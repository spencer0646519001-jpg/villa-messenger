"""Several room figures in one message are never read as the first one or
summed: the LLM reads the room count (bounded 1..total_rooms), or the customer
is asked. Before, this held only for a room-count answer and right after a
quote; a first message ("兩人房兩間+4人房兩間", eval v2) took the first "兩間"
and could quote 2 rooms. Example messages are made up."""

from __future__ import annotations

from eval.replay import run_case

from app.domain.llm_provider import LLMOutput
from app.domain.reply_text import QUOTE_GREETING


class RoomAnswerProvider:
    """Answers only the room-count question, with a fixed count."""

    def __init__(self, rooms: int | None) -> None:
        self.rooms = rooms
        self.room_calls = 0

    def parse(self, *, raw_text, reference_year, trigger, tenant_id):
        if "房" not in raw_text or "已知" not in raw_text:
            return None
        self.room_calls += 1
        if self.rooms is None:
            return None
        return LLMOutput(
            intent=None, checkin_date=None, checkout_date=None, adult_count=None, child_count=None,
            infant_count=None, pet_count=None, has_pet=None, last_message_text=None,
            is_booking_intent=None, needs_clarification=False, clarification_reason=None,
            answer="value", room_count=self.rooms,
        )


def _run(text: str, provider, history: tuple[str, ...] = ()):
    case = {
        "case_id": "t-rooms", "pseudonymous_user_id": "guest_t_rooms", "session_gap_hours": 0.1,
        "history": [{"role": "user", "content": h} for h in history], "input": text,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case, llm_provider=provider)


_FIRST = "12/20-12/21 10大人 兩人房兩間+四人房兩間 多少錢"


def test_the_llm_reads_the_room_count_of_a_first_message():
    result = _run(_FIRST, RoomAnswerProvider(4))
    assert result.final_state["room_count"] == 4
    assert result.final_composed.text.startswith(QUOTE_GREETING)


def test_without_an_llm_answer_the_room_count_is_asked_not_guessed():
    result = _run(_FIRST, RoomAnswerProvider(None))
    assert result.final_state["room_count"] is None
    assert not result.final_composed.text.startswith(QUOTE_GREETING)
    assert "幾間房" in result.final_composed.text


def test_the_rules_alone_never_quote_the_first_figure():
    result = _run(_FIRST, None)
    assert result.final_state["room_count"] is None


def test_one_room_figure_stays_with_the_rules():
    provider = RoomAnswerProvider(4)
    result = _run("12/20-12/21 10大人 開3間 多少錢", provider)
    assert result.final_state["room_count"] == 3
    assert provider.room_calls == 0


def test_several_figures_later_in_an_open_conversation():
    result = _run("兩人房兩間+四人房兩間", RoomAnswerProvider(4), history=("12/20-12/21 10大人 多少錢",))
    assert result.final_state["room_count"] == 4


def test_a_room_type_is_not_the_party():
    # Codex review of 1e305f8: "兩人房" was stored as 2 adults
    result = _run("兩人房兩間+四人房兩間 多少錢", RoomAnswerProvider(4))
    assert result.final_state["adult_count"] is None
    assert result.final_state["room_count"] == 4


def test_new_dates_with_several_figures_are_read_too():
    # Codex review of 1e305f8: a fresh date range replaced the state before
    # the room figures were looked at, and 2 rooms were quoted
    result = _run("12/25-12/26 8大人 兩人房兩間+四人房兩間 多少錢", RoomAnswerProvider(4),
                  history=("12/20-12/21 10大人 開3間 先問問",))
    assert result.final_state["checkin_date"] == "2026-12-25"
    assert result.final_state["room_count"] == 4


def test_new_dates_while_the_room_count_is_being_asked():
    # Codex review of ec8f503: waiting for a room count skipped the check, and
    # the fresh dates then replaced the state with the first "兩間"
    result = _run("12/25-12/26 8大人 兩人房兩間+四人房兩間", RoomAnswerProvider(4),
                  history=("12/20-12/21 10大人 多少錢",))
    assert result.final_state["checkin_date"] == "2026-12-25"
    assert result.final_state["room_count"] == 4
