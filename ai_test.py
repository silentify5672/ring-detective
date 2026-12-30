"""Does the AI help? Compare it with the model alone, on the same cases.

Run:  python ai_test.py --practice    (12 other cases, for improving the prompt)
      python ai_test.py               (the 50 test cases, once the prompt is final)
Finished reports are saved, so running it again only does the missing ones.
"""
import argparse
import json
import sys
import time

from openai import RateLimitError
from sklearn.metrics import roc_auc_score

from detective import store
from detective.factcheck import check
from detective.investigator import make_client


def tally(pairs):
    """pairs = [(decision, is it really laundering)]"""
    right = sum((d == "escalate") == real for d, real in pairs if d != "unsure")
    return {"right": right, "unsure": sum(d == "unsure" for d, _ in pairs),
            "missed": sum(d == "dismiss" and real for d, real in pairs),
            "false alarms": sum(d == "escalate" and not real for d, real in pairs)}


def patiently(job, tries=5):
    """Free plans limit calls per minute and per day. Wait out the first, give up on the second."""
    for attempt in range(tries):
        try:
            return job()
        except RateLimitError as error:
            if "perday" in str(error).lower() or attempt == tries - 1:
                raise
            print("  Google asked us to slow down. Waiting a minute...", flush=True)
            time.sleep(60)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--practice", action="store_true")
    options = parser.parse_args()
    limit = options.limit
    store.load_env()
    cases, transfers = store.load_cases()
    private = json.loads((store.OUT / "answers_private.json").read_text())
    by_id = {c["id"]: c for c in cases}
    client, model = None, store.MODEL
    print(f"Using {model}")

    ids = private["ai_test"]
    if options.practice:  # the lowest-ranked real and false cases that aren't in the test
        rest = sorted(set(private["answers"]) - set(ids))
        ids = sorted(cid for real in (True, False)
                     for cid in [c for c in rest if private["answers"][c]["real"] == real][-6:])
    ai, done, scores, proven, claims, tokens = [], [], [], 0, 0, 0
    for cid in ids[:limit]:
        report = store.saved_report(cid)
        if report is None:
            if client is None:
                try:
                    client = make_client()
                except RuntimeError as error:
                    sys.exit(str(error))
            print(f"{cid}: investigating, this can take a few minutes...", flush=True)
            try:
                report = patiently(lambda: store.investigate_and_save(by_id[cid], transfers, client, model))
            except RateLimitError as error:
                print(f"The free limit is used up. Run this again tomorrow and it will carry on.\n{str(error)[:600]}")
                break
            except Exception as error:
                print(f"{cid}: failed ({error})")
                continue
        report = check(report, transfers)  # so saved reports use the latest fact check
        answer = private["answers"][cid]
        ai.append((report["verdict"], answer["real"]))
        done.append((cid, answer["real"]))
        scores.append((answer["real"], report.get("likelihood", 50), -int(cid[1:])))  # ids are in rank order
        proven, claims = proven + report["proven"], claims + len(report["claims"])
        tokens += report.get("tokens", 0)
        print(f"{cid}: {report['verdict']:<9} likelihood {report.get('likelihood', '?')}, "
              f"really {'laundering' if answer['real'] else 'innocent'}, {report['proven']}/{len(report['claims'])} claims proven")

    if not ai:
        return print("No reports finished.")
    print(f"\nOn {len(ai)} cases:")
    print("  AI investigator:", tally(ai))
    # The model alone escalates the half it ranks highest. That's generous to the model,
    # because it gets told that about half the cases are real. The AI isn't told.
    top_half = {cid for cid, _ in sorted(done)[:len(done) // 2]}  # ids are in rank order
    print("  Model alone:    ", tally([("escalate" if cid in top_half else "dismiss", real) for cid, real in done]))
    if len({real for real, _, _ in scores}) == 2:  # 0.5 is guessing, 1.0 is perfect
        real, by_ai, by_model = zip(*scores)
        print(f"  Puts real cases above false ones: AI {roc_auc_score(real, by_ai):.2f}, "
              f"model {roc_auc_score(real, by_model):.2f}")
    print(f"  AI claims that match the data: {proven}/{claims}")
    print(f"  Tokens used: {tokens:,}")
    print("\nReal and false cases are mixed roughly half and half here, which is much more "
          "laundering than a bank would see.")


if __name__ == "__main__":
    main()
