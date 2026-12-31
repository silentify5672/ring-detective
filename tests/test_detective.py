import json
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest
from openai.types.chat import ChatCompletionMessageToolCall

from detective import data, explain, factcheck, investigator, privacy, rings, score, store, why


def frame(rows):
    """rows = [(hour, src, dst, amount, label)]"""
    df = pd.DataFrame(rows, columns=["h", "src", "dst", "amount", "label"])
    df["time"] = pd.Timestamp("2022-09-01") + pd.to_timedelta(df.h, unit="h")
    df["currency"], df["format"] = "US Dollar", "ACH"
    for c in ("src", "dst", "currency", "format"):
        df[c] = df[c].astype("category")
    df["id"], df["amount_rank"] = df.index, df.amount.rank(pct=True)
    return df


def ring_kinds(rows):
    df = frame(rows)
    return [r["kind"] for r in rings.link(df, np.ones(len(df)))]


def test_rings_are_linked_and_named():
    assert ring_kinds([(i, "1_A", f"1_B{i}", 10, 1) for i in range(5)]) == ["one-to-many"]
    assert ring_kinds([(i, f"1_B{i}", "1_A", 10, 1) for i in range(5)]) == ["many-to-one"]
    assert ring_kinds([(1, "1_A", "1_B", 10, 1), (2, "1_B", "1_C", 10, 1), (3, "1_C", "1_A", 10, 1)]) == ["loop"]
    assert ring_kinds([(1, "1_A", "1_B", 10, 1), (2, "1_B", "1_C", 10, 1)]) == ["layers"]
    assert ring_kinds([(1, "1_A", "1_B", 10, 1), (2, "1_C", "1_D", 10, 1)]) == []  # not linked


def test_low_scores_are_left_out():
    df = frame([(i, "1_A", f"1_B{i}", 10, 1) for i in range(4)])
    found = rings.link(df, np.array([0.9, 0.9, 0.0, 0.0]))
    assert len(found) == 1 and list(found[0]["rows"]) == [0, 1]


def test_labels_never_reach_the_model():
    df = frame([(i, "1_A", f"1_B{i}", 10, i % 2) for i in range(6)])
    pd.testing.assert_frame_equal(rings.describe(df), rings.describe(df.assign(label=1 - df.label)))


def test_quiet_tail_is_dropped():
    df = frame([(i % 48, "1_A", "1_B", 10, 0) for i in range(4800)] + [(200, "1_A", "1_B", 10, 1)])
    kept, dropped = data.drop_quiet_tail(df)
    assert dropped == 1 and kept.label.sum() == 0


T = frame([(0, "1_A", "1_B", 100.5, 0), (2, "1_A", "1_C", 200, 0), (4, "1_D", "1_E", 7, 0)])


@pytest.mark.parametrize("text, ids, ok", [
    ("1_A sent 300.50 in total", [0, 1], True),
    ("1_A made 2 transfers within 2 hours", [0, 1], True),
    ("1_A sent 999.00 in total", [0, 1], False),      # wrong number
    ("1_A sent 100.5", [0, 77], False),               # transfer doesn't exist
    ("1_A sent money", [], False),                    # no source
    ("1_D sent 100.5", [0], False),                   # wrong account
    ("9_ZZ9 sent 100.5", [0], False),                 # invented account
    ("1_A sent about 0.3 thousand", [0, 1], True),
    ("1_A sent 5 million", [0, 1], False),
    ("1_A sent 100.5 at 00:00", [0], True),
    ("1_A sent 100.5 at 16:53", [0], False),         # wrong time
    ("1_A sent 100.5 on September 25, 1999", [0], False),  # wrong day
])
def test_fact_check(text, ids, ok):
    assert factcheck.check_claim({"text": text, "transfer_ids": ids}, T)[0] is ok


class FakeAI:
    """Stands in for Gemini: looks one thing up, then reports."""
    def __init__(self):
        self.sent, self.chat = [], NS(completions=NS(create=self.create))

    def create(self, messages, **_):
        self.sent.append(json.dumps(messages))
        report = {"verdict": "unsure", "suspicious_case": "s", "innocent_case": "i",
                  "missing_evidence": "m", "claims": [
                      {"text": "1_A sent 300.5 in total", "transfer_ids": [0, 1]},
                      {"text": "1_A sent 5000000", "transfer_ids": [0]}]}
        name, args = (("account_history", {"account": "1_A"}) if len(self.sent) == 1
                      else ("submit_report", report))
        call = ChatCompletionMessageToolCall.model_validate({
            "id": "x", "type": "function", "function": {"name": name, "arguments": json.dumps(args)},
            "extra_content": {"google": {"thought_signature": "SIGNED"}}})
        return NS(usage=NS(total_tokens=10), choices=[NS(message=NS(content=None, tool_calls=[call]))])


