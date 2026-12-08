"""A pet mentioned mid-booking, without a count, asks how many instead of only
answering the pets FAQ (docs/design_pet_mention_mid_booking_2026-12.md,
Spencer 2026-12-08). Before: "會帶狗" after a quote got the pets answer only,
and the quote never gained the pet fee."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from eval.replay import run_case

from app.domain.reply_text import PETS_ASK_COUNT_LINE, QUOTE_GREETING


def _run(*turns: str):
    start = datetime(2026, 7, 1, 2, 0, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=5 * i) for i in range(len(turns))]
    case = {
        "case_id": "t-pet-mid", "pseudonymous_user_id": "guest_t_pet_mid", "replay_mode": "on",
        "history": [{"role": "user", "content": t, "created_at": ts.isoformat()} for t, ts in zip(turns, times)][:-1],
        "input": turns[-1], "input_created_at": times[-1].isoformat(),
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case)


def test_a_pet_after_the_quote_asks_how_many():
    composed = _run("12/20-12/21 4大人 開2間", "會帶狗").final_composed
    assert composed.text.startswith("您好,我們可以接受寵物入住")
    assert composed.text.endswith(PETS_ASK_COUNT_LINE)
    assert composed.question_key == "missing:pet_count"


def test_a_pet_next_to_another_faq_topic_still_asks_how_many():
    # Codex review of 895d999: breakfast is matched before pets.
    composed = _run("12/20-12/21 4大人 開2間", "會帶狗,也想問有早餐嗎").final_composed
    assert composed.text.endswith(PETS_ASK_COUNT_LINE)


def test_the_count_then_quotes_with_the_pet_fee():
    result = _run("12/20-12/21 4大人 開2間", "會帶狗", "1隻")
    assert result.final_composed.text.startswith(QUOTE_GREETING)
    assert "寵物清潔費:NT$500" in result.final_composed.text
    assert result.final_state["pet_count"] == 1


def test_a_pet_before_the_quote_also_asks_how_many():
    composed = _run("12/20-12/21 4大人", "有帶毛孩").final_composed
    assert composed.text.endswith(PETS_ASK_COUNT_LINE)


def test_a_pets_question_with_no_booking_is_only_answered():
    composed = _run("可以帶寵物嗎").final_composed
    assert composed.text.startswith("您好,我們可以接受寵物入住")
    assert PETS_ASK_COUNT_LINE not in composed.text


def test_a_known_pet_count_is_not_asked_again():
    composed = _run("12/20-12/21 4大人 開2間 帶2隻狗", "狗可以進房間嗎").final_composed
    assert PETS_ASK_COUNT_LINE not in (composed.text or "")
