"""The investigator's screen. Run:  streamlit run app.py"""
import importlib
import os
import time

import pandas as pd
import streamlit as st

from detective import explain, pictures, score, store

for module in (explain, pictures, score):  # the live site can keep an old copy of these after an update
    changed_at = os.path.getmtime(module.__file__)
    if getattr(module, "read_at", None) != changed_at:
        importlib.reload(module)
        module.read_at = changed_at

st.set_page_config(page_title="Ring Detective", page_icon=":material/search:", layout="wide")
store.load_env()
st.html("""<style>
[data-testid="stMainBlockContainer"] { padding-top: 4.2rem; }
[data-testid="stMainBlockContainer"] h2 { font-size: 1.7rem; padding: 0.2rem 0; }
[data-testid="stMainBlockContainer"] h3 { font-size: 1.2rem; padding: 0.2rem 0; }
.hero, .bar { background: linear-gradient(110deg, #12304a, #1f5f8b); color: #fff; border-radius: 0.8rem; }
.hero { padding: 2.2rem 2.4rem; }
@media (max-width: 640px) { .hero { padding: 1.4rem 1.3rem !important; } .hero h1 { font-size: 1.7rem !important; } .hero p { font-size: 1rem !important; } }
.hero h1 { font-size: 2.3rem; line-height: 1.2; margin: 0 0 0.7rem; padding: 0; color: #fff; }
.hero p { font-size: 1.15rem; line-height: 1.55; margin: 0; max-width: 46rem; color: #e3edf5; }
.bar { padding: 0.8rem 1.3rem; }
.bar h1 { font-size: 1.35rem; margin: 0; padding: 0; color: #fff; }
.bar p { margin: 0; font-size: 0.95rem; color: #dbe7f1; }
.scores { display: flex; flex-wrap: wrap; gap: 0.6rem 2.5rem; }
.scores div { max-width: 17rem; line-height: 1.35; font-size: 0.95rem; color: #4a5763; }
.scores b { display: block; font-size: 1.6rem; color: #1f5f8b; }
.trail { display: flex; flex-wrap: wrap; align-items: center; gap: 0.7rem; }
.trail div { border-radius: 0.6rem; padding: 0.7rem 1.1rem; border: 2px solid; display: flex; align-items: center; gap: 0.7rem; max-width: 19rem; line-height: 1.3; color: #1c2730; }
.trail b { font-size: 1.9rem; line-height: 1; }
.trail i { font-style: normal; font-size: 1.6rem; color: #6b7a87; }
.t-sends { background: #d6e6f5; border-color: #2f6f9f !important; }
.t-passes { background: #fbdcc4; border-color: #c2611f !important; }
.t-receives { background: #d9eedb; border-color: #3d8547 !important; }
.irl { display: flex; flex-wrap: wrap; gap: 0.8rem; }
.irl > div { flex: 1 1 18rem; border-radius: 0.5rem; padding: 0.8rem 1rem; line-height: 1.5; color: #1c2730; }
.irl .bad { background: #fdf1ea; border-left: 5px solid #c2611f; }
.irl .good { background: #edf6ef; border-left: 5px solid #3d8547; }
.st-key-crime, .st-key-innocent { padding: 1rem 1.2rem; border-radius: 0.5rem; height: 100%; }
.st-key-crime { background: #fdf1ea; border-left: 5px solid #c2611f; }
.st-key-innocent { background: #edf6ef; border-left: 5px solid #3d8547; }
.st-key-story { background: #f2f5f8; border-radius: 0.8rem; padding: 1.1rem 1.3rem; }
</style>""")

if not (store.folder() / "cases.json").exists():
    st.title("Ring Detective")
    st.info("There are no cases yet. Run `python search.py` first.")
    st.stop()


@st.cache_data
def load(changed):  # `changed` makes Streamlit reload after a new search
    return store.load_cases()


cases, transfers = load((store.folder() / "cases.json").stat().st_mtime)
ranked = sorted((c for c in cases if c["rank"]), key=lambda c: c["rank"])
decisions = st.session_state.setdefault("decisions", {})
replay = store.load_replay()

results = store.load_results()
r, live_run, second = results.get("ring detective"), results.get("replay"), results.get("second dataset")
third = results.get("third dataset")
caught = (replay or {}).get("cases", {})