def test_investigation_end_to_end_without_leaking_labels():
    ai = FakeAI()
    case = {"kind": "one-to-many", "hub": "1_A", "transfer_ids": [0, 1]}
    raw = investigator.investigate(case, T, ai, "fake")
    result = factcheck.check(raw, T)
    assert [c["proven"] for c in result["claims"]] == [True, False]
    assert raw["steps"] == [{"tool": "account_history", "account": "1_A"}]
    assert "label" not in " ".join(ai.sent)
    assert "SIGNED" in ai.sent[1]  # Gemini refuses the next turn without this


def test_plain_english():
    ring = frame([(0, "1_A", "1_B", 100, 1), (1, "1_B", "1_C", 90, 1), (50, "1_B", "1_D", 80, 1)])
    names = explain.nicknames(ring, "1_B")
    assert names["1_B"] == "A" and len(set(names.values())) == 4
    assert explain._letters(25) == "Z" and explain._letters(26) == "AA"
    facts = " ".join(explain.what_happened(ring, "1_B", names))
    assert "There were 3 payments between 4 accounts in 2 days" in facts
    assert "sent money to 2 accounts and received money from 1 account." in facts
    assert explain.rename("account 1_B paid 1_C", names) == "Account A paid Account C"
    assert set(explain.SHAPES) == {"one-to-many", "many-to-one", "layers", "loop", "back and forth", "web", "repeat payments"}


def test_real_account_numbers_never_reach_the_ai(tmp_path, monkeypatch):
    class MaskedAI(FakeAI):
        def create(self, messages, **kw):
            reply = super().create(messages, **kw)
            for call in reply.choices[0].message.tool_calls:
                call.function.arguments = call.function.arguments.replace("1_A", "ACC_00001")
            return reply
    monkeypatch.setattr(store, "OUT", tmp_path)
    (tmp_path / "cases.json").write_text("[]")
    ai = MaskedAI()
    case = {"id": "R1", "kind": "one-to-many", "hub": "1_A", "transfer_ids": [0, 1]}
    report = store.investigate_and_save(case, T, ai, "fake")
    sent = " ".join(ai.sent)
    assert not any(a in sent for a in ("1_A", "1_B", "1_C", "1_D", "1_E"))
    assert report["claims"][0]["text"].startswith("1_A sent") and report["claims"][0]["proven"]


def test_case_file_escapes_text():
    ring = frame([(0, "1_A", "1_B", 100, 1)])
    page = explain.case_file({"id": "R1", "kind": "repeat payments"}, ring, explain.nicknames(ring, "1_A"), ["fact"], None,
                             {"decision": "Looks fine", "when": "now", "reason": "<script>alert(1)</script>"})
    assert "<script>" not in page and "&lt;script&gt;" in page


def test_old_reports_are_not_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "OUT", tmp_path)
    (tmp_path / "cases.json").write_text("[]")
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "R1.json").write_text('{"verdict": "unsure"}')
    assert store.saved_report("R1") is None


def test_habits_count_normal_activity():
    text = investigator.habits(T[T.id.isin([0, 1])], T)
    assert "2 payments in this ring" in text and "label" not in text


def test_waits_for_the_minute_limit_but_not_the_daily_one(monkeypatch):
    import ai_test

    class Limit(Exception):
        pass
    waits, answers = [], [Limit("PerMinute"), "report"]
    monkeypatch.setattr(ai_test, "RateLimitError", Limit)
    monkeypatch.setattr(ai_test.time, "sleep", waits.append)

    def job():
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    assert ai_test.patiently(job) == "report" and waits == [60]
    answers.append(Limit("GenerateRequestsPerDayPerProject"))
    with pytest.raises(Limit):
        ai_test.patiently(job)
    assert waits == [60]


def test_demo_is_used_until_you_have_your_own_results(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "OUT", tmp_path)
    assert store.folder() == store.DEMO
    cases, transfers = store.load_cases()
    assert cases and "label" not in transfers.columns
    assert not (store.DEMO / "answers_private.json").exists()
    (tmp_path / "cases.json").write_text("[]")
    assert store.folder() == tmp_path


