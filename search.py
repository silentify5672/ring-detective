"""Find suspicious rings, rank them, score them and save the best cases.

Run:  python search.py                    (real data)
      python search.py data/sample.csv output/sample        (fake data, to try it out)
      python search.py data/LI-Small_Trans.csv output/li    (other data, saved separately)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

from detective import data, rings, score, why

TOP = 100          # cases for the app
AI_TEST = 25       # real and false cases (each) for testing the AI
AI_TEST_FROM = 200 # pick them from rings a person might really see
OUT = Path(__file__).resolve().parent / "output"


def learning_periods(early, days=3):
    """Split the earlier days into short periods, so the model sees more than one."""
    dates = sorted(early.time.dt.normalize().unique())
    chunks = np.array_split(np.array(dates), max(1, len(dates) // days))
    return [early[early.time.dt.normalize().isin(c)] for c in chunks]


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "data/HI-Small_Trans.csv"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT
    clock = time.time()
    def say(text):
        print(f"[{time.time() - clock:5.0f}s] {text}", flush=True)

    say(f"Loading {path}")
    df, dropped = data.drop_quiet_tail(data.load(path))
    say(f"{len(df):,} transfers, {int(df.label.sum()):,} labelled laundering "
        f"(dropped {dropped:,} from quiet final days)")
    early, late, cut = data.split_by_time(df)
    say(f"Learning from before {cut:%d %b}, testing from then on")
    model = rings.train(learning_periods(early))
    say("Learned. Scoring the later transfers")
    chance = model.predict_proba(rings.describe(late))[:, 1]
    found = rings.link(late, chance)
    if not found:
        sys.exit("No suspicious rings found.")
    real = score.is_real(late, found)
    say(f"Found {len(found):,} rings, {int(real.sum()):,} real")

    main_result = score.report(late, found, real, TOP)
    budget, risky = main_result["transfers_checked"], score.riskiest_format(early)
    results = {"ring detective": main_result,
               "same model, no rings": score.top_payments(late, chance, budget),
               f"biggest {risky}": score.biggest_transfers(late, budget, risky),
               "biggest transfers": score.biggest_transfers(late, budget)}
    print(f"\nRESULTS on later days ({int(late.label.sum()):,} laundering transfers)")
    print(f"{'method':<22}{'real in top ' + str(TOP):>16}{'transfers checked':>20}{'laundering caught':>20}")
    for name, r in results.items():
        print(f"{name:<22}{str(r.get('real_rings', '-')):>16}{r['transfers_checked']:>20,}"
              f"{r['laundering_caught']:>12,} ({r['share_caught']:.1%})")
    print()

    # Cases to save: the top ones, plus a mix of real and false ones to test the AI.
    rng = np.random.default_rng(0)
    near = np.arange(min(AI_TEST_FROM, len(found)))
    each = min(AI_TEST, int(real[near].sum()), int((~real[near]).sum()))
    ai_test = np.concatenate([rng.choice(near[real[near]], each, replace=False),
                              rng.choice(near[~real[near]], each, replace=False)])
    rng.shuffle(ai_test)
    late = late.assign(src=late.src.astype(str), dst=late.dst.astype(str))
    chosen = list(dict.fromkeys([*range(min(TOP, len(found))), *map(int, ai_test)]))
    say("Working out why each case was flagged")
    reasons = why.explain(model, late, [found[i] for i in chosen], why.learn_facts(early, late))
    cases, answers, accounts = [], {}, set()
    for i, clues in zip(chosen, reasons):
        rows, name = late.loc[found[i]["rows"]], f"C{i + 1:04d}"
        people = set(rows.src) | set(rows.dst)
        accounts |= people
        cases.append({"id": name, "kind": found[i]["kind"], "hub": found[i]["hub"],
                      "rank": i + 1 if i < TOP else None, "transfers": len(rows), "accounts": len(people),
                      "start": str(rows.time.min()), "end": str(rows.time.max()),
                      "transfer_ids": rows.id.astype(int).tolist(), "why": clues})
        answers[name] = {"real": bool(real[i]), "model_chance": found[i]["chance"]}

    out.mkdir(parents=True, exist_ok=True)
    context = late[late.src.isin(accounts) | late.dst.isin(accounts)]
    context.drop(columns=["label", "amount_rank"]).to_csv(out / "transfers.csv", index=False)
    (out / "cases.json").write_text(json.dumps(cases))
    (out / "results.json").write_text(json.dumps(results, indent=2))
    # The answers live in their own file, so they can't reach the AI or the app by accident.
    (out / "answers_private.json").write_text(json.dumps(
        {"ai_test": [f"C{int(i) + 1:04d}" for i in ai_test], "answers": answers}))
    say(f"Saved {len(cases)} cases and {len(context):,} transfers to {out}/")


if __name__ == "__main__":
    main()
