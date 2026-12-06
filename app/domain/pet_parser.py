import re

from app.domain.number_parser import parse_chinese_or_arabic_number
from app.domain.parser_models import PetParseResult


_NUMBER_PATTERN = r"\d+|十[一二兩三四五六]?|[一二兩三四五六七八九十]"
_DOG_TERMS = ("毛小孩", "毛孩", "狗狗", "小狗", "狗")
# Cats are accepted too (Spencer 2026-12-06; config pets.allowed_species). Longer
# terms first so the alternation takes "貓貓" whole.
_CAT_TERMS = ("貓咪", "貓貓", "小貓", "貓")
_PET_TERMS = (*_DOG_TERMS, *_CAT_TERMS, "寵物")
_PET_TERM_PATTERN = "|".join(_PET_TERMS)
# An optional size word between count and pet: "一隻大狗" / "兩隻中型狗" --
# without it the count was lost and, once "大狗" became a pets-FAQ keyword,
# the reply answered the policy instead of taking the count (Codex review of
# ab340df, P1).
_PET_COUNT_PATTERN = re.compile(
    rf"(?P<count>{_NUMBER_PATTERN})\s*(?:隻|只|個)?\s*(?:[大中]型?)?(?P<pet>{_PET_TERM_PATTERN})"
)
# Contextual answer only: used when the state machine already knows it just
# asked "幾隻寵物?", so a bare "1隻" (no pet noun repeated) still counts --
# mirrors room_count_parser.parse_room_count_answer's anchored-answer style.
_PET_COUNT_ANSWER_PATTERN = re.compile(rf"^(?P<count>{_NUMBER_PATTERN})\s*(?:隻|只|個)?$")

# "0" / "0隻": a zero count typed into the form's pet field is a "no pet"
# answer (eval failure_558 "是否有寵物：0隻" was read as having a pet).
_LABEL_NEGATION_TERMS = ("否", "沒有", "沒帶", "不需要", "不用", "不要", "不帶", "無", r"0(?![\d.])")
# Bare "否" is deliberately EXCLUDED here (unlike _LABEL_NEGATION_TERMS above):
# a lot of form-field questions are phrased "是否有寵物" ("是否" = "whether"),
# which itself contains "否" right before "有寵物" -- using the same term list
# for this prefix-style check would misread the QUESTION as a "no pet" ANSWER,
# regardless of what the customer actually filled in after it.
_NATURAL_NEGATION_TERMS = ("沒有", "沒帶", "不需要", "不用", "不要", "不帶", "無")
# Gap between the "label:" separator and its answer: same line (just
# horizontal whitespace), OR the answer wrapped to the very next line (one
# newline). NOT bare \s* -- that would let the match skip past several blank
# lines/fields to grab an unrelated later line's leading word as "the answer".
_COLON_GAP = r"[:：][ \t]*\r?\n?[ \t]*"
# Labeled-field negation: "是否有寵物(...)：否" / "：\n否" -- the customer
# answered a form field, not asked a question. Allow a short gap (parenthetical
# notes) between the pet term and the "label:value" separator. Anchored on the
# separator, so bare "否" is safe here: it only counts right after the
# separator, never inside "是否" in the label/question part before it.
_PET_LABEL_NEGATION_PATTERN = re.compile(
    rf"(?:{_PET_TERM_PATTERN})[^\n:：]{{0,30}}{_COLON_GAP}(?:{'|'.join(_LABEL_NEGATION_TERMS)})"
)
# Natural word order: "沒有帶寵物" / "不需要寵物"
_PET_PREFIX_NEGATION_PATTERN = re.compile(
    rf"(?:{'|'.join(_NATURAL_NEGATION_TERMS)})[^\n]{{0,4}}(?:{_PET_TERM_PATTERN})"
)
# Pet first, then "isn't coming": "毛孩這次不來" / "狗狗不會一起" -- read as
# bringing a pet before. Same clause only (no crossing ，。), so "狗狗很乖，不來
# 也沒關係" stays out of reach.
_PET_STAYS_HOME_TERMS = (
    "不來", "不會來", "不帶", "不會帶", "不跟", "不會跟", "不一起", "不會一起", "沒有要來", "沒有要帶",
)
# The phrase must END the clause: "狗狗不會跟陌生人亂跑" / "狗狗不會一起睡床上"
# describe the dog, they don't say it stays home (Codex review of ab340df, P1).
_PET_SUFFIX_NEGATION_PATTERN = re.compile(
    rf"(?:{_PET_TERM_PATTERN})[^\n，,。！？；;]{{0,4}}(?:{'|'.join(_PET_STAYS_HOME_TERMS)})"
    rf"(?:了|喔|哦|啦|囉)?(?=$|[\s，,。！!？?；;~～])"
)
# A policy QUESTION, not a statement: "可以帶寵物對嗎" / "能帶大狗嗎". The
# customer hasn't said a pet is coming (eval candidate_31), so this turn
# leaves has_pet unstated and the FAQ path answers the question. A stated
# count ("可以帶兩隻狗嗎") is still a pet the customer means to bring.
_PET_PERMISSION_QUESTION_PATTERN = re.compile(
    rf"(?:可以|可不可以|能不能|能|可否)\s*帶[^\n，,。]{{0,4}}(?:{_PET_TERM_PATTERN})"
    rf"[^\n，,。]{{0,6}}(?:嗎|呢|\?|？)"
)


