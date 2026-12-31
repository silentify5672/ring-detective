"""Turn a ring into plain English for someone who has never seen one."""
import re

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


REAL_LIFE = {  # name: (made-up criminal example, made-up innocent example, question for the start page)
    "one-to-many": ("A scammer has $50,000 from fake job adverts. He sends it to ten people who each take out some cash for him, so no single payment stands out.",
                    "It's payday, and a café owner pays her ten staff.", "Payday, or a scammer splitting up stolen money?"),
    "many-to-one": ("Lots of people fall for the same fake concert ticket seller, and all their payments land in one account.",
                    "Friends pay one person back for a holiday.", "Friends paying someone back, or victims of the same scam?"),
    "layers": ("Someone is tricked into sending away their savings. The money moves to a second account, then a third, before they realise and call the bank.",
               "A customer pays a builder, who then pays his own suppliers.", "Normal business, or someone covering their tracks?"),
    "loop": ("Fake companies pass the same money round in a circle, so it looks like they're making sales.",
             "Friends settle up after a trip, and the payments happen to go round in a circle.", "Friends settling up, or fake sales?"),
    "back and forth": ("Two fake companies keep paying each other for goods that don't exist, so stolen money looks like sales.",
                       "Two flatmates keep paying each other back for food and bills.", "Flatmates splitting bills, or fake sales?"),
    "web": ("A gang borrows lots of people's bank accounts and sends money between them, so nobody can follow one trail.",
            "Stalls at the same market buy from the same few suppliers.", "Market traders, or a gang hiding a trail?"),
    "repeat payments": ("Someone moves stolen money a little at a time, because one big payment would get noticed.",
                        "A parent pays for piano lessons every week.", "Weekly lessons, or stolen money moved bit by bit?"),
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
    if not send and not receive and middle == 2:
        return [("passes on", 2, "accounts paid each other")]
    s = lambda n, text: f"account{'' if n == 1 else 's'} {text}"
    steps = [("sends", send, s(send, "sent money")), ("passes on", middle, s(middle, "received money, then sent it on")),
             ("receives", receive, s(receive, "received money"))]
    return [x for x in steps if x[1]]


def odd_thing(clues, ring):
    """The clue that is easiest to understand, out of the ones the model relied on."""
    if ring.src.nunique() + ring.dst.nunique() > 2 and len(set(ring.src) | set(ring.dst)) == 2 or len(set(zip(ring.src, ring.dst))) == 1:
        return f"The same two accounts made {len(ring)} payments in {how_long(ring)}."
    found = {c["clue"]: c["text"] for c in clues or []}
    inside = {"sender": ring.groupby("src").dst.nunique().max(), "receiver": ring.groupby("dst").src.nunique().max()}
    for side in sorted(inside, key=lambda k: -inside[k]):
        total = re.search(r"(\d+) different accounts", found.get(side, ""))
        if total:
            outside = int(total[1]) - inside[side]
            return found[side] + (f" ({outside} of them {'is' if outside == 1 else 'are'} outside this group.)" if outside > 0 else "")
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


def _paid(t):
    """A total people can read, like '15,690 Euro', or a count when currencies are mixed."""
    if t.currency.nunique() > 1:
        return f"{len(t)} payments"
    total, currency = t.amount.sum(), t.currency.iloc[0]
    return f"{total:,.0f} {currency}" if total >= 100 else f"{total:,.2f} {currency}"


BLUE, ORANGE, GREEN, GREY = ("#d6e6f5", "#2f6f9f"), ("#fbdcc4", "#c2611f"), ("#d9eedb", "#3d8547"), ("#f4f6f8", "#cfd6dc")


def simple_drawing(ring, names, until=None, most=7):
    """Account A in the middle, who paid it on the left, who it paid on the right, plus one step further out.

    Returns the picture and how many of the ring's accounts it covers.
    """
    hub = next(iter(names))
    out = ["digraph {", 'rankdir=LR; bgcolor="transparent"; nodesep=0.13; ranksep=0.6;',
           'node [shape=box style="filled,rounded" fontname="Arial" fontsize=13 penwidth=1.5 margin="0.14,0.07" fontcolor="#1c2730"];',
           'edge [color="#8a97a3" penwidth=1.6 arrowsize=0.8 fontname="Arial" fontsize=13 fontcolor="#4a5763"];']
    happened = lambda t: t if until is None else t[t.time < until]
    middle = set(ring.src) & set(ring.dst)
    faded = ' [style=dashed color="#dde3e8"]'

    def box(key, title, text, colours):
        out.append(f'"{key}" [label="{title}\\n{text}" fillcolor="{colours[0]}" color="{colours[1]}"];')

    if len(names) == 2:  # two accounts: one arrow each way is clearer than three boxes
        for a, short in names.items():
            fill, line = ORANGE if a in middle else BLUE if (ring.src == a).any() else GREEN
            out.append(f'"{short}" [label="Account {short}" fillcolor="{fill}" color="{line}" fontsize=16 margin="0.2,0.16"];')
        for a, b in dict.fromkeys(zip(ring.src, ring.dst)):
            now = happened(ring[(ring.src == a) & (ring.dst == b)])
            text = f"{len(now)} payment{'' if len(now) == 1 else 's'}"
            if len(now) and now.currency.nunique() == 1:
                text += f"\\n{_paid(now)}"
            out.append(f'"{names[a]}" -> "{names[b]}" [label="{text}" minlen=2{"" if len(now) else " style=dashed"}];')
        return "\n".join(out + ["}"]), 2

    fill, line = ORANGE if hub in middle else BLUE if (ring.src == hub).any() else GREEN
    out.append(f'"hub" [label="Account A" fontsize=17 margin="0.22,0.16" fillcolor="{fill}" color="{line}"];')
    covered = {hub}
    for side, me, other, verb, plain in (("in", "dst", "src", "paid", BLUE), ("out", "src", "dst", "got", GREEN)):
        mine = ring[ring[me] == hub].sort_values("time", kind="stable")
        partners = sorted(dict.fromkeys(mine[other]), key=lambda a: a not in middle)  # the ones that passed money on come first
        shown = partners if len(partners) <= most + 1 else partners[:most]
        rest = partners[len(shown):]
        rows = [(f"{side}{i}", f"Account {names[a]}", [a]) for i, a in enumerate(shown)]
        if rest:
            rows.append((f"{side}rest", f"{len(rest)} more accounts", rest))
        arrow = lambda a, b, on: out.append((f'"{a}" -> "{b}"' if side == "in" else f'"{b}" -> "{a}"') + ("" if on else faded) + ";")
        covered |= set(partners)
        # One step further out: who paid the payers, or who the receivers went on to pay.
        beyond = ring[ring[me].isin(partners) & ~ring[other].isin(covered)]
        for key, title, group in rows:
            now = happened(mine[mine[other].isin(group)])
            colours = GREY if now.empty else ORANGE if set(group) <= middle else plain
            box(key, title, f"{verb} {_paid(now)}" if len(now) else "nothing yet", colours)
            arrow(key, "hub", len(now))
            further = beyond[beyond[me].isin(group)]
            if len(further):
                arrow(f"{side}far", key, len(happened(further)))
        if len(beyond):
            n = beyond[other].nunique()
            box(f"{side}far", f"{n} other account{'' if n == 1 else 's'}",
                ("paid them first" if side == "in" else "got money from them") if len(happened(beyond)) else "nothing yet",
                plain if len(happened(beyond)) else GREY)
            covered |= set(beyond[other])
    return "\n".join(out + ["}"]), len(covered)


def how_to_read(ring, names):
    if len(names) == 2:
        return "Each box is a bank account. The arrows show who paid whom."
    hub = next(iter(names))
    left, right = (ring.dst == hub).any(), (ring.src == hub).any()
    if left and right:
        return "Read it from left to right: who paid Account A, then who Account A paid."
    return "Read it from left to right, starting with Account A." if right else "Read it from left to right. The money ends up in Account A."


def wrong_total(claim, transfers):
    """Say what the AI got wrong, when it added up payments in one currency badly. Otherwise None."""
    said = re.search(r"the number ([\d,.]+) doesn't match", claim.get("check", ""))
    cited = transfers[transfers.id.isin(claim.get("transfer_ids", []))]
    if claim["proven"] or not said or "total" not in claim["text"].lower() or not len(cited) or cited.currency.nunique() > 1:
        return None
    said, really = float(said[1].replace(",", "")), float(cited.amount.sum())
    if abs(said - really) < 0.01 * really:
        return None
    return f"The AI said some payments came to {said:,.2f} {cited.currency.iloc[0]}. They really add up to {really:,.2f}."


def latest(ring, names, until):
    """The last payment before a moment, as a sentence."""
    t = ring[ring.time < until]
    if t.empty:
        return "No payments yet."
    t = t.sort_values("time", kind="stable").iloc[-1]
    return f"Latest: Account {names[t.src]} paid Account {names[t.dst]} {t.amount:,.2f} {t.currency}."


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
