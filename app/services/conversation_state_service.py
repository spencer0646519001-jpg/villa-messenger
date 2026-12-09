"""
ConversationStateService — accumulate multi-turn inquiry slots into
conversation_states (STAGE B).

On each inbound message it merges the message's parsed slots into the user's
active conversation state so memory accumulates across turns. STAGE B records
state ONLY — it does not change what the bot replies (that is STAGE C).

Two-tier policy (the goldfish-memory fix):
  - OPEN (create) a state when the message is a quote-relevant inquiry, OR when
    it states a full checkin+checkout date range on its own -- a date range is
    strong enough booking-slot evidence to start tracking even when the
    message's own intent classification stays ambiguous (e.g. a reply like "是
    的\n訂8/2～8/4兩晚的" mid-conversation), so those dates aren't silently
    discarded for lack of anywhere to land. Pure chatter ("hi") still never
    creates a state.
  - UPDATE an existing active state from ANY slot-bearing follow-up, regardless
    of whether that message independently classifies as an inquiry — so a bare
    "4 adults" reply still fills the open state.
  - SUPERSEDE (expire the old row, open a fresh one) instead of merging when a
    message restates a full checkin+checkout range that differs from the
    stored one AND a guest count that differs from the stored one -- two
    independent slots changing together is the signal that this is a
    different booking, not a correction to the same one (e.g. "另一組日期
    7/11-12 10人可以嗎" after an 8-adult/2-child state was already open for a
    different date). A date-only correction, or a restatement whose guest
    count still matches what's already stored, updates in place like normal
    -- so "還是同一群人,只是想確認另一組日期行不行" never loses room_count/
    pet info it never re-stated. Never edits a row in place to CLEAR a slot;
    old state is preserved (status=expired), not deleted.
  - A message with no booking slots and no active state is a no-op (and a
    no-slot message against an active state does NOT refresh its TTL).

Unlike InquiryService (which is forbidden the repository layer), this service
MAY import repositories: it is the seam that keeps the webhook route thin.
"""

import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.domain.guest_count_parser import has_labeled_guest_count
from app.domain.inquiry_completeness import compute_missing_fields
from app.domain.inquiry_decision import InquiryDecision
from app.domain.log_payload_to_state_slots import log_payload_to_state_slots
from app.domain.pet_parser import parse_pet_count_answer
from app.domain.room_count_parser import (
    count_room_mentions,
    parse_plain_room_count_answer,
    parse_room_count_answer,
)
from app.domain.text_normalizer import normalize_for_parsing
from app.repositories.conversation_state_repository import ConversationStateRepository
from app.schemas import InboundMessage

# Single source of truth for which intents are worth tracking; imported (not
# re-declared) so this create-gate cannot drift from the service's quote gate.
from app.services.inquiry_service import _QUOTE_RELEVANT_INTENTS

logger = logging.getLogger(__name__)

# (message, active state, has_stray_date=False) -> room count the customer
# means, or None. Wired to
# the LLM by the webhook route (llm_fallback.judge_room_count_answer); None
# whenever the LLM is off or unsure, so the rules below stay the fallback.
RoomCountResolver = Callable[..., "int | None"]

# Set (in-hand only, never stored) on the row record() returns when the
# room-count answer couldn't be read: compose_turn hands over to the owner.
ROOM_ANSWER_UNCLEAR = "room_answer_unclear"

# Set (in-hand only) when a follow-up right after a quote asks about the
# booking but adds nothing: compose_turn hands over to the owner.
FOLLOW_UP_NEEDS_OWNER = "follow_up_needs_owner"

# How long after a quote a follow-up still continues it (the eval's session
# gap; docs/design_requote_after_quote_2026-12.md).
CONTINUE_AFTER_QUOTE_HOURS = 6

# A bare "N人" in a message that also talks about rooms is a room type
# ("4人2間" = two 4-person rooms), not a new headcount -- unless the message
# states the headcount with a bound label ("10大2小", "大人8位"); see
# guest_count_parser.has_labeled_guest_count.
_GUEST_SLOT_KEYS = ("adult_count", "child_count", "infant_count")


# Booking slots that count as "this message carried information". intent and
# last_message_text are excluded: they are present on essentially every message.
_SLOT_KEYS = (
    "checkin_date",
    "checkout_date",
    "adult_count",
    "child_count",
    "infant_count",
    "room_count",
    "pet_count",
    "has_pet",
    "wants_bbq",
)

