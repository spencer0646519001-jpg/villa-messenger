"""Live sandbox test, 2026-12-03 -- what Spencer typed on the test LINE account."""

from eval.replay import run_case

from app.domain.date_parser import parse_stay_dates
from app.domain.inquiry_intent import parse_inquiry_intent
from app.domain.room_count_parser import parse_room_count


def _reply(turns: list[str], llm=None) -> str:
    *history, last = turns
    case = {
        "case_id": "t-live", "pseudonymous_user_id": "guest_t_live", "session_gap_hours": 0.01,
        "history": [{"role": "user", "content": t} for t in history], "input": last,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case, llm).final_composed.text or ""


def _llm_answering(answer, room_count=None):
    """An LLM that only answers TYPE_8 (the reply to the bot's own question)."""
    from app.domain.llm_fallback import TYPE_8_QUESTION_ANSWER
    from app.domain.llm_provider import LLMOutput

    class _Provider:
        def parse(self, *, trigger, **_):
            if trigger != TYPE_8_QUESTION_ANSWER:
                return None
            return LLMOutput(
                intent=None, checkin_date=None, checkout_date=None, adult_count=None, child_count=None,
                infant_count=None, pet_count=None, has_pet=None, last_message_text=None,
                is_booking_intent=None, needs_clarification=False, clarification_reason=None,
                room_count=room_count, answer=answer,
            )

    return _Provider()


def test_yes_to_the_room_suggestion_quotes_the_suggested_rooms():
    # 14人 -> 「3」 -> "建議開 4 房,需要為您改成 4 房報價嗎?" -> 「好」 was asked again forever.
    # The LLM (TYPE_8) reads the yes now; no word list (Spencer 2026-12-03).
    assert "開 4 間房" in _reply(["1/12-14 約14人可以訂房嗎？", "3", "好"], _llm_answering("yes"))
    # the suggested number itself needs no LLM
    for answer in ("4", "4間", "開4房"):
        assert "開 4 間房" in _reply(["1/12-14 約14人可以訂房嗎？", "3", answer]), answer


def test_without_an_llm_a_bare_yes_is_asked_again_then_handed_over():
    # Spencer 2026-12-03: no backup word list; the repeat-question net catches it.
    from app.domain.reply_text import MANUAL_REVIEW_MESSAGE

    assert "建議開 4 房" in _reply(["1/12-14 約14人可以訂房嗎？", "3", "好"])
    assert _reply(["1/12-14 約14人可以訂房嗎？", "3", "好", "好"]) == MANUAL_REVIEW_MESSAGE


def test_a_longer_reply_is_not_taken_as_yes():
    assert "開 4 間房" not in _reply(["1/12-14 約14人可以訂房嗎？", "3", "好像有點貴"], _llm_answering("unrelated"))


def test_room_sizes_typed_into_the_count():
    assert parse_room_count("如果開4/42間呢") == 2
    assert "開 2 間房" in _reply(["1/12-14 7人", "如果開4/42間呢"])


def test_room_size_list_is_not_a_date():
    assert parse_stay_dates("如果開4/4兩間呢").checkin_date is None
    assert "開 2 間房" in _reply(["1/12-14 7人", "如果開4/4兩間呢"])
    # a real date with a room count stays a date
    assert parse_stay_dates("8/10兩間房", reference_year=2026).checkin_date == "2026-08-10"
    assert parse_stay_dates("有開4/4嗎", reference_year=2026).checkin_date == "2026-04-04"
    # no 開 before it: a date plus a room count (Codex review of 810d96f)
    for text in ("想訂4/4兩間房", "4/4兩間房可以訂嗎"):
        assert parse_stay_dates(text, reference_year=2026).checkin_date == "2026-04-04", text


def test_one_explicit_room_count_is_not_left_to_the_llm():
    class _SaysFour:
        calls = 0

        def parse(self, **_):
            _SaysFour.calls += 1
            from app.domain.llm_provider import LLMOutput

            return LLMOutput(
                intent=None, checkin_date=None, checkout_date=None, adult_count=None, child_count=None,
                infant_count=None, pet_count=None, has_pet=None, last_message_text=None,
                is_booking_intent=None, needs_clarification=False, clarification_reason=None, room_count=4,
            )

    assert "開 2 間房" in _reply(["1/12-14 7人", "如果開4/42間呢"], _SaysFour())


def test_short_form_declines():
    assert parse_inquiry_intent("我們這次沒要訂房謝謝").is_inquiry is False