def test_reasons_name_the_clue_that_mattered():
    class OnlyLikesBigPayments:
        def predict_proba(self, x):
            p = (x.amount > 0.7).to_numpy(dtype=float)
            return np.column_stack([1 - p, p])
    late = frame([(i, f"1_S{i}", f"1_R{i}", 10 + i, 0) for i in range(40)] + [(41, "1_A", "1_B", 900, 1), (42, "1_A", "1_C", 950, 1)])
    ring = {"rows": late.index[late.src.astype(str) == "1_A"].to_numpy()}
    facts = {"days": 1, "type_share": {"ACH": 0.1}, "type_share_bad": {"ACH": 0.8}}
    clues = why.explain(OnlyLikesBigPayments(), late, [ring], facts)[0]
    assert [c["clue"] for c in clues] == ["amount"] and "bigger than" in clues[0]["text"]


def test_likely_range():
    low, high = score.likely_range(90, 100)
    assert round(low, 2) == 0.83 and round(high, 2) == 0.94


def test_the_page_opens_and_moves_between_cases(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setattr(store, "OUT", tmp_path)  # so it uses the demo
    page = AppTest.from_file("../app.py", default_timeout=60).run()
    press = lambda word: next(b for b in page.button if word in b.label).click().run()
    title = lambda: next(h.value for h in page.header if h.value.startswith("Case"))
    assert not page.exception and not page.header  # the start page comes first
    press("Open case")
    assert not page.exception and "One account paid" in title()
    first = title()
    press("Next")
    assert not page.exception and title() != first
    press("The AI slipped up")
    assert not page.exception and any("We hid" in w.value for w in page.warning)
    press("What is this?")
    assert not page.exception and not page.header


def test_every_shape_has_a_headline():
    ring = frame([(0, "1_A", "1_B", 100, 1), (1, "1_B", "1_C", 90, 1)])
    assert explain.headline("layers", ring) == "Money passed through one account"
    assert [n for _, n, _ in explain.story(ring)] == [1, 1, 1]
    assert all(explain.headline(kind, ring) for kind in explain.SHAPES)


def test_simple_picture_shows_amounts_and_groups_the_rest():
    rows = [(i, "1_A", f"1_R{i}", 1000 + i, 1) for i in range(12)] + [(20, "1_S", "1_A", 9000, 1)]
    ring = frame(rows)
    names = explain.nicknames(ring, "1_A")
    dot, covered = explain.simple_drawing(ring, names)
    assert covered == 14 and "5 more accounts" in dot and "paid 9,000" in dot and "got 1,000" in dot
    empty, _ = explain.simple_drawing(ring, names, until=ring.time.min())
    assert "nothing yet" in empty and "got " not in empty
    assert set(explain.REAL_LIFE) == set(explain.SHAPES)


def test_simple_picture_goes_one_step_further_out():
    ring = frame([(0, "1_S1", "1_M1", 500, 1), (1, "1_S2", "1_M2", 500, 1), (2, "1_M1", "1_A", 480, 1), (3, "1_M2", "1_A", 470, 1)])
    dot, covered = explain.simple_drawing(ring, explain.nicknames(ring, "1_A"))
    assert covered == 5 and "2 other accounts" in dot and "paid them first" in dot


def test_odd_thing_agrees_with_the_picture():
    ring = frame([(i, f"1_S{i}", "1_A", 100, 1) for i in range(9)])
    clues = [{"clue": "receiver", "text": "One account was paid by 11 different accounts this way in 4 days. The usual number is 1."}]
    assert "2 of them are outside this group" in explain.odd_thing(clues, ring)
    pair = frame([(0, "1_A", "1_B", 100, 1), (1, "1_B", "1_A", 100, 1)])
    assert explain.odd_thing(clues, pair).startswith("The same two accounts made 2 payments")


def test_bank_steps_have_pictures():
    from detective import pictures
    assert len(pictures.BANK_STEPS) == 4 and all(p.startswith("<svg") for p, _, _ in pictures.BANK_STEPS)


def test_movement_sees_money_come_in_and_go_out():
    df = frame([(0, "1_S", "1_M", 500, 1), (5, "1_M", "1_R", 500, 1)])
    facts = rings.movement(df)
    assert facts.until_sent_on.tolist()[0] == 5 and facts.since_received.tolist()[1] == 5
    assert facts.src_balance.tolist()[1] == 0  # everything M received went out again


def test_wrong_total_is_explained():
    df = frame([(0, "1_A", "1_B", 100, 1), (1, "1_C", "1_B", 50, 1)])
    claim = {"text": "B got a total of 120", "transfer_ids": [0, 1], "proven": False, "check": "the number 120 doesn't match the cited transfers"}
    assert explain.wrong_total(claim, df) == "The AI said some payments came to 120.00 US Dollar. They really add up to 150.00."
    assert explain.wrong_total({**claim, "proven": True}, df) is None