# Column template for a freshly-created row, so the in-hand merged row mirrors a
# real DB row's shape (every column present, None when absent) -- STAGE C reads
# these keys directly. id is filled in by _open_if_inquiry.
_EMPTY_STATE_ROW: dict = {
    "id": None,
    "status": "in_progress",
    "intent": None,
    "checkin_date": None,
    "checkout_date": None,
    "adult_count": None,
    "child_count": None,
    "infant_count": None,
    "room_count": None,
    "pet_count": None,
    "has_pet": False,
    "wants_bbq": False,
    "last_message_text": None,
    "accumulated_while_off": False,
    "last_off_mode_update_at": None,
}


class ConversationStateService:
    def __init__(
        self,
        repo: ConversationStateRepository,
        room_count_resolver: RoomCountResolver | None = None,
        now_provider: Callable[[], datetime] | None = None,
    ) -> None:
        """now_provider stamps last_off_mode_update_at. Production leaves it
        unset (wall clock); the eval replays a conversation hours long in
        seconds and passes the replayed message time, or the composer's
        "stale off-mode context" check could never fire there (eval
        candidate_10)."""
        self._repo = repo
        self._room_count_resolver = room_count_resolver
        self._now = now_provider or (lambda: datetime.now(timezone.utc))

    def record(self, *, message: InboundMessage, decision: InquiryDecision) -> dict | None:
        """Merge this message's slots into the user's active state (or open one)."""
        # Returns the merged in_progress row (or None) so STAGE C drives the reply
        # from the ACCUMULATED slots; assembled in-hand (mirrors the repo COALESCE),
        # no extra query.
        identity = _state_identity(message)
        self._repo.expire_stale_for_user(**identity)
        slots = log_payload_to_state_slots(decision.log_payload)
        off_kwargs = _off_flag_kwargs(decision, self._now())
        active = self._repo.get_active_for_user(**identity)
        if active is not None:
            return self._update_active(message, active, slots, off_kwargs)
        quoted = self._just_quoted(identity)
        if quoted is not None:
            return self._continue_after_quote(message, decision, quoted, slots, off_kwargs)
        return self._open_if_inquiry(message, decision, slots, off_kwargs)

    def _just_quoted(self, identity: dict) -> dict | None:
        since = (self._now() - timedelta(hours=CONTINUE_AFTER_QUOTE_HOURS)).isoformat()
        return self._repo.get_continuable(**identity, since=since)

    def _continue_after_quote(
        self, message: InboundMessage, decision: InquiryDecision, quoted: dict, slots: dict, off_kwargs: dict
    ) -> dict | None:
        # A follow-up right after a quote ("那兩間呢", new dates) is about that
        # quote: start from its slots (docs/design_requote_after_quote_2026-12.md).
        text = normalize_for_parsing(message.text)
        room_figures = count_room_mentions(text)
        _drop_room_type_headcount(slots, text)  # "4人2間": a room type, not the party
        if not self._has_slot(slots) and room_figures == 0:
            return _nothing_new_after_quote(decision, slots, quoted)
        several = self._settle_several_room_figures(message, slots, quoted)
        if _is_fresh_full_date_range(slots, quoted):
            return self._create_state(message, slots, off_kwargs)
        carried = {key: quoted[key] for key in ("intent", *_SLOT_KEYS)}
        merged = {**carried, **_drop_none(_guard_intent_downgrade(slots, quoted))}
        if several:  # unread stays unread: the quoted room count is not carried over
            merged["room_count"] = slots["room_count"]
        return self._create_state(message, merged, off_kwargs)

    def _update_active(self, message: InboundMessage, active: dict, slots: dict, off_kwargs: dict) -> dict:
        fresh = _is_fresh_full_date_range(slots, active)
        if fresh or not _is_waiting_for_room_count(active):  # else it is read as that answer below
            self._settle_several_room_figures(message, slots, active)
        if fresh:
            return self._supersede_with_fresh_state(message, active, slots, off_kwargs)
        if self._fill_contextual_room_count(slots, active, message):
            # Nothing is written: the owner takes over from the state as it was.
            return {**active, ROOM_ANSWER_UNCLEAR: True}
        self._fill_contextual_pet_count(slots, active, message.text)
        slots = _guard_intent_downgrade(slots, active)
        if not self._has_slot(slots):
            return active
        self._repo.update_slots(
            tenant_id=message.tenant_id, state_id=active["id"], **slots, **off_kwargs
        )
        return _merge_row(active, {**slots, **off_kwargs})

    def _supersede_with_fresh_state(
        self, message: InboundMessage, active: dict, slots: dict, off_kwargs: dict
    ) -> dict:
        create_kwargs = {**slots, **_drop_none(off_kwargs)}
        state_id = self._repo.supersede(
            tenant_id=message.tenant_id,
            platform=message.platform,
            platform_user_id=message.platform_user_id,
            old_state_id=active["id"],
            **create_kwargs,
        )
        return _merge_row({**_EMPTY_STATE_ROW, "id": state_id}, create_kwargs)

    def mark_completed(self, *, tenant_id: int, state_id: int, completed_by: str | None = None) -> None:
        """Flip a state to completed (STAGE C, after a quote is sent)."""
        self._repo.mark_completed(
            tenant_id=tenant_id, state_id=state_id,
            completed_by=completed_by, completed_at=self._now().isoformat(),
        )

    def record_question(self, *, tenant_id: int, state_id: int, key: str, repeats: int) -> None:
        """After the reply went out: which question it asked, how many times in a row."""
        self._repo.record_question(tenant_id=tenant_id, state_id=state_id, key=key, repeats=repeats)

    def clear_accumulated_while_off(self, *, tenant_id: int, state_id: int) -> None:
        """Best-effort: called after the reply composer shows the Layer 2
        reconfirmation nudge once, so the next turn is treated as fresh."""
        self._repo.clear_accumulated_while_off(tenant_id=tenant_id, state_id=state_id)

    def _open_if_inquiry(
        self, message: InboundMessage, decision: InquiryDecision, slots: dict, off_kwargs: dict
    ) -> dict | None:
        if not _should_open(decision, slots):
            return None
        self._settle_several_room_figures(message, slots)
        return self._create_state(message, slots, off_kwargs)

    def _settle_several_room_figures(self, message: InboundMessage, slots: dict, state: dict | None = None) -> bool:
        # Several room figures in one message ("兩人房兩間+4人房兩間", the
        # 2026-09-30 incident "4人2間 2人2間"): the rules' first "N間" is a
        # guess, and so is a sum. The LLM reads the room count, or it is asked.
        text = normalize_for_parsing(message.text)
        if count_room_mentions(text) > 1:
            _drop_room_type_headcount(slots, text)  # "兩人房": a room type, not the party
            known = {**(state or {}), **_drop_none(slots), "room_count": None}
            slots["room_count"] = self._resolve_room_count(message, known)
            return True
        return False

    def _create_state(self, message: InboundMessage, slots: dict, off_kwargs: dict) -> dict:
        create_kwargs = {**slots, **_drop_none(off_kwargs)}
        state_id = self._repo.create(
            tenant_id=message.tenant_id,
            platform=message.platform,
            platform_user_id=message.platform_user_id,
            **create_kwargs,
        )
        return _merge_row({**_EMPTY_STATE_ROW, "id": state_id}, create_kwargs)

    def _has_slot(self, slots: dict) -> bool:
        return any(slots.get(key) is not None for key in _SLOT_KEYS)

    def _fill_contextual_room_count(self, slots: dict, active: dict, message: InboundMessage) -> bool:
        # Returns True when the answer can't be read and a person should take over.
        # The open state just asked how many rooms. Real incident (2026-09-30):
        # 8大4小 -> 「全部」 went unread and 「4人2間 2人2間」 became 4大4小 in
        # 2 rooms, because parse_room_count took the first "2間" and the bare
        # "4人" overwrote the stored adults. So only a plain answer ("4",
        # "開3房") is trusted to the rules; anything else goes to the LLM for
        # the room count alone, and the rules fall back to re-asking.
        if not _is_waiting_for_room_count(active):
            return False
        text = normalize_for_parsing(message.text)
        _drop_room_type_headcount(slots, text)
        if _has_stray_date(slots, active):
            return self._room_answer_with_stray_date(slots, active, message)
        resolved = _plain_room_count_answer(text)
        if resolved is None:
            resolved = self._resolve_room_count(message, active)
        if resolved is not None:
            slots["room_count"] = resolved
        elif count_room_mentions(text) > 1:
            # Several room figures and no LLM verdict: summing them is a guess.
            # Leave room_count unset so the question is asked again.
            slots["room_count"] = None
        return False

    def _room_answer_with_stray_date(self, slots: dict, active: dict, message: InboundMessage) -> bool:
        # "4/4 2間可以嗎" (live sandbox 2026-12-03): a room layout or 4 April?
        # Not another phrasing rule: the LLM reads it with the booking's dates
        # in view, and if it can't, a person does (True).
        resolved = self._resolve_room_count(message, active, has_stray_date=True)
        slots["checkin_date"] = slots["checkout_date"] = None
        slots["room_count"] = resolved
        return resolved is None

    def _resolve_room_count(self, message: InboundMessage, active: dict, has_stray_date: bool = False) -> int | None:
        if self._room_count_resolver is None:
            return None
        try:
            if has_stray_date:
                return self._room_count_resolver(message, active, has_stray_date=True)
            return self._room_count_resolver(message, active)
        except Exception:  # noqa: BLE001 -- the LLM must NEVER break state recording
            logger.warning("Room-count LLM resolution failed", exc_info=True)
            return None

    def _fill_contextual_pet_count(self, slots: dict, active: dict, text: str) -> None:
        if slots.get("pet_count") is not None or not _is_waiting_for_pet_count(active):
            return
        slots["pet_count"] = parse_pet_count_answer(normalize_for_parsing(text))


