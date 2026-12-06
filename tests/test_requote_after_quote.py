"""A follow-up right after a quote continues the quoted conversation
(docs/design_requote_after_quote_2026-12.md, Spencer 2026-12-07).

Before: a quote closed the conversation, so "那兩間呢" found nothing open --
owner push only, no reply -- and "所以有房間對嗎" opened a blank conversation
that asked for the dates and headcount all over again (eval v2 1372/1373/1678).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from eval import fixtures
from eval.replay import run_case

from app.domain.reply_text import MANUAL_REVIEW_MESSAGE, QUOTE_GREETING
from app.repositories.conversation_state_repository import ConversationStateRepository
from app.repositories.sqlite import init_db
from app.services.conversation_state_service import ConversationStateService
from app.schemas import InboundMessage
from app.domain.inquiry_decision import InquiryDecision

_QUOTE_TURNS = ["8/12-8/13 6大人 多少錢", "3間"]


def _run(*later: str, minutes_after_quote: int = 10):
    turns = _QUOTE_TURNS + list(later)
    start = datetime(2026, 7, 1, 2, 0, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=10 * i) for i in range(len(_QUOTE_TURNS))]
    times += [times[-1] + timedelta(minutes=minutes_after_quote * (i + 1)) for i in range(len(later))]
    case = {
        "case_id": "t-requote", "pseudonymous_user_id": "guest_t_requote", "replay_mode": "on",
        "history": [{"role": "user", "content": t, "created_at": ts.isoformat()} for t, ts in zip(turns, times)][:-1],
        "input": turns[-1], "input_created_at": times[-1].isoformat(),
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case)


def test_the_setup_quotes():
    assert _run().final_composed.text.startswith(QUOTE_GREETING)


def test_a_new_room_count_after_the_quote_is_quoted_again():
    result = _run("那兩間呢")
    assert result.final_composed.text.startswith(QUOTE_GREETING)
    assert result.final_state["room_count"] == 2
    assert result.final_state["adult_count"] == 6  # carried over from the quote
    assert result.final_state["checkin_date"] == "2026-08-12"


def test_new_dates_after_the_quote_keep_the_party():
    result = _run("那 8/19-8/20 呢")
    assert result.final_composed.text.startswith(QUOTE_GREETING)
    assert result.final_state["checkin_date"] == "2026-08-19"
    assert result.final_state["adult_count"] == 6
    assert result.final_state["room_count"] == 3


def test_several_room_figures_are_not_summed_or_guessed():
    # Rules alone read "4人2間 2人2間" as 2 rooms (the 2026-09-30 incident shape).
    # With no LLM verdict the room count is asked again, never quoted as 2.
    result = _run("4人1間 2人1間")
    assert not (result.final_composed.text or "").startswith(QUOTE_GREETING)
    assert "幾間房" in result.final_composed.text
    assert result.final_state["adult_count"] == 6  # the bare "4人" is a room type


def test_a_booking_question_with_nothing_new_goes_to_the_owner():
    result = _run("所以有房間對嗎")
    assert result.final_composed.text == MANUAL_REVIEW_MESSAGE
    assert result.final_composed.pause_customer is not None
    assert result.final_state["adult_count"] == 6  # the quoted booking stays in view


def test_thanks_after_the_quote_stays_an_owner_push():
    result = _run("謝謝")
    assert result.final_composed.text is None


def test_too_long_after_the_quote_starts_over():
    result = _run("那兩間呢", minutes_after_quote=60 * 7)
    assert not (result.final_composed.text or "").startswith(QUOTE_GREETING)


# ---- which closed conversations may be continued ----------------------------

@pytest.fixture
def repo(tmp_path):
    db = tmp_path / "t.db"
    init_db(db)
    assert fixtures.seed_tenant(db) == 1
    return ConversationStateRepository(db)


_NOW = datetime(2026, 7, 1, 2, 0, tzinfo=timezone.utc)


def _closed(repo, completed_by: str | None) -> int:
    state_id = repo.create(
        tenant_id=1, platform="line", platform_user_id="U1",
        checkin_date="2026-08-12", checkout_date="2026-08-13", adult_count=6, room_count=3,
    )
    repo.mark_completed(tenant_id=1, state_id=state_id, completed_by=completed_by, completed_at=_NOW.isoformat())
    return state_id


def _record(repo, text: str):
    service = ConversationStateService(repo, now_provider=lambda: _NOW + timedelta(minutes=5))
    message = InboundMessage(
        tenant_id=1, tenant_slug="t", tenant_timezone="Asia/Taipei", platform="line",
        platform_user_id="U1", customer_display_name=None, text=text, timestamp=_NOW,
    )
    decision = InquiryDecision(
        action_type="push_to_owner_only", owner_push_text="push",
        log_payload={"inquiry_intent": "unknown", "parsed_room_count": 2, "raw_text": text},
    )
    return service.record(message=message, decision=decision)


@pytest.mark.parametrize("completed_by", ["quote", "full_house"])
def test_a_quote_or_full_house_can_be_continued(repo, completed_by):
    _closed(repo, completed_by)
    state = _record(repo, "那兩間呢")
    assert state is not None and state["adult_count"] == 6 and state["room_count"] == 2


@pytest.mark.parametrize("completed_by", ["hand_over", None])
def test_a_handover_or_a_row_from_before_this_change_is_not_continued(repo, completed_by):
    _closed(repo, completed_by)
    assert _record(repo, "那兩間呢") is None
