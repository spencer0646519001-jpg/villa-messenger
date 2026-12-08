"""
ConversationReplyComposer — STAGE C: turn the ACCUMULATED conversation state
into the customer reply, so a multi-turn flow that only completes across several
messages still produces a quote (the goldfish-memory payoff).

The per-message InquiryDecision answered one message in isolation. This composer
re-decides the reply from the merged state:
  - no active state            -> the per-message reply (today's behavior, intact)
  - off mode / urgent message  -> the per-message reply (stay silent / un-hijacked)
  - active state, still missing -> ask for the missing slot (accumulated missing)
  - active state, complete      -> quote from the accumulated slots, mark complete

It reuses the SAME domain functions as InquiryService — compute_missing_fields,
calculate_price, render_quote_message, render_missing_info_message — so the
quote/missing logic never diverges from the single-message path.

Allowed imports: stdlib, pydantic, app.domain.*, app.schemas. Like InquiryService
it is forbidden the repository layer; it receives the state row as a plain dict
and returns a ComposedReply for the route to send/act on.
"""

from datetime import date, datetime, timedelta, timezone
from typing import Callable

from pydantic import BaseModel

from app.domain.holiday_gate import evaluate_holiday_gate
from app.domain.availability_gate import (
    AvailabilityGateResult,
    AvailabilityServiceLike,
    evaluate_availability_gate,
)
from app.domain.faq_matcher import (
    FaqMatch,
    NON_PRICEABLE,
    is_booking_equivalent_topic,
    match_all_faq_topics,
    match_faq,
)
from app.domain.form_reply_detector import looks_like_structured_form_reply
from app.domain.inquiry_completeness import compute_missing_fields
from app.domain.inquiry_decision import InquiryDecision
from app.domain.inquiry_intent import has_explicit_booking_term
from app.domain.pricing_models import PricingResult
from app.domain.question_answers import SUGGESTION_REPLY
from app.domain.pricing_policy import calculate_price
from app.domain.reply_templates import (
    render_faq_amenities,
    render_faq_bbq,
    render_faq_breakfast,
    render_faq_checkout,
    render_faq_confirm_and_defer,
    render_faq_deposit,
    render_faq_location,
    render_faq_parking,
    render_faq_pets,
    render_pets_answer_asking_count,
    render_faq_room_type,
    render_faq_wifi,
    render_faq_whole_house,
    render_full_house_message,
    render_invalid_date_message,
    render_manual_review_message,
    render_missing_info_message,
    render_missing_room_count_message,
    render_over_capacity_message,
    render_owner_push_availability_unverified,
    render_owner_push_full_house,
    render_owner_push_uncategorized,
    render_quote_message,
    render_reconfirm_stale_context_message,
    render_room_capacity_suggestion_message,
    render_room_suggestion_declined_reason,
)
from app.domain.reply_text import (
    FAQ_FALLBACK_LEAD,
)
from app.domain.room_policy import (
    max_guest_capacity,
    minimum_rooms_for_guest_count,
    resolve_room_pricing_rule,
    room_count_suggestion,
)
from app.domain.text_normalizer import normalize_for_parsing
from app.schemas import InboundMessage

# confirm-and-defer lead per tier-2 topic; non-whitelist faq uses the fallback.
# wifi and parking are now tier-1; no tier-2 topics remain.
_DEFER_LEADS: dict[str, str] = {}
_QUOTE_RELEVANT_INTENTS = {"price", "availability", "booking_question"}

# Layer 2 (23:00-boot-interrupt fix): a state whose slots were last touched
# while off/paused gets ONE reconfirmation nudge instead of an auto-quote once
# the bot is on again -- but only if enough time has passed that the customer
# plausibly forgot they asked. A same-session continuation within this window
# (e.g. 22:59 then 23:05) is common and harmless, so it is NOT nudged.
_STALE_RECONFIRM_MINUTES = 20

# A one-message decision that completed the conversation itself.
_COMPLETED_BY_ACTION = {"quoted": "quote", "quoted_unverified": "quote", "full_house": "full_house"}


