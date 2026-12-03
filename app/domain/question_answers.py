"""What a customer's reply means as an answer to the question the bot just
asked -- read by the LLM (TYPE_8), with rules only as guards
(docs/design_answer_interpretation_llm_2026-12.md, approved 2026-12-03).

Rules keep two jobs here and nothing else:
  - a fast path for the plain answers they read exactly ("4", "開3房");
  - guards on what the LLM returns (only the numbers the question allows).
There is deliberately no list of yes/no words: when the LLM is off or unsure
the answer is None, the bot asks again, and the repeat-question safety net
hands the customer to a person after two asks (Spencer's choice 2026-12-03).
"""

from __future__ import annotations

from typing import Literal

from app.domain.llm_fallback import QuestionAnswer, judge_question_answer, room_count_backed_by_text
from app.domain.llm_provider import LLMProvider
from app.domain.reply_templates import render_room_capacity_suggestion_message
from app.domain.room_count_parser import parse_plain_room_count_answer
from app.domain.text_normalizer import normalize_for_parsing

SuggestionReply = Literal["accept", "decline"]

# In-hand key (never stored) on the state row the composer gets: the reply to
# the room suggestion just asked, read once per turn by pipeline_turn.
SUGGESTION_REPLY = "room_suggestion_reply"


def suggested_room_count_asked(state: dict | None) -> int | None:
    """M when the last reply asked "需要為您改成 M 房報價嗎?"."""
    key = str((state or {}).get("last_question_key") or "")
    prefix = "room_suggestion:"
    if not key.startswith(prefix) or not key[len(prefix):].isdigit():
        return None
    return int(key[len(prefix):])


def read_room_suggestion_reply(
    *,
    raw_text: str,
    guest_count: int,
    room_count: int,
    suggested: int,
    provider: LLMProvider | None,
    tenant_id: int,
    reference_year: int,
) -> SuggestionReply | None:
    """The reply to "N 間房可能住不下,建議開 M 房,需要為您改成 M 房報價嗎?".
    accept = quote M rooms; decline = keep N rooms (only a person can settle
    that); None = not an answer the bot can act on."""
    plain = parse_plain_room_count_answer(normalize_for_parsing(raw_text))
    if plain is not None:
        return _suggestion_from_room_count(plain, room_count=room_count, suggested=suggested)
    answer = judge_question_answer(
        question=render_room_capacity_suggestion_message(
            guest_count=guest_count, room_count=room_count, suggested_room_count=suggested
        ),
        facts=f"已知人數:{guest_count} 位;客人原本要開 {room_count} 間",
        raw_text=raw_text,
        reference_year=reference_year,
        tenant_id=tenant_id,
        provider=provider,
    )
    return suggestion_outcome(answer, raw_text=raw_text, room_count=room_count, suggested=suggested)


def suggestion_outcome(
    answer: QuestionAnswer | None, *, raw_text: str, room_count: int, suggested: int
) -> SuggestionReply | None:
    if answer is None:
        return None
    if answer.answer == "yes":
        return "accept"
    if answer.answer == "no":
        return "decline"
    if (
        answer.answer == "value"
        and answer.room_count is not None
        and room_count_backed_by_text(answer.room_count, raw_text)
    ):
        return _suggestion_from_room_count(answer.room_count, room_count=room_count, suggested=suggested)
    return None


def _suggestion_from_room_count(count: int, *, room_count: int, suggested: int) -> SuggestionReply | None:
    # Only the two numbers on the table mean yes or no. Any other count is a
    # new room count, which the normal slot flow already reads.
    if count == suggested:
        return "accept"
    if count == room_count:
        return "decline"
    return None