def _has_full_date_range(slots: dict) -> bool:
    return slots.get("checkin_date") is not None and slots.get("checkout_date") is not None


def _has_stray_date(slots: dict, active: dict) -> bool:
    """A date in the answer that differs from the booking's and isn't a whole
    new range (a full range is a date change, handled before this)."""
    if _has_full_date_range(slots):
        return False
    return any(
        slots.get(key) is not None and slots[key] != active.get(key)
        for key in ("checkin_date", "checkout_date")
    )


def _is_fresh_full_date_range(slots: dict, active: dict) -> bool:
    # Deliberately does NOT require the message to independently classify as
    # quote-relevant -- verified against real phrasings ("10人 另一組日期
    # 7/11-12", "改一下 7/11-12入住 10人") that a customer casually switching
    # dates mid-conversation often doesn't repeat a full question shape, so
    # gating on intent would make this rarely fire in practice. The two
    # independent slot changes (full date range AND adult_count, both
    # differing from what's stored) are strong enough structural evidence on
    # their own -- same philosophy as _should_open's date-range bypass.
    #
    # Compares adult_count specifically, NOT the adult+child total: control_11
    # is exactly "8大2小" (total 10) superseded by a later "10人" (parsed as
    # adult_count=10, child_count=None -- guest_count_parser's own convention
    # for a bare "N人"), and both total 10. A total-based comparison would
    # have MISSED that real case (10 == 10) despite being a genuinely
    # different party. adult_count is the field guest_count_parser always
    # resolves a bare headcount into, so it's the stable anchor; a change to
    # child_count alone (adult_count restated the same) is treated as a
    # correction to the same booking, not a different party.
    if not _has_full_date_range(slots):
        return False
    # active must ALREADY have a complete range and a known adult_count of
    # its own before this can be a "restatement" at all -- otherwise a
    # message that's simply FILLING IN previously-missing info (e.g. active
    # has "10人、3房、有1隻狗、要烤肉" with no dates yet, and this message
    # gives the first dates) compares unequal to None and wrongly looks like
    # a different party, superseding away the room/pet/bbq info that was
    # never actually contradicted. Codex review of commit 28f67f7 (P1).
    if not _has_full_date_range(active) or active["adult_count"] is None:
        return False
    if (
        slots["checkin_date"] == active["checkin_date"]
        and slots["checkout_date"] == active["checkout_date"]
    ):
        return False
    new_adult_count = slots.get("adult_count")
    return new_adult_count is not None and new_adult_count != active["adult_count"]


