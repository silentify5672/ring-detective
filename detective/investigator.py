"""An AI investigator that runs on Google Gemini, looks things up and argues both sides."""
import json
import os

import pandas as pd

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
MAX_STEPS = 8
VERSION = 2  # raise this when the prompt changes, so old saved reports are not reused

PROMPT = """You investigate possible money laundering for a bank. A person makes the final decision.

You get one flagged ring of linked transfers. Being flagged proves nothing: many flagged rings are
ordinary businesses. In a "layers" ring, some accounts both receive and pass on money. Use the tools to look things up before you decide.

Argue both sides fairly. For the innocent side, think of payroll, suppliers, rent, refunds,
marketplaces and family transfers, and say which fits best.

Every claim must cite the transfer ids that prove it. Only state numbers you can get from the
transfers you cite: single amounts, their total, how many there are, how many accounts, or the
hours between first and last. Never add amounts in different currencies together.
Write each claim as one finished plain sentence, without transfer ids in it or thinking aloud.

Your verdict says what to do next, not whether a crime is proven:
- escalate: a person should spend time on this, because the pattern is hard to explain innocently.
- dismiss: an ordinary explanation fits the payments at least as well.
- unsure: only when the payments point both ways equally.
You never have invoices or customer details, so their absence is not a reason to say unsure.
Compare the flagged payments with how the same accounts normally behave. Also give a likelihood
from 0 to 100 that this is laundering, and use the whole range.
When you're ready, call submit_report."""

TOOLS = [
    {"type": "function", "function": {
        "name": "account_history",
        "description": "Transfers in and out of one account, oldest first, with totals per currency.",
        "parameters": {"type": "object", "required": ["account"],
                       "properties": {"account": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "partners",
        "description": "Who one account sends to and receives from most often.",
        "parameters": {"type": "object", "required": ["account"],
                       "properties": {"account": {"type": "string"}}}}},
    {"type": "function", "function": {
        "name": "submit_report",
        "description": "Finish the investigation.",
        "parameters": {
            "type": "object",
            "required": ["likelihood", "verdict", "suspicious_case", "innocent_case", "missing_evidence", "claims"],
            "properties": {
                "likelihood": {"type": "integer", "description": "0 to 100"},
                "verdict": {"type": "string", "enum": ["escalate", "dismiss", "unsure"]},
                "suspicious_case": {"type": "string", "description": "2-3 sentences, no numbers"},
                "innocent_case": {"type": "string", "description": "2-3 sentences, no numbers"},
                "missing_evidence": {"type": "string", "description": "What would settle it"},
                "claims": {"type": "array", "items": {
                    "type": "object", "required": ["text", "transfer_ids"],
                    "properties": {"text": {"type": "string"},
                                   "transfer_ids": {"type": "array", "items": {"type": "integer"}}}}},
            }}}},
]


def habits(group, transfers, limit=12):
    """How each account in the ring normally behaves, worked out by code."""
    lines = []
    people = pd.concat([group.src, group.dst]).astype(str).value_counts().index
    for a in people[:limit]:
        out, into = transfers[transfers.src == a], transfers[transfers.dst == a]
        flagged = int(((group.src == a) | (group.dst == a)).sum())
        formats = pd.concat([out, into]).drop_duplicates("id").format.astype(str).value_counts().to_dict()
        lines.append(f"{a}: {len(out)} sent to {out.dst.nunique()} accounts, {len(into)} received from "
                     f"{into.src.nunique()} accounts, {flagged} payments in this ring, types {formats}")
    return "\n".join(lines)


def _table(t, limit=60):
    cols = ["id", "time", "src", "dst", "amount", "currency", "format"]
    note = f"\n(showing {limit} of {len(t)})" if len(t) > limit else ""
    return t[cols].head(limit).to_csv(index=False) + note


def run_tool(name, args, transfers):
    account = str(args.get("account", ""))
    out, into = transfers[transfers.src == account], transfers[transfers.dst == account]
    if out.empty and into.empty:
        return f"No transfers found for {account!r}."
    if name == "account_history":
        def totals(t):
            return t.groupby("currency", observed=True).amount.agg(["count", "sum"]).round(2).to_dict("index")
        rows = pd.concat([out, into]).sort_values("id")
        return f"Sent: {totals(out)}\nReceived: {totals(into)}\n{_table(rows)}"
    if name == "partners":
        return (f"Sends to: {out.dst.astype(str).value_counts().head(15).to_dict()}\n"
                f"Receives from: {into.src.astype(str).value_counts().head(15).to_dict()}")
    return f"Unknown tool {name!r}."


def make_client():
    from openai import OpenAI
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("No GEMINI_API_KEY found. Paste your key into the .env file.")
    return OpenAI(api_key=key, base_url=BASE_URL, timeout=60, max_retries=3)  # retries when the free tier says slow down


def investigate(case, transfers, client, model):
    """Returns the AI's raw report. Always pass it through factcheck.check before showing it."""
    transfers = transfers.drop(columns=["label"], errors="ignore")  # the AI must never see the answer
    group = transfers[transfers.id.isin(case["transfer_ids"])]
    messages = [
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": f"Shape: {case['kind']}. Busiest account: {case['hub']}.\n"
                                    f"Flagged transfers:\n{_table(group, 100)}\n\n"
                                    f"All activity of these accounts:\n{habits(group, transfers)}"}]
    steps, tokens = [], 0
    for step in range(MAX_STEPS):
        last = step == MAX_STEPS - 1
        choice = {"type": "function", "function": {"name": "submit_report"}} if last else "auto"
        reply = client.chat.completions.create(model=model, messages=messages, tools=TOOLS,
                                               tool_choice=choice)
        tokens += getattr(reply.usage, "total_tokens", 0) or 0
        msg = reply.choices[0].message
        if not msg.tool_calls:
            messages += [{"role": "assistant", "content": msg.content or ""},
                         {"role": "user", "content": "Use a tool, or call submit_report to finish."}]
            continue
        # Send the calls back whole: Gemini hides a signature in them that it needs next turn.
        messages.append({"role": "assistant", "content": msg.content or "",
                         "tool_calls": [c.model_dump(exclude_none=True) for c in msg.tool_calls]})
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = None
            if not isinstance(args, dict):
                result = "Those arguments weren't valid JSON. Try again."
            elif call.function.name == "submit_report":
                if args.get("verdict") in ("escalate", "dismiss", "unsure"):
                    return {**args, "steps": steps, "tokens": tokens, "model": model,
                            "version": VERSION}
                result = "verdict must be escalate, dismiss or unsure. Try again."
            else:
                steps.append({"tool": call.function.name, "account": args.get("account")})
                result = run_tool(call.function.name, args, transfers)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    raise RuntimeError("The AI didn't finish its report. Try again.")
