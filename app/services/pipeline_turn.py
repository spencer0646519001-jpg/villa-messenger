"""What one customer message does to the conversation, minus LINE I/O.

The webhook route (app/api/line_webhook_routes.py) and the eval replay
(eval/replay.py) both run every message through here, so the eval scores the
same state/reply path production takes. It used to be a hand copy in the eval,
which silently fell behind when the LLM room-count resolver and the off-topic
gate were added to the route only.

The caller owns everything around it: building the services, persisting the
message, sending the reply, and only then calling finalize_turn (send-first).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timezone

from app.domain.inquiry_decision import InquiryDecision
from app.domain.llm_fallback import judge_room_count_answer, judge_state_continuation
from app.domain.llm_provider import LLMProvider
from app.domain.question_answers import SUGGESTION_REPLY, read_room_suggestion_reply, suggested_room_count_asked
from app.domain.log_payload_to_state_slots import log_payload_to_state_slots
from app.domain.reply_templates import (
    render_follow_up_after_quote_reason,
    render_manual_review_message,
    render_owner_push_stuck_question,
    render_owner_push_uncategorized,
    render_room_answer_unclear_reason,
)
from app.schemas import InboundMessage
from app.services.conversation_reply_composer import (
    ComposedReply,
    ConversationReplyComposer,
)
from app.services.conversation_state_service import (
    _SLOT_KEYS,
    FOLLOW_UP_NEEDS_OWNER,
    ROOM_ANSWER_UNCLEAR,
    ConversationStateService,
    RoomCountResolver,
)
from app.services.conversation_handoff_service import ConversationHandoffService
from app.services.inquiry_service import _QUOTE_RELEVANT_INTENTS
from app.services.tenant_config_loaders import make_tenant_room_policy_loader

logger = logging.getLogger(__name__)

# Asked twice without an answer the bot could read: the third ask goes to the
# owner instead (docs/design_repeat_question_handoff_2026-12.md).
_MAX_SAME_QUESTION = 2


@dataclass(frozen=True)
class TurnOutcome:
    state: dict | None
    composed: ComposedReply


def compose_turn(
    *,
    state_service: ConversationStateService,
    composer: ConversationReplyComposer,
    llm_provider: LLMProvider | None,
    message: InboundMessage,
    decision: InquiryDecision,
    handoff_service: ConversationHandoffService | None = None,
) -> TurnOutcome:
    """STAGE B, then STAGE C unless the off-topic gate replaces it (+ repeat-question handover)."""
    state = with_suggestion_reply(record_state(state_service, message, decision), message, llm_provider)
    composed = _first_reply(state, composer, llm_provider, message, decision, handoff_service)
    composed = track_repeated_question(composed, state, message, decision, handoff_service)
    return TurnOutcome(state=state, composed=composed)


def _first_reply(
    state: dict | None,
    composer: ConversationReplyComposer,
    llm_provider: LLMProvider | None,
    message: InboundMessage,
    decision: InquiryDecision,
    handoff_service: ConversationHandoffService | None,
) -> ComposedReply:
    """Handovers first (the triage's, then an unreadable room answer), then the
    off-topic gate, then the normal composed reply."""
    return (
        _hand_over_if_decided(decision, state, message, handoff_service)
        or _hand_over_if_room_answer_unclear(state, message, handoff_service)
        or _hand_over_if_follow_up_needs_owner(state, message, handoff_service)
        or maybe_override_for_off_topic(llm_provider=llm_provider, message=message, decision=decision, state=state)
        or compose_reply(composer, message, decision, state)
    )


def with_suggestion_reply(state: dict | None, message: InboundMessage, llm_provider: LLMProvider | None) -> dict | None:
    """The last reply asked "需要為您改成 M 房報價嗎?": read the customer's
    answer (TYPE_8) once, before the off-topic gate and the composer use it."""
    suggested = suggested_room_count_asked(state)
    if suggested is None or state.get("room_count") is None:
        return state
    try:
        reply = read_room_suggestion_reply(
            raw_text=message.text,
            guest_count=(state.get("adult_count") or 0) + (state.get("child_count") or 0),
            room_count=state["room_count"],
            suggested=suggested,
            provider=llm_provider,
            tenant_id=message.tenant_id,
            reference_year=(message.timestamp or datetime.now(timezone.utc)).year,
        )
    except Exception:  # noqa: BLE001 -- reading an answer must NEVER break receiving
        logger.warning("Reading the reply to the room suggestion failed", exc_info=True)
        return state
    return {**state, SUGGESTION_REPLY: reply}


def _hand_over_if_decided(
    decision: InquiryDecision,
    state: dict | None,
    message: InboundMessage,
    handoff_service: ConversationHandoffService | None,
) -> ComposedReply | None:
    """The triage said staff must take this message (InquiryService; docs/
    design_manual_handoff_2026-12.md): the same handover as a stuck question."""
    if decision.hand_over_reason is None:
        return None
    return _hand_over(state, message, handoff_service, reason=decision.hand_over_reason)


def _hand_over_if_room_answer_unclear(
    state: dict | None, message: InboundMessage, handoff_service: ConversationHandoffService | None
) -> ComposedReply | None:
    """Neither the rules nor the LLM could tell a date from a room layout in
    the room-count answer ("4/4 2間"): a person reads it (Spencer 2026-12-03)."""
    if state is None or not state.get(ROOM_ANSWER_UNCLEAR):
        return None
    return _hand_over(state, message, handoff_service, reason=render_room_answer_unclear_reason())


def _hand_over_if_follow_up_needs_owner(
    state: dict | None, message: InboundMessage, handoff_service: ConversationHandoffService | None
) -> ComposedReply | None:
    """Right after a quote the customer asks about the booking but adds nothing
    ("所以有房間對嗎"): only the owner can answer (docs/design_requote_after_quote_2026-12.md)."""
    if state is None or not state.get(FOLLOW_UP_NEEDS_OWNER):
        return None
    return _hand_over(None, message, handoff_service, reason=render_follow_up_after_quote_reason())


# Slots a message can contribute. A message that gives none of them -- "好",
# "嗯嗯" -- is what "could not read the answer" means; one that gives any
# (resending the form, restating the dates) is the customer engaging, just
# not with the question asked, and starts the count over (eval failure_326/
# 404/557/558 resend or add details between asks).
_ANSWER_LOG_KEYS = (
    "parsed_checkin", "parsed_checkout", "parsed_adult_count", "parsed_child_count",
    "parsed_infant_count", "parsed_room_count", "parsed_pet_count", "parsed_has_pet", "parsed_wants_bbq",
    "parsed_date_unresolved_reason",
)


def track_repeated_question(
    composed: ComposedReply,
    state: dict | None,
    message: InboundMessage,
    decision: InquiryDecision,
    handoff_service: ConversationHandoffService | None,
) -> ComposedReply:
    """Count this reply's question against the last one asked in the same
    conversation. Replies that ask nothing (FAQ, quotes, ...) leave the count
    alone; a different question, or a message that gave the bot anything it
    could read, starts over at 1."""
    if composed.hand_over_reason is not None and state is not None:
        return _hand_over(state, message, handoff_service, reason=composed.hand_over_reason)
    key = composed.question_key
    if key is None or state is None or state.get("id") is None:
        return composed
    gave_nothing = all(decision.log_payload.get(k) is None for k in _ANSWER_LOG_KEYS)
    same = state.get("last_question_key") == key and gave_nothing
    repeats = (state.get("last_question_repeats") or 0) if same else 0
    if repeats < _MAX_SAME_QUESTION:
        return composed.model_copy(update={"question_state_id": state["id"], "question_repeats": repeats + 1})
    return _hand_over(state, message, handoff_service, question_key=key)


def _hand_over(
    state: dict | None,
    message: InboundMessage,
    handoff_service: ConversationHandoffService | None,
    *,
    question_key: str | None = None,
    reason: str | None = None,
) -> ComposedReply:
    """The owner takes this conversation: the customer is told staff will
    follow up, the owner gets why, and finalize_turn pauses the bot for this
    customer after the reply went out (Spencer's choice B)."""
    return ComposedReply(
        text=render_manual_review_message(),
        owner_push_text=render_owner_push_stuck_question(
            question_key=question_key,
            original_text=message.text,
            display_name=message.customer_display_name,
            resumes_at=_pause_end(message, handoff_service),
            reason=reason,
        ),
        completed_state_id=state["id"] if state else None,
        pause_customer={
            "platform": message.platform,
            "platform_user_id": message.platform_user_id,
            "tenant_timezone": message.tenant_timezone,
        },
    )


def _pause_end(message: InboundMessage, handoff_service: ConversationHandoffService | None) -> str | None:
    """Local time ("08:00") the pause set in finalize_turn will lift, for the
    owner push; None if it can't be worked out (the push then says so)."""
    if handoff_service is None:
        return None
    try:
        until = handoff_service.next_pause_end(tenant_id=message.tenant_id, tenant_timezone=message.tenant_timezone)
    except Exception:  # noqa: BLE001 -- the handover must still go out
        logger.warning("Working out the pause end for a stuck conversation failed", exc_info=True)
        return None
    return until.strftime("%H:%M")


def pause_if_handed_over(
    handoff_service: ConversationHandoffService | None, tenant_id: int, composed: ComposedReply
) -> bool:
    """AFTER the handover reply went out: pause the bot for this customer
    (like the owner's /name), so it never answers over the owner. False when
    the pause failed (Codex review of 4d94be8: the owner push had already
    said "paused")."""
    if composed.pause_customer is None or handoff_service is None:
        return True
    try:
        handoff_service.pause_until_window_end(tenant_id=tenant_id, **composed.pause_customer)
    except Exception:  # noqa: BLE001 -- the reply is already out; report and move on
        logger.warning("Pausing a stuck conversation for the owner failed", exc_info=True)
        return False
    return True


def finalize_turn(
    state_service: ConversationStateService,
    tenant_id: int,
    composed: ComposedReply,
    handoff_service: ConversationHandoffService | None = None,
) -> bool:
    """Run only after the reply actually went out. Returns False when a
    handover's pause could not be written -- the owner was already told it
    was, so the caller must send the correction."""
    mark_if_complete(state_service, tenant_id, composed)
    clear_reconfirm_if_shown(state_service, tenant_id, composed)
    record_question_if_asked(state_service, tenant_id, composed)
    return pause_if_handed_over(handoff_service, tenant_id, composed)


def record_question_if_asked(
    state_service: ConversationStateService, tenant_id: int, composed: ComposedReply
) -> None:
    """Best-effort AFTER the reply is sent, like mark_if_complete: a retried
    delivery of the same message must not count the same ask twice."""
    if composed.question_state_id is None or composed.question_key is None:
        return
    try:
        state_service.record_question(
            tenant_id=tenant_id,
            state_id=composed.question_state_id,
            key=composed.question_key,
            repeats=composed.question_repeats,
        )
    except Exception:  # noqa: BLE001 -- bookkeeping must NEVER break the sent reply
        logger.warning("Recording the asked question failed", exc_info=True)


def build_room_count_resolver(
    database_path: str, llm_provider: LLMProvider | None
) -> RoomCountResolver | None:
    """LLM reading of a room-count answer the rules can't safely read. Bounded
    by the tenant's own total_rooms; anything else is None (rules decide)."""
    if llm_provider is None:
        return None
    room_policy_loader = make_tenant_room_policy_loader(database_path)

    def resolve(message: InboundMessage, state: dict, has_stray_date: bool = False) -> int | None:
        total_rooms = room_policy_loader(message.tenant_id).get("total_rooms")
        if isinstance(total_rooms, bool) or not isinstance(total_rooms, int):
            return None
        return judge_room_count_answer(
            state=state,
            raw_text=message.text,
            total_rooms=total_rooms,
            reference_year=(message.timestamp or datetime.now(timezone.utc)).year,
            tenant_id=message.tenant_id,
            provider=llm_provider,
            has_stray_date=has_stray_date,
        )

    return resolve


def record_state(
    state_service: ConversationStateService,
    message: InboundMessage,
    decision: InquiryDecision,
) -> dict | None:
    """Best-effort multi-turn state accumulation (STAGE B). Returns the merged
    in_progress state row (or None) so STAGE C can drive the reply from the
    ACCUMULATED slots. Fully isolated from receiving: any failure (DB error,
    unique-index race on the one-active constraint) is logged at WARNING and
    swallowed -- returning None falls back to the per-message reply -- so
    persistence/reply are untouched and the webhook still returns 200."""
    try:
        return state_service.record(message=message, decision=decision)
    except Exception:  # noqa: BLE001 -- state write must NEVER break receiving
        logger.warning("LINE conversation-state record failed", exc_info=True)
        return None


def compose_reply(
    composer: ConversationReplyComposer,
    message: InboundMessage,
    decision: InquiryDecision,
    state: dict | None,
) -> ComposedReply:
    """Best-effort STAGE C reply composition. Any failure (e.g. a malformed
    accumulated state) is logged and falls back to the per-message reply, so a
    compose/quote error NEVER breaks receiving or the 200."""
    try:
        return composer.compose(message=message, decision=decision, state=state)
    except Exception:  # noqa: BLE001 -- compose must NEVER break receiving
        logger.warning("LINE state-reply compose failed", exc_info=True)
        return ComposedReply(text=decision.customer_reply_text)


def looks_off_topic_against_open_state(decision: InquiryDecision, state: dict | None) -> bool:
    """Rule-based pre-filter for the STAGE C off-topic gate: True only when this
    message contributed nothing to an already-open booking state AND does not
    itself classify as quote-relevant. This is the narrow, ambiguous slice
    rules can't resolve -- everything else (a bare slot answer like "2房", or
    a message that's quote-relevant on its own) is left alone."""
    if state is None or decision.completes_conversation_state:
        return False
    if state.get(SUGGESTION_REPLY) is not None:
        # "好" / "不要" answered the room suggestion just asked (read by the
        # LLM in with_suggestion_reply); the composer handles it (live sandbox
        # 2026-12-03: "不要" went to the owner with no reply). An "unrelated"
        # or unread reply still goes through this gate -- a "不要" after "請補充
        # 日期" may be calling the booking off (Codex review of 2e69b9f).
        return False
    if decision.log_payload.get("inquiry_intent") in _QUOTE_RELEVANT_INTENTS:
        return False
    slots = log_payload_to_state_slots(decision.log_payload)
    return not any(slots.get(key) is not None for key in _SLOT_KEYS)


def maybe_override_for_off_topic(
    *,
    llm_provider: LLMProvider | None,
    message: InboundMessage,
    decision: InquiryDecision,
    state: dict | None,
) -> ComposedReply | None:
    """Best-effort: when the rule-based pre-filter above flags this message as a
    candidate, ask the LLM whether the customer is still continuing the open
    booking conversation before letting STAGE C re-issue the same missing-info
    prompt. False means "not continuing" -> stop nagging, notify the owner
    instead (no customer reply, so the reply-composer's own text is never
    double-sent). True or None (LLM off/unavailable/timeout/bad output) ->
    return None so the caller runs the composer unchanged -- this judgment
    only ever narrows today's behavior, never widens it."""
    if not looks_off_topic_against_open_state(decision, state):
        return None
    reference_year = (message.timestamp or datetime.now(timezone.utc)).year
    try:
        still_continuing = judge_state_continuation(
            state=state,
            raw_text=message.text,
            reference_year=reference_year,
            tenant_id=message.tenant_id,
            provider=llm_provider,
        )
    except Exception:  # noqa: BLE001 -- this judgment must NEVER break receiving
        logger.warning("LINE state-continuation judgment failed", exc_info=True)
        return None
    if still_continuing is not False:
        return None
    return ComposedReply(
        owner_push_text=render_owner_push_uncategorized(
            original_text=message.text,
            display_name=message.customer_display_name,
            customer_was_replied=False,
        )
    )


def mark_if_complete(
    state_service: ConversationStateService, tenant_id: int, composed: ComposedReply
) -> None:
    """Best-effort completion AFTER the reply is sent (send-first). A failure is
    logged and swallowed: the quote already went out, so at worst the still-open
    state re-quotes next turn (at-least-once), never a double-send this turn."""
    if composed.completed_state_id is None:
        return
    try:
        state_service.mark_completed(
            tenant_id=tenant_id,
            state_id=composed.completed_state_id,
            completed_by=composed.completed_by,
        )
    except Exception:  # noqa: BLE001 -- completion must NEVER break the sent reply
        logger.warning("LINE conversation-state mark_completed failed", exc_info=True)


def clear_reconfirm_if_shown(
    state_service: ConversationStateService, tenant_id: int, composed: ComposedReply
) -> None:
    """Best-effort AFTER the reply is sent (send-first), mirrors mark_if_complete.
    The Layer 2 reconfirmation nudge was just sent -- clear accumulated_while_off
    so the NEXT turn proceeds normally instead of nudging again."""
    if composed.reconfirm_shown_state_id is None:
        return
    try:
        state_service.clear_accumulated_while_off(
            tenant_id=tenant_id,
            state_id=composed.reconfirm_shown_state_id,
        )
    except Exception:  # noqa: BLE001 -- clearing must NEVER break the sent reply
        logger.warning("LINE conversation-state clear_accumulated_while_off failed", exc_info=True)
