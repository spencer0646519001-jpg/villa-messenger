"""Same question, third time, nothing readable in between -> the owner takes
over and the bot pauses itself for that customer
(docs/design_repeat_question_handoff_2026-12.md)."""

from eval.replay import run_case

from app.domain.reply_text import MANUAL_REVIEW_MESSAGE, OWNER_PUSH_STUCK_HEADER


def _run(turns: list[str]):
    *history, last = turns
    case = {
        "case_id": "t-stuck", "pseudonymous_user_id": "guest_t_stuck", "session_gap_hours": 0.01,
        "history": [{"role": "user", "content": t} for t in history], "input": last,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case)


_STUCK = ["1/12-14 約14人可以訂房嗎？", "3"]  # -> "建議開 4 房,需要為您改成 4 房報價嗎?"


def test_two_unreadable_answers_hand_over_on_the_third_ask():
    asked_again = _run(_STUCK + ["哈哈"])
    assert "建議開 4 房" in asked_again.final_composed.text  # 2nd ask: still the bot

    handed_over = _run(_STUCK + ["哈哈", "哈哈"])
    composed = handed_over.final_composed
    assert composed.text == MANUAL_REVIEW_MESSAGE
    assert composed.owner_push_text.startswith(OWNER_PUSH_STUCK_HEADER)
    assert "要不要改成 4 房報價" in composed.owner_push_text
    assert "自動恢復" in composed.owner_push_text
    assert composed.completed_state_id is not None


def test_the_bot_stays_quiet_for_that_customer_after_handing_over():
    after = _run(_STUCK + ["哈哈", "哈哈", "請問還在嗎"])
    assert after.final_decision.log_payload.get("system_state_at_time") == "paused_by_owner"
    assert after.final_composed.text is None


def test_a_readable_answer_starts_the_count_over():
    # the customer keeps giving details, just not the room count: no handover
    result = _run(["1/12-14 7人", "有帶狗", "2隻", "要烤肉"])
    assert result.final_composed.text != MANUAL_REVIEW_MESSAGE


def test_a_faq_in_between_does_not_reset_the_count():
    # ask -> 哈哈 (2nd ask) -> FAQ (no question) -> 哈哈 (3rd ask) => handover
    result = _run(_STUCK + ["哈哈", "有早餐嗎", "哈哈"])
    assert result.final_composed.text == MANUAL_REVIEW_MESSAGE


def test_a_failed_pause_still_hands_over_and_says_so():
    from datetime import datetime, timezone

    from app.domain.inquiry_decision import InquiryDecision
    from app.schemas import InboundMessage
    from app.services.conversation_reply_composer import ComposedReply
    from app.services.pipeline_turn import track_repeated_question

    class _Broken:
        def pause_until_window_end(self, **_):
            raise RuntimeError("db locked")

    message = InboundMessage(
        tenant_id=1, tenant_slug="t", tenant_timezone="Asia/Taipei", platform="line",
        platform_user_id="U1", customer_display_name="王小明", text="哈哈",
        timestamp=datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    decision = InquiryDecision(action_type="do_nothing", log_payload={"action_taken": "non_inquiry_uncategorized"})
    state = {"id": 7, "last_question_key": "room_count", "last_question_repeats": 2}
    composed = track_repeated_question(
        ComposedReply(text="q", question_key="room_count"), state, message, decision, _Broken()
    )
    assert composed.text == MANUAL_REVIEW_MESSAGE
    assert "暫停自動回覆失敗" in composed.owner_push_text


def test_the_pause_waits_until_the_reply_went_out():
    # Codex review of fe29aba: pausing before the send meant a failed send,
    # retried by LINE, met its own pause and the customer never heard back.
    from datetime import datetime, timezone

    from app.domain.inquiry_decision import InquiryDecision
    from app.schemas import InboundMessage
    from app.services.conversation_reply_composer import ComposedReply
    from app.services.pipeline_turn import pause_if_handed_over, track_repeated_question

    class _Recorder:
        paused = []

        def next_pause_end(self, **_):
            return datetime(2026, 12, 4, 8, 0)

        def pause_until_window_end(self, **kwargs):
            _Recorder.paused.append(kwargs)

    message = InboundMessage(
        tenant_id=1, tenant_slug="t", tenant_timezone="Asia/Taipei", platform="line",
        platform_user_id="U1", customer_display_name="王小明", text="哈哈",
        timestamp=datetime(2026, 12, 3, tzinfo=timezone.utc),
    )
    decision = InquiryDecision(action_type="do_nothing", log_payload={"action_taken": "non_inquiry_uncategorized"})
    state = {"id": 7, "last_question_key": "room_count", "last_question_repeats": 2}
    composed = track_repeated_question(
        ComposedReply(text="q", question_key="room_count"), state, message, decision, _Recorder()
    )
    assert _Recorder.paused == []  # composing the handover does not pause yet
    assert "08:00 自動恢復" in composed.owner_push_text

    pause_if_handed_over(_Recorder(), 1, composed)  # finalize_turn, after the send
    assert _Recorder.paused == [
        {"tenant_id": 1, "platform": "line", "platform_user_id": "U1", "tenant_timezone": "Asia/Taipei"}
    ]


def test_an_infant_count_alone_is_a_readable_answer():
    # Codex review of fe29aba: "還有 1 個嬰兒" counted as "gave nothing".
    from app.services.pipeline_turn import _ANSWER_LOG_KEYS

    assert "parsed_infant_count" in _ANSWER_LOG_KEYS


def test_a_pause_that_fails_after_the_send_is_reported():
    # Codex review of 4d94be8: the owner push already said "paused".
    from app.services.conversation_reply_composer import ComposedReply
    from app.services.pipeline_turn import pause_if_handed_over

    class _Broken:
        def pause_until_window_end(self, **_):
            raise RuntimeError("db locked")

    handed = ComposedReply(text="x", pause_customer={"platform": "line", "platform_user_id": "U1", "tenant_timezone": "Asia/Taipei"})
    assert pause_if_handed_over(_Broken(), 1, handed) is False
    assert pause_if_handed_over(_Broken(), 1, ComposedReply(text="x")) is True  # nothing to pause