def full_results():
    low, high = score.likely_range(r["real_rings"], r["rings"])
    lines = [f"Of its top {r['rings']} cases, **{r['real_rings']} were real**. The rest were false alarms. "
             f"With only {r['rings']} cases, luck alone could put that anywhere from about {low * 100:.0f} to {high * 100:.0f}.",
             f"Those cases held **{r['share_caught']:.0%}** of all the laundering in the test. "
             f"It missed the other {1 - r['share_caught']:.0%}."]
    plain = results.get("same model, no rings")
    if plain:
        mine, single = r["laundering_caught"], plain["laundering_caught"]
        lines.append(f"Checking the same number of payments one by one, without making groups, caught {single} laundering payments. "
                     f"Our groups caught {mine}. " + ("So grouping helps here." if mine > single else
                     "So grouping didn't catch more here, but it gives staff whole cases to look at instead of loose payments."))
    if live_run:
        lines.append(f"Checked live every {replay['every_hours']} hours, it flagged {live_run['real_rings_flagged_live']} of those "
                     f"{live_run['real_rings']} real cases, **{live_run['flagged_before_finished']} of them before all the payments were made**.")
    if second:
        lines.append(f"**On a second dataset** with half as much laundering, {second['real_rings']} of the top {second['rings']} were real. "
                     f"Groups caught {second['laundering_caught']} laundering payments there, against {second['without_rings']} one by one.")
    if third:
        lines.append(f"**On data from a different maker** (SAML-D, from Bournemouth University), {third['real_rings']} of the top {third['rings']} "
                     f"were real. They held {third['share_caught']:.0%} of the laundering, which was spread over four months and every payment type. "
                     "That data makes laundering easier to spot than real life, so don't read too much into the score.")
    used = transfers[transfers.id.isin([i for c in ranked for i in c["transfer_ids"]])].format.unique()
    if len(used) == 1:
        lines.append(f"**A weak spot:** every payment in these {r['rings']} cases is an {used[0]} transfer, because most laundering "
                     "in this data is. Laundering by cheque, card, cash or Bitcoin gets missed here.")
    st.markdown("\n".join(f"- {x}" for x in lines))
    st.caption("Each dataset was tested on days the model hadn't learned from. The data is synthetic and real criminals "
               "behave differently, so a bank would need to retrain and retest it on its own cases.")


def go_to(case_id, view=None, tab=None):
    """Open a case, in the current list unless another one is named."""
    view = view or st.session_state.get("kind", "All types")
    st.session_state.update({"started": True, "kind": view, f"case-{view}": case_id, "first_tab": tab})


def tour():
    """Good cases for a first look, picked from the saved results: (name, question, case, tab)."""
    small = [c for c in ranked if c["accounts"] <= 15]
    ask = lambda c: explain.REAL_LIFE[c["kind"]][2]
    first_of = lambda kind, most=12: next((c for c in small if c["kind"] == kind and c["accounts"] <= most), None)
    easy = first_of("one-to-many") or ranked[0]
    chosen = [("An easy one", ask(easy), easy, None)]
    if first_of("many-to-one"):
        chosen.append(("Lots into one", ask(first_of("many-to-one")), first_of("many-to-one"), None))
    early = [c for c in small if c["id"] in caught and c["kind"] == "layers"]
    if early:
        c = min(early, key=lambda c: caught[c["id"]]["made"] / caught[c["id"]]["total"])
        chosen.append(("Spotted early", ask(c), c, None))
    shown = {short[x[2]["id"]] for x in chosen}
    for c in small + [c for c in ranked if c not in small]:
        claims = (store.saved_report(c["id"]) or {}).get("claims") or []
        if short[c["id"]] not in shown and any(explain.wrong_total(x, transfers) for x in claims):
            chosen.append(("The AI slipped up", "The AI added up wrong here. See how our check caught it.", c, FOR_AGAINST))
            break
    return chosen


FOR_AGAINST = "For and against"


@st.cache_data
def headlines(changed):
    return {c["id"]: explain.headline(c["kind"], transfers[transfers.id.isin(c["transfer_ids"])]) for c in ranked}


short = headlines((store.folder() / "cases.json").stat().st_mtime)
picks = tour()

