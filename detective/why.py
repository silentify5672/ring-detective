"""Explain why the model flagged a ring.

For each group of clues we swap in the values of ordinary payments and see how far the
ring's score falls. A big fall means the model relied on that clue. This explains the
model. It doesn't prove what the accounts were doing.
"""
import numpy as np
import pandas as pd

from .rings import describe

GROUPS = {"type": ["format"], "amount": ["amount"], "pair": ["same_pair"],
          "sender": ["src_all_transfers", "src_all_partners", "src_all_amount",
                     "src_same_type_transfers", "src_same_type_partners", "src_same_type_amount"],
          "receiver": ["dst_all_transfers", "dst_all_partners", "dst_all_amount",
                       "dst_same_type_transfers", "dst_same_type_partners", "dst_same_type_amount"],
          "flow": ["src_receives_transfers", "src_receives_partners", "dst_sends_transfers", "dst_sends_partners",
                   "src_balance", "dst_balance"],
          "speed": ["since_last_sent", "until_next_received", "since_received", "until_sent_on"]}
SAMPLE = 100       # ordinary payments to swap in
WORTH_SAYING = 0.05


def effects(model, x, ordinary):
    """How much the ring's average score depends on each group of clues."""
    base = model.predict_proba(x)[:, 1].mean()
    many = pd.concat([x] * len(ordinary), ignore_index=True)
    out = {}
    for name, columns in GROUPS.items():
        swapped = many.copy()
        swapped[columns] = np.repeat(ordinary[columns].to_numpy(), len(x), axis=0)
        out[name] = float(base - model.predict_proba(swapped)[:, 1].mean())
    return out


def sentence(name, ring, x, facts):
    """A plain fact about the ring for one group of clues, or None if there's nothing clear to say."""
    n, days = len(ring), facts["days"]
    if name == "type":
        kind = ring.format.astype(str).value_counts().index[0]
        used = int((ring.format.astype(str) == kind).sum())
        normal, bad = facts["type_share"][kind], facts["type_share_bad"][kind]
        if bad <= normal:
            return None
        meaning = ", an ordinary electronic bank transfer in the US" if kind == "ACH" else ""
        return (f"{'All' if used == n else f'{used} of its'} {n} payments were {kind} transfers{meaning}. In the days the model "
                f"learned from, {kind} was {normal:.0%} of all payments but {bad:.0%} of the laundering.")
    if name == "pair":
        once = int((x.same_pair * days < 1.5).sum())
        if once * 2 < n:
            return None
        return (f"{'All' if once == n else f'{once} of its'} {n} payments were one-offs: the sender paid that account "
                f"only once in {days} days. Regular payments usually repeat.")
    if name == "amount":
        middle = float(x.amount.median())
        return f"Its typical payment was bigger than {middle:.0%} of payments in the same currency." if middle > 0.6 else None
    if name in ("sender", "receiver"):
        side, verb = ("src", "paid") if name == "sender" else ("dst", "was paid by")
        most = round(float(x[f"{side}_same_type_partners"].max() * days))
        size = float(x[f"{side}_same_type_amount"].median())
        if most >= 5:
            return f"One account {verb} {most} different accounts this way in {days} days. The usual number is 1."
        if size > 0.6:
            return f"The accounts {'sending' if name == 'sender' else 'receiving'} the money usually deal in large amounts this way."
        return None
    if name == "speed":
        received, sent = ring.groupby(ring.dst.astype(str)).time.min(), ring.groupby(ring.src.astype(str)).time.max()
        both = received.index.intersection(sent.index)
        quick = int(((sent[both] - received[both]).dt.total_seconds().between(1, 86400)).sum())
        return f"{quick} of its accounts sent money on within a day of receiving some." if quick > 1 else None
    if name == "flow":
        both = set(ring.src.astype(str)) & set(ring.dst.astype(str))
        return f"{len(both)} of its accounts received money and then sent money on." if len(both) > 1 else None


def learn_facts(early, late):
    share = lambda t: (t.format.astype(str).value_counts(normalize=True)).to_dict()
    normal, bad = share(early), share(early[early.label == 1])
    return {"days": int(late.time.dt.normalize().nunique()), "type_share": normal,
            "type_share_bad": {k: bad.get(k, 0.0) for k in normal}}


def explain(model, late, rings, facts):
    """For each ring, its main clues in plain English, strongest first."""
    x = describe(late)
    ordinary = x.iloc[np.random.default_rng(0).choice(len(x), min(SAMPLE, len(x)), replace=False)].reset_index(drop=True)
    out = []
    for r in rings:
        mine, ring = x.iloc[late.index.get_indexer(r["rows"])], late.loc[r["rows"]]
        found = effects(model, mine, ordinary)
        clues = [{"clue": k, "effect": round(v, 3), "text": sentence(k, ring, mine, facts)}
                 for k, v in sorted(found.items(), key=lambda kv: -kv[1]) if v >= WORTH_SAYING]
        out.append([c for c in clues if c["text"]])
    return out
