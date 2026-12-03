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


def test_yes_to_the_room_suggestion_quotes_the_suggested_rooms():
    # 14人 -> 「3」 -> "建議開 4 房,需要為您改成 4 房報價嗎?" -> 「好」 was asked again forever
    for answer in ("好", "可以", "ok", "4", "好 謝謝"):
        assert "開 4 間房" in _reply(["1/12-14 約14人可以訂房嗎？", "3", answer]), answer


def test_a_longer_reply_is_not_taken_as_yes():
    assert "開 4 間房" not in _reply(["1/12-14 約14人可以訂房嗎？", "3", "好像有點貴"])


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