if not st.session_state.get("started"):
    st.html("""<div class="hero"><p style="font-weight:700;margin-bottom:0.3rem">Ring Detective</p><h1>Can you spot the money laundering?</h1>
<p>Criminals hide stolen money by moving it through lots of bank accounts. One payment on its own looks normal.
Ring Detective searches millions of payments for <b>groups of accounts</b> that look suspicious together, so bank staff can check them.</p>
<p style="margin-top:0.9rem"><b>This is a demo of a tool banks would use inside the bank.</b> The payments here are made up.</p></div>""")
    st.subheader("Try one of these cases")
    st.markdown("**Pretend you work at the bank.** See how the money moved, read both sides, then decide if someone should look into it.")
    for column, (name, question, c, tab) in zip(st.columns(len(picks)), picks):
        with column.container(border=True, height="stretch"):
            st.markdown(f":blue-badge[{name}]  \n**{short[c['id']]}**  \n{question}")
            st.button(f"Open case {c['rank']}", key=f"open{c['id']}", type="primary", width="stretch",
                      on_click=go_to, args=(c["id"], "All types", tab))
    st.subheader("How criminals hide money")
    for column, (picture, heading, text) in zip(st.columns(3), pictures.STEPS):
        with column.container(border=True, height="stretch"):
            st.image(picture, width="stretch")
            st.markdown(f"**{heading}**  \n{text}")
    st.subheader("How a bank would use it")
    st.markdown("Banks already have staff whose job is to look for money laundering. This would help them choose what to check first.")
    for column, (picture, heading, text) in zip(st.columns(4), pictures.BANK_STEPS):
        with column.container(border=True, height="stretch"):
            st.image(picture, width="stretch")
            st.markdown(f"**{heading}**  \n{text}")
    st.caption("This version isn't ready for a real bank. It would first need training and testing on that bank's own past cases, plus logins and security.")
    st.subheader("Why it matters to you")
    st.markdown("If you're ever scammed, this can be what happens next: your money gets moved from account to account, so it's harder to "
                "get back. Banks look for groups like these to stop it.  \nSome of the accounts belong to ordinary people who were "
                "offered easy money to lend out their bank account. They're called **money mules**, and they can get into serious trouble too.")
    if r:
        scores = [(r["real_rings"], r["rings"], "groups it ranked highest were real laundering")]
        if second:
            scores.append((second["real_rings"], second["rings"], "were real on a second dataset with half as much laundering"))
        if third:
            scores.append((third["real_rings"], third["rings"], "were real on data from a different maker, which is easier than real life"))
        if live_run:
            scores.append((live_run["flagged_before_finished"], live_run["real_rings"], "real groups were spotted before all their payments were made"))
        st.subheader("Does it work?")
        st.html('<div class="scores">' + "".join(f"<div><b>{int(n)} of {int(total)}</b>{text}</div>" for n, total, text in scores) + "</div>")
        with st.popover("Full results"):
            full_results()
    st.caption("A student project. Every account and payment is made up, from IBM's practice data. Being flagged isn't proof of a crime.")
    st.stop()


with st.sidebar:
    st.header("Choose a case")
    titles = {kind: text[0] for kind, text in explain.SHAPES.items()}
    present = [k for k in explain.SHAPES if any(c["kind"] == k for c in ranked)]
    kind = st.selectbox("Show", ["All types"] + present, key="kind", format_func=lambda k: titles.get(k, k))
    shown = [c for c in ranked if kind in ("All types", c["kind"])]

    def label(c):  # must not change while someone is using the page, or the list jumps back to the first case
        return f"{c['rank']}. {short[c['id']].replace('Money passed', 'Passed')}"

    if decisions:
        log = pd.DataFrame(decisions.values())
        st.download_button(f"Download decision log ({len(log)})", log.to_csv(index=False).encode("utf-8-sig"),
                           "decision-log.csv", "text/csv", width="stretch")
        st.caption("Decided so far: case " + ", ".join(str(c["rank"]) for c in ranked if c["id"] in decisions))
    by_id = {c["id"]: c for c in ranked}
    case = by_id[st.radio("Most suspicious first", [c["id"] for c in shown], format_func=lambda i: label(by_id[i]),
                          key=f"case-{kind}")]

st.html("<div class=\"bar\"><h1>Ring Detective</h1><p>Demo of a bank investigator's screen. In a real bank, these would be its own customers' payments.</p></div>")
with st.container(horizontal=True, vertical_alignment="center"):
    st.button("What is this?", icon=":material/home:", on_click=lambda: st.session_state.update(started=False))
    st.markdown("**Good examples:**", width="content")
    for name, question, c, tab in picks:
        st.button(name, key=f"tour{c['id']}", on_click=go_to, args=(c["id"], "All types", tab), help=f"Case {c['rank']}: {question}",
                  type="primary" if c["id"] == case["id"] else "secondary")
    if r:
        with st.popover("Full results"):
            full_results()