def parse_pets(text: str) -> PetParseResult:
    count_matches = list(_PET_COUNT_PATTERN.finditer(text))
    count_match = count_matches[0] if count_matches else None
    pet_count = None
    matched_pet_term = None
    if count_match is not None:
        matched_pet_term = count_match.group("pet")
    if len(count_matches) == 1:
        pet_count = parse_chinese_or_arabic_number(count_match.group("count"))
    # Two or more counts ("1隻狗和1隻貓", "不是2隻狗,是1隻狗") are not read:
    # keeping the first charges a fee short, adding them up overcharges a
    # correction (Codex reviews of 6020007 / 61a2008). pet_count stays None,
    # so the guest is asked how many -- never a silently wrong fee.

    if count_match is None and _is_only_a_pet_question(text):
        return PetParseResult(
            has_pet=False,
            pet_count=None,
            pet_type=None,
            needs_pet_count_confirmation=False,
            mentioned=False,
        )

    if pet_count == 0 or (
        count_match is None
        and (
            _PET_LABEL_NEGATION_PATTERN.search(text) is not None
            or _PET_PREFIX_NEGATION_PATTERN.search(text) is not None
            or _PET_SUFFIX_NEGATION_PATTERN.search(text) is not None
        )
    ):
        return PetParseResult(
            has_pet=False,
            pet_count=None,
            pet_type=None,
            needs_pet_count_confirmation=False,
            mentioned=True,
        )

    mentioned_pet_terms = [term for term in _PET_TERMS if term in text]
    has_pet = count_match is not None or bool(mentioned_pet_terms)
    if matched_pet_term is None and mentioned_pet_terms:
        matched_pet_term = mentioned_pet_terms[0]

    return PetParseResult(
        has_pet=has_pet,
        pet_count=pet_count,
        pet_type=_pet_type(matched_pet_term),
        needs_pet_count_confirmation=has_pet and pet_count is None,
        mentioned=has_pet,
    )


def _is_only_a_pet_question(text: str) -> bool:
    """A pet is mentioned ONLY inside a "can I bring ...?" question. "會帶四個月
    小狗 可以帶狗嗎" also states a pet outside the question, so it is not."""
    if _PET_PERMISSION_QUESTION_PATTERN.search(text) is None:
        return False
    rest = _PET_PERMISSION_QUESTION_PATTERN.sub("", text)
    return not any(term in rest for term in _PET_TERMS)


def parse_pet_count_answer(text: str) -> int | None:
    """Parse a bare reply to "幾隻寵物?" (e.g. "1隻", "1", "一隻") -- only
    valid when the caller already knows this message is answering that
    specific question, since it has no pet-noun requirement of its own."""
    match = _PET_COUNT_ANSWER_PATTERN.match(text.strip())
    if match is None:
        return None
    return parse_chinese_or_arabic_number(match.group("count"))


def _pet_type(term: str | None) -> str | None:
    if term in _DOG_TERMS:
        return "dog"
    if term in _CAT_TERMS:
        return "cat"
    return None
