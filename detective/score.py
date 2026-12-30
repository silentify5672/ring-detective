"""Measure how good a ranking of rings is."""
import numpy as np

# A ring counts as "real" if at least 2 of its transfers, and at least 25% of them,
# are labelled laundering.
MIN_BAD, MIN_SHARE = 2, 0.25


def is_real(df, rings):
    out = []
    for r in rings:
        labels = df.label.loc[r["rows"]]
        out.append(labels.sum() >= MIN_BAD and labels.mean() >= MIN_SHARE)
    return np.array(out, dtype=bool)


def report(df, rings, real, top=100):
    """Results for the first `top` rings."""
    rows = np.unique(np.concatenate([r["rows"] for r in rings[:top]]))
    caught = int(df.label.loc[rows].sum())
    return {"real_rings": int(real[:top].sum()), "rings": min(top, len(rings)),
            "transfers_checked": len(rows), "laundering_caught": caught,
            "share_caught": caught / max(1, int(df.label.sum()))}


def top_payments(df, chance, how_many):
    """A tougher baseline: the same model's highest-scoring payments, without making rings."""
    rows = np.argsort(-np.asarray(chance), kind="stable")[:how_many]
    caught = int(df.label.to_numpy()[rows].sum())
    return {"transfers_checked": how_many, "laundering_caught": caught,
            "share_caught": caught / max(1, int(df.label.sum()))}


def likely_range(hits, n, z=1.96):
    """Wilson 95% range: how far luck alone could move a score of `hits` out of `n`."""
    p, extra = hits / n, z * z / n
    middle, spread = p + extra / 2, z * np.sqrt(p * (1 - p) / n + extra / (4 * n))
    return float((middle - spread) / (1 + extra)), float((middle + spread) / (1 + extra))


def riskiest_format(early):
    """The payment type with the highest laundering rate in the earlier days."""
    return early.groupby("format", observed=True).label.mean().idxmax()


def biggest_transfers(df, how_many, format=None):
    """The baseline: check the same number of transfers, but just pick the largest."""
    pool = df if format is None else df[df.format == format]
    caught = int(pool.nlargest(how_many, "amount_rank").label.sum())
    return {"transfers_checked": how_many, "laundering_caught": caught,
            "share_caught": caught / max(1, int(df.label.sum()))}