class ComposedReply(BaseModel):
    """What the route should do, described declaratively (the composer does NO
    I/O -- the route delivers).

      - send `text` (None = stay silent);
      - when `owner_push_text` is set, the route pushes it to the owner FIRST,
        and -- because "已通知" must be truthful -- swaps in `push_failed_text`
        as the customer reply if (and only if) that push fails;
      - when `completed_state_id` is set, best-effort mark that state completed.
        Quotes and manual-review handoffs both end the quote state.
      - when `reconfirm_shown_state_id` is set, best-effort clear that state's
        accumulated_while_off flag -- the nudge was shown once, so the state
        stays in_progress (unlike completed_state_id) but the NEXT turn
        proceeds normally instead of nudging again.

    FAQ replies never set `completed_state_id` (FAQ does not touch quote state)."""

    text: str | None = None
    owner_push_text: str | None = None
    push_failed_text: str | None = None
    completed_state_id: int | None = None
    # How it completed: "quote" / "full_house" let a follow-up right after
    # continue the conversation; None (a handover) closes it for good
    # (docs/design_requote_after_quote_2026-12.md).
    completed_by: str | None = None
    reconfirm_shown_state_id: int | None = None
    # A question the customer must answer (missing fields, room count, ...):
    # the same key asked a third time in a row hands the customer to the owner
    # (pipeline_turn.compose_turn; docs/design_repeat_question_handoff_2026-12.md).
    question_key: str | None = None
    # Set by compose_turn, persisted by finalize_turn after the reply went out.
    question_state_id: int | None = None
    question_repeats: int = 0
    # Handed over to the owner: finalize_turn pauses the bot for this customer
    # AFTER the reply went out, so a failed send (retried by LINE) is never
    # silenced by its own pause. {"platform", "platform_user_id", "tenant_timezone"}
    pause_customer: dict | None = None
    # The customer answered in a way only the owner can settle (declined the
    # suggested room count): compose_turn turns this into the handover reply,
    # owner push and pause. Owner-facing reason text.
    hand_over_reason: str | None = None


