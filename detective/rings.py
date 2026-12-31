"""Score every transfer, then link the suspicious ones into rings.

Looking for fixed shapes misses rings with unusual ones. Here a model first scores each
transfer using facts about its two accounts. Suspicious transfers that share an account
are then joined up, so a ring of any shape can appear.
"""
import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.ensemble import HistGradientBoostingClassifier

LINK_ABOVE = 0.03    # only transfers scoring above this can be part of a ring
MAX_TRANSFERS = 100  # bigger rings are too much for a person to review
MODELS = 4           # several models vote, so one unlucky one matters less


def describe(df):
    """Facts about each transfer and its two accounts. Never includes the label or the date.

    Counts are per day, so periods of different lengths can be compared.
    """
    days = max(1, df.time.dt.normalize().nunique())
    codes = pd.factorize(pd.concat([df.src.astype(str), df.dst.astype(str)]))[0]
    p = pd.DataFrame({"src": codes[:len(df)], "dst": codes[len(df):],
                      "format": df.format.cat.codes.to_numpy(),
                      "rank": df.amount_rank.to_numpy()})
    out = pd.DataFrame(index=p.index)
    for side, other in (("src", "dst"), ("dst", "src")):
        for name, keys in (("all", [side]), ("same_type", [side, "format"])):
            g = p.groupby(keys)
            out[f"{side}_{name}_transfers"] = g[other].transform("size") / days
            out[f"{side}_{name}_partners"] = g[other].transform("nunique") / days
            out[f"{side}_{name}_amount"] = g["rank"].transform("mean")
    # Does the sender also receive this way? Does the receiver pass money on this way?
    received = p.groupby(["dst", "format"]).src.agg(["size", "nunique"]) / days
    sent = p.groupby(["src", "format"]).dst.agg(["size", "nunique"]) / days
    for name, table, account in (("src_receives", received, p.src), ("dst_sends", sent, p.dst)):
        found = table.reindex(pd.MultiIndex.from_arrays([account, p.format])).fillna(0)
        out[f"{name}_transfers"] = found["size"].to_numpy()
        out[f"{name}_partners"] = found["nunique"].to_numpy()
    out["same_pair"] = p.groupby(["src", "dst"])["rank"].transform("size") / days
    out["format"] = p.format
    out["currency"] = df.currency.cat.codes.to_numpy()
    out["amount"] = p["rank"]
    out["hour"] = df.time.dt.hour.to_numpy()
    bank = lambda s: s.astype(str).str.split("_").str[0].to_numpy()
    out["same_bank"] = bank(df.src) == bank(df.dst)
    return pd.concat([out, movement(df)], axis=1).astype("float32")


def movement(df):
    """How money flows through each account: what comes in against what goes out, and how fast."""
    p = pd.DataFrame({"src": df.src.astype(str).to_numpy(), "dst": df.dst.astype(str).to_numpy(),
                      "format": df.format.cat.codes.to_numpy(), "currency": df.currency.cat.codes.to_numpy(),
                      "amount": df.amount.to_numpy(),
                      "hours": (df.time - pd.Timestamp(0)).dt.total_seconds().to_numpy() / 3600})
    out = pd.DataFrame(index=p.index)
    came_in, went_out = p.groupby(["dst", "currency"]).amount.sum(), p.groupby(["src", "currency"]).amount.sum()
    for side in ("src", "dst"):
        key = pd.MultiIndex.from_arrays([p[side], p.currency])
        total = lambda table: np.log1p(table.reindex(key).fillna(0).to_numpy())
        out[f"{side}_balance"] = total(came_in) - total(went_out)  # near 0: whatever comes in goes out
        out[f"{side}_currencies"] = p.groupby(side).currency.transform("nunique")
        out[f"{side}_formats"] = p.groupby(side).format.transform("nunique")
    p = p.sort_values("hours", kind="stable")
    out["since_last_sent"] = p.groupby(["src", "format"]).hours.diff()
    out["until_next_received"] = -p.groupby(["dst", "format"]).hours.diff(-1)
    # Hours since the sender last received money this way, and until the receiver next sends some on.
    rows = p.reset_index(names="row")
    for name, account, other, direction in (("since_received", "src", "dst", "backward"),
                                            ("until_sent_on", "dst", "src", "forward")):
        events = rows[["hours", other, "format"]].rename(columns={other: account}).assign(event=rows.hours)
        near = pd.merge_asof(rows[["row", "hours", account, "format"]], events, on="hours", by=[account, "format"],
                             direction=direction, allow_exact_matches=False)
        out.loc[near.row, name] = (near.event - near.hours).abs().to_numpy()
    out["same_amount"] = p.groupby(["amount", "currency"]).amount.transform("size")
    return out


class Vote:
    """Several models trained slightly differently. The score is their average."""

    def fit(self, x, y):
        self.models = [HistGradientBoostingClassifier(max_iter=400, learning_rate=0.03, max_leaf_nodes=31, min_samples_leaf=50,
                                                      l2_regularization=1.0, max_features=0.5, random_state=i).fit(x, y)
                       for i in range(MODELS)]
        return self

    def predict_proba(self, x):
        return np.mean([m.predict_proba(x) for m in self.models], axis=0)


def train(parts):
    """Learn from one or more periods. Each is described separately, then stacked."""
    return Vote().fit(pd.concat([describe(p) for p in parts]), pd.concat([p.label for p in parts]))


def shape(t):
    """A plain name for what the ring looks like."""
    links = set(zip(t.src.astype(str), t.dst.astype(str)))
    senders, receivers = {a for a, _ in links}, {b for _, b in links}
    if len(links) == 1:
        return "repeat payments"
    if len(senders) == 1:
        return "one-to-many"
    if len(receivers) == 1:
        return "many-to-one"
    if senders == receivers and len(links) == len(senders):
        return "loop" if len(senders) > 2 else "back and forth"
    return "layers" if senders & receivers else "web"


def link(df, chance):
    """Join suspicious transfers that share an account. Best rings come first."""
    keep = np.flatnonzero(chance >= LINK_ABOVE)
    if not len(keep):
        return []
    t = df.iloc[keep]
    accounts = pd.factorize(pd.concat([t.src.astype(str), t.dst.astype(str)]))[0]
    a, b = accounts[:len(t)], accounts[len(t):]
    size = accounts.max() + 1
    _, part = connected_components(coo_matrix((np.ones(len(t)), (a, b)), shape=(size, size)), directed=False)
    rings = []
    for rows in pd.Series(np.arange(len(t))).groupby(part[a]).indices.values():
        if not 2 <= len(rows) <= MAX_TRANSFERS:
            continue
        r = t.iloc[rows]
        busiest = pd.concat([r.src.astype(str), r.dst.astype(str)]).value_counts().index[0]
        average = float(chance[keep[rows]].mean())
        rings.append({"kind": shape(r), "hub": busiest, "rows": r.index.to_numpy(),
                      "chance": average, "score": average * np.log1p(len(r))})
    return sorted(rings, key=lambda x: -x["score"])
