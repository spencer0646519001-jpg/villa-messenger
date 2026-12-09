import re

from app.domain.number_parser import parse_chinese_or_arabic_number
from app.domain.parser_models import GuestCountParseResult

_NUMBER_PATTERN = r"\d+|十[一二兩三四五六]?|[一二兩三四五六七八九十]"

_ADULT_LABELS = ("大人", "成人")
_CHILD_LABELS = ("小孩", "小朋友", "兒童")
_INFANT_LABELS = ("嬰兒", "嬰", "幼兒", "寶寶")

# The one-character 大/小 are abbreviations only when they are not the start of
# a pet description: "1小型犬" / "1小狗" / "2大型犬" are dogs, not people
# (Codex review of 9d6b6de: "帶1小型犬" read as one child; 495892d added
# 小隻/大隻/毛孩). Breed names ("1小柴犬") are deliberately NOT chased: the
# list is open-ended, and flipping to "only before a digit/punctuation" would
# break real headcounts like "8大4小入住". Revisit if it shows up in real data.
# 約/概 too: "1/12-15 大約14人" read "15 大" as 15 adults (live sandbox
# 2026-12-03) -- 大約/大概 mean "about", never "adults".
_NOT_PET_SIZE = r"(?![型狗犬貓隻毛約概])"
_NUMBER_BEFORE_ADULT = re.compile(
    rf"(?P<count>{_NUMBER_PATTERN})\s*(?:[位個]?\s*(?:大人|成人)|位?\s*大{_NOT_PET_SIZE})"
)
# 個 only before the full labels: "一個小家庭" / "一個大房間" are not people
# (Codex review of b501baa).
_NUMBER_BEFORE_CHILD = re.compile(
    rf"(?P<count>{_NUMBER_PATTERN})\s*(?:[位個]?\s*(?:小孩|小朋友|兒童)|位?\s*小{_NOT_PET_SIZE})"
)
_NUMBER_BEFORE_INFANT = re.compile(rf"(?P<count>{_NUMBER_PATTERN})\s*位?\s*(?:嬰兒|嬰|幼兒|寶寶)")

_ADULT_BEFORE_NUMBER = re.compile(rf"(?:大人|成人)\s*(?P<count>{_NUMBER_PATTERN})\s*(?:位|人)?")
_CHILD_BEFORE_NUMBER = re.compile(rf"(?:小孩|小朋友|兒童)\s*(?P<count>{_NUMBER_PATTERN})\s*(?:位|人)?")
_INFANT_BEFORE_NUMBER = re.compile(rf"(?:嬰兒|嬰|幼兒|寶寶)\s*(?P<count>{_NUMBER_PATTERN})\s*(?:位|人)?")

_TOTAL_GUESTS = re.compile(rf"(?:總共|一共|共)?\s*(?P<count>{_NUMBER_PATTERN})\s*(?:個)?\s*(?:人|位)")

# A ranged ("8~12人") or approximate ("20人左右") total guest count is not a
# firm number -- eval failure_681/failure_682/failure_558 regression: these
# used to silently resolve to one end of the range / the approximate figure
# instead of staying unresolved so the reply can ask for a firm count.
# The lower bound's unit is optional (both "8~12人" and "8人~12人" are
# ranges) and 至 is accepted alongside ~/～/-/到 -- Codex review of commit
# 115c28b (P2): without these, "8人~12人"/"8位到12位"/"8至12人" resolved to
# a firm 8 or 12 instead of staying unresolved.
_RANGE_TOTAL_GUESTS = re.compile(
    rf"(?:{_NUMBER_PATTERN})\s*(?:(?:個)?\s*(?:人|位))?\s*[~～\-到至]\s*"
    rf"(?:{_NUMBER_PATTERN})\s*(?:個)?\s*(?:人|位)"
)
_APPROX_TOTAL_GUESTS = re.compile(
    rf"(?:{_NUMBER_PATTERN})\s*(?:個)?\s*(?:人|位)\s*(?:左右|上下|大概|差不多)"
    rf"|(?:大概|差不多|大約)\s*(?:{_NUMBER_PATTERN})\s*(?:個)?\s*(?:人|位)"
)
# The LINE form's own 入住人數 field, answered without a unit: "入住人數：9-13
# （待確認）" (eval failure_345) / "入住人數：20左右" (failure_557). The label
# already says these numbers are people, so no 人/位 is needed -- and anchoring
# on the label keeps a bare "8-12" elsewhere from being read as a guest range.
_FORM_LABEL_VAGUE_GUESTS = re.compile(
    rf"人數\s*[:：]?\s*(?:{_NUMBER_PATTERN})\s*(?:[~～\-到至]\s*(?:{_NUMBER_PATTERN})|左右|上下)"
)

# The same 入住人數 field answered with ONLY a number ("入住人數：7", eval
# candidate_634): the label says it is people. The number must end the line --
# anything after it ("7（待確認）", "9-13") is not a firm count and is left
# alone. Tried before the generic "N人/位" so the field wins over a stray
# "2位訪客" elsewhere in the form.
_FORM_LABEL_BARE_TOTAL = re.compile(
    rf"^[ \t]*入住人數[ \t]*[:：][ \t]*(?P<count>{_NUMBER_PATTERN})[ \t]*$", re.MULTILINE
)

# "NUMBER位?" / "NUMBER個" ending right where a label starts (allowing a whitespace gap,
# e.g. "10 大人") -- i.e. that label already got its own count in
# label-before-number order, so it will not also claim the number that
# follows it (see _has_label_theft below).
_TRAILING_NUMBER = re.compile(rf"(?:{_NUMBER_PATTERN})[位個]?\s*$")


