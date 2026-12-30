"""Turn a ring into plain English for someone who has never seen one."""

SHAPES = {  # name: (title, what is happening, an ordinary reason it might happen)
    "one-to-many": ("Splitting up", "One account sends money to many others. Criminals do this to break a large sum into small, normal-looking payments.",
                    "A company paying its staff or suppliers looks the same."),
    "many-to-one": ("Collecting", "Many accounts send money to one. Criminals do this to gather split-up money back together.",
                    "A shop or landlord being paid by customers looks the same."),
    "layers": ("Passing along", "Money goes through accounts in the middle before it reaches the end. Criminals do this to hide where it came from.",
               "Businesses that get paid and then pay their own suppliers look the same."),
    "loop": ("Going in a circle", "Money travels through several accounts and ends up back where it started. Criminals do this to make it look like real trade.",
             "Friends or related companies settling debts can look the same."),
    "back and forth": ("Back and forth", "Two accounts keep sending money to each other. Criminals do this to make it look like real trade.",
                       "Two friends or businesses settling up can look the same."),
    "web": ("Tangled group", "Several accounts pay several others, with no clear start or end. Criminals do this to make the money hard to follow.",
            "Traders who share the same customers and suppliers can look the same."),
    "repeat payments": ("Repeated payments", "One account keeps paying the same other account. Criminals do this to avoid one large, noticeable payment.",
                        "Rent, wages or instalments look the same."),
}


def _letters(n):
    name = ""
    n += 1
    while n:
        n, rest = divmod(n - 1, 26)
        name = chr(65 + rest) + name
    return name


def nicknames(ring, hub):
    """Short names for the accounts. The busiest is always A."""
    order = [hub] + [a for pair in zip(ring.src, ring.dst) for a in pair]
    return {a: _letters(i) for i, a in enumerate(dict.fromkeys(order))}


def role(account, ring):
    sends, receives = (ring.src == account).any(), (ring.dst == account).any()
    return "passes on" if sends and receives else "sends" if sends else "receives"


def count_roles(ring):
    """How many accounts only send, pass money on, or only receive."""
    senders, receivers = set(ring.src), set(ring.dst)
    return len(senders - receivers), len(senders & receivers), len(receivers - senders)


def headline(kind, ring):
    """The case in a few words, for someone who has never seen one."""
    send, middle, receive = count_roles(ring)
    n = lambda count: "one" if count == 1 else str(count)
    return {
        "one-to-many": f"One account paid {n(receive)} others",
        "many-to-one": f"{n(send).capitalize()} accounts paid the same account",
        "layers": f"Money passed through {n(middle)} account{'' if middle == 1 else 's'}",
        "loop": f"Money went in a circle through {n(middle)} accounts",
        "back and forth": "Two accounts paid each other",
        "web": f"{n(send).capitalize()} accounts paid {n(receive)} others",
        "repeat payments": f"One account paid another {len(ring)} times"}[kind]


def story(ring):
    """The money's journey as (role, how many accounts, what they did)."""
    send, middle, receive = count_roles(ring)
    s = lambda n, text: f"account{'' if n == 1 else 's'} {text}"
    steps = [("sends", send, s(send, "sent money")), ("passes on", middle, s(middle, "received money, then sent it on")),
             ("receives", receive, s(receive, "received money"))]
    return [x for x in steps if x[1]]


def odd_thing(clues):
    """The clue that is easiest to understand, out of the ones the model relied on."""
    found = {c["clue"]: c["text"] for c in clues or []}
    if "different accounts" in found.get("sender", ""):
        return found["sender"]
    if "different accounts" in found.get("receiver", ""):
        return found["receiver"]
    return next((found[k] for k in ("pair", "flow", "amount", "type") if k in found), None)


WORDS = {"layering": "moving money through many accounts to hide where it came from",
         "structuring": "splitting money into smaller payments to avoid attention",
         "ACH": "an ordinary electronic bank transfer in the US",
         "disbursement": "paying money out",
         "counterpart": "the other account in a payment",
         "typolog": "known patterns that criminals use",
         "beneficial owner": "the person who really owns an account or company"}
NAMES = {"counterpart": "counterparty", "typolog": "typology"}


def hard_words(text):
    """Plain meanings for the jargon in a piece of text."""
    low = str(text).lower()
    return [(NAMES.get(w, w), meaning) for w, meaning in WORDS.items() if w.lower() in low]


def day(t):
    return f"{t.day} {t:%b}, {t.hour % 12 or 12}:{t:%M} {'am' if t.hour < 12 else 'pm'}"


def how_long(ring):
    hours = (ring.time.max() - ring.time.min()).total_seconds() / 3600
    if hours < 1:
        return "less than an hour"
    if hours < 36:
        return f"{round(hours)} hour{'s' if round(hours) != 1 else ''}"
    return f"{round(hours / 24)} days"


