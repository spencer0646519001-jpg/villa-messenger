"""TYPE_8: the LLM reads a reply to the bot's own question; rules only guard
(docs/design_answer_interpretation_llm_2026-12.md)."""

from app.adapters.llm.fake_provider import FakeProvider
from app.adapters.llm.openrouter_base import _build_system_prompt, _llm_output_from_dict
from app.domain.llm_fallback import TYPE_8_QUESTION_ANSWER, QuestionAnswer, judge_question_answer
from app.domain.llm_provider import LLMFallbackExhaustedError, LLMOutput, LLMTimeoutError
from app.domain.question_answers import read_room_suggestion_reply, suggestion_outcome


def _out(answer=None, room_count=None, stay_choice=None) -> LLMOutput:
    return LLMOutput(
        intent=None, checkin_date=None, checkout_date=None, adult_count=None, child_count=None,
        infant_count=None, pet_count=None, has_pet=None, last_message_text=None, is_booking_intent=None,
        needs_clarification=False, clarification_reason=None, room_count=room_count,
        answer=answer, stay_choice=stay_choice,
    )


def _judge(provider, text="好"):
    return judge_question_answer(
        question="需要為您改成 4 房報價嗎?", facts="已知人數:14 位", raw_text=text,
        reference_year=2026, tenant_id=1, provider=provider, enabled=True,
    )


def _suggestion(text, provider):
    return read_room_suggestion_reply(
        raw_text=text, guest_count=14, room_count=3, suggested=4,
        provider=provider, tenant_id=1, reference_year=2026,
    )


def test_the_llm_sees_the_question_and_the_reply():
    provider = FakeProvider(_out("yes"))
    assert _judge(provider) == QuestionAnswer("yes")
    call = provider.calls[0]
    assert call["trigger"] == TYPE_8_QUESTION_ANSWER
    assert "需要為您改成 4 房報價嗎?" in call["raw_text"] and call["raw_text"].endswith("好")


def test_no_llm_or_no_label_is_no_answer():
    assert _judge(None) is None
    assert _judge(FakeProvider(None)) is None
    assert _judge(FakeProvider(_out(answer=None))) is None
    assert judge_question_answer(
        question="q", facts="", raw_text="好", reference_year=2026, tenant_id=1,
        provider=FakeProvider(_out("yes")), enabled=False,
    ) is None


def test_both_llms_failing_is_no_answer():
    class _Down:
        def parse(self, **_):
            err = LLMTimeoutError("t")
            raise LLMFallbackExhaustedError("down", primary_error=err, fallback_error=err)

    assert _judge(_Down()) is None


def test_numbers_below_one_are_dropped():
    assert _judge(FakeProvider(_out("value", room_count=0, stay_choice=-1))) == QuestionAnswer("value")


def test_suggestion_outcomes():
    def outcome(text="開 N 間", **kw):
        return suggestion_outcome(QuestionAnswer(**kw), raw_text=text, room_count=3, suggested=4)

    assert outcome(answer="yes") == "accept"
    assert outcome(answer="no") == "decline"
    assert outcome("那就4間吧", answer="value", room_count=4) == "accept"
    assert outcome("還是3間好了", answer="value", room_count=3) == "decline"
    assert outcome("開2間", answer="value", room_count=2) is None  # a new count: the slot flow reads it
    assert outcome(answer="unrelated") is None
    assert outcome(answer="unclear") is None
    assert suggestion_outcome(None, raw_text="好", room_count=3, suggested=4) is None


def test_a_room_count_the_message_does_not_back_is_dropped():
    # Codex review of d04c973: the LLM's number must come from the message
    def outcome(text, count):
        return suggestion_outcome(QuestionAnswer("value", room_count=count), raw_text=text, room_count=3, suggested=4)

    assert outcome("我問一下朋友", 4) is None  # no number in the message
    assert outcome("我們還是開 3 間吧", 4) is None  # contradicts the written "3 間"


def test_plain_numbers_skip_the_llm():
    provider = FakeProvider(_out("no"))
    assert _suggestion("4", provider) == "accept"
    assert _suggestion("開3房", provider) == "decline"
    assert provider.calls == []


def test_without_an_llm_a_bare_yes_is_not_read():
    # Spencer 2026-12-03: no word-list backup -- ask again, then a person.
    assert _suggestion("好", None) is None


def test_the_answer_fields_are_only_asked_for_on_type_8():
    assert '"answer"' in _build_system_prompt(2026, TYPE_8_QUESTION_ANSWER)
    assert '"answer"' not in _build_system_prompt(2026, "type_6_unclassified_inquiry")


def test_answer_parsing_rejects_unknown_labels():
    assert _llm_output_from_dict({"answer": "yes", "stay_choice": 2}).answer == "yes"
    assert _llm_output_from_dict({"answer": "maybe"}).answer is None
    assert _llm_output_from_dict({"stay_choice": True}).stay_choice is None