def _should_open(decision: InquiryDecision, slots: dict) -> bool:
    intent = decision.log_payload.get("inquiry_intent")
    is_quote_relevant = decision.parsed_as_inquiry and intent in _QUOTE_RELEVANT_INTENTS
    # Only a genuinely UNCLASSIFIED message (intent=="unknown" AND the LLM
    # never explicitly rejected it) gets the date-range bypass -- a message
    # the pipeline confidently routed elsewhere (faq, urgent, non_inquiry,
    # ...) must not be reopened into quote state just because it happens to
    # also contain two dates, e.g. "8/2到8/4有Wi-Fi嗎" (faq) or an urgent
    # safety message that mentions dates in passing. "unknown" alone isn't
    # enough either: TYPE_2_INTENT_JUDGMENT leaves intent as "unknown" even
    # when the LLM explicitly said this ISN'T a booking intent (deliberately,
    # so as not to disturb that path's own slot/intent invariants) --
    # llm_rejected_booking_intent is what distinguishes that confirmed
    # rejection from a genuinely unjudged case. Flagged by Codex review of
    # commits 3409642 and 0027fec (both P2).
    is_ambiguous_with_dates = (
        intent == "unknown"
        and not decision.was_urgent
        and not decision.log_payload.get("llm_rejected_booking_intent")
        and _has_full_date_range(slots)
    )
    return is_quote_relevant or is_ambiguous_with_dates


