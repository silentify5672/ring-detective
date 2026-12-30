"""Load the transfers and split them by time."""
import sys

import pandas as pd

COLUMNS = ["time", "from_bank", "from_acc", "to_bank", "to_acc", "amount_in",
           "currency_in", "amount", "currency", "format", "label"]


def load(path):
    """Read an IBM AML file. Returns one row per transfer, oldest first."""
    try:
        df = pd.read_csv(path, header=0, names=COLUMNS,
                         dtype={"from_bank": "str", "from_acc": "str", "to_bank": "str",
                                "to_acc": "str", "currency_in": "category",
                                "currency": "category", "format": "category"})
    except FileNotFoundError:
        sys.exit(f"Can't find {path}. See data/README.md for how to get it, "
                 "or try: python make_sample.py")
    df["time"] = pd.to_datetime(df["time"], format="%Y/%m/%d %H:%M")
    # The same account code can appear at two banks, so an account is bank + code.
    df["src"] = (df.from_bank + "_" + df.from_acc).astype("category")
    df["dst"] = (df.to_bank + "_" + df.to_acc).astype("category")
    df = df.drop(columns=["from_bank", "from_acc", "to_bank", "to_acc", "amount_in", "currency_in"])
    df = df.sort_values("time", kind="stable").reset_index(drop=True)
    df["id"] = df.index  # our own transfer number, used as evidence in reports
    # Money moved to yourself can't link two accounts.
    df = df[df.src.astype(str) != df.dst.astype(str)].reset_index(drop=True)
    # Currencies can't be compared directly, so rank each amount within its own currency:
    # 0.99 means "bigger than 99% of transfers in this currency".
    df["amount_rank"] = df.groupby("currency", observed=True)["amount"].rank(pct=True)
    return df


def drop_quiet_tail(df):
    """Drop final days that have almost no traffic.

    If normal traffic stops but laundering carries on, those days are nearly all
    laundering. A detector could then score well just by noticing the date.
    """
    per_day = df.groupby(df.time.dt.normalize()).size()
    busy = per_day[per_day >= 0.01 * per_day.median()]
    last = busy.index.max()
    kept = df[df.time < last + pd.Timedelta(days=1)]
    return kept, len(df) - len(kept)


def split_by_time(df, train_share=0.6):
    """Earlier transfers for learning, later ones for testing."""
    days = sorted(df.time.dt.normalize().unique())
    cut = days[max(1, min(len(days) - 1, round(len(days) * train_share)))]
    return df[df.time < cut], df[df.time >= cut], pd.Timestamp(cut)
