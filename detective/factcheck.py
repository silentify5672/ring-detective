"""Check the AI's claims against the data, using normal code."""
import re
from math import floor

NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w])")

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
MONTH = "|".join(f"{m}|{m[:3]}" for m in MONTHS)
DATES = [re.compile(r"(?P<y>\d{4})[-/](?P<m>\d\d)[-/](?P<d>\d\d)(?:[ T]\d\d:\d\d(?::\d\d)?)?"),
         re.compile(rf"\b(?P<m>{MONTH})\.? (?P<d>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,? (?P<y>\d{{4}})\b)?", re.I),
         re.compile(rf"\b(?P<d>\d{{1,2}})(?:st|nd|rd|th)? (?P<m>{MONTH})\b\.?(?:,? (?P<y>\d{{4}})\b)?", re.I)]
CLOCK = re.compile(r"\b(\d{1,2}):(\d\d)(?::\d\d)?\b")
SCALED = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.(\d+))?) (thousand|million|billion)\b", re.I)
SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


def _wrong_date(match, t):
    """True if a date falls outside the days of the cited transfers."""
    month = match["m"].lower()
    month = int(month) if month.isdigit() else [m[:3] for m in MONTHS].index(month[:3]) + 1
    year = int(match["y"]) if match["y"] else t.time.min().year
    return not (t.time.min().date().timetuple()[:3] <= (year, month, int(match["d"])) <= t.time.max().date().timetuple()[:3])


def _allowed(t):
    """Every number a claim about these transfers is allowed to state."""
    values = set(t.amount.astype(float))
    if t.currency.nunique() == 1:
        values.add(float(t.amount.sum()))
    # Totals for one currency, and for what one account sent or received in it.
    for keys in (["currency"], ["src", "currency"], ["dst", "currency"]):
        values |= set(t.groupby([t[k].astype(str) for k in keys]).amount.sum().astype(float))
    hours = (t.time.max() - t.time.min()).total_seconds() / 3600
    accounts = set(t.src.astype(str)) | set(t.dst.astype(str))
    values |= {float(len(t)), float(len(accounts)), float(t.src.nunique()),
               float(t.dst.nunique()), round(hours, 1), float(round(hours)), float(int(hours))}
    return values


def check_claim(claim, transfers):
    ids = claim.get("transfer_ids") or []
    if not ids:
        return False, "cites no transfers"
    t = transfers[transfers.id.isin(ids)]
    missing = set(ids) - set(t.id)
    if missing:
        return False, f"cites transfers that don't exist: {sorted(missing)[:5]}"
    text = str(claim.get("text", ""))
    known = set(transfers.src.astype(str)) | set(transfers.dst.astype(str))
    cited = set(t.src.astype(str)) | set(t.dst.astype(str))
    for token in re.findall(r"\b\w+_\w+\b", text):
        if token in known and token not in cited:
            return False, f"names {token}, which isn't in the cited transfers"
        if token not in known and any(ch.isdigit() for ch in token):
            return False, f"names an unknown account: {token}"
        text = text.replace(token, " ")
    allowed = _allowed(t)
    for pattern in DATES:
        for match in pattern.finditer(text):
            if _wrong_date(match, t):
                return False, f"the date {match[0]} is outside the cited transfers"
        text = pattern.sub(" ", text)
    for match in CLOCK.finditer(text):
        if not ((t.time.dt.hour == int(match[1])) & (t.time.dt.minute == int(match[2]))).any():
            return False, f"no cited transfer happened at {match[0]}"
    text = CLOCK.sub(" ", text)
    for number, decimals, word in SCALED.findall(text):  # "11 million" can be rounded or cut short
        value, step = float(number.replace(",", "")), 10 ** len(decimals)
        if not any(value in (round(a / SCALE[word.lower()] * step) / step,
                             floor(a / SCALE[word.lower()] * step) / step) for a in allowed):
            return False, f"the number {number} {word} doesn't match the cited transfers"
    text = SCALED.sub(" ", text)
    for raw in NUMBER.findall(text):
        value = float(raw.replace(",", ""))
        if value in {float(i) for i in ids}:
            continue
        if not any(abs(value - a) <= max(0.01, 0.001 * abs(a)) for a in allowed):
            return False, f"the number {raw} doesn't match the cited transfers"
    return True, "matches the data"


def check(report, transfers):
    """Adds a result to every claim. Numbers and sources are checked; wording is not."""
    claims = []
    for c in report.get("claims") or []:
        ok, why = check_claim(c, transfers)
        claims.append({**c, "proven": ok, "check": why})
    return {**report, "claims": claims, "proven": sum(c["proven"] for c in claims)}