def test_declining_the_room_suggestion_goes_to_the_owner_and_pauses():
    # second live round: "不要" to "改成 4 房報價嗎?" went silent (off-topic gate)
    from app.domain.reply_text import MANUAL_REVIEW_MESSAGE

    for answer, llm in (("不要", _llm_answering("no")), ("就3間", _llm_answering("value", 3)), ("3", None)):
        *history, last = ["1/12-15 15人", "3", answer]
        case = {
            "case_id": "t-decline", "pseudonymous_user_id": "guest_t_decline", "session_gap_hours": 0.01,
            "history": [{"role": "user", "content": t} for t in history], "input": last,
            "production_reference": {"system_state_at_time": "on"},
            "gold": {"expected_action": "", "expected_fields": {}},
        }
        composed = run_case(case, llm).final_composed
        assert composed.text == MANUAL_REVIEW_MESSAGE, answer
        assert "不接受系統建議的 4 間" in composed.owner_push_text
        assert composed.pause_customer is not None
    assert _reply(["1/12-15 15人", "3", "不要", "請問還在嗎"], _llm_answering("no")) == ""  # paused: no reply


def test_the_first_room_answer_is_never_taken_as_insisting():
    # "3" right after "幾間房?" is an answer, not a decline of a suggestion
    assert "建議開 4 房" in _reply(["1/12-15 15人", "3"])


def test_about_is_not_adults_and_spaced_room_sizes_are_not_dates():
    from app.domain.guest_count_parser import parse_guest_counts

    result = parse_guest_counts("1/12-15 大約14人可以訂嗎")
    assert (result.adult_count, result.unresolved_reason) == (None, "approximate")
    assert parse_stay_dates("開4/4 2間呢", reference_year=2026).checkin_date is None
    assert parse_stay_dates("4/4 2間", reference_year=2026).checkin_date == "2026-04-04"  # no 開: a date


def test_only_a_read_answer_to_the_suggestion_skips_the_off_topic_gate():
    # Codex review of 2e69b9f: "不要" after "請補充日期、人數" may be calling it off.
    from app.domain.inquiry_decision import InquiryDecision
    from app.domain.question_answers import SUGGESTION_REPLY
    from app.services.pipeline_turn import looks_off_topic_against_open_state

    decision = InquiryDecision(
        action_type="do_nothing",
        log_payload={"action_taken": "non_inquiry_uncategorized", "raw_text": "不要", "inquiry_intent": "unknown"},
    )
    assert looks_off_topic_against_open_state(decision, {"id": 1, "last_question_key": "missing:checkin_date"})
    assert looks_off_topic_against_open_state(decision, {"id": 1, "last_question_key": "room_suggestion:4"})
    assert not looks_off_topic_against_open_state(
        decision, {"id": 1, "last_question_key": "room_suggestion:4", SUGGESTION_REPLY: "decline"}
    )


def _llm_saying_rooms(room_count):
    from app.domain.llm_provider import LLMOutput

    class _Provider:
        calls = 0

        def parse(self, **_):
            _Provider.calls += 1
            return LLMOutput(
                intent=None, checkin_date=None, checkout_date=None, adult_count=None, child_count=None,
                infant_count=None, pet_count=None, has_pet=None, last_message_text=None,
                is_booking_intent=None, needs_clarification=False, clarification_reason=None,
                room_count=room_count, answer="value" if room_count is not None else "unclear",
            )

    return _Provider()


def _final(turns, llm=None):
    *history, last = turns
    case = {
        "case_id": "t-stray", "pseudonymous_user_id": "guest_t_stray", "session_gap_hours": 0.01,
        "history": [{"role": "user", "content": t} for t in history], "input": last,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case, llm).final_composed


def test_a_date_in_the_room_answer_goes_to_the_llm_and_keeps_the_booking_dates():
    # third live round: "4/4 2間可以嗎" (no 開) after "幾間房?" became 4 April
    llm = _llm_saying_rooms(2)
    composed = _final(["1/12-14 7人", "4/4 2間可以嗎"], llm)
    assert "開 2 間房" in composed.text
    assert "01/12" in composed.text or "1/12" in composed.text
    assert type(llm).calls >= 1  # the one "2間" did not skip the LLM


def test_a_date_in_the_room_answer_the_llm_cannot_read_goes_to_a_person():
    from app.domain.reply_text import MANUAL_REVIEW_MESSAGE

    for llm in (None, _llm_saying_rooms(None)):
        composed = _final(["1/12-14 7人", "4/4 2間可以嗎"], llm)
        assert composed.text == MANUAL_REVIEW_MESSAGE
        assert "日期還是房型" in composed.owner_push_text
        assert composed.pause_customer is not None


def test_a_new_full_range_while_asking_rooms_is_still_a_date_change():
    composed = _final(["1/12-14 7人", "改1/20-22"])
    assert "日期還是房型" not in (composed.owner_push_text or "")


def test_an_llm_room_count_that_contradicts_the_written_one_goes_to_a_person():
    # Codex review of 4a6fc57: "4/4 2間" answered as 4 rooms must not be quoted
    from app.domain.reply_text import MANUAL_REVIEW_MESSAGE

    composed = _final(["1/12-14 7人", "4/4 2間可以嗎"], _llm_saying_rooms(4))
    assert composed.text == MANUAL_REVIEW_MESSAGE
    assert composed.pause_customer is not None
