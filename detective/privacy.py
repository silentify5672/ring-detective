"""Hide account numbers before anything is sent to an outside AI."""
import json
import re


def hide(case, transfers):
    """Swap every account number for a made-up one. Returns the key to swap them back."""
    accounts = list(dict.fromkeys([case["hub"], *transfers.src, *transfers.dst]))
    key = {a: f"ACC_{i:05d}" for i, a in enumerate(accounts, 1)}
    masked = transfers.assign(src=transfers.src.map(key), dst=transfers.dst.map(key))
    return {**case, "hub": key[case["hub"]]}, masked, {v: k for k, v in key.items()}


def restore(report, key):
    """Put the real account numbers back into the finished report."""
    text = re.sub(r"ACC_\d{5}", lambda m: key.get(m[0], m[0]), json.dumps(report))
    return json.loads(text)
