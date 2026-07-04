"""
Train the Credit Early-Warning model.

  - Builds trajectory features (features.py)
  - Splits BY BORROWER (never the same account in train and test — that would
    leak an account's future into its own training rows)
  - Trains an XGBoost classifier (best-in-class on tabular credit data;
    outperforms deep learning here and gives exact SHAP contributions for free)
  - Reports AUC, precision/recall, and precision@top-k (what a risk team lives by)

Output:
  ml/model.json    trained booster
  ml/meta.json     feature order, score bands, base rate, metrics
  ml/report.txt    human-readable evaluation

Run:  python ml/train.py
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import roc_auc_score, precision_score, recall_score, average_precision_score
import xgboost as xgb

from features import build_features, feature_columns

HERE = os.path.dirname(__file__)
PANEL = os.path.join(HERE, "..", "data", "panel.csv")

# Score bands the dashboard uses to turn a probability into an action.
BANDS = {"monitor": 0.30, "watch": 0.55, "act": 0.75}  # >=0.75 => escalate


def main():
    panel = pd.read_csv(PANEL)
    feat = build_features(panel)

    # only train on account-months that are still performing (an already
    # hard-defaulted month is not an early-warning case)
    train_pool = feat[panel["hard_default"] == 0].copy()

    cols = feature_columns()
    X = train_pool[cols].values
    y = panel.loc[train_pool.index, "default_next_90d"].values
    groups = train_pool["account_id"].values

    # leakage-safe split by borrower
    gss = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=7)
    tr, te = next(gss.split(X, y, groups))
    Xtr, Xte, ytr, yte = X[tr], X[te], y[tr], y[te]

    # soften the imbalance weight (sqrt) so predicted probabilities stay
    # calibrated enough for the dashboard's risk bands to mean something
    raw_scale = (len(ytr) - ytr.sum()) / max(1, ytr.sum())
    scale = float(np.sqrt(raw_scale))
    model = xgb.XGBClassifier(
        n_estimators=350, max_depth=4, learning_rate=0.05,
        subsample=0.9, colsample_bytree=0.8, min_child_weight=3,
        scale_pos_weight=scale, eval_metric="aucpr", n_jobs=4, random_state=7,
    )
    model.fit(Xtr, ytr)

    p = model.predict_proba(Xte)[:, 1]
    auc = roc_auc_score(yte, p)
    ap = average_precision_score(yte, p)
    pred = (p >= 0.5).astype(int)
    prec = precision_score(yte, pred, zero_division=0)
    rec = recall_score(yte, pred, zero_division=0)

    # precision@top-k: if a risk officer reviews the k riskiest accounts,
    # how many are genuinely heading to default?
    order = np.argsort(-p)
    patk = {}
    for k in (50, 100, 200):
        idx = order[:k]
        patk[f"precision@{k}"] = round(float(yte[idx].mean()), 3)

    metrics = {
        "auc": round(float(auc), 3),
        "average_precision": round(float(ap), 3),
        "precision@0.5": round(float(prec), 3),
        "recall@0.5": round(float(rec), 3),
        **patk,
        "test_positive_rate": round(float(yte.mean()), 3),
        "n_train": int(len(ytr)), "n_test": int(len(yte)),
    }

    booster = model.get_booster()
    booster.save_model(os.path.join(HERE, "model.json"))
    meta = {
        "features": cols,
        "bands": BANDS,
        "base_rate": round(float(y.mean()), 4),
        "metrics": metrics,
    }
    with open(os.path.join(HERE, "meta.json"), "w") as f:
        json.dump(meta, f, indent=2)

    lines = ["=== Credit Early-Warning — model evaluation ===",
             f"features: {len(cols)}   train rows: {metrics['n_train']}   test rows: {metrics['n_test']}",
             f"test positive rate (base): {metrics['test_positive_rate']}", ""]
    for k, v in metrics.items():
        lines.append(f"{k:22s} {v}")
    txt = "\n".join(lines)
    with open(os.path.join(HERE, "report.txt"), "w") as f:
        f.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
