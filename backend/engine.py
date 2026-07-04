"""
Scoring engine for the Credit Early-Warning System.

Loads the trained model + the account panel and exposes everything the API
needs: live risk scores, the SHAP "why-trail" for each account, a recommended
action, a counterfactual ("what would flip this account back to safe"),
per-account risk history, portfolio totals, and a fairness audit.

Notes on explainability: XGBoost computes exact SHAP values natively via
`pred_contribs=True` — no separate SHAP library needed, and it's fast enough
to serve per request. Contributions are in log-odds space; the sign is what
matters (positive pushes default risk up).
"""
import os
import json
import numpy as np
import pandas as pd
import xgboost as xgb

from features import build_features, feature_columns, FEATURE_LABELS

# score -> band (must match the meaning of ml/meta.json "bands")
ESCALATE, ACT, WATCH = 0.75, 0.55, 0.30
ACTIONABLE = ["utilization", "emi_delay_days", "dpd", "partial_payments"]
HEALTHY_TARGET = {"utilization": 0.30, "emi_delay_days": 1.0, "dpd": 0.0, "partial_payments": 0}

ACTIONS = {
    "escalate": "Escalate to a human risk officer for review now",
    "act": "Offer EMI restructuring and contact the borrower",
    "watch": "Send a payment reminder; monitor weekly",
    "monitor": "No action — routine monitoring",
}


def band_of(score: float) -> str:
    if score >= ESCALATE:
        return "escalate"
    if score >= ACT:
        return "act"
    if score >= WATCH:
        return "watch"
    return "monitor"