ring = transfers[transfers.id.isin(case["transfer_ids"])]
names = explain.nicknames(ring, case["hub"])

place = [c["id"] for c in shown].index(case["id"])
with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.header(f"Case {case['rank']}: {short[case['id']]}", width="content", anchor=False)
    with st.container(horizontal=True, width="content"):
        st.button("Previous", icon=":material/arrow_back:", disabled=place == 0,
                  on_click=go_to, args=(shown[max(place - 1, 0)]["id"],))
        st.button("Next", icon=":material/arrow_forward:", icon_position="right", disabled=place == len(shown) - 1,
                  on_click=go_to, args=(shown[min(place + 1, len(shown) - 1)]["id"],))

with st.container(key="story"):
    arrow = "<i>&#10140;</i>"
    st.html('<div class="trail">' + arrow.join(f'<div class="t-{role.split()[0]}"><b>{n}</b><span>{text}</span></div>'
                                               for role, n, text in explain.story(ring)) + "</div>")
    odd = explain.odd_thing(case.get("why"), ring)
    if odd:
        st.markdown(f"**What looks odd:** {odd}")
    crime_story, innocent_story, _ = explain.REAL_LIFE[case["kind"]]
    st.html(f"""<div class="irl"><div class="bad"><b>It could be a crime</b><br>{crime_story}</div>
<div class="good"><b>Or it could be innocent</b><br>{innocent_story}</div></div>""")
    st.markdown("**Your job as the bank's investigator:** decide if the bank should look into it.")

tabs = ["What happened", FOR_AGAINST, "Your decision"]
first = st.session_state.get("first_tab")
what, both_sides, decide = st.tabs(tabs, default=first if first in tabs else tabs[0], key=f"tabs-{case['id']}-{first}")

with what:
    picture, words = st.columns([3, 2], gap="large")
    with picture:
        st.subheader("How the money moved")
        simple, covered = explain.simple_drawing(ring, names)
        whole = (covered < len(names) or len(names) > 9) and st.toggle("Show the whole group", key=f"whole{case['id']}",
                                                    help="Off is the simple picture. On shows every account, which can get crowded.")
        if whole:
            guide = "Each circle is an account, and each arrow is money being sent."
        else:
            guide = explain.how_to_read(ring, names)
            if covered < len(names):
                left_out = len(names) - covered
                guide += f" {left_out} more account{' in the group isn' if left_out == 1 else 's in the group aren'}'t shown."
        st.markdown(guide)

        def draw(until):
            if whole:
                st.graphviz_chart(explain.drawing(ring, names, until=until)[0], width="content")
            else:
                st.graphviz_chart(explain.simple_drawing(ring, names, until=until)[0], width="content")
            if until is not None:
                st.markdown(f"**{explain.day(until)}:** {int((ring.time < until).sum())} of {len(ring)} payments made. "
                            f"{explain.latest(ring, names, until)}")

        if replay:
            times = [pd.Timestamp(x["time"]) for x in replay["checks"]]
            spot = st.empty()
            moment = st.select_slider("Watch it happen", times, value=times[-1], format_func=explain.day, key=f"time{case['id']}",
                                      help="Drag to see the case as it looked at that time. Grey boxes are payments that hadn't happened yet.")
            if st.button("Play", icon=":material/play_arrow:", key=f"play{case['id']}"):
                for moment_now in times:
                    with spot.container():
                        draw(moment_now)
                    time.sleep(1.2)
            with spot.container():
                draw(moment)
        else:
            draw(None)
        st.markdown(":blue-badge[Blue] sends money  :orange-badge[Orange] receives it, then sends it on  :green-badge[Green] receives money")
        links = len(ring.groupby(["src", "dst"]))
        if whole and links > 40:
            st.caption(f"This is a big case, so {links - 40} smaller links aren't drawn.")
    with words:
        st.subheader("What happened")
        for fact in explain.what_happened(ring, case["hub"], names):
            st.markdown(f"- {fact}")
        flag = caught.get(case["id"])
        if flag:
            when = explain.day(pd.Timestamp(flag["time"]))
            st.subheader("How early was it spotted?")
            early = flag["made"] < flag["total"]
            st.markdown(f"Running live, it's flagged on {when}, after **{flag['made']} of its {flag['total']} payments**"
                        + (". The rest hadn't happened yet." if early else "."))
        elif replay:
            st.subheader("How early was it spotted?")
            st.markdown("Running live, it wouldn't have made the top 100 in any check.")
        if case.get("why"):
            with st.expander("Why the model flagged it"):
                for clue in case["why"][:4]:
                    st.markdown(f"- {clue['text']}")
                st.caption("The clues our model relied on most, strongest first. A clue isn't proof.")