def what_happened(ring, hub, names):
    """Facts only, all counted from the transfers."""
    out, into = ring[ring.src == hub], ring[ring.dst == hub]
    s = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"
    facts = [f"There {'was' if len(ring) == 1 else 'were'} {s(len(ring), 'payment')} between {s(len(names), 'account')} in {how_long(ring)}."]
    did = []
    if len(out):
        did.append(f"sent money to {s(out.dst.nunique(), 'account')}")
    if len(into):
        did.append(f"received money from {s(into.src.nunique(), 'account')}")
    facts.append(f"Account A, the busiest, {' and '.join(did)}.")
    middle = sum(role(a, ring) == "passes on" for a in names)
    if middle:
        facts.append(f"{s(middle, 'account')} both received money and sent money on.")
    top = ring.currency.value_counts()
    biggest = ring[ring.currency == top.index[0]].amount.max()
    where = "" if len(top) == 1 else f"{len(top)} currencies were used. In the most common, {top.index[0]}, the "
    start = where + ("largest" if where else "The largest")
    facts.append(f"{start} payment was {biggest:,.2f}{'' if where else ' ' + top.index[0]}.")
    return facts


def drawing(ring, names, limit=40, until=None):
    """The ring as a picture. Returns the picture and how many links were left out.

    With `until`, payments that haven't happened yet are faded, so you can watch it form.
    """
    colours = {"sends": ("#d6e6f5", "#2f6f9f"), "passes on": ("#fbdcc4", "#c2611f"), "receives": ("#d9eedb", "#3d8547")}
    links = ring.groupby(["src", "dst"], sort=False).size().sort_values(ascending=False, kind="stable")
    shown = links.head(limit)
    done = ring if until is None else ring[ring.time < until]
    counts = done.groupby(["src", "dst"]).size().to_dict()
    active = set(done.src) | set(done.dst)
    lines = ["digraph {", 'rankdir=LR; bgcolor="transparent"; nodesep=0.18; ranksep=0.9; size="5.6,6.5";',
             'node [shape=circle style=filled fontname="Arial" fontsize=13 width=0.5 fixedsize=true penwidth=1.5];',
             'edge [color="#8a97a3" fontname="Arial" fontsize=11 fontcolor="#4a5763" arrowsize=0.7];']
    for a in dict.fromkeys(x for pair in shown.index for x in pair):
        fill, line = colours[role(a, done)] if a in active else ("#f4f6f8", "#cfd6dc")
        size = " width=0.75 fontsize=18" if names[a] == "A" else ""
        lines.append(f'"{names[a]}" [fillcolor="{fill}" color="{line}"{size}];')
    for a, b in shown.index:
        n = counts.get((a, b), 0)
        style = ' [color="#dde3e8" style=dashed]' if not n else f' [label="{n} times"]' if n > 1 else ""
        lines.append(f'"{names[a]}" -> "{names[b]}"{style};')
    return "\n".join(lines + ["}"]), len(links) - len(shown)


def rename(text, names):
    """Swap long account numbers in the AI's writing for the short names."""
    for account, short in sorted(names.items(), key=lambda x: -len(x[0])):
        text = text.replace(account, f"Account {short}")
    return text.replace("Account Account", "Account").replace("account Account", "Account")


def case_file(case, ring, names, facts, report, decision):
    """A case report a person can save or print. Everything is escaped, as some of it is AI text."""
    from html import escape as e
    title, meaning, innocent = SHAPES[case["kind"]]
    row = lambda cells, tag="td": "<tr>" + "".join(f"<{tag}>{e(str(c))}</{tag}>" for c in cells) + "</tr>"
    items = lambda xs: "<ul>" + "".join(f"<li>{e(str(x))}</li>" for x in xs) + "</ul>"
    ai = "<p>The AI hasn't looked at this case.</p>"
    if report:
        say = lambda x: rename(str(x), names)
        ai = ("<p>Written by an AI. It argues both sides and doesn't decide.</p>"
              f"<p><b>Why it could be a crime:</b> {e(say(report['suspicious_case']))}</p>"
              f"<p><b>Why it could be innocent:</b> {e(say(report['innocent_case']))}</p>"
              f"<p><b>What would settle it:</b> {e(say(report['missing_evidence']))}</p>"
              "<p><b>Facts that match the payments:</b></p>"
              + items(say(c["text"]) for c in report["claims"] if c["proven"]))
    made = "<p>No decision has been recorded.</p>"
    reasons = "<h2>Why it was flagged</h2>" + items(c["text"] for c in case["why"]) if case.get("why") else ""
    if decision:
        made = f"<p><b>{e(decision['decision'])}</b> on {e(decision['when'])}</p><p>Reason: {e(decision['reason'])}</p>"
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>{e(case['id'])}</title>
<style>body{{font:15px/1.5 Arial,sans-serif;max-width:800px;margin:40px auto;padding:0 20px;color:#1c2730}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border:1px solid #ccd4da;padding:5px 8px;text-align:left}}</style>
<h1>Case {e(case['id'])}: {e(title)}</h1>
<p>Synthetic data. A flag is a reason to look, not proof of a crime.</p>
<h2>What happened</h2>{items(facts)}
{reasons}<h2>What this shape can mean</h2><p><b>It could be a crime.</b> {e(meaning)}</p><p><b>It could be innocent.</b> {e(innocent)}</p>
<h2>AI investigator</h2>{ai}<h2>Decision</h2>{made}
<h2>Accounts</h2><table>{row(['Name', 'Account number'], 'th')}{''.join(row([s, a]) for a, s in names.items())}</table>
<h2>Payments</h2><table>{row(['When', 'From', 'To', 'Amount', 'Currency', 'Type'], 'th')}
{''.join(row([t.time, names[t.src], names[t.dst], f'{t.amount:,.2f}', t.currency, t.format]) for t in ring.itertuples())}</table></html>"""