class Engine:
    def __init__(self, panel_path, model_path, meta_path):
        self.panel = pd.read_csv(panel_path)
        self.meta = json.load(open(meta_path))
        self.cols = self.meta["features"]

        self.booster = xgb.Booster()
        self.booster.load_model(model_path)

        self.feat = build_features(self.panel)
        # score every account-month once (used for risk history sparklines)
        self.feat["score"] = self.booster.inplace_predict(
            self.feat[self.cols].values.astype("float32")
        )

        # "now" = latest month, accounts still performing (not hard-defaulted)
        self.now_month = int(self.panel["month"].max())
        mask = (self.panel["month"] == self.now_month) & (self.panel["hard_default"] == 0)
        self.now = self.feat[mask].copy()
        self.now_idx = self.now.index
        self.now["group"] = self.panel.loc[self.now_idx, "group"].values
        self.now["actual"] = self.panel.loc[self.now_idx, "default_next_90d"].values

        # SHAP contributions for all current accounts, in one batch
        dm = xgb.DMatrix(self.now[self.cols].values, feature_names=self.cols)
        self.contribs = self.booster.predict(dm, pred_contribs=True)  # (n, k+1), last col = bias
        self._row_pos = {aid: i for i, aid in enumerate(self.now["account_id"].values)}

    # ---------- helpers ----------
    def _whytrail(self, aid, top=5):
        row = self.contribs[self._row_pos[aid]][:-1]  # drop bias term
        acct = self.now[self.now["account_id"] == aid].iloc[0]
        pairs = sorted(zip(self.cols, row), key=lambda kv: abs(kv[1]), reverse=True)[:top]
        out = []
        for feat, contrib in pairs:
            out.append({
                "feature": FEATURE_LABELS.get(feat, feat),
                "raw_feature": feat,
                "value": round(float(acct[feat]), 3),
                "impact": round(float(contrib), 3),
                "direction": "raises" if contrib > 0 else "lowers",
            })
        return out

    def _score_modified(self, aid, overrides: dict) -> float:
        """Re-score an account after overriding some current-month behaviours,
        correctly recomputing the dependent delta / 3-month-trend features."""
        acct = self.now[self.now["account_id"] == aid].iloc[0]
        vec = {c: float(acct[c]) for c in self.cols}
        hist = self.panel[self.panel["account_id"] == aid].sort_values("month")
        prev1 = hist[hist["month"] == self.now_month - 1]
        prev3 = hist[hist["month"] == self.now_month - 3]
        for f, newval in overrides.items():
            vec[f] = float(newval)
            if f + "_delta" in vec:
                p1 = float(prev1[f].iloc[0]) if len(prev1) else float(acct[f])
                vec[f + "_delta"] = newval - p1
            if f + "_trend3" in vec:
                p3 = float(prev3[f].iloc[0]) if len(prev3) else float(acct[f])
                vec[f + "_trend3"] = newval - p3
        arr = np.array([[vec[c] for c in self.cols]], dtype="float32")
        return float(self.booster.inplace_predict(arr)[0])

    def _counterfactual(self, aid, score):
        """Find the single most effective lever that most reduces risk, plus the
        combined 'if the borrower fully recovers' score."""
        if score < WATCH:
            return None
        best = None
        for f in ACTIONABLE:
            cur = float(self.now[self.now["account_id"] == aid].iloc[0][f])
            tgt = HEALTHY_TARGET[f]
            if cur <= tgt:
                continue
            new_score = self._score_modified(aid, {f: tgt})
            drop = score - new_score
            if best is None or drop > best["drop"]:
                best = {"raw_feature": f, "feature": FEATURE_LABELS.get(f, f),
                        "from": round(cur, 2), "to": tgt,
                        "new_score": round(new_score, 3), "drop": drop}
        combined = self._score_modified(aid, {f: HEALTHY_TARGET[f] for f in ACTIONABLE})
        if best:
            best.pop("drop", None)
        return {"top_lever": best, "recovered_score": round(combined, 3)}

    # ---------- API-facing ----------
    def accounts(self, flag=None):
        out = []
        for _, r in self.now.iterrows():
            s = float(r["score"])
            b = band_of(s)
            if flag and flag != "all" and b != flag:
                continue
            wt = self._whytrail(int(r["account_id"]), top=1)
            out.append({
                "account_id": int(r["account_id"]),
                "score": round(s, 3),
                "band": b,
                "group": r["group"],
                "top_reason": wt[0]["feature"] if wt else "",
                "utilization": round(float(r["utilization"]), 3),
                "emi_delay_days": round(float(r["emi_delay_days"]), 1),
                "dpd": round(float(r["dpd"]), 1),
                "loan_amount": round(float(r["loan_amount"]), 0),
                "actual": int(r["actual"]),  # ground truth (for demo/eval only)
            })
        out.sort(key=lambda x: -x["score"])
        return out

    def account_detail(self, aid):
        r = self.now[self.now["account_id"] == aid]
        if len(r) == 0:
            return None
        r = r.iloc[0]
        s = float(r["score"])
        b = band_of(s)
        hist = self.feat[self.feat["account_id"] == aid].sort_values("month")
        history = [{
            "month": int(h["month"]),
            "score": round(float(h["score"]), 3),
            "emi_delay_days": round(float(h["emi_delay_days"]), 1),
            "utilization": round(float(h["utilization"]), 3),
            "dpd": round(float(h["dpd"]), 1),
        } for _, h in hist.iterrows()]
        return {
            "account_id": int(aid),
            "score": round(s, 3),
            "band": b,
            "group": r["group"],
            "action": ACTIONS[b],
            "actual": int(r["actual"]),
            "static": {
                "income": round(float(r["income"]), 0),
                "loan_amount": round(float(r["loan_amount"]), 0),
                "interest_rate": round(float(r["interest_rate"]), 4),
                "tenure": int(r["tenure"]),
                "age": int(r["age"]),
            },
            "why_trail": self._whytrail(aid, top=5),
            "counterfactual": self._counterfactual(aid, s),
            "history": history,
        }

    def portfolio(self):
        counts = {"escalate": 0, "act": 0, "watch": 0, "monitor": 0}
        money_at_risk = 0.0
        exposure = 0.0
        for _, r in self.now.iterrows():
            s = float(r["score"])
            b = band_of(s)
            counts[b] += 1
            exposure += float(r["loan_amount"])
            if b in ("act", "escalate"):
                money_at_risk += float(r["loan_amount"]) * s  # expected-loss proxy
        return {
            "total_accounts": int(len(self.now)),
            "flagged": counts["escalate"] + counts["act"] + counts["watch"],
            "bands": counts,
            "money_at_risk": round(money_at_risk, 0),
            "total_exposure": round(exposure, 0),
            "as_of_month": self.now_month,
            "model_auc": self.meta["metrics"]["auc"],
        }

    def fairness(self):
        rows = []
        tprs, flags = {}, {}
        for grp, sub in self.now.groupby("group"):
            s = sub["score"].values
            truth = sub["actual"].values
            flagged = s >= ACT
            flag_rate = float(flagged.mean())
            pos = truth == 1
            tpr = float(flagged[pos].mean()) if pos.sum() else 0.0
            flags[grp] = flag_rate
            tprs[grp] = tpr
            rows.append({
                "group": grp,
                "accounts": int(len(sub)),
                "flag_rate": round(flag_rate, 3),
                "default_rate": round(float(truth.mean()), 3),
                "true_positive_rate": round(tpr, 3),
            })
        vals_f = list(flags.values())
        vals_t = list(tprs.values())
        return {
            "groups": rows,
            "demographic_parity_diff": round(abs(vals_f[0] - vals_f[1]), 3) if len(vals_f) == 2 else None,
            "equal_opportunity_diff": round(abs(vals_t[0] - vals_t[1]), 3) if len(vals_t) == 2 else None,
        }
