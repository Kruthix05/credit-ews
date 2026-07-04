"""
Shared feature engineering for the Credit Early-Warning System.

Imported by BOTH ml/train.py and backend/engine.py so the exact same
features are built at training time and serving time (no train/serve skew).

The key idea that makes this an EARLY-WARNING system rather than a static
default classifier: alongside each month's raw behaviour we compute
*trajectory* features — month-over-month change and 3-month trend. A drifting
account is caught by the direction it is moving, not just where it is today.
"""
import numpy as np
import pandas as pd

# Raw monthly behavioural signals recorded per account.
BEHAVIOUR = ["emi_delay_days", "utilization", "partial_payments", "balance_volatility", "dpd"]
# Static borrower attributes.
STATIC = ["income", "loan_amount", "tenure", "interest_rate", "age"]

# Human-readable labels for the dashboard "why-trail".
FEATURE_LABELS = {
    "emi_delay_days": "EMI delay (days)",
    "utilization": "Credit utilization",
    "partial_payments": "Partial payments",
    "balance_volatility": "Balance volatility",
    "dpd": "Days past due",
    "emi_delay_days_delta": "EMI delay trend (MoM)",
    "utilization_delta": "Utilization trend (MoM)",
    "dpd_delta": "Days-past-due trend (MoM)",
    "emi_delay_days_trend3": "EMI delay 3-mo trend",
    "utilization_trend3": "Utilization 3-mo trend",
    "dpd_trend3": "Days-past-due 3-mo trend",
    "income": "Income",
    "loan_amount": "Loan amount",
    "tenure": "Loan tenure",
    "interest_rate": "Interest rate",
    "age": "Age",
    "dti": "Debt-to-income",
}


def feature_columns():
    """The exact ordered list of model input features."""
    cols = list(STATIC) + ["dti"] + list(BEHAVIOUR)
    for b in ["emi_delay_days", "utilization", "dpd"]:
        cols.append(b + "_delta")
        cols.append(b + "_trend3")
    return cols


def build_features(panel: pd.DataFrame) -> pd.DataFrame:
    """
    Given the full monthly panel (all accounts, all months) return a frame
    indexed the same as `panel` with the engineered feature columns plus
    account_id and month, ready to score or train on.
    """
    df = panel.sort_values(["account_id", "month"]).copy()

    df["dti"] = df["loan_amount"] / df["income"]

    g = df.groupby("account_id", sort=False)
    for b in ["emi_delay_days", "utilization", "dpd"]:
        # month-over-month change
        df[b + "_delta"] = g[b].diff().fillna(0.0)
        # 3-month trend = current minus value 3 months ago (average slope proxy)
        df[b + "_trend3"] = (df[b] - g[b].shift(3)).fillna(df[b + "_delta"] * 3)

    return df
