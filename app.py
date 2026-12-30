"""The investigator's screen. Run:  streamlit run app.py"""
import os
import time

import pandas as pd
import streamlit as st

from detective import explain, score, store

st.set_page_config(page_title="Ring Detective", page_icon=":material/search:", layout="wide")
store.load_env()
st.html("""<style>
[data-testid="stMainBlockContainer"] { padding-top: 4.2rem; }
[data-testid="stMainBlockContainer"] h1 { font-size: 2.1rem; padding: 0 0 0.3rem; }
[data-testid="stMainBlockContainer"] h2 { font-size: 1.6rem; padding: 0.2rem 0; }
[data-testid="stMainBlockContainer"] h3 { font-size: 1.2rem; padding: 0.2rem 0; }
.scores { display: flex; flex-wrap: wrap; gap: 0.5rem 2.5rem; margin: 0.1rem 0 0.3rem; }
.scores div { max-width: 17rem; line-height: 1.35; font-size: 0.9rem; color: #4a5763; }
.scores b { display: block; font-size: 1.5rem; color: #1f5f8b; }
.st-key-crime, .st-key-innocent { padding: 1rem 1.2rem; border-radius: 0.5rem; height: 100%; }
.st-key-crime { background: #fdf1ea; border-left: 5px solid #c2611f; }
.st-key-innocent { background: #edf6ef; border-left: 5px solid #3d8547; }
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

with st.sidebar:
    st.header("Choose a case")
    titles = {kind: text[0] for kind, text in explain.SHAPES.items()}
    present = [k for k in explain.SHAPES if any(c["kind"] == k for c in ranked)]
    kind = st.selectbox("Show", ["All types"] + present, key="kind", format_func=lambda k: titles.get(k, k))
    shown = [c for c in ranked if kind in ("All types", c["kind"])]

    some_reports = any(store.saved_report(c["id"]) for c in ranked)

    def label(c):
        note = " ✓" if c["id"] in decisions else ""
        if some_reports and not store.saved_report(c["id"]):
            note += " (no AI report)"
        return f"{c['rank']}. {titles[c['kind']]}, {c['accounts']} accounts{note}"

    if decisions:
        log = pd.DataFrame(decisions.values())
        st.download_button(f"Download decision log ({len(log)})", log.to_csv(index=False).encode("utf-8-sig"),
                           "decision-log.csv", "text/csv", width="stretch")
        st.caption("Decided so far: case " + ", ".join(str(c["rank"]) for c in ranked if c["id"] in decisions))
    by_id = {c["id"]: c for c in ranked}
    case = by_id[st.radio("Most suspicious first", [c["id"] for c in shown], format_func=lambda i: label(by_id[i]),
                          key=f"case-{kind}")]

FOR_AGAINST = "For and against"


def go_to(case_id, view=None, tab=None):
    """Open a case, in the current list unless another one is named."""
    if view:
        st.session_state["kind"] = view
    st.session_state[f"case-{view or kind}"] = case_id
    st.session_state["first_tab"] = tab


results = store.load_results()
st.title("Ring Detective")
st.markdown("Finds groups of bank accounts that may be hiding stolen money together.")

if "ring detective" in results:
    r, live_run, second = results["ring detective"], results.get("replay"), results.get("second dataset")
    scores = [(r["real_rings"], r["rings"], "top cases were real laundering")]
    if second:
        scores.append((second["real_rings"], second["rings"], "were real on a second dataset with half as much laundering"))
    if live_run:
        scores.append((live_run["flagged_before_finished"], live_run["real_rings"], "real cases were spotted before all their payments were made"))
    st.html('<div class="scores">' + "".join(f"<div><b>{int(n)} of {int(total)}</b>{text}</div>" for n, total, text in scores) + "</div>")

# Three good cases for a first look, picked from the saved results.
caught = (replay or {}).get("cases", {})
early_on = [c for c in ranked[1:] if c["id"] in caught and c["accounts"] <= 15 and store.saved_report(c["id"])]
unproven = [c for c in ranked if (store.saved_report(c["id"]) or {}).get("claims")
            and not all(x["proven"] for x in store.saved_report(c["id"])["claims"])]
tour = [("most suspicious", ranked[0], None)]
if early_on:
    tour.append(("spotted early", min(early_on, key=lambda c: caught[c["id"]]["made"] / caught[c["id"]]["total"]), None))
if unproven:
    tour.append(("AI claim hidden", unproven[0], FOR_AGAINST))
with st.container(horizontal=True, vertical_alignment="center"):
    st.markdown("**Start here:**", width="content")
    for text, c, tab in tour:
        st.button(f"Case {c['rank']}: {text}", key=f"tour{c['id']}", on_click=go_to, args=(c["id"], "All types", tab))
    with st.popover("Help"):
        st.markdown("""
Each payment can look normal. The pattern only shows when you see them as a group.

1. **Pick a case** from the list on the left. On a small screen, tap **»** at the top to open it.
   The computer thinks number 1 is the most suspicious.
2. **Look at the picture** to see how the money moved.
3. **Read both sides:** why it could be a crime, and why it could be innocent.
4. **Decide** if someone should look into it.

Hiding where stolen money came from is called **money laundering**. Being on this list doesn't prove
anyone did it. All the accounts and payments here are made up, from IBM's practice data.
""")
    if "ring detective" in results:
        with st.popover("Full results"):
            low, high = score.likely_range(r["real_rings"], r["rings"])
            lines = [f"Of its top {r['rings']} cases, **{r['real_rings']} were real**. The rest were false alarms. "
                     f"With only {r['rings']} cases, luck alone could put that anywhere from about {low * 100:.0f} to {high * 100:.0f}.",
                     f"Those cases held **{r['share_caught']:.0%}** of all the laundering in the test. "
                     f"It missed the other {1 - r['share_caught']:.0%}."]
            plain = results.get("same model, no rings")
            if plain:
                lines.append(f"Grouping helps: checking the same number of payments one by one, without making groups, "
                             f"caught {plain['laundering_caught']} laundering payments instead of {r['laundering_caught']}.")
            if live_run:
                lines.append(f"Checked live every {replay['every_hours']} hours, it flagged {live_run['real_rings_flagged_live']} of those "
                             f"{live_run['real_rings']} real cases, **{live_run['flagged_before_finished']} of them before all the payments were made**.")
            if second:
                lines.append(f"**On a second dataset** with half as much laundering, {second['real_rings']} of the top {second['rings']} were real. "
                             f"It still caught more than checking payments one by one ({second['laundering_caught']} against {second['without_rings']}).")
            used = transfers[transfers.id.isin([i for c in ranked for i in c["transfer_ids"]])].format.unique()
            if len(used) == 1:
                lines.append(f"**A weak spot:** every payment in these {r['rings']} cases is an {used[0]} transfer, because most laundering "
                             "in this data is. Laundering by cheque, card, cash or Bitcoin gets missed.")
            st.markdown("\n".join(f"- {x}" for x in lines))
            st.caption("Each dataset was tested on 4 days the model hadn't learned from. The data is synthetic and real criminals "
                       "behave differently, so a bank would need to retrain and retest it on its own cases.")

ring = transfers[transfers.id.isin(case["transfer_ids"])]
names = explain.nicknames(ring, case["hub"])
title, meaning, innocent = explain.SHAPES[case["kind"]]

st.html('<hr style="margin:0.2rem 0;border:0;border-top:1px solid #dfe5ea">')
place = [c["id"] for c in shown].index(case["id"])
with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.header(f"Case {case['rank']}: {title}", width="content", anchor=False)
    with st.container(horizontal=True, width="content"):
        st.button("Previous", icon=":material/arrow_back:", disabled=place == 0,
                  on_click=go_to, args=(shown[max(place - 1, 0)]["id"],))
        st.button("Next", icon=":material/arrow_forward:", icon_position="right", disabled=place == len(shown) - 1,
                  on_click=go_to, args=(shown[min(place + 1, len(shown) - 1)]["id"],))

summary = f"**{len(names)} accounts, {len(ring)} payments, {explain.how_long(ring)}.** "
flag = caught.get(case["id"])
if flag:
    when = explain.day(pd.Timestamp(flag["time"]))
    if flag["made"] < flag["total"]:
        st.success(summary + f"**Caught early:** running live, it's spotted after {flag['made']} of {flag['total']} payments, on {when}.")
    else:
        st.info(summary + f"Running live, it would have been flagged on {when}, after all {flag['total']} payments were made.")
elif replay:
    st.info(summary + "Running live, it wouldn't have made the top 100 in any check.")
else:
    st.info(summary)

tabs = ["What happened", FOR_AGAINST, "Your decision"]
first = st.session_state.get("first_tab")
what, both_sides, decide = st.tabs(tabs, default=first if first in tabs else tabs[0], key=f"tabs-{case['id']}-{first}")

with what:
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
        st.markdown("**Facts we checked against the payments**")
        good = [x for x in report["claims"] if x["proven"]]
        for x in good:
            st.markdown(f":green[:material/check_circle:] {say(x['text'])}")
        if not good:
            st.write("None of the AI's facts could be confirmed, so treat its opinion with care.")
        removed = len(report["claims"]) - len(good)
        if removed:
            st.warning(f"We hid {removed} of the AI's statements because we couldn't match them to the payments.",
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
