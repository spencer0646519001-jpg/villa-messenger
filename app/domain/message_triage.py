"""What one message asks for, and whether staff must take it.

The LLM (TYPE_9) only labels the message -- is it an on-site emergency, what
kinds of requests it makes, which animals it mentions. Whether that means a
handover is decided HERE, by fixed rules (docs/design_manual_handoff_2026-12.md,
Spencer 2026-12-06):

  - the guest asks or requests something the system can't answer
    (an existing booking's business, a question with no feature behind it)
    -> hand over (ack + owner push + pause);
  - an animal the tenant doesn't list as accepted -> hand over;
  - only informing / greeting / thanking -> not a handover (owner push only,
    decided by the normal non-inquiry path).

Pure: no I/O, no LLM.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.domain.urgency_detector import UrgencyDetectionResult

# What a message can ask for. The LLM picks from this list only.
REQUEST_KINDS: tuple[str, ...] = (
    "booking",          # book / price / availability / answering the bot's booking questions
    "faq",              # a question one of the FAQ topics answers
    "booking_change",   # an existing booking: cancel, reschedule, late checkout, payment sent, hold
    "unsupported",      # a question or request no feature answers
    "info_only",        # informing, greeting, thanking, feedback -- asks nothing
)
# "unknown": a pet is coming but the guest didn't say what. Not a reason to hand
# over -- the booking form already says small pets only (eval v2 1355).
PET_SPECIES: tuple[str, ...] = ("dog", "cat", "other", "unknown")

HAND_OVER_BOOKING_CHANGE = "booking_change"
HAND_OVER_UNSUPPORTED = "unsupported"
HAND_OVER_PET_SPECIES = "pet_species"


@dataclass(frozen=True)
class MessageTriage:
    urgency: UrgencyDetectionResult | None = None
    requests: tuple[str, ...] = field(default_factory=tuple)
    pet_species: tuple[str, ...] = field(default_factory=tuple)


def hand_over_reason(triage: MessageTriage | None, *, allowed_species: Sequence[str] | None) -> str | None:
    """The reason key when staff must take this message, else None. No triage
    (LLM off or failed) is never a handover: the normal flow stays as it was.
    `allowed_species` None means the tenant set no list: species are not checked."""
    if triage is None:
        return None
    if HAND_OVER_BOOKING_CHANGE in triage.requests:
        return HAND_OVER_BOOKING_CHANGE
    if HAND_OVER_UNSUPPORTED in triage.requests:
        return HAND_OVER_UNSUPPORTED
    named = [s for s in triage.pet_species if s != "unknown"]
    if allowed_species is not None and any(s not in allowed_species for s in named):
        return HAND_OVER_PET_SPECIES
    return None
