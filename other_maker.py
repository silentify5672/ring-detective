"""Test the same search on data from a different maker: SAML-D, from Bournemouth University.

Get SAML-D.csv from Kaggle (by Berkan Oztas), then run:  python other_maker.py data/SAML-D.csv
Takes about 20 minutes and needs about 7 GB of memory. Nothing in the search is changed for this data.
"""
import json
import sys

import numpy as np
import pandas as pd

from detective import rings, score

DAYS = 4      # look at 4 days at a time, like the IBM test
LEARN = 0.6   # learn from the first 60% of days
TOP = 100


def load(path):
    """Read SAML-D into the same layout as the IBM data. The type of laundering is never read."""
    d = pd.read_csv(path, usecols=["Time", "Date", "Sender_account", "Receiver_account", "Amount", "Payment_currency",
                                   "Sender_bank_location", "Receiver_bank_location", "Payment_type", "Is_laundering"],
                    dtype={"Sender_account": str, "Receiver_account": str, "Payment_type": "category", "Payment_currency": "category"})
    d["time"] = pd.to_datetime(d.Date + " " + d.Time)
    d = d.sort_values("time", kind="stable")
    # A few accounts appear under two countries, so give each one the first country it was seen in.
    seen = pd.concat([d[["time", f"{side}_account", f"{side}_bank_location"]].set_axis(["time", "account", "country"], axis=1)
                      for side in ("Sender", "Receiver")]).sort_values("time", kind="stable")
    country = seen.drop_duplicates("account").set_index("account").country
    name = lambda account: (account.map(country) + "_" + account).astype("category")
    df = pd.DataFrame({"time": d.time, "src": name(d.Sender_account), "dst": name(d.Receiver_account), "amount": d.Amount,
                       "currency": d.Payment_currency, "format": d.Payment_type, "label": d.Is_laundering}).reset_index(drop=True)
    df["id"] = df.index
    df["amount_rank"] = df.groupby("currency", observed=True).amount.rank(pct=True)
    return df


def periods(df):
    """Split into 4-day periods. A short last one joins the one before it."""
    day = (df.time.dt.normalize() - df.time.min().normalize()).dt.days
    period, left_over = day // DAYS, (day.max() + 1) % DAYS
    if 0 < left_over < 0.6 * DAYS and period.max():
        period = period.where(period < period.max(), period.max() - 1)
    return [p for _, p in df.groupby(period)]


def main():
    df = load(sys.argv[1] if len(sys.argv) > 1 else "data/SAML-D.csv")
    day = (df.time.dt.normalize() - df.time.min().normalize()).dt.days
    cut = round((day.max() + 1) * LEARN)
    early, late = df[day < cut], df[day >= cut].reset_index(drop=True)
    del df
    print(f"Learning from {len(early):,} payments in {cut} days, testing on {len(late):,} in {day.max() + 1 - cut} days", flush=True)
    model, chances, found = rings.train(periods(early)), [], []
    for p in periods(late):
        chances.append(model.predict_proba(rings.describe(p))[:, 1])
        found += rings.link(p, chances[-1])
    found.sort(key=lambda r: -r["score"])
    result = score.report(late, found, score.is_real(late, found), TOP)
    checked = result["transfers_checked"]
    rows = late.loc[np.unique(np.concatenate([r["rows"] for r in found[:TOP]]))]
    print(json.dumps({"ring detective": result,
                      "same model, no rings": score.top_payments(late, np.concatenate(chances), checked),
                      "biggest transfers": score.biggest_transfers(late, checked),
                      "caught by payment type": rows[rows.label == 1].format.value_counts().to_dict()}, indent=2))


if __name__ == "__main__":
    main()
