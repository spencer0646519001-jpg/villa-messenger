from datetime import date

from app.domain.bbq_parser import parse_bbq
from app.domain.date_parser import parse_stay_dates
from app.domain.faq_matcher import match_all_faq_topics
from app.domain.form_reply_detector import positional_pet_and_bbq_answers
from app.domain.guest_count_parser import parse_guest_counts
from app.domain.inquiry_completeness import compute_missing_fields
from app.domain.inquiry_intent import parse_inquiry_intent
from app.domain.parser_models import BbqParseResult, InquiryParseResult, PetParseResult
from app.domain.pet_parser import parse_pets
from app.domain.room_count_parser import parse_room_count
from app.domain.text_normalizer import normalize_for_parsing


_QUOTE_RELEVANT_INTENTS = {"price", "availability", "booking_question"}


def _with_positional_form_answers(
    text: str, pets: PetParseResult, bbq: BbqParseResult
) -> tuple[PetParseResult, BbqParseResult]:
    """Bare 是/否 lines in an unlabeled form (see positional_pet_and_bbq_answers)
    fill only what the regular parsers left unstated."""
    pet_answer, bbq_answer = positional_pet_and_bbq_answers(text)
    if not pets.mentioned and pet_answer is not None:
        pets = PetParseResult(
            has_pet=pet_answer,
            pet_count=None,
            pet_type=None,
            needs_pet_count_confirmation=pet_answer,
            mentioned=True,
        )
    if not bbq.mentioned and bbq_answer is not None:
        bbq = BbqParseResult(wants_bbq=bbq_answer, mentioned=True)
    return pets, bbq


def parse_inquiry(
    text: str,
    reference_year: int | None = None,
    *,
    reference_date: date | None = None,
) -> InquiryParseResult:
    # Normalize ONCE here, before every sub-parser, so full-width IME input
    # (／ ６ １４ 　) matches the half-width-assuming regexes. original_text below
    # keeps the UN-normalized `text` so the stored record / owner push preserve
    # exactly what the customer typed.
    normalized = normalize_for_parsing(text)
    intent = parse_inquiry_intent(normalized)
    dates = parse_stay_dates(
        normalized, reference_year=reference_year, reference_date=reference_date
    )
    guests = parse_guest_counts(normalized)
    pets = parse_pets(normalized)
    bbq = parse_bbq(normalized)
    pets, bbq = _with_positional_form_answers(normalized, pets, bbq)
    room_count = parse_room_count(normalized)

    # Only quote-relevant intents ask for these slots; the shared rule then says
    # which are missing (same function STAGE C runs over the accumulated state).
    missing_fields: list[str] = []
    if intent.inquiry_type in _QUOTE_RELEVANT_INTENTS:
        missing_fields = compute_missing_fields(
            checkin_date=dates.checkin_date,
            checkout_date=dates.checkout_date,
            guest_count=guests.guest_count,
            has_pet=pets.has_pet,
            pet_count=pets.pet_count,
        )

    can_preliminarily_quote = (
        intent.inquiry_type in _QUOTE_RELEVANT_INTENTS
        and dates.checkin_date is not None
        and dates.checkout_date is not None
        and dates.nights is not None
        and dates.nights > 0
        and guests.guest_count is not None
        and (not pets.has_pet or pets.pet_count is not None)
    )

    return InquiryParseResult(
        original_text=text,
        intent=intent,
        dates=dates,
        guests=guests,
        pets=pets,
        bbq=bbq,
        room_count=room_count,
        missing_fields=missing_fields,
        can_preliminarily_quote=can_preliminarily_quote,
        matched_faq_topics=[
            match.topic for match in match_all_faq_topics(normalized)
        ],
    )