def parse_guest_counts(text: str) -> GuestCountParseResult:
    adult_count = _extract_count(
        text, _NUMBER_BEFORE_ADULT, _ADULT_BEFORE_NUMBER, _CHILD_LABELS + _INFANT_LABELS
    )
    child_count = _extract_count(
        text, _NUMBER_BEFORE_CHILD, _CHILD_BEFORE_NUMBER, _ADULT_LABELS + _INFANT_LABELS
    )
    infant_count = _extract_count(
        text, _NUMBER_BEFORE_INFANT, _INFANT_BEFORE_NUMBER, _ADULT_LABELS + _CHILD_LABELS
    )

    guest_count = None
    unresolved_reason = None
    if adult_count is not None:
        guest_count = adult_count + (child_count or 0)
    else:
        # No firm adult count: a vague total ("8～12人，其中2小") leaves the whole
        # party size open even though a child count was given. Before this, the
        # 2 children alone became a quotable party of 2 -- here AND again in the
        # state layer, which sums the stored adult/child slots -- so the child
        # count is dropped too and the reply asks for the full count (Codex
        # review of af445d4, P1). Explicit 大/小 ("8~10人 6大4小") win above.
        unresolved_reason = _vague_total_guest_count_reason(text)
        if unresolved_reason is not None:
            child_count = None
        elif child_count is not None:
            guest_count = child_count
        elif unresolved_reason is None:
            guest_count = _first_count(text, (_FORM_LABEL_BARE_TOTAL, _TOTAL_GUESTS))
            # conversation_states has no guest_count column; total-only counts are
            # treated as adults so multi-turn pricing can retain the value.
            adult_count = guest_count

    has_any_count = any(
        count is not None for count in (adult_count, child_count, infant_count, guest_count)
    )

    return GuestCountParseResult(
        adult_count=adult_count,
        child_count=child_count,
        infant_count=infant_count,
        guest_count=guest_count,
        confidence="high" if has_any_count else "low",
        needs_child_confirmation=child_count is not None,
        needs_infant_confirmation=infant_count is not None,
        unresolved_reason=unresolved_reason,
    )


def _extract_count(
    text: str,
    number_before_label: re.Pattern[str],
    label_before_number: re.Pattern[str],
    other_category_labels: tuple[str, ...],
) -> int | None:
    """Try 'N位label' first (rejecting matches that actually belong to a
    DIFFERENT category's own label-before-number count, e.g. the "2" in
    "大人2位小孩1位" belongs to 大人, not to a phantom "2位小孩"), then fall
    back to the existing 'label N位' order."""
    match = _first_unstolen_match(text, number_before_label, other_category_labels)
    if match is not None:
        parsed = parse_chinese_or_arabic_number(match.group("count"))
        if parsed is not None:
            return parsed
    return _first_count(text, (label_before_number,))


def _first_unstolen_match(
    text: str, pattern: re.Pattern[str], other_category_labels: tuple[str, ...]
) -> re.Match[str] | None:
    for match in pattern.finditer(text):
        if not _has_label_theft(text, match.start(), other_category_labels):
            return match
    return None


def _has_label_theft(text: str, number_start: int, other_category_labels: tuple[str, ...]) -> bool:
    prefix = text[:number_start]
    for label in other_category_labels:
        # Allow whitespace between the OTHER category's label and the number
        # it already claimed (e.g. "大人 2位小孩 1位" -- 大人's own "2位" is
        # separated from 小孩 by a space, not adjacent to it), otherwise a
        # bare endswith(label) misses the gap and lets 小孩 steal the "2"
        # that already belongs to 大人.
        match = re.search(rf"(?:{re.escape(label)})\s*$", prefix)
        if match is not None:
            label_start = match.start()
            return _TRAILING_NUMBER.search(text[:label_start]) is None
    return False


def _vague_total_guest_count_reason(text: str) -> str | None:
    if _RANGE_TOTAL_GUESTS.search(text):
        return "range"
    if _APPROX_TOTAL_GUESTS.search(text):
        return "approximate"
    label_match = _FORM_LABEL_VAGUE_GUESTS.search(text)
    if label_match:
        return "approximate" if label_match.group().endswith(("左右", "上下")) else "range"
    return None


def _first_count(text: str, patterns: tuple[re.Pattern[str], ...]) -> int | None:
    for pattern in patterns:
        match = pattern.search(text)
        if match is None:
            continue
        parsed = parse_chinese_or_arabic_number(match.group("count"))
        if parsed is not None:
            return parsed
    return None


def has_labeled_guest_count(text: str) -> bool:
    """True when the text states a headcount with an explicit 大人/小孩/嬰兒
    label bound to a number ("10大2小", "大人8位"). A lone 大/小 character
    elsewhere ("小型犬", "大概") does not count, and neither does a bare "N人"."""
    patterns = (
        _NUMBER_BEFORE_ADULT, _NUMBER_BEFORE_CHILD, _NUMBER_BEFORE_INFANT,
        _ADULT_BEFORE_NUMBER, _CHILD_BEFORE_NUMBER, _INFANT_BEFORE_NUMBER,
    )
    return any(pattern.search(text) for pattern in patterns)


def vague_guest_count_text(text: str) -> str | None:
    """The ranged/approximate head count as the customer wrote it ("20左右",
    "8～12人"), quoted back when the reply asks for a firm number."""
    for pattern in (_FORM_LABEL_VAGUE_GUESTS, _RANGE_TOTAL_GUESTS, _APPROX_TOTAL_GUESTS):
        match = pattern.search(text)
        if match is not None:
            return re.sub(r"^人數\s*[:：]?\s*", "", match.group()).strip()
    return None
