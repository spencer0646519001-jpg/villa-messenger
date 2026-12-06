"""
Replays one gold case's full history + final turn through the real Villa Messenger
pipeline against a fresh throwaway SQLite DB. Each turn goes through
InquiryService.handle_message and then app/services/pipeline_turn.py
(compose_turn + finalize_turn) -- the SAME functions the LINE webhook route
calls -- minus LINE I/O, message persistence, and webhook dedup, none of which
affect state/action/reply outcomes.

Every turn (history AND final) runs that full sequence, because a history
turn's compose can mark the state "completed" or clear its
accumulated_while_off flag -- both change what the NEXT turn sees. Only the
final turn's outputs are returned for scoring.

LLM: llm_provider=None by default (rule-based-only mode, eval plan decision 1);
pass a provider to score the LLM-assisted path production runs.
No live Calendar: a deterministic FakeAvailabilityService (eval.fixtures).
Holiday pricing goes through production's HolidayCalendarService, seeded from
eval/data and offline (eval.fixtures.build_holiday_calendar_service).
"""

from __future__ import annotations

import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.domain.inquiry_decision import InquiryDecision
from app.domain.llm_provider import LLMProvider
from app.repositories.conversation_state_repository import ConversationStateRepository
from app.repositories.sqlite import init_db
from app.schemas import InboundMessage
from app.repositories.manual_hold_repository import ManualHoldRepository
from app.repositories.message_repository import MessageRepository
from app.repositories.operation_state_repository import OperationStateRepository
from app.services.conversation_handoff_service import ConversationHandoffService
from app.services.conversation_reply_composer import ComposedReply, ConversationReplyComposer
from app.services.conversation_state_service import ConversationStateService
from app.services.inquiry_service import InquiryService
from app.services.pipeline_turn import build_room_count_resolver, compose_turn, finalize_turn
from app.services.tenant_config_loaders import (
    make_tenant_amenities_loader,
    make_tenant_location_loader,
    make_tenant_pricing_loader,
    make_tenant_room_policy_loader,
    make_tenant_stay_policy_loader,
)

from eval import fixtures


@dataclass
class CaseResult:
    case_id: str
    final_message: InboundMessage
    final_decision: InquiryDecision
    final_state: dict | None
    final_composed: ComposedReply
    # Every replayed turn's decision, oldest first (the last one IS final_decision).
    turn_decisions: list[InquiryDecision]


def run_case(case: dict, llm_provider: LLMProvider | None = None) -> CaseResult:
    history = fixtures.customer_turns(case)
    turns_text = [h["content"] for h in history] + [case["input"]]
    timestamps = fixtures.turn_timestamps(case)
    modes = fixtures.turn_operation_modes(case)
    assert len(turns_text) == len(timestamps) == len(modes), (
        "turn count mismatch between history+input, timestamps, and operation modes"
    )

    platform_user_id = case.get("pseudonymous_user_id") or case["case_id"]
    availability_service = fixtures.build_availability_service(case)

    with tempfile.TemporaryDirectory(prefix="villa-eval-") as tmp_dir:
        db_path = Path(tmp_dir) / f"{uuid.uuid4()}.db"
        init_db(db_path)
        tenant_id = fixtures.seed_tenant(db_path)

        pricing_loader = make_tenant_pricing_loader(db_path)
        # Wired the way line_webhook_routes._pricing_loaders wires production:
        # the national calendar merged under the tenant config, plus the gate
        # that hands an uncovered year to staff. eval v2 asks about 2027
        # (spring festival, New Year), which the config alone does not cover.
        holiday_service = fixtures.build_holiday_calendar_service(db_path)
        special_dates_loader = holiday_service.special_dates_for
        room_policy_loader = make_tenant_room_policy_loader(db_path)
        stay_policy_loader = make_tenant_stay_policy_loader(db_path)
        amenities_loader = make_tenant_amenities_loader(db_path)
        location_loader = make_tenant_location_loader(db_path)

        # One clock for the whole replay, moved to each turn's timestamp below:
        # the state service stamps off-mode updates with it and the composer
        # judges "stale" against it, as the wall clock does in production.
        clock = {"now": timestamps[0]}
        state_service = ConversationStateService(
            ConversationStateRepository(db_path),
            room_count_resolver=build_room_count_resolver(str(db_path), llm_provider),
            now_provider=lambda: clock["now"],
        )
        # Same handoff service the webhook gives InquiryService and compose_turn:
        # a conversation handed to the owner stays paused on later turns.
        handoff_service = ConversationHandoffService(
            hold_repo=ManualHoldRepository(db_path),
            message_repo=MessageRepository(db_path),
            operation_state_repo=OperationStateRepository(db_path),
            now_provider=lambda: clock["now"],
        )
        composer = ConversationReplyComposer(
            now_provider=lambda: clock["now"],
            tenant_pricing_loader=pricing_loader,
            tenant_special_dates_loader=special_dates_loader,
            tenant_stay_policy_loader=stay_policy_loader,
            tenant_amenities_loader=amenities_loader,
            tenant_room_policy_loader=room_policy_loader,
            tenant_location_loader=location_loader,
            availability_service=availability_service,
            holiday_ensure_years=holiday_service.ensure_years,
        )

        final_message: InboundMessage | None = None
        final_decision: InquiryDecision | None = None
        final_state: dict | None = None
        final_composed: ComposedReply | None = None
        turn_decisions: list[InquiryDecision] = []

        for text, ts, mode in zip(turns_text, timestamps, modes):
            clock["now"] = ts
            mode_service = fixtures.build_operation_mode_service(db_path, now=ts)
            fixtures.apply_operation_mode(
                mode_service,
                tenant_id=tenant_id,
                mode=mode,
                database_path=db_path,
                platform_user_id=platform_user_id,
                now=ts,
            )

            message = InboundMessage(
                tenant_id=tenant_id,
                tenant_slug=fixtures.TENANT_SLUG,
                tenant_timezone=fixtures.TENANT_TIMEZONE,
                platform="line",
                platform_user_id=platform_user_id,
                customer_display_name=None,
                text=text,
                timestamp=ts,
            )
            service = InquiryService(
                operation_mode_service=mode_service,
                tenant_pricing_loader=pricing_loader,
                tenant_special_dates_loader=special_dates_loader,
                tenant_room_policy_loader=room_policy_loader,
                now_provider=lambda ts=ts: ts,
                availability_service=availability_service,
                holiday_ensure_years=holiday_service.ensure_years,
                llm_provider=llm_provider,
                conversation_handoff_service=handoff_service,
            )
            decision = service.handle_message(message=message)
            turn_decisions.append(decision)
            outcome = compose_turn(
                state_service=state_service,
                composer=composer,
                llm_provider=llm_provider,
                message=message,
                decision=decision,
                handoff_service=handoff_service,
            )
            finalize_turn(state_service, tenant_id, outcome.composed, handoff_service)
            final_message, final_decision, final_state, final_composed = (
                message,
                decision,
                outcome.state,
                outcome.composed,
            )

        assert final_message is not None
        assert final_decision is not None
        assert final_composed is not None
        return CaseResult(
            case_id=case["case_id"],
            final_message=final_message,
            final_decision=final_decision,
            final_state=final_state,
            final_composed=final_composed,
            turn_decisions=turn_decisions,
        )
