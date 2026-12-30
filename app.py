"""The investigator's screen. Run:  streamlit run app.py"""
import os
import time

import pandas as pd
import streamlit as st

from detective import explain, score, store

st.set_page_config(page_title="Ring Detective", page_icon=":material/search:", layout="wide")
store.load_env()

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

with st.sidebar:
    st.header("Choose a case")
    titles = {kind: text[0] for kind, text in explain.SHAPES.items()}
    present = [k for k in explain.SHAPES if any(c["kind"] == k for c in ranked)]
    kind = st.selectbox("Show", ["All types"] + present, key="kind", format_func=lambda k: titles.get(k, k))
    shown = [c for c in ranked if kind in ("All types", c["kind"])]

    def label(c):
        mark = " · AI" if store.saved_report(c["id"]) else ""
        return f"{c['rank']}. {titles[c['kind']]}, {c['accounts']} accounts{mark}"

    if decisions:
        log = pd.DataFrame(decisions.values())
        st.download_button(f"Download decision log ({len(log)})", log.to_csv(index=False).encode("utf-8-sig"),
                           "decision-log.csv", "text/csv", width="stretch")
        st.caption("Decided so far: case " + ", ".join(str(c["rank"]) for c in ranked if c["id"] in decisions))
    st.caption("**AI** means an AI has written up the case.")
    by_id = {c["id"]: c for c in ranked}
    case = by_id[st.radio("Most suspicious first", [c["id"] for c in shown], format_func=lambda i: label(by_id[i]),
                          key=f"case-{kind}")]

st.title("Ring Detective")
st.markdown("**Finds groups of bank accounts that may be hiding stolen money together.** "
            "Each payment can look normal. The pattern only shows when you see them as a group.")


def open_case(case_id):
    st.session_state["kind"] = "All types"
    st.session_state["case-All types"] = case_id


# Three good cases for a first look, picked from the saved results.
caught = (replay or {}).get("cases", {})
early_on = [c for c in ranked[1:] if c["id"] in caught and c["accounts"] <= 15 and store.saved_report(c["id"])]
unproven = [c for c in ranked if (store.saved_report(c["id"]) or {}).get("claims")
            and not all(x["proven"] for x in store.saved_report(c["id"])["claims"])]
tour = [("most suspicious", ranked[0])]
if early_on:
    tour.append(("spotted early", min(early_on, key=lambda c: caught[c["id"]]["made"] / caught[c["id"]]["total"])))
if unproven:
    tour.append(("AI claim hidden", unproven[0]))
st.markdown("**Start here:**")
for column, (text, c) in zip(st.columns(3), tour):
    column.button(f"Case {c['rank']}: {text}", key=f"tour{c['id']}", on_click=open_case, args=(c["id"],), width="stretch")
st.caption("All the cases are in the list on the left. On a small screen, tap **»** at the top to open it.")

with st.expander("New here? How to use this page"):
    st.markdown("""
1. **Pick a case** on the left. The computer thinks number 1 is the most suspicious.
2. **Look at the picture** to see how the money moved.
3. **Read both sides:** why it could be a crime, and why it could be innocent.
4. **Decide** if someone should look into it.

Hiding where stolen money came from is called **money laundering**. Being on this list doesn't prove
anyone did it. All the accounts and payments here are made up, from IBM's practice data.
""")

results = store.load_results()
if "ring detective" in results:
    with st.expander("How well does it work?"):
        r, live_run = results["ring detective"], results.get("replay")
        lines = [f"Of its top {r['rings']} cases, **{r['real_rings']} were real**. The rest were false alarms.",
                 f"Those cases held **{r['share_caught']:.0%}** of all the laundering in the test. "
                 f"It missed the other {1 - r['share_caught']:.0%}."]
        low, high = score.likely_range(r["real_rings"], r["rings"])
        lines[0] += f" With only {r['rings']} cases, luck alone could put that anywhere from about {low * 100:.0f} to {high * 100:.0f}."
        plain = results.get("same model, no rings")
        if plain:
            lines.append(f"Grouping helps: checking the same number of payments one by one, without making groups, "
                         f"caught {plain['laundering_caught']} laundering payments instead of {r['laundering_caught']}.")
        if live_run:
            lines.append(f"Checked live every {replay['every_hours']} hours, it flagged {live_run['real_rings_flagged_live']} of those "
                         f"{live_run['real_rings']} real cases, **{live_run['flagged_before_finished']} of them before all the payments were made**.")
        second = results.get("second dataset")
        if second:
            lines.append(f"**On a second dataset** with half as much laundering, {second['real_rings']} of the top {second['rings']} were real. "
                         f"It still caught more than checking payments one by one ({second['laundering_caught']} against {second['without_rings']}).")
        used = transfers[transfers.id.isin([i for c in ranked for i in c["transfer_ids"]])].format.unique()
        if len(used) == 1:
            lines.append(f"**A weak spot:** every payment in these {r['rings']} cases is an {used[0]} transfer, because most laundering "
                         "in this data is. Laundering by cheque, card, cash or Bitcoin gets missed.")
        st.markdown("\n".join(f"- {x}" for x in lines))
        st.caption("Measured on 4 days of synthetic data the model hadn't learned from. Real criminals behave "
                   "differently, so a bank would need to retrain and retest it on its own cases.")

