"""
LLM fallback for inquiry parsing.

Moat: the LLM is only allowed to help with fuzzy semantic parsing and booking
intent judgment. It never touches pricing, gates, FAQ, state machines, or any
customer-visible reply text. LLM output may only become structured slots or
single-turn clarification signals. Bad JSON, timeout, provider exceptions, or
ambiguous output all fall back to the rule-parser result unchanged.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date

from app.domain.bbq_parser import _BBQ_TERMS
from app.domain.inquiry_completeness import compute_missing_fields
from app.domain.date_parser import parse_stay_dates
from app.domain.faq_matcher import match_all_faq_topics
from app.domain.form_reply_detector import (
    form_answers_only,
    looks_like_booking_intake_form,
    looks_like_structured_form_reply,
)
from app.domain.guest_count_parser import parse_guest_counts
from app.domain.llm_provider import LLMFallbackExhaustedError, LLMOutput, LLMProvider
from app.domain.parser_models import (
    BbqParseResult,
    DateParseResult,
    GuestCountParseResult,
    InquiryIntentResult,
    InquiryParseResult,
    PetParseResult,
)
from app.domain.room_count_parser import count_room_mentions, parse_room_count
from app.domain.reply_text import MISSING_ROOM_COUNT_MESSAGE
from app.domain.text_normalizer import normalize_for_parsing
from app.domain.message_triage import MessageTriage
from app.domain.urgency_detector import UrgencyDetectionResult

TYPE_1_DATE_TRANSLATION = "type_1_date_translation"
TYPE_2_INTENT_JUDGMENT = "type_2_intent_judgment"
TYPE_3_FAQ_BOOKING_COLLISION = "type_3_faq_booking_collision"
TYPE_4_STATE_CONTINUATION_JUDGMENT = "type_4_state_continuation_judgment"
# TYPE_5/TYPE_6: added to let the LLM resolve cases the rule engine can see
# but not confidently classify, instead of hand-patching bbq_parser.py's
# regex for every new phrasing variant (7 rounds of Codex review on that
# file's "想"/"、"/negation-scope edge cases -- see commits 10088ec through
# 2d855fc -- showed that approach has no natural end). Design discussed with
# Spencer: keep the EXISTING "ask for missing info" flow untouched (these
# triggers fire on genuine ambiguity, never on "customer simply hasn't said
# it yet" -- that's still handled for free by missing_fields/needs_info,
# computed downstream of this module).
TYPE_5_BBQ_AMBIGUITY = "type_5_bbq_ambiguity"
TYPE_6_UNCLASSIFIED_INQUIRY = "type_6_unclassified_inquiry"
# TYPE_8: what the customer's reply means as an answer to the question the bot
# just asked ("好" / "不用" / "還是3間好了" / "第一組"). Replaces per-phrasing
# word lists (Spencer 2026-12-03; docs/design_answer_interpretation_llm_2026-12.md).
TYPE_8_QUESTION_ANSWER = "type_8_question_answer"
# TYPE_9: one triage call per message. An on-site emergency the keyword list
# can't see ("水淹" is not "淹水"; docs/design_urgency_llm_2026-12.md), plus the
# kinds of requests and the animals mentioned, from which app/domain/
# message_triage.py decides a handover (docs/design_manual_handoff_2026-12.md).
TYPE_9_MESSAGE_TRIAGE = "type_9_message_triage"

_QUOTE_RELEVANT_INTENTS = {"price", "availability", "booking_question"}
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_SIGNAL_PATTERNS = (
    re.compile(r"\d{1,2}\s*/\s*\d{1,2}\s*[-~]\s*\d{1,2}"),
    re.compile(r"(?:入住|退房)\s*\d{1,2}(?!\s*(?:/|月))|\d{1,2}\s*(?:入住|退房)"),
    re.compile(r"\d{1,2}\s*(?:晚|夜|天|日遊|日游)"),
    re.compile(r"(?:下個?月|這個?月|下週|下周|本週|這週|週末|周末|連假|月底|月初|月中)"),
)


def llm_fallback_parse(
    inquiry: InquiryParseResult,
    raw_text: str,
    *,
    reference_year: int | None = None,
    reference_date: date | None = None,
    is_quote_relevant: bool,
    tenant_id: int,
    provider: LLMProvider | None,
    enabled: bool | None = None,
) -> InquiryParseResult:
    """Pass reference_date (preferred) or reference_year; date wins if both.

    reference_date additionally lets _merge_dates discard an LLM date that has
    already passed. reference_year stays accepted so existing callers and tests
    keep working unchanged.
    """
    if not _llm_enabled(enabled) or provider is None:
        return inquiry

    trigger = _select_trigger(inquiry, raw_text, is_quote_relevant)
    if trigger is None:
        return inquiry

    effective_year = reference_date.year if reference_date is not None else reference_year
    if effective_year is None:
        raise ValueError("llm_fallback_parse needs reference_date or reference_year")

    try:
        llm_out = provider.parse(
            raw_text=raw_text,
            reference_year=effective_year,
            trigger=trigger,
            tenant_id=tenant_id,
        )
    except LLMFallbackExhaustedError:
        return inquiry
    if llm_out is None:
        return inquiry
    return _merge_llm_into_inquiry(
        inquiry,
        llm_out,
        trigger,
        reference_date,
        keep_rule_booking=_is_filled_booking_form(inquiry, raw_text),
    )


def _llm_enabled(enabled: bool | None) -> bool:
    if enabled is not None:
        return enabled
    value = os.environ.get("LLM_ENABLED")
    return value is None or value.strip().lower() not in {"0", "false", "no", "off"}


def _select_trigger(
    inquiry: InquiryParseResult,
    raw_text: str,
    is_quote_relevant: bool,
) -> str | None:
    if _has_faq_booking_collision(raw_text):
        return TYPE_3_FAQ_BOOKING_COLLISION
    dates_complete = inquiry.dates.checkin_date is not None and inquiry.dates.checkout_date is not None
    if not dates_complete and _date_signal_present(raw_text):
        return TYPE_1_DATE_TRANSLATION
    if dates_complete and not is_quote_relevant:
        return TYPE_2_INTENT_JUDGMENT
    if not is_quote_relevant and _has_date_and_guests(inquiry):
        # A date AND a head count with no keyword the rules know: "8/15，16，
        # 17想訂6人" (live sandbox 2026-12-03) went silent -- no reply, no
        # LLM. Keyword lists can't fix it: in 726 real messages, 3 of the 4
        # 想訂/要訂 were "沒有要訂", "沒有說要訂", "要訂需先支付多少訂金".
        # The LLM judges; a "no" still ends in the owner push, never silence.
        return TYPE_2_INTENT_JUDGMENT
    if _has_unresolved_bbq_mention(raw_text, inquiry.bbq):
        return TYPE_5_BBQ_AMBIGUITY
    # Only the rule parser's OWN "genuinely unclassified" bucket -- reached
    # via 請問/想問/詢問/問一下 with no other keyword match at all (see
    # inquiry_intent.py) -- not "is_inquiry=False" chit-chat (你好/謝謝),
    # which never reaches here regardless of this check.
    if inquiry.intent.is_inquiry and inquiry.intent.inquiry_type == "unknown":
        return TYPE_6_UNCLASSIFIED_INQUIRY
    return None


def _has_date_and_guests(inquiry: InquiryParseResult) -> bool:
    has_date = inquiry.dates.checkin_date is not None or inquiry.dates.checkout_date is not None
    return has_date and inquiry.guests.guest_count is not None


def _has_unresolved_bbq_mention(raw_text: str, bbq: BbqParseResult) -> bool:
    if bbq.mentioned:
        return False
    text = _customer_words(normalize_for_parsing(raw_text))
    return any(term in text for term in _BBQ_TERMS)


def _date_signal_present(raw_text: str) -> bool:
    text = normalize_for_parsing(raw_text)
    return any(pattern.search(text) for pattern in _DATE_SIGNAL_PATTERNS)


def _customer_words(text: str) -> str:
    """A filled-in form's FIELD LABELS carry FAQ/BBQ words (寵物/烤肉) of their
    own; only the customer's answers say anything. Used wherever a keyword
    alone would send the message to the LLM (TYPE_3 here, TYPE_5 for BBQ --
    a blank 是否烤肉 field must not become an LLM guess at the BBQ fee; Codex
    review of 220f421, P1)."""
    return form_answers_only(text) if looks_like_structured_form_reply(text) else text


def _is_filled_booking_form(inquiry: InquiryParseResult, raw_text: str) -> bool:
    """A filled-in booking intake form the rules already called a booking.
    That form is the one WE send to customers who want to book, so an LLM
    "not a booking" there is a flip, not a judgment: on a form plus
    "想問假日包棟價格" DeepSeek said so in about half its runs, dropping the
    whole booking into FAQ (eval candidate_634; GPT-4o-mini did the same on
    candidate_517). Only OUR form counts, not any "label: value" text (Codex
    review of 94aa9b9, P1). Plain text keeps honoring the LLM's rejection -- see
    docs/design_llm_no_guess_2026-12.md."""
    rule_says_booking = inquiry.intent.is_inquiry and inquiry.intent.inquiry_type in _QUOTE_RELEVANT_INTENTS
    return rule_says_booking and looks_like_booking_intake_form(normalize_for_parsing(raw_text))


def _has_faq_booking_collision(raw_text: str) -> bool:
    text = normalize_for_parsing(raw_text)
    dates = parse_stay_dates(text)
    has_date = dates.checkin_date is not None or dates.checkout_date is not None
    faq_matches = [
        match
        for match in match_all_faq_topics(_customer_words(text))
        if not (match.topic == "checkout" and has_date)
    ]
    if not faq_matches:
        return False
    has_guests = parse_guest_counts(text).guest_count is not None
    return has_date or has_guests


def _merge_llm_into_inquiry(
    inquiry: InquiryParseResult,
    llm_out: LLMOutput,
    trigger: str,
    reference_date: date | None = None,
    *,
    keep_rule_booking: bool = False,
) -> InquiryParseResult:
    if trigger == TYPE_3_FAQ_BOOKING_COLLISION:
        return _merge_collision_judgment(inquiry, llm_out, reference_date, keep_rule_booking=keep_rule_booking)
    if trigger == TYPE_5_BBQ_AMBIGUITY:
        # The bbq verdict is a direct answer to a direct question ("does
        # this customer want BBQ"), not a slot whose validity depends on
        # THIS message establishing overall booking intent -- unlike
        # TYPE_1/2's dates/guests, which really would be spurious if the
        # LLM says this isn't a booking at all (a business meeting
        # mentioning dates). Merge it before the is_booking_intent
        # rejection below can discard it. Codex review (P1): an explicit
        # decline (wants_bbq=False) paired with is_booking_intent=False was
        # being silently dropped -- mentioned stayed False, so it couldn't
        # clear a stale wants_bbq=True from an earlier turn.
        inquiry = inquiry.model_copy(update={"bbq": _merge_bbq(inquiry.bbq, llm_out)})
    if trigger == TYPE_6_UNCLASSIFIED_INQUIRY and llm_out.intent == "faq":
        # Same reasoning as the TYPE_5 bbq merge above, one level up: a
        # coherent LLM response naturally pairs intent="faq" with
        # is_booking_intent=false, which the rejection branch below would
        # otherwise return through BEFORE this trigger's whole point --
        # reclassifying a genuinely-unclassified message -- ever takes
        # effect, leaving it "unknown" and the customer with no reply.
        # Codex review (P2, second pass): the first fix only handled
        # is_booking_intent left null, not the far more likely case where
        # the LLM explicitly confirms it isn't a booking.
        merged = _merge_slots(inquiry, llm_out, reference_date)
        updates: dict = {"intent": InquiryIntentResult(is_inquiry=True, inquiry_type="faq")}
        if llm_out.is_booking_intent is False:
            # The flag's contract (see _reject_booking_intent) is "the LLM
            # explicitly said this isn't a booking", independent of what we
            # then do with the intent classification -- still record it,
            # or InquiryService's log payload reports no rejection even
            # though the provider gave one. Codex review (P2, third pass).
            updates["llm_rejected_booking_intent"] = True
        merged = merged.model_copy(update=updates)
        return _recompute_flags(merged)
    if llm_out.is_booking_intent is False and not keep_rule_booking:
        return _reject_booking_intent(inquiry)
    if llm_out.needs_clarification:
        clarified = _maybe_upgrade_intent(inquiry, llm_out)
        clarified = clarified.model_copy(
            update={
                "needs_clarification": True,
                "clarification_reason": llm_out.clarification_reason,
            }
        )
        return _recompute_flags(clarified)

    merged = _merge_slots(inquiry, llm_out, reference_date)
    merged = _maybe_upgrade_intent(merged, llm_out)
    return _recompute_flags(merged)


def _reject_booking_intent(inquiry: InquiryParseResult) -> InquiryParseResult:
    """Applies regardless of trigger -- TYPE_1_DATE_TRANSLATION can also
    return resolved dates alongside an explicit is_booking_intent=False (e.g.
    "會議安排下週五到下週日", a business meeting, not a stay), and trusting
    those dates as booking slots would be exactly as wrong as trusting a
    TYPE_2 rejection's slots. Never touches dates/guests/pets -- only
    downgrades intent, and only when the RULE parser had already called this
    quote-relevant (e.g. TYPE_1 firing on an already-"price"-classified
    message with incomplete dates): a rule intent that was already
    non-quote-relevant (unknown, faq, ...) is left exactly as the rule parser
    set it, never forced to "unknown". Always records the rejection so
    callers like ConversationStateService can tell a CONFIRMED rejection
    apart from a genuinely unjudged "unknown". Codex review of commits
    0027fec, fceb69e, and fd603d6 (all P2)."""
    updates: dict = {"llm_rejected_booking_intent": True}
    was_quote_relevant = inquiry.intent.is_inquiry and inquiry.intent.inquiry_type in _QUOTE_RELEVANT_INTENTS
    if was_quote_relevant:
        updates["intent"] = InquiryIntentResult(is_inquiry=False, inquiry_type="unknown")
    # Recompute missing_fields/can_preliminarily_quote too -- otherwise a
    # downgraded intent keeps the stale quote-only missing_fields list from
    # when it was still quote-relevant. Codex review of commit 5565677 (P2).
    return _recompute_flags(inquiry.model_copy(update=updates))


def _merge_collision_judgment(
    inquiry: InquiryParseResult,
    llm_out: LLMOutput,
    reference_date: date | None = None,
    *,
    keep_rule_booking: bool = False,
) -> InquiryParseResult:
    # Slots are merged here too now (Spencer's request, alongside TYPE_5/6):
    # this trigger's prompt used to tell the LLM to leave every slot null
    # ("不做欄位抽取") since the ONLY job was resolving the FAQ-vs-booking
    # classification conflict -- discarding whatever the same LLM call could
    # have told us about dates/guests/pets/bbq. The prompt now asks for full
    # extraction on this trigger too, so use it the same way TYPE_1/2/5/6 do.
    judgment = _collision_booking_judgment(llm_out)
    if judgment is False and keep_rule_booking:
        judgment = None  # keep the rule's booking intent; see _is_filled_booking_form
    merged = inquiry.model_copy(
        update={"llm_detected_intents": list(llm_out.intents)}
    )
    merged = _merge_slots(merged, llm_out, reference_date)
    if judgment is None:
        return _recompute_flags(merged)
    if judgment:
        mapped = _map_llm_intent(llm_out.intent) or "availability"
        merged = merged.model_copy(
            update={
                "intent": InquiryIntentResult(
                    is_inquiry=True,
                    inquiry_type=mapped,
                )
            }
        )
    else:
        merged = merged.model_copy(
            update={
                "intent": InquiryIntentResult(
                    is_inquiry=True,
                    inquiry_type="faq",
                )
            }
        )
    return _recompute_flags(merged)


def _collision_booking_judgment(llm_out: LLMOutput) -> bool | None:
    if llm_out.is_booking_intent is not None:
        return llm_out.is_booking_intent
    if llm_out.intent in ("price", "availability", "booking"):
        return True
    if llm_out.intent == "faq":
        return False
    return None


def _merge_slots(
    inquiry: InquiryParseResult,
    llm_out: LLMOutput,
    reference_date: date | None = None,
) -> InquiryParseResult:
    return inquiry.model_copy(
        update={
            "dates": _merge_dates(inquiry.dates, llm_out, reference_date),
            "guests": _merge_guests(inquiry.guests, llm_out),
            "pets": _merge_pets(inquiry.pets, llm_out),
            "bbq": _merge_bbq(inquiry.bbq, llm_out),
        }
    )


def _drop_if_already_past(value: str | None, reference_date: date | None) -> str | None:
    """Decline an LLM date that has already been and gone.

    An LLM date outranks the rule parser's (see below), which is what a "下週五"
    style phrase needs. But a stay cannot be booked into the past, so a past
    date is certainly wrong and must not win. This only declines -- it never
    invents or shifts a date -- so the rule parser's own value stands, and a
    customer who really said 今年 still keeps the past date they asked about
    (date_parser leaves explicit year words alone).
    """
    if value is None or reference_date is None:
        return value
    return None if date.fromisoformat(value) < reference_date else value


def _merge_dates(
    dates: DateParseResult,
    llm_out: LLMOutput,
    reference_date: date | None = None,
) -> DateParseResult:
    if dates.unresolved_reason is not None:
        # The rules saw these dates and deliberately left the stay open so the
        # reply asks (see DateParseResult.unresolved_reason). Filling it here
        # is the LLM guessing -- design_llm_no_guess_2026-12.md, root cause A.
        return dates
    checkin = (
        _drop_if_already_past(_valid_iso_date_or_none(llm_out.checkin_date), reference_date)
        or dates.checkin_date
    )
    checkout = (
        _drop_if_already_past(_valid_iso_date_or_none(llm_out.checkout_date), reference_date)
        or dates.checkout_date
    )
    nights = _nights_between(checkin, checkout)
    return dates.model_copy(
        update={
            "checkin_date": checkin,
            "checkout_date": checkout,
            "nights": nights,
            "confidence": "high" if nights is not None else dates.confidence,
            "missing_fields": _date_missing_fields(checkin, checkout),
        }
    )


def _merge_guests(guests: GuestCountParseResult, llm_out: LLMOutput) -> GuestCountParseResult:
    if guests.unresolved_reason is not None:
        # "8~12人" / "20左右": the rules deliberately ask for a firm count; the
        # LLM picked 8 on one run and 12 on the next (eval failure_681).
        return guests
    adult = _valid_count_or_none(llm_out.adult_count, guests.adult_count)
    child = _valid_count_or_none(llm_out.child_count, guests.child_count)
    infant = _valid_count_or_none(llm_out.infant_count, guests.infant_count)
    guest_count = _guest_count(adult, child, guests.guest_count, llm_out)
    return guests.model_copy(
        update={
            "adult_count": adult,
            "child_count": child,
            "infant_count": infant,
            "guest_count": guest_count,
            "confidence": "high" if guest_count is not None or infant is not None else guests.confidence,
            "needs_child_confirmation": child is not None,
            "needs_infant_confirmation": infant is not None,
        }
    )


def _merge_pets(pets: PetParseResult, llm_out: LLMOutput) -> PetParseResult:
    # The rules saw a pet but no count ("寵物：四個月小狗") and ask how many; the
    # LLM's count there is an inference (it said 1), not something the customer
    # wrote (eval failure_402). Only the count is protected -- has_pet still merges.
    llm_pet_count = None if pets.needs_pet_count_confirmation else llm_out.pet_count
    if llm_pet_count == 0 and not pets.mentioned:
        # A zero the rules never heard is the model's default, not the customer
        # saying "no pets" -- taking it would zero a stored count on a turn about
        # something else (Codex review of 93636c9, P1).
        llm_pet_count = None
    pet_count = _valid_count_or_none(llm_pet_count, pets.pet_count)
    has_pet = llm_out.has_pet if isinstance(llm_out.has_pet, bool) else pets.has_pet
    if llm_pet_count is not None:
        has_pet = pet_count is not None and pet_count > 0
    # mentioned drives the log's tri-state and so whether the state slots are
    # touched at all. Without it an LLM-found pet ("帶我家柯基" -> has_pet=True,
    # pet_count=1) was logged as "never mentioned" and the state kept has_pet
    # False next to pet_count 1 -- a pet fee that could go uncharged. Deliberately
    # one-sided: an LLM has_pet=False alone does NOT count, so a turn about
    # something else (a date change) can never wipe a pet the customer stated
    # earlier just because the model filled false instead of null.
    mentioned = pets.mentioned or llm_out.has_pet is True or llm_pet_count is not None
    return pets.model_copy(
        update={
            "has_pet": has_pet,
            "pet_count": pet_count,
            "needs_pet_count_confirmation": has_pet and pet_count is None,
            "mentioned": mentioned,
        }
    )


def _merge_bbq(bbq: BbqParseResult, llm_out: LLMOutput) -> BbqParseResult:
    # Same tri-state contract as _merge_pets: None means the LLM wasn't asked
    # or couldn't tell (leave the rule parser's result alone -- it may have
    # already resolved this via a pattern LLM wasn't even consulted about);
    # True/False is an explicit statement THIS turn and overwrites.
    if not isinstance(llm_out.wants_bbq, bool):
        return bbq
    return bbq.model_copy(update={"wants_bbq": llm_out.wants_bbq, "mentioned": True})


def _valid_iso_date_or_none(value: str | None) -> str | None:
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        return None
    try:
        date.fromisoformat(value)
    except ValueError:
        return None
    return value


def _valid_count_or_none(value: int | None, fallback: int | None) -> int | None:
    if value is None:
        return fallback
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return fallback
    return value


def _guest_count(
    adult: int | None,
    child: int | None,
    existing: int | None,
    llm_out: LLMOutput,
) -> int | None:
    if llm_out.adult_count is not None or llm_out.child_count is not None:
        return (adult or 0) + (child or 0)
    return existing


def _nights_between(checkin: str | None, checkout: str | None) -> int | None:
    if checkin is None or checkout is None:
        return None
    delta_days = (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days
    return delta_days if delta_days > 0 else None


def _date_missing_fields(checkin: str | None, checkout: str | None) -> list[str]:
    missing = []
    if checkin is None:
        missing.append("checkin_date")
    if checkout is None:
        missing.append("checkout_date")
    return missing


def _maybe_upgrade_intent(
    inquiry: InquiryParseResult,
    llm_out: LLMOutput,
) -> InquiryParseResult:
    # TYPE_6's "faq" classification is handled earlier in
    # _merge_llm_into_inquiry (before the is_booking_intent rejection check
    # this function is called after), not here -- see that function's
    # comment for why. This function only ever upgrades to the three
    # quote-relevant intents.
    mapped_intent = _map_llm_intent(llm_out.intent)
    if mapped_intent is None and llm_out.is_booking_intent is True:
        mapped_intent = "booking_question"
    if mapped_intent not in _QUOTE_RELEVANT_INTENTS:
        return inquiry
    return inquiry.model_copy(
        update={
            "intent": InquiryIntentResult(
                is_inquiry=True,
                inquiry_type=mapped_intent,
            )
        }
    )


def _map_llm_intent(intent: str | None) -> str | None:
    if intent == "booking":
        return "booking_question"
    if intent in _QUOTE_RELEVANT_INTENTS:
        return intent
    return None


def _recompute_flags(inquiry: InquiryParseResult) -> InquiryParseResult:
    quote_relevant = inquiry.intent.is_inquiry and inquiry.intent.inquiry_type in _QUOTE_RELEVANT_INTENTS
    missing_fields = _missing_fields(inquiry) if quote_relevant else []
    can_quote = _can_preliminarily_quote(inquiry, quote_relevant)
    return inquiry.model_copy(
        update={
            "missing_fields": missing_fields,
            "can_preliminarily_quote": can_quote,
        }
    )


def _missing_fields(inquiry: InquiryParseResult) -> list[str]:
    return compute_missing_fields(
        checkin_date=inquiry.dates.checkin_date,
        checkout_date=inquiry.dates.checkout_date,
        guest_count=inquiry.guests.guest_count,
        has_pet=inquiry.pets.has_pet,
        pet_count=inquiry.pets.pet_count,
    )


def _can_preliminarily_quote(inquiry: InquiryParseResult, quote_relevant: bool) -> bool:
    return (
        quote_relevant
        and inquiry.dates.checkin_date is not None
        and inquiry.dates.checkout_date is not None
        and inquiry.dates.nights is not None
        and inquiry.dates.nights > 0
        and inquiry.guests.guest_count is not None
        and (not inquiry.pets.has_pet or inquiry.pets.pet_count is not None)
    )


def judge_state_continuation(
    *,
    state: dict,
    raw_text: str,
    reference_year: int,
    tenant_id: int,
    provider: LLMProvider | None,
    enabled: bool | None = None,
) -> bool | None:
    """Single-purpose judgment for an open (in_progress) conversation_states row:
    given what's already known and still missing, is this new message still
    trying to continue that booking conversation, or has the customer moved on
    to something else? Returns None (never a guess) when the LLM is disabled,
    unavailable, or fails -- callers must treat None as "keep today's
    rule-based behavior unchanged", never as a false negative.

    Does NOT extract slots and does not touch reply text, pricing, or the
    state machine itself -- the caller alone decides what to do with the
    True/False/None verdict."""
    if not _llm_enabled(enabled) or provider is None:
        return None
    try:
        llm_out = provider.parse(
            raw_text=_state_continuation_context_text(state, raw_text),
            reference_year=reference_year,
            trigger=TYPE_4_STATE_CONTINUATION_JUDGMENT,
            tenant_id=tenant_id,
        )
    except LLMFallbackExhaustedError:
        return None
    if llm_out is None:
        return None
    return llm_out.is_booking_intent


def _state_continuation_context_text(state: dict, raw_text: str) -> str:
    guest_count = (state.get("adult_count") or 0) + (state.get("child_count") or 0)
    known_parts = []
    if state.get("checkin_date"):
        known_parts.append(f"入住 {state['checkin_date']}")
    if state.get("checkout_date"):
        known_parts.append(f"退房 {state['checkout_date']}")
    if guest_count:
        known_parts.append(f"人數 {guest_count}")
    if state.get("has_pet"):
        known_parts.append("有寵物")
    missing_parts = []
    if not state.get("checkin_date") or not state.get("checkout_date"):
        missing_parts.append("入住/退房日期")
    if not guest_count:
        missing_parts.append("人數")
    if state.get("room_count") is None:
        missing_parts.append("房數")
    known_summary = "、".join(known_parts) if known_parts else "尚無"
    missing_summary = "、".join(missing_parts) if missing_parts else "無"
    return (
        f"[訂房對話已知資訊:{known_summary};還缺:{missing_summary}]\n"
        f"客人最新一句話:{raw_text}"
    )


# A room-count answer names a number, or "all of them" ("全部" -- the real
# case in docs/case_study_room_count_answer_2026-09-30.md).
# Only room-bound words: a bare 都要/所有/一 also appears in "烤肉跟早餐都要",
# "所有人都不吃牛", "一起" (Codex review of 22e4626).
_ROOM_ANSWER_SIGNAL = re.compile(
    r"\d"
    r"|[一二兩三四五六七八九十]+\s*個?\s*(?:間|房)"
    r"|^\s*[一二兩三四五六七八九十]+\s*個?\s*$"
    r"|全部|全開|都開|整棟|包棟|全包|所有的?房|房間?都要|全要開"
)


def judge_room_count_answer(
    *,
    state: dict,
    raw_text: str,
    total_rooms: int,
    reference_year: int,
    tenant_id: int,
    provider: LLMProvider | None,
    enabled: bool | None = None,
    has_stray_date: bool = False,
) -> int | None:
    """Read how many rooms the customer means, when the open state has just
    asked for a room count. Returns None (never a guess) when the LLM is off,
    unavailable, fails, or answers outside 1..total_rooms -- callers treat None
    as "the rules alone decide", which at worst re-asks the question.

    has_stray_date: the rules also read a date in this answer that doesn't
    match the booking ("4/4 2間可以嗎" -- two 4-person rooms, or 4 April?).
    The rules can't tell, so the LLM always decides, with the booking's dates
    in view; the caller hands over to a person when this returns None.

    Returns ONLY a room count: guest counts, dates and everything else in the
    LLM output are ignored, so this can never rewrite what the state already
    holds. Pricing, capacity checks and the reply all stay rule-based."""
    if not _llm_enabled(enabled) or provider is None or total_rooms <= 0:
        return None
    text = normalize_for_parsing(raw_text)
    if count_room_mentions(text) == 1 and not has_stray_date:
        # ONE explicit "N間/N房" is unambiguous: "如果開4/4兩間呢" = 2. The LLM
        # is for what the rules can't read ("全部", or several room figures
        # like "4人2間 2人2間"); on "如果開4/42間呢" Gemini answered 4 (live
        # sandbox 2026-12-03).
        ruled = parse_room_count(text)
        if ruled is not None and 1 <= ruled <= total_rooms:
            return ruled
    answer = judge_question_answer(
        question=MISSING_ROOM_COUNT_MESSAGE,
        facts=_room_count_facts(state, total_rooms, with_dates=has_stray_date),
        raw_text=raw_text,
        reference_year=reference_year,
        tenant_id=tenant_id,
        provider=provider,
        enabled=enabled,
    )
    if answer is None or answer.answer != "value" or answer.room_count is None:
        return None
    room_count = answer.room_count
    if not 1 <= room_count <= total_rooms:
        return None
    return room_count if room_count_backed_by_text(room_count, raw_text) else None


def room_count_backed_by_text(room_count: int, raw_text: str) -> bool:
    """The guards on any room count the LLM reads from a reply."""
    text = normalize_for_parsing(raw_text)
    if not _ROOM_ANSWER_SIGNAL.search(text):
        # No number and no "all of them" in the message: the LLM is inventing
        # a room count (eval candidate_25/26 -- a BBQ answer came back as "2
        # rooms"). Same "don't guess" rule as the slot merge; the question is
        # asked again instead.
        return False
    # "4/4 2間" read as 4 rooms contradicts the "2間" the customer wrote:
    # rules and LLM disagree, so nobody guesses (Codex review of 4a6fc57).
    return count_room_mentions(text) != 1 or parse_room_count(text) == room_count


def _room_count_facts(state: dict, total_rooms: int, *, with_dates: bool = False) -> str:
    guests = []
    if state.get("adult_count"):
        guests.append(f"{state['adult_count']} 大")
    if state.get("child_count"):
        guests.append(f"{state['child_count']} 小")
    guest_summary = " ".join(guests) if guests else "未知"
    facts = f"本館共 {total_rooms} 間房;已知人數:{guest_summary}"
    if with_dates:
        facts += (
            f";已知日期:{state.get('checkin_date')} 到 {state.get('checkout_date')}。"
            "客人這句話裡像「4/4」的寫法可能是日期,也可能是每間房住幾人(4/4 = 兩間各住 4 人,"
            "這不是房數 4)。客人如果明寫了幾間(例如「2間」),就以明寫的間數為準回 value;"
            "沒寫幾間又看不出來,就回 unclear"
        )
    return facts


@dataclass(frozen=True)
class QuestionAnswer:
    """The LLM's reading of a reply to the bot's own question. Only a label
    and at most one number -- never text, prices or state. Callers apply the
    range / contradiction guards for the question they asked."""

    answer: str  # yes | no | value | unrelated | unclear
    room_count: int | None = None
    stay_choice: int | None = None


def judge_question_answer(
    *,
    question: str,
    facts: str,
    raw_text: str,
    reference_year: int,
    tenant_id: int,
    provider: LLMProvider | None,
    enabled: bool | None = None,
) -> QuestionAnswer | None:
    """None when the LLM is off, unavailable, fails, or returns no usable
    label -- callers treat that like "unclear" (ask again; the repeat-question
    safety net hands over after two asks). Never guesses on its own."""
    if not _llm_enabled(enabled) or provider is None:
        return None
    try:
        llm_out = provider.parse(
            raw_text=f"[系統剛問客人:「{question}」。{facts}]\n客人的回答:{raw_text}",
            reference_year=reference_year,
            trigger=TYPE_8_QUESTION_ANSWER,
            tenant_id=tenant_id,
        )
    except LLMFallbackExhaustedError:
        return None
    if llm_out is None or llm_out.answer is None:
        return None
    return QuestionAnswer(
        answer=llm_out.answer,
        room_count=_positive_int_or_none(llm_out.room_count),
        stay_choice=_positive_int_or_none(llm_out.stay_choice),
    )


def _positive_int_or_none(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        return None
    return value


def triage_message(
    *,
    raw_text: str,
    reference_year: int,
    tenant_id: int,
    provider: LLMProvider | None,
    enabled: bool | None = None,
) -> MessageTriage | None:
    """The LLM's labels for this message. None for every failure (LLM off,
    unavailable, bad output): no urgency beyond the keywords, no handover --
    today's behaviour. A non-boolean is_urgent is "not urgent"."""
    if not _llm_enabled(enabled) or provider is None:
        return None
    try:
        llm_out = provider.parse(
            raw_text=raw_text,
            reference_year=reference_year,
            trigger=TYPE_9_MESSAGE_TRIAGE,
            tenant_id=tenant_id,
        )
    except LLMFallbackExhaustedError:
        return None
    if llm_out is None:
        return None
    urgency = None
    if llm_out.is_urgent is True:
        urgency = UrgencyDetectionResult(
            is_urgent=True, matched_keywords=[], category=llm_out.urgency_category or "other"
        )
    return MessageTriage(
        urgency=urgency, requests=tuple(llm_out.requests), pet_species=tuple(llm_out.pet_species)
    )
