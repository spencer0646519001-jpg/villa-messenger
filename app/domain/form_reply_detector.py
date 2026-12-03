from app.domain.date_parser import parse_stay_dates
from app.domain.guest_count_parser import parse_guest_counts

_MIN_LABELED_LINES = 3
_LABEL_SEPARATORS = (":", "：")
_MIN_UNLABELED_LINES = 3
_MAX_UNLABELED_LINE_CHARS = 20
_QUESTION_MARKERS = ("?", "？", "請問", "想問", "嗎")
# Field labels of the booking intake form the LINE OA sends customers who want
# to book. Any "label: value" shape can pass looks_like_structured_form_reply
# ("活動：公司會議 / 日期：8/10 / 人數：8"); only these labels prove the customer
# is answering OUR booking form (Codex review of 94aa9b9, P1).
_BOOKING_FORM_LABELS = ("聯絡人", "聯絡電話", "入住日期", "入住人數", "是否有寵物", "是否烤肉", "幾台車")
_MIN_BOOKING_FORM_LABELS = 3


def looks_like_structured_form_reply(text: str) -> bool:
    """True when text looks like a filled-in multi-field intake form -- either
    labeled ("是否有寵物:否") or unlabeled sequential answers (name/phone/dates/
    headcount/pet-status each retyped free-hand on its own short line, no field
    labels) -- rather than a question, PLUS a real date or guest-count signal.
    i.e. the customer filled in a multi-field intake form (e.g. a LINE OA
    auto-reply asking for contact/date/headcount/pets/...) rather than asking a
    question. Used to keep such replies out of FAQ-keyword routing, since a
    filled-in field like "是否有寵物:否" (or a bare "無寵物" line in the
    unlabeled form) contains an FAQ keyword but is an answer, not an inquiry."""
    dates = parse_stay_dates(text)
    guests = parse_guest_counts(text)
    # A date or head count the rules saw but deliberately left open (two
    # candidate stays, "20左右") is still a date/head-count answer -- without
    # this the form of eval failure_557/558 was not a form, and its field
    # labels (寵物/烤肉) routed it to an FAQ reply.
    has_date = dates.checkin_date is not None or dates.unresolved_reason is not None
    has_guests = guests.guest_count is not None or guests.unresolved_reason is not None
    if not has_date and not has_guests:
        return False
    if _labeled_line_count(text) >= _MIN_LABELED_LINES:
        return True
    return _unlabeled_answer_line_count(text) >= _MIN_UNLABELED_LINES


def looks_like_booking_intake_form(text: str) -> bool:
    """A filled-in copy of our own booking intake form, not just any form."""
    if not looks_like_structured_form_reply(text):
        return False
    labels = {_line_label(line) for line in text.splitlines()}
    hits = sum(1 for wanted in _BOOKING_FORM_LABELS if any(label.startswith(wanted) for label in labels))
    return hits >= _MIN_BOOKING_FORM_LABELS


def _line_label(line: str) -> str:
    for sep in _LABEL_SEPARATORS:
        if sep in line:
            return line.partition(sep)[0].strip()
    return ""


def _labeled_line_count(text: str) -> int:
    count = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        for sep in _LABEL_SEPARATORS:
            if sep not in line:
                continue
            label, _, value = line.partition(sep)
            if label.strip() and value.strip():
                count += 1
            break
    return count


def _unlabeled_answer_line_count(text: str) -> int:
    """Counts short, non-question lines -- the shape of a customer filling in
    several discrete answers one per line without the field labels (e.g. a
    LINE OA intake form retyped free-hand: name / phone / dates / headcount /
    pet-status, each its own short line). A line long enough to read as a real
    sentence, or carrying a question marker, is excluded from the count so a
    genuine question sent across a few short lines is not misread as a form."""
    count = 0
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > _MAX_UNLABELED_LINE_CHARS:
            continue
        if any(marker in line for marker in _QUESTION_MARKERS):
            continue
        count += 1
    return count


_YES_ANSWERS = frozenset({"是", "有", "要", "需要"})
_NO_ANSWERS = frozenset({"否", "無", "沒有", "不要", "不用", "不需要", "0"})


def positional_pet_and_bbq_answers(text: str) -> tuple[bool | None, bool | None]:
    """The LINE OA form retyped WITHOUT its labels, in the template's order --
    name / phone / dates / headcount / pets? / BBQ? / cars:
    "王小明\\n[PHONE]\\n9/25\\n10大2小\\n否\\n是\\n3台車" (eval failure_326). A bare
    是/否 means nothing on its own; it is the pet answer only because it is the
    first yes/no line right after a dates line and a headcount line, and the BBQ
    answer only as the second. Anything less form-shaped returns (None, None)."""
    if _labeled_line_count(text) >= _MIN_LABELED_LINES:
        return None, None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    guest_index = _headcount_line_after_a_dates_line(lines)
    if guest_index is None:
        return None, None
    answers: list[bool] = []
    for line in lines[guest_index + 1:]:
        if line in _YES_ANSWERS:
            answers.append(True)
        elif line in _NO_ANSWERS:
            answers.append(False)
        else:
            break
    pet = answers[0] if answers else None
    bbq = answers[1] if len(answers) > 1 else None
    return pet, bbq


def _headcount_line_after_a_dates_line(lines: list[str]) -> int | None:
    # Starts at 3: the template puts name and phone before the dates, so a
    # short "8/10\n8人\n是" is not a form and its 是 answers something else.
    for i in range(3, len(lines)):
        if (
            parse_guest_counts(lines[i]).guest_count is not None
            and parse_stay_dates(lines[i - 1]).checkin_date is not None
        ):
            return i
    return None


def form_answers_only(text: str) -> str:
    """The customer's own words in a filled-in form: each "label:value" line
    reduced to its value, other lines kept as they are. The LINE OA template's
    labels carry FAQ keywords of their own ("是否有寵物(僅限小型寵物，每隻酌收
    NT500)", "是否烤肉(酌收清潔費NT1,000)"), so matching FAQ topics on the raw
    form flags every filled-in form as an FAQ question -- see
    docs/design_llm_no_guess_2026-12.md, root cause B."""
    kept = []
    for line in text.splitlines():
        for sep in _LABEL_SEPARATORS:
            if sep in line:
                label, _, value = line.partition(sep)
                if label.strip():
                    # An unanswered field ("是否烤肉(...)：") keeps nothing --
                    # its label alone is the template talking, not the customer.
                    line = value
                break
        kept.append(line)
    return "\n".join(kept)