report = store.saved_report(case["id"])
with both_sides:
    live = os.environ.get("ALLOW_LIVE_AI") == "1" and os.environ.get("GEMINI_API_KEY")
    if report is None and live and st.button("Ask the AI to investigate", type="primary"):
        from detective.investigator import make_client
        with st.spinner("Checking the accounts. This can take a minute."):
            try:
                report = store.investigate_and_save(case, transfers, make_client(), store.MODEL)
            except Exception as error:
                st.error(f"The investigation didn't finish. {error}")
    elif report is None and not live:
        st.info("The AI hasn't looked at this case yet.")

    if report:
        say = lambda text: explain.rename(str(text), names)
        st.write("An AI looked through these accounts and argued both sides. It doesn't decide: in our test "
                 "it missed 14 of 25 real laundering cases, so that part is up to you.")
        left, right = st.columns(2)
        with left.container(key="crime"):
            st.markdown("**Why it could be a crime**")
            st.write(say(report["suspicious_case"]))
        with right.container(key="innocent"):
            st.markdown("**Why it could be innocent**")
            st.write(say(report["innocent_case"]))
        words_used = explain.hard_words(" ".join([report["suspicious_case"], report["innocent_case"], report["missing_evidence"],
                                                  *[x["text"] for x in report["claims"] if x["proven"]]]))
        if words_used:
            st.info("**Hard words, explained**  \n" + "  \n".join(f"**{w[0].upper() + w[1:]}:** {m}" for w, m in words_used))
        st.markdown("**Facts we checked against the payments**")
        good = [x for x in report["claims"] if x["proven"]]
        for x in good:
            st.markdown(f":green[:material/check_circle:] {say(x['text'])}")
        if not good:
            st.write("We couldn't confirm any of the AI's facts, so treat its opinion with care.")
        removed = len(report["claims"]) - len(good)
        if removed:
            wrong = [w for w in (explain.wrong_total(x, transfers) for x in report["claims"]) if w]
            st.warning(" ".join([f"We hid {removed} of the AI's statements because {'it' if removed == 1 else 'they'} didn't match the payments.", *wrong]),
                       icon=":material/visibility_off:")
        st.markdown("**What would settle it**")
        st.write(say(report["missing_evidence"]))
        st.caption("We check the AI's numbers and sources. Its opinions can still be wrong.")

with decide:
    with st.form(f"decide{case['id']}"):
        choice = st.radio("What should happen?", ["Look into this", "Looks fine"], index=None, horizontal=True)
        reason = st.text_input("Why?", placeholder="For example: A pays 14 new accounts in 3 days, with no link to a business")
        if st.form_submit_button("Save decision", type="primary"):
            if not choice or not reason.strip():
                st.error("Choose an option and give a reason, so others can follow your thinking.")
            else:
                decisions[case["id"]] = {"case": case["id"], "decision": choice, "reason": reason.strip(),
                                         "when": time.strftime("%Y-%m-%d %H:%M"),
                                         "had_ai_report": bool(report)}
                st.rerun()
    saved = decisions.get(case["id"])
    if saved:
        st.success(f"Saved: **{saved['decision']}**. Reason: {saved['reason']}")
        st.info("**What happens next in a real bank:** " + (
            "staff look at who owns these accounts and where the money came from. If they still suspect a crime, they report it to the authorities."
            if saved["decision"] == "Look into this" else
            "the case is closed, and your reason is kept in case anyone asks about it later."))
    st.caption("Decisions are only kept while this page is open, so download the log from the left before you leave.")
    st.download_button("Download this case as a report",
                       explain.case_file(case, ring, names, explain.what_happened(ring, case["hub"], names), report, saved),
                       f"case-{case['id']}.html", "text/html")

with st.expander("See every payment"):
    table = ring.assign(When=ring.time.map(explain.day), From=ring.src.map(names), To=ring.dst.map(names),
                        Amount=ring.amount.map("{:,.2f}".format))
    st.dataframe(table[["When", "From", "To", "Amount", "currency", "format"]].rename(
        columns={"currency": "Currency", "format": "Payment type"}), hide_index=True)
with st.expander("See the real account numbers"):
    st.dataframe([{"Name": short, "Account number": account} for account, short in names.items()], hide_index=True)
