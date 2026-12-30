"""Read and write the files in output/."""
import json
import os
from pathlib import Path

import pandas as pd

from .factcheck import check
from .investigator import VERSION, investigate
from .privacy import hide, restore

OUT = Path(__file__).resolve().parent.parent / "output"
DEMO = OUT.parent / "demo"  # saved results that come with the project
MODEL = "gemini-3.5-flash-lite"  # free tier. 3.8 Flash kept timing out (30 Dec)


def load_env():
    from dotenv import load_dotenv
    load_dotenv(OUT.parent / ".env")


def folder():
    """Your own results if you have run search.py, or the saved demo."""
    return OUT if (OUT / "cases.json").exists() else DEMO


def load_cases():
    cases = json.loads((folder() / "cases.json").read_text())
    transfers = pd.read_csv(folder() / "transfers.csv", parse_dates=["time"], dtype={"src": str, "dst": str})
    return cases, transfers


def saved_report(case_id):
    path = folder() / "reports" / f"{case_id}.json"
    report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    return report if report and report.get("version") == VERSION else None


def investigate_and_save(case, transfers, client, model):
    masked_case, masked, key = hide(case, transfers)
    report = restore(check(investigate(masked_case, masked, client, model), masked), key)
    reports = folder() / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    (reports / f"{case['id']}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def load_replay():
    path = folder() / "replay.json"
    return json.loads(path.read_text()) if path.exists() else None


def load_results():
    path = folder() / "results.json"
    return json.loads(path.read_text()) if path.exists() else {}