ring = transfers[transfers.id.isin(case["transfer_ids"])]
names = explain.nicknames(ring, case["hub"])
title, meaning, innocent = explain.SHAPES[case["kind"]]

st.divider()
st.header(f"Case {case['rank']}: {title}")
a, b, c = st.columns(3)
a.metric("Accounts", len(names))
b.metric("Payments", len(ring))
c.metric("Time taken", explain.how_long(ring).capitalize())

flag = (replay or {}).get("cases", {}).get(case["id"])
if flag:
    left_to_go = flag["total"] - flag["made"]
    when = explain.day(pd.Timestamp(flag["time"]))
    if left_to_go:
        st.success(f"**Caught early.** Running live, this case would first have been spotted on {when}, "
                   f"after {flag['made']} of its {flag['total']} payments. The other {left_to_go} hadn't been made yet.")
    else:
        st.info(f"Running live, this would have been flagged on {when}, after all {flag['total']} payments were made.")
elif replay:
    st.info("Running live, this case wouldn't have made the top 100 in any check.")

picture, words = st.columns([3, 2], gap="large")
with picture:
    st.subheader("How the money moved")
    until, moment = None, None
    if replay:
        times = [pd.Timestamp(x["time"]) for x in replay["checks"]]
        spot = st.empty()
        moment = st.select_slider("Watch it form", times, value=times[-1], format_func=explain.day, key=f"time{case['id']}",
                                  help="Drag to see the case as it looked at that time. Faded lines are payments that hadn't happened yet.")
        until = moment
    dot, hidden = explain.drawing(ring, names, until=until)
    if replay:
        play = st.button("Play", key=f"play{case['id']}")
        if play:
            for moment_now in times:
                with spot.container():
                    st.markdown(f"**{explain.day(moment_now)}**: {int((ring.time < moment_now).sum())} of {len(ring)} payments made")
                    st.graphviz_chart(explain.drawing(ring, names, until=moment_now)[0], width="content")
                time.sleep(1.2)
        with spot.container():
            st.markdown(f"**{explain.day(until)}**: {int((ring.time < until).sum())} of {len(ring)} payments made")
            st.graphviz_chart(dot, width="content")
    else:
        st.graphviz_chart(dot, width="content")
    st.markdown("Each circle is an account, and each arrow is money being sent.  \n"
                ":blue-badge[Blue] only sends  :orange-badge[Orange] receives, then sends on  "
                ":green-badge[Green] only receives")
    if hidden:
        st.caption(f"This is a big case, so {hidden} smaller links aren't drawn.")
with words:
    st.subheader("What happened")
    for fact in explain.what_happened(ring, case["hub"], names):
        st.markdown(f"- {fact}")
    if case.get("why"):
        st.subheader("Why it was flagged")
        for clue in case["why"][:4]:
            st.markdown(f"- {clue['text']}")
        st.caption("The clues our model relied on most, strongest first. A clue isn't proof.")
    st.subheader("What this shape can mean")
    st.markdown(f"**It could be a crime.** {meaning}")
    st.markdown(f"**It could be innocent.** {innocent}")

st.divider()
st.header("The case for and against")
report = store.saved_report(case["id"])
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
    left, right = st.columns(2, gap="large")
    left.markdown("**Why it could be a crime**")
    left.write(say(report["suspicious_case"]))
    right.markdown("**Why it could be innocent**")
    right.write(say(report["innocent_case"]))
    st.markdown("**What would settle it**")
    st.write(say(report["missing_evidence"]))
    st.markdown("**Facts we checked against the payments**")
    good = [x for x in report["claims"] if x["proven"]]
    for x in good:
        st.markdown(f"- {say(x['text'])}")
    if not good:
        st.write("None of the AI's facts could be confirmed, so treat its opinion with care.")
    removed = len(report["claims"]) - len(good)
    if removed:
        st.warning(f"We hid {removed} of the AI's statements because we couldn't match them to the payments.")
    st.caption("We check the AI's numbers and sources. Its opinions can still be wrong.")

st.divider()
st.header("Your decision")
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
