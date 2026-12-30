"""Step 1: get to know the data before building anything.

Run:  python explore.py
"""
import sys

import pandas as pd

path = sys.argv[1] if len(sys.argv) > 1 else "data/HI-Small_Trans.csv"

# Bank and account codes are labels, not numbers, so read them as text.
# (Otherwise bank "010" would turn into 10.)
# The file has two columns called "Account": pandas names the second "Account.1".
text = {"From Bank": str, "Account": str, "To Bank": str, "Account.1": str}
try:
    df = pd.read_csv(path, dtype=text)
except FileNotFoundError:
    sys.exit(f"Can't find {path}. Download HI-Small_Trans.csv and put it in the data folder.")
df = df.rename(columns={"Account": "From Account", "Account.1": "To Account"})
df["Timestamp"] = pd.to_datetime(df["Timestamp"])

# The same account code could appear at two banks, so join bank + account.
df["sender"] = df["From Bank"] + "_" + df["From Account"]
df["receiver"] = df["To Bank"] + "_" + df["To Account"]

print("\n1. THE BASICS")
print(f"Transfers: {len(df):,}")
print(f"Accounts:  {pd.concat([df['sender'], df['receiver']]).nunique():,}")
print(f"Dates:     {df['Timestamp'].min()} to {df['Timestamp'].max()}")
print(f"Missing values: {int(df.isna().sum().sum()):,}")

print("\n2. HOW RARE IS LAUNDERING?")
bad = df["Is Laundering"] == 1
print(f"Laundering transfers: {bad.sum():,} ({bad.mean():.3%})")
print(f"Always guessing 'not laundering' would be {1 - bad.mean():.3%} accurate.")

print("\n3. LAUNDERING RATE BY PAYMENT TYPE")
by_type = df.groupby("Payment Format")["Is Laundering"].agg(["count", "sum", "mean"])
by_type.columns = ["transfers", "laundering", "rate"]
by_type = by_type.sort_values("rate", ascending=False)
print(by_type.to_string(formatters={"rate": "{:.3%}".format}))

print("\n4. ACCOUNTS SENDING TO THE MOST DIFFERENT PEOPLE (fan-out)")
others = df[df["sender"] != df["receiver"]]  # ignore transfers to yourself
print(others.groupby("sender")["receiver"].nunique().nlargest(5).to_string())

print("\n5. ACCOUNTS RECEIVING FROM THE MOST DIFFERENT PEOPLE (fan-in)")
print(others.groupby("receiver")["sender"].nunique().nlargest(5).to_string())

print("\n6. LAUNDERING BY DAY (look for anything odd)")
by_day = df.groupby(df["Timestamp"].dt.date)["Is Laundering"].agg(["count", "sum", "mean"])
by_day.columns = ["transfers", "laundering", "rate"]
print(by_day.to_string(formatters={"rate": "{:.3%}".format}))
