"""
Synthetic data generator for the Credit Early-Warning System.

Why simulate? There is no public dataset that contains *monthly account
behaviour leading up to* a default with a 60-90 day early-warning label — real
ones are proprietary. So we generate a behavioural panel on principled rules:

  - Each borrower has static attributes (income, loan, rate, age, group).
  - A subset will eventually default, at some month `default_month`.
  - In the ~4 months BEFORE defaulting, a defaulter's behaviour deteriorates
    gradually (EMI delays creep up, utilization climbs, days-past-due grows).
  - The label `default_next_90d` is 1 in the 1-3 months before hard default —
    i.e. while the account is still *performing*. That is the early-warning
    window the model must learn to detect.

Output:
  data/panel.csv    full monthly panel (for training + account history)
  data/report.txt   quick summary of the generated data

Run:  python data/generate_data.py
"""
import os
import numpy as np
import pandas as pd

OUT = os.path.join(os.path.dirname(__file__), "panel.csv")
RNG = np.random.default_rng(42)

N = 3000          # borrowers
T = 12            # observed months (0..11); "now" = month 11
FIRST_AT_RISK = 4 # defaults can't happen in the first few months


def main():
    # ---- static borrower attributes ----
    income = RNG.lognormal(mean=10.9, sigma=0.45, size=N)          # ~ annual income
    loan_amount = income * RNG.uniform(0.4, 4.0, size=N)
    tenure = RNG.integers(12, 60, size=N)
    interest = RNG.uniform(0.10, 0.28, size=N)
    age = RNG.integers(23, 60, size=N)
    group = RNG.choice(["A", "B"], size=N, p=[0.62, 0.38])         # protected attr (fairness)

    dti = loan_amount / income
    frag = (dti - dti.mean()) / dti.std()

    # probability a borrower ever defaults — driven by debt load + rate
    logit = -1.95 + 0.55 * frag + 0.35 * (interest - 0.19) / 0.05
    p_default = 1 / (1 + np.exp(-logit))
    # inject a mild real-world label bias by group so the fairness audit has teeth
    p_default = np.clip(p_default + np.where(group == "B", 0.035, 0.0), 0.02, 0.85)

    will_default = RNG.random(N) < p_default
    # default month can fall just beyond the observation window, so that at
    # "now" (month 11) some accounts are mid-deterioration but not yet defaulted
    default_month = np.where(will_default, RNG.integers(FIRST_AT_RISK, T + 3, size=N), -1)

    # some defaults build up gradually (good early warning); others hit abruptly
    onset = RNG.choice(["gradual", "abrupt"], size=N, p=[0.6, 0.4])

    rows = []
    for i in range(N):
        base_delay = RNG.uniform(0, 2.5)      # this borrower's healthy baseline
        base_util = RNG.uniform(0.18, 0.5)
        dm = default_month[i]
        stress_timer, stress_level = 0, 0.0

        for m in range(T):
            # ---- transient stress: a rough patch that healthy accounts recover
            # from. This is what creates false alarms and makes the problem hard:
            # an elevated month does NOT always mean a coming default. ----
            if stress_timer > 0:
                stress = stress_level
                stress_timer -= 1
            elif RNG.random() < 0.10:
                stress_timer = int(RNG.integers(1, 3))
                stress_level = float(RNG.uniform(0.15, 0.55))
                stress = stress_level
            else:
                stress = 0.0

            # ---- genuine deterioration ramp toward default ----
            if will_default[i] and dm != -1:
                mtd = dm - m
                if onset[i] == "gradual":
                    ramp = 0.0 if mtd > 5 else float(np.clip((5 - mtd) / 5.0, 0, 1))
                else:  # abrupt — little early warning
                    ramp = 0.0 if mtd > 2 else float(np.clip((2 - mtd) / 2.0, 0, 1))
                ramp *= RNG.uniform(0.6, 1.0)
            else:
                ramp = 0.0

            # both real deterioration and transient stress push the same signals
            drive = max(ramp, stress * 0.85)

            emi_delay = max(0.0, base_delay + drive * RNG.uniform(5, 15) + RNG.normal(0, 1.8))
            util = float(np.clip(base_util + drive * RNG.uniform(0.12, 0.38) + RNG.normal(0, 0.06), 0.05, 1.35))
            partials = int(RNG.poisson(0.08 + drive * 1.3))
            volatility = float(0.10 + drive * 0.35 + abs(RNG.normal(0, 0.07)))
            dpd = float(max(0.0, emi_delay - 3 + drive * RNG.uniform(0, 16) + RNG.normal(0, 2)))

            hard_default = int(will_default[i] and dm != -1 and m >= dm)
            # early-warning label: 1 in the 1-3 months before hard default
            label = int(will_default[i] and dm != -1 and (dm - m) in (1, 2, 3))

            rows.append({
                "account_id": 100000 + i,
                "month": m,
                "income": round(float(income[i]), 2),
                "loan_amount": round(float(loan_amount[i]), 2),
                "tenure": int(tenure[i]),
                "interest_rate": round(float(interest[i]), 4),
                "age": int(age[i]),
                "group": group[i],
                "emi_delay_days": round(emi_delay, 1),
                "utilization": round(util, 3),
                "partial_payments": partials,
                "balance_volatility": round(volatility, 3),
                "dpd": round(dpd, 1),
                "hard_default": hard_default,
                "default_next_90d": label,
            })

    df = pd.DataFrame(rows)
    df.to_csv(OUT, index=False)

    now = df[df["month"] == T - 1]
    live = now[now["hard_default"] == 0]
    report = [
        f"Borrowers: {N}   Months: {T}   Rows: {len(df)}",
        f"Ever-default borrowers: {int(will_default.sum())} ({will_default.mean()*100:.1f}%)",
        f"Positive early-warning labels (all months): {int(df['default_next_90d'].sum())}",
        f"'Now' (month {T-1}) live accounts: {len(live)}",
        f"  of which truly heading to default in 90d: {int(live['default_next_90d'].sum())}",
        f"Default rate by group: " + ", ".join(
            f"{grp}={sub['default_next_90d'].mean()*100:.1f}%"
            for grp, sub in df.groupby('group')),
        f"Saved -> {OUT}",
    ]
    txt = "\n".join(report)
    with open(os.path.join(os.path.dirname(__file__), "report.txt"), "w") as f:
        f.write(txt + "\n")
    print(txt)


if __name__ == "__main__":
    main()
