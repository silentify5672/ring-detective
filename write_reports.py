"""Ask the AI to write up every top case that has no report yet.

Run after search.py:  python write_reports.py
Finished reports are saved, so you can stop and run it again at any time.
"""
import sys

from openai import RateLimitError

from ai_test import patiently
from detective import store
from detective.investigator import make_client


def main():
    store.load_env()
    cases, transfers = store.load_cases()
    todo = [c for c in sorted((c for c in cases if c["rank"]), key=lambda c: c["rank"]) if not store.saved_report(c["id"])]
    if not todo:
        return print("Every top case has a report.")
    try:
        client = make_client()
    except RuntimeError as error:
        sys.exit(str(error))
    print(f"{len(todo)} cases to write up with {store.MODEL}")
    for i, case in enumerate(todo, 1):
        try:
            report = patiently(lambda: store.investigate_and_save(case, transfers, client, store.MODEL))
            print(f"{i}/{len(todo)}  case {case['rank']}: {report['proven']}/{len(report['claims'])} facts match", flush=True)
        except RateLimitError:
            return print("The free limit is used up. Run this again tomorrow after 4pm and it will carry on.")
        except Exception as error:
            print(f"{i}/{len(todo)}  case {case['rank']}: failed ({error})", flush=True)
    print("Done.")


if __name__ == "__main__":
    main()
