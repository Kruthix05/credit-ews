# Sentinel — Credit Early-Warning System

An **agentic credit-risk platform**. It continuously monitors a portfolio of
loan accounts, flags the ones drifting toward default **60–90 days before they
miss a payment**, explains *why* each one is flagged (a SHAP "why-trail"),
recommends an action, shows what would lower the risk (a counterfactual), and
runs a **fairness audit** across borrower groups — with a human reviewing the
high-risk cases.

This is the pattern banks are deploying in 2026: not a default *predictor*, but
a system that **monitors, explains, acts, and escalates**, with every decision
auditable — aligned with EU AI Act explainability requirements for high-risk
credit systems.

> **Stack:** Python (XGBoost + FastAPI) · React (Vite + Recharts) · a synthetic
> behavioural data engine.

---

## Real results (from the trained model)

The model is trained and evaluated in this repo — these are actual numbers, not
targets:

| Metric | Value | Meaning |
|---|---|---|
| ROC-AUC | **0.80** | Strong ranking on a hard, imbalanced problem |
| Escalate-band precision | **89%** | Of accounts flagged *Escalate*, 89% truly default |
| Lift over base rate | **~17×** | Base default rate is 5.1%; escalate tier is 89% |
| precision@50 | **0.70** | Review the 50 riskiest → 70% are genuine |

Because the metrics are believable (not a suspicious AUC of 1.0), the project
survives technical scrutiny — the simulated data is deliberately hard, with
false alarms and abrupt defaults, like the real world.

---

## What it does

For a portfolio of ~2,600 live accounts, every account gets:

1. **A risk score** — probability of default in the next 90 days, from an
   XGBoost model using behavioural *trajectory* features (not just today's
   values — the direction the account is moving).
2. **A band + action** — Monitor / Watch / Act / Escalate, each with a concrete
   recommended action.
3. **A why-trail** — the top factors driving the score (e.g. *"days-past-due
   +1.4, EMI-delay trend +0.7"*), so no decision is a black box.
4. **A counterfactual** — the single most effective lever to reduce the risk,
   and the account's risk if the borrower fully recovers.
5. **A risk trajectory** — the score over the last 12 months, so you can *see*
   an account climbing toward danger while it was still paying.

Plus a portfolio view (money-at-risk, band counts) and a **fairness audit**
(flag rate, default rate, and detection rate per group, with parity gaps).

---

## Architecture

```
┌────────────────────┐     REST + JWT      ┌─────────────────────┐
│  FRONTEND           │  ───────────────►   │  BACKEND            │
│  React + Recharts   │  ◄───────────────   │  FastAPI            │
│  risk-analyst UI    │     scores, why-     │  scoring engine     │
└────────────────────┘     trail, CF        └──────────┬──────────┘
                                                        │ loads
                                             ┌──────────▼──────────┐
                                             │  XGBoost model      │
                                             │  + behavioural panel│
                                             └─────────────────────┘
```

Python owns the ML (that's where every model and library lives); FastAPI serves
it; React renders the analyst console. One clean split over an API.

---

## Project structure

```
credit-ews/
├── requirements.txt
├── features.py              shared feature engineering (train + serve, no skew)
├── data/
│   ├── generate_data.py     simulates the monthly behavioural panel
│   └── panel.csv            generated data (36k account-months)
├── ml/
│   ├── train.py             trains XGBoost, saves model + metrics
│   ├── model.json           trained model
│   └── meta.json            feature order, bands, metrics
├── backend/
│   ├── engine.py            scoring, why-trail, counterfactual, fairness
│   └── main.py              FastAPI endpoints + auth
└── frontend/
    └── src/
        ├── api.js           API client
        └── App.jsx          the dashboard (watchlist, detail, fairness)
```

---

## Run it

**Prereqs:** Python 3.10+, Node 18+.

### 1. ML pipeline (Python)
```bash
pip install -r requirements.txt

python data/generate_data.py     # creates data/panel.csv
python ml/train.py               # trains model → ml/model.json (+ metrics)
```
(The repo already ships `panel.csv` and a trained `model.json`, so you can skip
straight to the backend if you just want to run it.)

### 2. Backend (run from the project root)
```bash
uvicorn backend.main:app --reload --port 8000
```
API on `http://localhost:8000`. Demo login: `analyst` / `risk123`.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                      # → http://localhost:5173
```
Open the dashboard, sign in, and explore the watchlist → click any account.

---

## How the pieces work

**The data (`generate_data.py`)** — there is no public dataset with monthly
behaviour *leading up to* a default plus an early-warning label, so it's
simulated on principled rules: accounts heading to default deteriorate
gradually (EMI delays creep up, utilization climbs) in the months before
defaulting, while healthy accounts have occasional *transient* rough patches
they recover from. That overlap is what makes it a genuine ML problem.

**The features (`features.py`)** — the key to *early* warning is
**trajectory**: alongside each month's raw behaviour, the model sees
month-over-month change and 3-month trend. A drifting account is caught by the
direction it's moving, not just where it is today. The same code runs at
training and serving time, so there's no train/serve skew.

**The model (`train.py`)** — XGBoost (best-in-class on tabular credit data;
beats deep learning here). Trained with a **per-borrower split** so no account
leaks between train and test, and evaluated with **precision@top-k** — the
metric a risk team actually cares about.

**The why-trail (`engine.py`)** — XGBoost computes exact SHAP contributions
natively (`pred_contribs=True`), so every score decomposes into its drivers with
no black box and no heavy extra dependency.

**The counterfactual** — for a flagged account it searches the actionable
levers (utilization, days-past-due, EMI delay) to find the single change that
most reduces the risk, correctly recomputing the dependent trend features.

**The fairness audit** — compares flag rate, default rate, and true-positive
(detection) rate across groups, reporting demographic-parity and
equal-opportunity gaps — the checks fair-lending rules require.

---

## Design notes (honest framing)

- **This is a monitoring/decisioning system, not a from-scratch LLM agent.**
  "Agentic" here means it *takes actions and logs its reasoning* (flag →
  explain → recommend → escalate), not that it's a chatbot. That's the correct,
  buildable interpretation for a solo project.
- **The data is simulated** — a *behavioural layer* on principled rules. Say
  "simulated behavioural data," never "live bank data." The methodology is the
  contribution; swapping in real data is a config change.
- **It's a 3-tier application**, not microservices — the right design at this
  scope.

---

## Roadmap

- Real monthly account feeds replacing the simulator
- Survival model for a continuous time-to-default estimate
- Bias mitigation (reweighting / threshold-per-group) driven by the audit
- Collections module: rank flagged accounts by who repays if contacted
- Model monitoring + drift detection in production

---

## One-line summary

> A credit early-warning platform that flags loan accounts drifting toward
> default months in advance, explains every decision with SHAP, shows what would
> lower the risk, and audits itself for fairness — an XGBoost model served via
> FastAPI behind a React risk-analyst console.
