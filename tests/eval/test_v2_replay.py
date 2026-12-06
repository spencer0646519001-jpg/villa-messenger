"""eval v2 replay rules: customer-only history, real send times, explicit
replay_mode (incl. the owner's manual hold), and holiday pricing through the
seeded, offline HolidayCalendarService."""

from app.domain.reply_text import MANUAL_REVIEW_MESSAGE
from app.services.conversation_reply_composer import ComposedReply
from eval import action_taxonomy, response_requirements
from eval.replay import run_case


def _case(text: str, *, sent_at: str | None = "2026-11-01T14:00:00+08:00", history=None,
          replay_mode: str | None = "on", state: str = "on", case_id: str = "t") -> dict:
    case = {
        "case_id": case_id,
        "pseudonymous_user_id": f"guest_{case_id}",
        "session_gap_hours": 6,
        "history": history or [],
        "input": text,
        "production_reference": {"system_state_at_time": state},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    if sent_at:
        case["input_created_at"] = sent_at
    if replay_mode:
        case["replay_mode"] = replay_mode
    return case


def _action(result) -> str:
    return action_taxonomy.classify_actual_action(
        result.final_decision, result.final_composed, result.final_state
    )


def test_assistant_history_entries_are_not_replayed_as_customer_text():
    history = [
        {"role": "user", "content": "你好", "created_at": "2026-11-01T13:00:00+08:00",
         "system_state_at_time": "on"},
        {"role": "assistant", "content": "12/5入住 12/6退房 8大人 開2間"},
    ]
    result = run_case(_case("謝謝", history=history, case_id="t-assistant"))

    assert len(result.turn_decisions) == 2
    assert (result.final_state or {}).get("checkin_date") is None


def test_real_send_time_resolves_a_bare_date_the_way_the_customer_meant_it():
    # Sent on 2026-06-01, "6/5" is four days later. The v1 fallback clock
    # (2026-07-01) would roll it into 2027.
    result = run_case(_case("6/5-6/6 8大人", sent_at="2026-06-01T14:00:00+08:00", case_id="t-time"))

    assert result.final_state["checkin_date"] == "2026-06-05"


def test_owner_hold_keeps_the_bot_quiet_for_that_customer():
    paused = run_case(_case("12/5-12/6 8大人 開2間 多少錢", replay_mode="as_recorded",
                            state="paused_by_owner", case_id="t-paused"))
    on = run_case(_case("12/5-12/6 8大人 開2間 多少錢", case_id="t-on"))

    assert paused.final_composed.text is None
    assert on.final_composed.text is not None


def test_2027_spring_festival_is_priced_from_the_seeded_calendar():
    # Sent in Nov 2026, "2/6" is Feb 2027 -- the spring festival.
    result = run_case(_case("2/6-2/7 8大人 開2間", case_id="t-2027"))

    assert result.final_state["checkin_date"] == "2027-02-06"
    assert _action(result) == "quoted"
    assert "25,000" in result.final_composed.text


def test_a_year_with_no_calendar_goes_to_staff_instead_of_weekday_pricing():
    # Sent in Nov 2027, "3/1" is in 2028: no seeded calendar, network offline.
    result = run_case(_case("3/1-3/2 8大人 開2間", sent_at="2027-11-01T14:00:00+08:00", case_id="t-2028"))

    assert result.final_state["checkin_date"] == "2028-03-01"
    assert _action(result) == "manual_handoff"


def test_manual_handoff_ack_needs_the_ack_text_and_an_owner_push():
    pushed = ComposedReply(text=MANUAL_REVIEW_MESSAGE, owner_push_text="有客人需要您確認")
    silent = ComposedReply(text=MANUAL_REVIEW_MESSAGE, owner_push_text=None)

    assert response_requirements.check_must_include("manual_handoff_ack", pushed) is True
    assert response_requirements.check_must_include("manual_handoff_ack", silent) is False
