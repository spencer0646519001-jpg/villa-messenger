"""Two candidate stays in one message: quote them back and ask the customer to
pick one -- plus, when the head count was rough, ask for the exact number
(eval failure_557/558; wording approved by Spencer 2026-12-03)."""

from app.domain.date_parser import candidate_stay_texts
from app.domain.guest_count_parser import vague_guest_count_text
from app.domain.reply_templates import render_date_range_choice_message

_FORM = (
    "聯絡人：王小明\n聯絡電話：[PHONE]\n入住日期：8/24-8/26、8/25-8/27\n入住人數：{guests}\n"
    "是否有寵物(僅限小型寵物，每隻酌收NT500)：否\n是否烤肉(酌收清潔費NT1,000)：否\n幾台車：5"
)


def _reply(text: str) -> str:
    from eval.replay import run_case

    case = {
        "case_id": "t-choice", "pseudonymous_user_id": "guest_t_choice", "session_gap_hours": 1,
        "history": [], "input": text, "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case).final_composed.text


def test_the_reply_quotes_both_stays_and_asks_for_a_firm_head_count():
    assert _reply(_FORM.format(guests="20左右")) == (
        "您好,看到您填了兩組日期(8/24-8/26、8/25-8/27),請問最後想選哪一組呢?\n"
        "另外人數目前寫「20左右」,方便提供確切人數嗎?(幾大幾小)\n"
        "確認後,系統可以幫您試算初步報價。"
    )


def test_a_firm_head_count_is_not_asked_again():
    reply = _reply(_FORM.format(guests="8人"))
    assert "請問最後想選哪一組呢" in reply
    assert "確切人數" not in reply


def test_extractors_and_renderer():
    assert candidate_stay_texts("8/24-8/26、8/25-8/27") == ["8/24-8/26", "8/25-8/27"]
    assert candidate_stay_texts("8/10-8/12") == []
    assert vague_guest_count_text("入住人數：20人左右") == "20人左右"
    assert render_date_range_choice_message(ranges=["8/1-8/2", "8/3-8/4", "8/5-8/6"], vague_guests=None).startswith(
        "您好,看到您填了三組日期(8/1-8/2、8/3-8/4、8/5-8/6)"
    )


def test_new_candidate_stays_win_over_dates_already_in_the_state():
    # Codex review of 79fdbd4: with 8/10-8/12 and 8 people stored, the reply
    # quoted the OLD dates and ignored the two new candidates.
    from eval.replay import run_case

    case = {
        "case_id": "t-choice-state", "pseudonymous_user_id": "guest_t_choice_state", "session_gap_hours": 1,
        "history": [{"role": "user", "content": "8/10入住 8/12退房 8人 開2間 多少錢"}],
        "input": _FORM.format(guests="8人"), "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    assert "請問最後想選哪一組呢" in run_case(case).final_composed.text


def test_the_specific_reply_wins_over_an_llm_asking_for_dates_in_general():
    # Live Gemini answered needs_clarification=date_range_too_broad on this form
    # and the generic "which days?" replaced the quoted candidates.
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent))
    from test_llm_no_guess import _out

    from eval.replay import run_case

    class _AsksForDates:
        def parse(self, **_):
            return _out(needs_clarification=True, clarification_reason="date_range_too_broad")

    case = {
        "case_id": "t-choice-llm", "pseudonymous_user_id": "guest_t_choice_llm", "session_gap_hours": 1,
        "history": [], "input": _FORM.format(guests="20左右"),
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    text = run_case(case, _AsksForDates()).final_composed.text
    assert "請問最後想選哪一組呢" in text and "確切人數" in text