class ConversationReplyComposer:
    def __init__(
        self,
        *,
        tenant_pricing_loader: Callable[[int], dict],
        tenant_special_dates_loader: Callable[[int], dict],
        tenant_stay_policy_loader: Callable[[int], dict],
        tenant_amenities_loader: Callable[[int], dict],
        tenant_room_policy_loader: Callable[[int], dict],
        tenant_location_loader: Callable[[int], dict],
        holiday_ensure_years: Callable[[int, list[int]], list[int]] | None = None,
        availability_service: AvailabilityServiceLike | None = None,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        self._pricing_loader = tenant_pricing_loader
        self._special_dates_loader = tenant_special_dates_loader
        self._stay_policy_loader = tenant_stay_policy_loader
        self._amenities_loader = tenant_amenities_loader
        self._room_policy_loader = tenant_room_policy_loader
        self._location_loader = tenant_location_loader
        self._holiday_ensure_years = holiday_ensure_years
        self._availability_service = availability_service
        self._now = now_provider or (lambda: datetime.now(timezone.utc))

    def compose(
        self,
        *,
        message: InboundMessage,
        decision: InquiryDecision,
        state: dict | None,
    ) -> ComposedReply:
        """Pick the reply. Order: urgent preserves owner push while sending no
        customer reply; off non-urgent stays silent; NON_PRICEABLE FAQ topics
        override price/availability intent (so '早餐多少錢嗎' answers breakfast,
        not quotes); remaining faq-intent fallback; then the state-driven
        quote/missing path."""
        if decision.was_urgent:
            return ComposedReply(
                text=decision.customer_reply_text,
                owner_push_text=decision.owner_push_text,
            )
        if decision.was_system_off:
            return ComposedReply(text=decision.customer_reply_text)
        faq_matches = match_all_faq_topics(normalize_for_parsing(message.text))
        faq_match = faq_matches[0] if faq_matches else None
        has_booking_equivalent_match = any(
            is_booking_equivalent_topic(match.topic) for match in faq_matches
        )
        # A structured multi-field form reply (e.g. answering a LINE OA
        # auto-reply's "聯絡人/入住日期/是否有寵物/..." prompt) can contain an FAQ
        # keyword as an *answered* field label ("是否有寵物:否"), not a question.
        # None of the FAQ branches below should claim it.
        is_form_reply = looks_like_structured_form_reply(
            normalize_for_parsing(message.text)
        )
        # Any pets hit, not only the first: "會帶狗,也想問有早餐嗎" matches
        # breakfast first (Codex review of 895d999).
        if any(match.topic == "pets" for match in faq_matches) and not is_form_reply:
            asking = self._pets_answer_asking_count(message, state)
            if asking is not None:
                return asking
        if (
            faq_match is not None
            and faq_match.topic in NON_PRICEABLE
            and not is_form_reply
            and not _is_booking_equivalent_quote(
                decision, has_booking_equivalent_match
            )
            and not _has_resolved_booking_context(decision, message.text)
        ):
            return self._compose_faq(message)
        # gate3: tier-1 FAQ match answers directly when it is clearly FAQ-only.
        # Excluded cases:
        #   checkout — "退房" collides with checkout-date slots ("5/14 退房 多少錢"
        #              must quote, not answer checkout time); only bare checkout FAQ
        #              with no parsed dates and no active quote state is safe.
        #   price intent — 決策F: a message that carries a price keyword ("多少錢",
        #              "費用", …) is asking for a quote; routing it to FAQ ignores the
        #              user's real request.  inquiry_intent read from log_payload, same
        #              as _is_faq, so the value is always present after the urgent/off
        #              early-returns above.
        #   structured form reply — see is_form_reply above.
        if (
            faq_match is not None
            and faq_match.tier == 1
            and not is_form_reply
            and _should_answer_gate3_faq(
                faq_match,
                decision,
                state,
                message.text,
                has_booking_equivalent_match=has_booking_equivalent_match,
            )
        ):
            return self._compose_faq(message)
        if (
            _is_faq(decision)
            and not is_form_reply
            and not _is_checkout_slot_followup(faq_match, decision, state)
        ):
            return self._compose_faq(message)
        if state is None:
            if decision.completes_conversation_state:
                return ComposedReply(
                    text=decision.customer_reply_text,
                    owner_push_text=decision.owner_push_text,
                )
            if (
                decision.customer_reply_text is None
                and decision.owner_push_text is not None
                and (faq_match is None or is_form_reply)
            ):
                return ComposedReply(owner_push_text=decision.owner_push_text)
            return ComposedReply(text=decision.customer_reply_text)
        if decision.completes_conversation_state:
            return ComposedReply(
                text=decision.customer_reply_text,
                owner_push_text=decision.owner_push_text,
                completed_state_id=state["id"],
                completed_by=_COMPLETED_BY_ACTION.get(decision.log_payload.get("action_taken")),
            )
        if _is_stale_off_accumulation(state, self._now()):
            return ComposedReply(
                text=render_reconfirm_stale_context_message(),
                reconfirm_shown_state_id=state["id"],
            )
        if _asked_to_pick_a_stay(decision):
            # This turn listed two candidate stays and InquiryService already
            # asked the customer to pick one (eval failure_557/558). It wins
            # over the accumulated state: older dates there are exactly what
            # the customer is replacing, so neither the generic "please give
            # your dates" list nor a quote on them is right (Codex review of
            # 79fdbd4).
            return ComposedReply(text=decision.customer_reply_text, question_key="pick_stay")
        early_gate = self._early_availability_gate(message, decision, state)
        if early_gate is not None:
            return early_gate
        missing = self._missing_for_state(state)
        if missing:
            return ComposedReply(
                text=_render_missing(missing), question_key="missing:" + ",".join(sorted(missing))
            )
        room_gate = self._room_gate(message, state)
        if room_gate is not None:
            return room_gate
        return self._quote_for_state(message, state)

    def _compose_faq(self, message: InboundMessage) -> ComposedReply:
        """A faq-intent message: tier-1 answers from config (no push); tier-2 and
        non-whitelist faq confirm-and-defer + a REAL owner push."""
        faq = match_faq(normalize_for_parsing(message.text))
        if faq is not None and faq.tier == 1:
            return ComposedReply(text=self._tier1_answer(message.tenant_id, faq.topic))
        lead = _defer_lead(faq)
        return ComposedReply(
            text=render_faq_confirm_and_defer(lead=lead, notified=True),
            push_failed_text=render_faq_confirm_and_defer(lead=lead, notified=False),
            owner_push_text=render_owner_push_uncategorized(
                original_text=message.text,
                display_name=message.customer_display_name,
                customer_was_replied=True,  # the confirm-and-defer reply DID go out
            ),
        )

    def _pets_answer_asking_count(self, message: InboundMessage, state: dict | None) -> ComposedReply | None:
        """A pet is coming in a booking in progress but how many is unknown: the
        pets answer plus "how many?", so the next quote includes the pet fee
        (docs/design_pet_mention_mid_booking_2026-12.md). A pet is a booking
        field, unlike a side question such as breakfast."""
        if state is None or not state.get("has_pet") or state.get("pet_count") is not None:
            return None
        pets = (self._pricing_loader(message.tenant_id).get("pets") or {})
        if not pets.get("allowed_with_notice"):
            return None
        answer = self._tier1_answer(message.tenant_id, "pets")
        return ComposedReply(text=render_pets_answer_asking_count(answer), question_key="missing:pet_count")

    def _tier1_answer(self, tenant_id: int, topic: str) -> str:
        if topic == "breakfast":
            sp = self._stay_policy_loader(tenant_id)
            return render_faq_breakfast(breakfast_provided=bool(sp.get("breakfast_provided")))
        if topic == "checkout":
            sp = self._stay_policy_loader(tenant_id)
            return render_faq_checkout(
                check_in_after=sp.get("check_in_after"),
                checkout_before=sp.get("checkout_before"),
            )
        if topic == "pets":
            pricing = self._pricing_loader(tenant_id)
            pets = pricing.get("pets") or {}
            deposits = pricing.get("deposits") or {}
            return render_faq_pets(
                allowed_with_notice=bool(pets.get("allowed_with_notice")),
                small_dogs_only=bool(pets.get("small_dogs_only_for_now")),
                fee_twd_per_pet=pets.get("fee_twd_per_pet_per_stay") or 0,
                allowed_species=pets.get("allowed_species") or ("dog",),
                security_deposit_twd=deposits.get("equipment_security_deposit_on_arrival_twd") or 0,
            )
        if topic == "wifi":
            sp = self._stay_policy_loader(tenant_id)
            return render_faq_wifi(
                provided=bool(sp.get("wifi_provided")),
                free=bool(sp.get("wifi_free")),
            )
        if topic == "parking":
            sp = self._stay_policy_loader(tenant_id)
            return render_faq_parking(
                available=bool(sp.get("parking_available")),
                free=bool(sp.get("parking_free")),
            )
        if topic == "whole_house":
            return render_faq_whole_house()
        if topic == "amenities":
            items = self._amenities_loader(tenant_id).get("items") or []
            return render_faq_amenities(items=items)
        if topic == "bbq":
            bbq = self._pricing_loader(tenant_id).get("bbq") or {}
            return render_faq_bbq(cleaning_fee_twd=bbq.get("cleaning_fee_twd") or 0)
        if topic == "deposit":
            deposits = self._pricing_loader(tenant_id).get("deposits") or {}
            return render_faq_deposit(
                equipment_security_deposit_on_arrival_twd=deposits.get(
                    "equipment_security_deposit_on_arrival_twd"
                ) or 0,
            )
        if topic == "room_type":
            description = self._room_policy_loader(tenant_id).get("description")
            return render_faq_room_type(description=description)
        if topic == "location":
            address = self._location_loader(tenant_id).get("address")
            return render_faq_location(address=address)
        raise ValueError(f"unhandled tier-1 FAQ topic: {topic!r}")

    def _missing_for_state(self, state: dict) -> list[str]:
        return compute_missing_fields(
            checkin_date=state["checkin_date"],
            checkout_date=state["checkout_date"],
            guest_count=_state_guest_count(state),
            has_pet=bool(state["has_pet"]),
            pet_count=state["pet_count"],
        )

    def _quote_for_state(self, message: InboundMessage, state: dict) -> ComposedReply:
        kwargs = _state_stay_kwargs(state)
        room_policy = self._room_policy_loader(message.tenant_id)
        # Missing holiday data must hand the stay to staff, never be priced as
        # "no holidays" -- the multi-turn path reaches calculate_price too, so
        # it needs the same gate the single-turn path has.
        holiday_gate = evaluate_holiday_gate(
            ensure_years=self._holiday_ensure_years,
            tenant_id=message.tenant_id,
            checkin=kwargs["checkin_date"],
            checkout=kwargs["checkout_date"],
        )
        if not holiday_gate.can_quote:
            return ComposedReply(
                text=render_manual_review_message(),
                owner_push_text=_manual_review_push(message),
                completed_state_id=state["id"],
            )
        pricing = calculate_price(
            **kwargs,
            tenant_pricing=self._pricing_loader(message.tenant_id),
            room_policy=room_policy,
            tenant_special_dates=self._special_dates_loader(message.tenant_id),
        )
        if not pricing.can_quote:
            return ComposedReply(
                text=_unquotable_reply(pricing),
                completed_state_id=state["id"],
            )
        gate = self._availability_gate(kwargs)
        if gate.status == "blocked":
            return self._blocked_availability_reply(message, state, kwargs)
        return self._quoted_reply(message, state, kwargs, pricing, gate)

    def _early_availability_gate(
        self, message: InboundMessage, decision: InquiryDecision, state: dict
    ) -> ComposedReply | None:
        if not _should_check_availability_early(state, decision):
            return None
        kwargs = _state_date_kwargs(state)
        gate = self._availability_gate(kwargs)
        if gate.status != "blocked":
            return None
        return self._blocked_availability_reply(message, state, kwargs)

    def _availability_gate(self, kwargs: dict) -> AvailabilityGateResult:
        return evaluate_availability_gate(
            availability_service=self._availability_service,
            checkin=kwargs["checkin_date"],
            checkout=kwargs["checkout_date"],
        )

    def _blocked_availability_reply(
        self, message: InboundMessage, state: dict, kwargs: dict
    ) -> ComposedReply:
        return ComposedReply(
            text=render_full_house_message(),
            owner_push_text=_full_house_push(message, kwargs, _state_guest_count(state)),
            completed_state_id=state["id"],
            completed_by="full_house",
        )

    def _quoted_reply(
        self,
        message: InboundMessage,
        state: dict,
        kwargs: dict,
        pricing: PricingResult,
        gate: AvailabilityGateResult,
    ) -> ComposedReply:
        text = render_quote_message(pricing=pricing, **kwargs)
        if gate.status != "error":
            return ComposedReply(text=text, completed_state_id=state["id"], completed_by="quote")
        return ComposedReply(
            text=text,
            owner_push_text=_availability_unverified_push(message, kwargs),
            completed_state_id=state["id"],
            completed_by="quote",
        )

    def _room_gate(self, message: InboundMessage, state: dict) -> ComposedReply | None:
        room_policy = self._room_policy_loader(message.tenant_id)
        guest_count = _state_guest_count(state) or 0
        room_count = state.get("room_count")
        if room_count is None:
            return ComposedReply(
                text=render_missing_room_count_message(
                    **room_count_suggestion(guest_count=guest_count or None, room_policy=room_policy)
                ),
                question_key="room_count",
            )
        if _needs_manual_room_review(room_count, guest_count, room_policy):
            return ComposedReply(
                text=render_manual_review_message(),
                owner_push_text=_manual_review_push(message),
                completed_state_id=state["id"],
            )
        room_rule = resolve_room_pricing_rule(room_count=room_count, room_policy=room_policy)
        if guest_count <= room_rule.standard_capacity:
            return None
        if room_count == 4 and guest_count <= room_rule.max_capacity:
            return None
        suggested = minimum_rooms_for_guest_count(guest_count=guest_count, room_policy=room_policy)
        # What the customer said to the suggestion, as read by the LLM (TYPE_8)
        # before composing -- only when this very suggestion was just asked.
        reply = state.get(SUGGESTION_REPLY) if state.get("last_question_key") == f"room_suggestion:{suggested}" else None
        if suggested is not None and reply == "decline":
            # "不要" / "就3間" to "需要為您改成 4 房報價嗎?": the customer wants a
            # room count the rules won't quote -- only the owner can settle it
            # (live sandbox 2026-12-03: the reply went silent instead).
            return ComposedReply(
                hand_over_reason=render_room_suggestion_declined_reason(
                    guest_count=guest_count, room_count=room_count, suggested_room_count=suggested
                ),
                completed_state_id=state["id"],
            )
        if suggested is not None and reply == "accept":
            # The last reply asked "需要為您改成 N 房報價嗎?" and the customer
            # said yes -- quote N rooms instead of asking the same question
            # forever (live sandbox 2026-12-03: 14人, 3間, then 「好」 x3).
            return self._quote_for_state(message, {**state, "room_count": suggested})
        return _room_capacity_suggestion(
            message, room_count, guest_count, room_policy, state_id=state["id"]
        )


def _asked_to_pick_a_stay(decision: InquiryDecision) -> bool:
    return (
        decision.log_payload.get("parsed_date_unresolved_reason") == "multiple_ranges"
        and decision.customer_reply_text is not None
    )


def _is_stale_off_accumulation(state: dict, now: datetime) -> bool:
    if not state.get("accumulated_while_off"):
        return False
    last_touch = state.get("last_off_mode_update_at")
    if not last_touch:
        return False
    return now - datetime.fromisoformat(last_touch) > timedelta(minutes=_STALE_RECONFIRM_MINUTES)


def _is_faq(decision: InquiryDecision) -> bool:
    """True when the per-message intent classifier said 'faq'.
    NON_PRICEABLE topic override (e.g. breakfast/pets while text also
    contains a price keyword) is handled at the call site in compose() —
    before this check — so this function only fires for non-NON_PRICEABLE faq."""
    return decision.log_payload.get("inquiry_intent") == "faq"


def _is_checkout_slot_followup(
    faq_match: FaqMatch | None, decision: InquiryDecision, state: dict | None
) -> bool:
    return (
        state is not None
        and faq_match is not None
        and faq_match.topic == "checkout"
        and decision.log_payload.get("parsed_checkout") is not None
    )


def _should_answer_gate3_faq(
    faq_match: FaqMatch,
    decision: InquiryDecision,
    state: dict | None,
    raw_text: str,
    *,
    has_booking_equivalent_match: bool | None = None,
) -> bool:
    product_match = (
        is_booking_equivalent_topic(faq_match.topic)
        if has_booking_equivalent_match is None
        else has_booking_equivalent_match
    )
    if _is_booking_equivalent_quote(decision, product_match):
        return False
    # Same reasoning as gate1's _has_resolved_booking_context check --
    # before that fix, gate1 unconditionally caught every NON_PRICEABLE
    # topic first, so this gate never even SAW one. Now that gate1 can let
    # a NON_PRICEABLE topic with a genuine resolved booking context fall
    # through, this gate's own topic != "checkout" branch (which only
    # excludes literal price intent, per Decision F) would otherwise claim
    # it right back -- confirmed live: fixing only gate1 still left "9/20-
    # 9/22入住,8大2小,想烤肉" (intent=availability) answering the bare BBQ
    # policy text instead of the booking reply.
    if _has_resolved_booking_context(decision, raw_text):
        return False
    if faq_match.topic != "checkout":
        return decision.log_payload.get("inquiry_intent") != "price"
    return _is_bare_checkout_faq(decision, state)


def _is_booking_equivalent_quote(
    decision: InquiryDecision, has_booking_equivalent_match: bool
) -> bool:
    return (
        has_booking_equivalent_match
        and decision.log_payload.get("inquiry_intent") in _QUOTE_RELEVANT_INTENTS
    )


def _has_resolved_booking_context(decision: InquiryDecision, raw_text: str) -> bool:
    """True when THIS message's own parsed slots already show real, resolved
    dates and/or a guest count -- not just a NON_PRICEABLE keyword -- AND the
    final intent is quote-relevant. Distinguishes "9/20-9/22入住,8大2小,想烤肉"
    (a booking/availability inquiry with a supplemental BBQ mention -- the
    booking reply must stay primary) from a bare "BBQ多少錢"/"早餐多少錢嗎"
    (price intent too, but no dates/guests at all -- there's nothing to quote
    against, so the fixed policy FAQ answer is correct, per Decision F).
    Deliberately reads only decision.log_payload (this message's OWN parsed
    fields), never the accumulated `state` dict -- gate1 runs before the
    state-driven path below and an unrelated FAQ tangent mid-quote
    ("有早餐嗎" during an active complete state) must still answer FAQ.
    Real LINE E2E regression: this exact bbq case reached production with
    intent=availability + full slots correctly persisted, but the reply was
    still the bare BBQ policy text -- confirms the "8 other tier-1 topics
    hijack availability intent" gap noted 2026-08-17 for whole_house's
    narrower is_booking_equivalent_topic-only fix.

    Requires resolved DATES specifically, not a guest count alone -- Codex
    review: "8人 BBQ多少錢" rule-parses adult_count=8 alongside intent="price"
    (多少錢 keyword) with NO dates at all, and is exactly the same kind of
    bare ancillary-policy question as "BBQ多少錢" itself; a guest count is
    routinely mentioned in a hypothetical/policy question ("8人早餐算不算
    錢") and isn't evidence of an active booking the way committed dates
    are. Treating a guest count alone as sufficient suppressed the FAQ
    answer and produced a "please give me your dates" booking prompt for a
    pure policy question.

    Requires only ONE resolved date, not both -- Codex review (second
    pass): "9/20入住,8人,想訂房也想烤肉" gives checkin but not checkout yet
    (a genuinely in-progress booking, still missing a slot), and requiring
    BOTH dates routed it to the bare BBQ policy answer instead of the
    missing-checkout prompt the booking flow should ask for next. A single
    committed date is still real evidence of an active booking attempt,
    unlike a guest count with no date at all.

    Does NOT additionally require intent to be specifically availability/
    booking_question, for a message with BOTH a date and a stated guest
    count (tried in a third pass, then reverted): "多少錢" is checked before
    booking/availability terms in inquiry_intent.py's priority order, so a
    message combining a date AND a guest count with a price question
    rule-classifies as "price" regardless of what else it says -- including
    "9/20入住,8人,想訂房也想烤肉,總共多少錢", which explicitly labels the
    date with 入住 AND says 想訂房. Requiring a non-"price" intent rejected
    this and every similarly-phrased real booking inquiry, not just the
    bare policy questions it was meant to exclude -- confirmed independently
    by Spencer ("9/20 8人BBQ多少錢" reads as a booking inquiry to any normal
    person, not a bare policy question) and by Codex's own labeled-date
    counterexample above.

    DOES still require a stated guest count alongside a single date when
    intent is literally "price" (fifth pass, Codex review): a single date
    with NO guest count and a price question -- "9/20 停車要多少錢"/"9/20
    早餐多少錢" -- is a bare ancillary-fee question tied to a specific day,
    not evidence of an active booking; dropping the guest-count requirement
    entirely (as the fourth pass did) made every dated FAQ price question
    skip its policy answer. A single date is trusted on its own merit ONLY
    when the intent itself isn't the ambiguous "price" case (e.g.
    "booking_question"/"availability" won the classifier despite a date
    being present); when "price" specifically wins -- which happens
    whenever 多少錢 appears, regardless of what else the message says -- an
    accompanying guest count is what distinguishes a real booking request
    ("9/20 8人 BBQ多少錢") from a bare policy question about a specific day
    ("9/20 停車要多少錢").

    ALSO accepts an explicit booking-intent keyword (訂房/預訂/保留) as an
    alternative to a guest count, for the same single-date + intent=="price"
    case (sixth pass, Codex review): "9/20入住,想訂房也想烤肉,總共多少錢" has
    no guest count at all, but 想訂房 makes the booking request explicit --
    requiring a headcount in every single-date price message would reject
    this and answer the bare BBQ policy instead of the booking flow's own
    missing-slot prompt. raw_text is this message's own text (not the
    accumulated state), same scope restriction as the parsed slots above."""
    log = decision.log_payload
    intent = log.get("inquiry_intent")
    if intent not in _QUOTE_RELEVANT_INTENTS:
        return False
    has_checkin = bool(log.get("parsed_checkin"))
    has_checkout = bool(log.get("parsed_checkout"))
    if has_checkin and has_checkout:
        return True
    if not (has_checkin or has_checkout):
        return False
    if intent != "price":
        return True
    return (
        bool(log.get("parsed_adult_count"))
        or bool(log.get("parsed_child_count"))
        or has_explicit_booking_term(raw_text)
    )


def _is_bare_checkout_faq(decision: InquiryDecision, state: dict | None) -> bool:
    return (
        decision.log_payload.get("inquiry_intent")
        not in ("price", "availability", "booking_question")
        and not decision.log_payload.get("parsed_checkin")
        and not decision.log_payload.get("parsed_checkout")
        and state is None
    )


def _defer_lead(faq: FaqMatch | None) -> str:
    """Tier-2 topic -> its lead; non-whitelist faq (faq is None) -> fallback."""
    if faq is None:
        return FAQ_FALLBACK_LEAD
    return _DEFER_LEADS[faq.topic]


def _state_guest_count(state: dict) -> int | None:
    """Derive guest_count from the stored adult/child slots (no guest_count
    column exists — total-guests-only messages stay unsupported, by design)."""
    return ((state["adult_count"] or 0) + (state["child_count"] or 0)) or None


def _state_stay_kwargs(state: dict) -> dict:
    """State slots -> calculate_price/render_quote_message kwargs (mirrors
    InquiryService._stay_kwargs: parse dates, default the optionals to 0)."""
    return {
        "checkin_date": date.fromisoformat(state["checkin_date"]),
        "checkout_date": date.fromisoformat(state["checkout_date"]),
        "adult_count": state["adult_count"],
        "child_count": state["child_count"] or 0,
        "infant_count": state["infant_count"] or 0,
        "pet_count": state["pet_count"] or 0,
        "wants_bbq": bool(state.get("wants_bbq")),
        "room_count": state.get("room_count"),
    }


def _state_date_kwargs(state: dict) -> dict:
    return {
        "checkin_date": date.fromisoformat(state["checkin_date"]),
        "checkout_date": date.fromisoformat(state["checkout_date"]),
    }


def _should_check_availability_early(state: dict, decision: InquiryDecision) -> bool:
    if state.get("checkin_date") is None or state.get("checkout_date") is None:
        return False
    payload = decision.log_payload
    return payload.get("parsed_checkin") is not None or payload.get("parsed_checkout") is not None


def _needs_manual_room_review(
    room_count: int, guest_count: int, room_policy: dict
) -> bool:
    capacity = max_guest_capacity(room_policy)
    if capacity is not None and guest_count > capacity:
        return True
    return resolve_room_pricing_rule(room_count=room_count, room_policy=room_policy) is None


def _room_capacity_suggestion(
    message: InboundMessage,
    room_count: int,
    guest_count: int,
    room_policy: dict,
    *,
    state_id: int | None = None,
) -> ComposedReply:
    suggested = minimum_rooms_for_guest_count(
        guest_count=guest_count,
        room_policy=room_policy,
    )
    if suggested is None:
        return ComposedReply(
            text=render_manual_review_message(),
            owner_push_text=_manual_review_push(message),
            completed_state_id=state_id,
        )
    return ComposedReply(
        text=render_room_capacity_suggestion_message(
            guest_count=guest_count,
            room_count=room_count,
            suggested_room_count=suggested,
        ),
        question_key=f"room_suggestion:{suggested}",
    )


def _manual_review_push(message: InboundMessage) -> str:
    return render_owner_push_uncategorized(
        original_text=message.text,
        display_name=message.customer_display_name,
        customer_was_replied=True,
    )


def _availability_unverified_push(message: InboundMessage, kwargs: dict) -> str:
    return render_owner_push_availability_unverified(
        checkin_date=kwargs["checkin_date"],
        checkout_date=kwargs["checkout_date"],
        display_name=message.customer_display_name,
    )


def _full_house_push(
    message: InboundMessage, kwargs: dict, guest_count: int | None
) -> str:
    return render_owner_push_full_house(
        checkin_date=kwargs["checkin_date"],
        checkout_date=kwargs["checkout_date"],
        guest_count=guest_count,
        display_name=message.customer_display_name,
    )


def _render_missing(missing: list[str]) -> str:
    return render_missing_info_message(
        missing_checkin="checkin_date" in missing,
        missing_checkout="checkout_date" in missing,
        missing_guest_count="guest_count" in missing,
        missing_pet_count="pet_count" in missing,
    )


def _unquotable_reply(pricing: PricingResult) -> str:
    """Mirror InquiryService._unquotable_reply for a complete-but-unquotable
    accumulated state (e.g. over-capacity), so we answer instead of crashing."""
    if "exceeds_max_capacity" in pricing.reasons:
        return render_over_capacity_message()
    return render_invalid_date_message()
