"""Make a small fake dataset, so you can try everything before the real data arrives.

It has the same columns as the real file. Scores on it mean nothing: the laundering was
planted by this script, so it's far easier to find than in the real data.
"""
import sys

import numpy as np
import pandas as pd

def make(n=60_000, accounts=8_000, rings=150, days=10, seed=0):
    rng = np.random.default_rng(seed)
    start = pd.Timestamp("2022-09-01")
    minutes = days * 1440
    formats = ["Cheque", "Credit Card", "ACH", "Cash", "Wire"]
    rows = []
    src, dst = rng.integers(0, accounts, n), rng.integers(0, accounts, n)
    amount = np.round(rng.lognormal(6, 2, n), 2)
    for s, d, a, t, f in zip(src, dst, amount, rng.integers(0, minutes, n), rng.choice(formats, n)):
        rows.append((t, s, d, a, f, 0))
    for boss in rng.choice(accounts, 60, replace=False):  # honest payroll, to cause false alarms
        t0 = rng.integers(0, minutes - 600)
        for d in rng.choice(accounts, rng.integers(6, 25), replace=False):
            rows.append((t0 + rng.integers(0, 600), boss, d, round(rng.normal(3000, 500), 2), "ACH", 0))
    for r in range(rings):
        t0 = rng.integers(0, minutes - 2000)
        people = rng.choice(accounts, 9, replace=False)
        hub, rest = people[0], people[1:]
        def pay(s, d, t):
            rows.append((t, s, d, round(rng.normal(9000, 1500), 2), "ACH", 1))
        if r % 3 == 0:
            for p in rest: pay(hub, p, t0 + rng.integers(0, 1900))
        elif r % 3 == 1:
            for p in rest: pay(p, hub, t0 + rng.integers(0, 1900))
        else:
            loop = list(people[:4])
            for i in range(4): pay(loop[i], loop[(i + 1) % 4], t0 + i * 300)
    t, s, d, a, f, y = zip(*rows)
    s, d = np.array(s), np.array(d)
    return pd.DataFrame({
        "Timestamp": (start + pd.to_timedelta(t, unit="m")).strftime("%Y/%m/%d %H:%M"),
        "From Bank": [f"{x % 40:03d}" for x in s], "Account": [f"8{x:07X}0" for x in s],
        "To Bank": [f"{x % 40:03d}" for x in d], "Account.1": [f"8{x:07X}0" for x in d],
        "Amount Received": a, "Receiving Currency": "US Dollar", "Amount Paid": a,
        "Payment Currency": "US Dollar", "Payment Format": f, "Is Laundering": y,
    }).sort_values("Timestamp").rename(columns={"Account.1": "Account"})

if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "data/sample.csv"
    make().to_csv(path, index=False)
    print(f"Wrote {path}")