def _nothing_new_after_quote(decision: InquiryDecision, slots: dict, quoted: dict) -> dict | None:
    """Asks about the booking but adds nothing ("所以有房間對嗎"): the system has
    no answer beyond the quote -- the owner takes it, with the quoted booking
    in view. Thanks, greetings: None. The quoted row is not reopened; its last
    question is dropped so nothing reads this turn as an answer to it."""
    if _should_open(decision, slots):
        return {**quoted, "last_question_key": None, FOLLOW_UP_NEEDS_OWNER: True}
    return None


def _guard_intent_downgrade(slots: dict, active: dict) -> dict:
    """A follow-up's OWN per-message intent classification (e.g. a bare "我要
    加烤肉" reads as "faq" in isolation, same as any other bare topic-keyword
    mention) is a turn-level judgment about what THIS message is about, not a
    reclassification of the whole booking conversation -- it must not
    downgrade an already-established quote-relevant state intent. Real E2E
    regression: an active availability state's intent flipped to "faq" from
    a BBQ add-on follow-up, even though dates/guests/wants_bbq all merged
    correctly. Only fires on a genuine downgrade; an upgrade (e.g.
    price -> availability) or a same-or-first classification passes through."""
    if (
        slots.get("intent") is not None
        and slots["intent"] not in _QUOTE_RELEVANT_INTENTS
        and active.get("intent") in _QUOTE_RELEVANT_INTENTS
    ):
        return {**slots, "intent": None}
    return slots


def _merge_row(base: dict, slots: dict) -> dict:
    """Apply non-None slots over a base row (mirrors the repo's COALESCE merge)."""
    merged = dict(base)
    for key, value in slots.items():
        if value is not None:
            merged[key] = value
    return merged


def _off_flag_kwargs(decision: InquiryDecision, now: datetime) -> dict:
    """None/None when this update happened while the system was ON (leaves
    whatever accumulated_while_off/last_off_mode_update_at the row already
    carries untouched -- e.g. a same-turn slot fill after the reconfirm nudge
    already fired stays cleared). True/now when it happened OFF (tenant-wide
    schedule off OR a Layer 1 per-customer pause both set was_system_off) --
    forces the flag on and the timestamp forward every off-mode touch, so a
    customer who keeps messaging while off has last_off_mode_update_at track
    their MOST RECENT off-mode message, not their first."""
    if not decision.was_system_off:
        return {"accumulated_while_off": None, "last_off_mode_update_at": None}
    return {
        "accumulated_while_off": True,
        "last_off_mode_update_at": now.isoformat(),
    }


def _drop_none(values: dict) -> dict:
    return {key: value for key, value in values.items() if value is not None}


def _state_identity(message: InboundMessage) -> dict:
    return {
        "tenant_id": message.tenant_id,
        "platform": message.platform,
        "platform_user_id": message.platform_user_id,
    }


def _plain_room_count_answer(text: str) -> int | None:
    plain = parse_plain_room_count_answer(text)
    return plain if plain is not None else parse_room_count_answer(text)


def _drop_room_type_headcount(slots: dict, text: str) -> None:
    if count_room_mentions(text) == 0 or has_labeled_guest_count(text):
        return
    for key in _GUEST_SLOT_KEYS:
        slots[key] = None


def _is_waiting_for_room_count(state: dict) -> bool:
    if state.get("room_count") is not None:
        return False
    return not compute_missing_fields(
        checkin_date=state["checkin_date"],
        checkout_date=state["checkout_date"],
        guest_count=_state_guest_count(state),
        has_pet=bool(state["has_pet"]),
        pet_count=state["pet_count"],
    )


def _is_waiting_for_pet_count(state: dict) -> bool:
    if not state.get("has_pet") or state.get("pet_count") is not None:
        return False
    return compute_missing_fields(
        checkin_date=state["checkin_date"],
        checkout_date=state["checkout_date"],
        guest_count=_state_guest_count(state),
        has_pet=bool(state["has_pet"]),
        pet_count=state["pet_count"],
    ) == ["pet_count"]


def _state_guest_count(state: dict) -> int | None:
    return ((state["adult_count"] or 0) + (state["child_count"] or 0)) or None
