"""Replay the test days as if they were happening live, checking every 12 hours.

At each check the system only sees payments made so far (the last 3 days of them).
This shows how early each ring would have been flagged.

Run after search.py:  python replay.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from detective import data, rings
from search import OUT, learning_periods

EVERY_HOURS = 12
HISTORY_DAYS = 3
QUEUE = 100       # how many rings people can look at in each check
OVERLAP = 2       # a case counts as flagged once an alert holds this many of its payments


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/HI-Small_Trans.csv"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    if not (out / "cases.json").exists():
        sys.exit("Run search.py first.")
    cases = [c for c in json.loads((out / "cases.json").read_text()) if c["rank"]]
    answers = json.loads((out / "answers_private.json").read_text())["answers"]
    df, _ = data.drop_quiet_tail(data.load(path))
    early, late, start = data.split_by_time(df)
    model = rings.train(learning_periods(early))

    of_case = {c["id"]: set(c["transfer_ids"]) for c in cases}
    times = df.set_index("id").time
    first, checks, flagged, now = {}, [], set(), start
    end = late.time.max()
    while now < end:
        now += pd.Timedelta(hours=EVERY_HOURS)
        seen = df[(df.time < now) & (df.time >= now - pd.Timedelta(days=HISTORY_DAYS))].copy()
        # Rank amounts using only what has been seen, so nothing leaks in from the future.
        seen["amount_rank"] = seen.groupby("currency", observed=True).amount.rank(pct=True)
        alerts = rings.link(seen, model.predict_proba(rings.describe(seen))[:, 1])[:QUEUE]
        new = []
        for alert in alerts:
            ids = set(df.id.loc[alert["rows"]])
            flagged |= ids
            for cid, wanted in of_case.items():
                if cid not in first and len(ids & wanted) >= min(OVERLAP, len(wanted)):
                    first[cid] = {"time": str(now), "made": int((times.loc[list(wanted)] < now).sum()),
                                  "total": len(wanted)}
                    new.append(cid)
        checks.append({"time": str(now), "payments_seen": int(((late.time < now)).sum()), "new_cases": new})
        print(f"{now:%d %b %H:%M}  {len(alerts):>3} alerts, {len(new):>2} of our cases flagged for the first time", flush=True)

    # Results for the write-up. These use the labels, so they are kept out of the app's data.
    late_ids = set(late.id)
    hits = late[late.id.isin(flagged & late_ids)]
    real = [first[c["id"]] for c in cases if answers[c["id"]]["real"] and c["id"] in first]
    n_real = sum(answers[c["id"]]["real"] for c in cases)
    left = [1 - r["made"] / r["total"] for r in real]
    result = {"real_rings_flagged_live": len(real), "real_rings": n_real,
              "flagged_before_finished": sum(r["made"] < r["total"] for r in real),
              "average_share_of_payments_still_to_come": float(np.mean(left)),
              "payments_flagged": len(hits), "laundering_flagged": int(hits.label.sum()),
              "laundering_total": int(late.label.sum())}
    (out / "replay.json").write_text(json.dumps({"every_hours": EVERY_HOURS, "checks": checks, "cases": first}))
    results = json.loads((out / "results.json").read_text())
    results["replay"] = result
    (out / "results.json").write_text(json.dumps(results, indent=2))
    print("\nLIVE REPLAY RESULTS")
    for name, value in result.items():
        print(f"  {name.replace('_', ' ')}: {value:.1%}" if isinstance(value, float) else f"  {name.replace('_', ' ')}: {value:,}")


if __name__ == "__main__":
    main()
