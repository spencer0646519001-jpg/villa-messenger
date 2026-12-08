"""TYPE_9: the LLM judges on-site emergencies the keyword list cannot see.

docs/design_urgency_llm_2026-12.md. Keywords still run first and never call
the LLM; the LLM only adds to them, and every failure means "not urgent".
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.adapters.llm import openrouter_base
from app.domain.llm_fallback import TYPE_9_MESSAGE_TRIAGE, triage_message
from app.domain.llm_provider import LLMFallbackExhaustedError, LLMOutput, LLMTimeoutError
from app.domain.reply_text import OWNER_PUSH_URGENT_KEYWORDS_PREFIX
from app.schemas import InboundMessage
from app.services.inquiry_service import InquiryService


def _out(**kw) -> LLMOutput:
    base = dict(
        intent=None, checkin_date=None, checkout_date=None, adult_count=None,
        child_count=None, infant_count=None, pet_count=None, has_pet=None,
        last_message_text=None, is_booking_intent=None, needs_clarification=False,
        clarification_reason=None,
    )
    return LLMOutput(**{**base, **kw})


class FakeProvider:
    """Answers TYPE_9 with `urgent`; every other trigger gets no answer."""

    def __init__(self, urgent: LLMOutput | None) -> None:
        self._urgent = urgent
        self.triggers: list[str] = []

    def parse(self, *, raw_text, reference_year, trigger, tenant_id):
        self.triggers.append(trigger)
        return self._urgent if trigger == TYPE_9_MESSAGE_TRIAGE else None


class _ModeService:
    def __init__(self, on: bool) -> None:
        self._on = on

    def is_system_active(self, *, tenant_id, tenant_timezone):
        return self._on


def _service(provider, *, system_on: bool = False) -> InquiryService:
    return InquiryService(
        operation_mode_service=_ModeService(system_on),
        tenant_pricing_loader=lambda tid: {},
        tenant_special_dates_loader=lambda tid: {},
        tenant_room_policy_loader=lambda tid: {},
        llm_provider=provider,
    )


def _message(text: str) -> InboundMessage:
    return InboundMessage(
        tenant_id=1, tenant_slug="t", tenant_timezone="Asia/Taipei", platform="line",
        platform_user_id="u1", customer_display_name="客人", text=text,
        timestamp=datetime(2026, 11, 10, 2, 0, tzinfo=timezone.utc),
    )


_URGENT = _out(is_urgent=True, urgency_category="water")


def test_llm_urgent_pushes_owner_even_when_system_is_off():
    provider = FakeProvider(_URGENT)
    decision = _service(provider, system_on=False).handle_message(message=_message("浴室地板全濕了"))

    assert decision.action_type == "push_owner_urgent"
    assert decision.was_urgent is True
    assert decision.customer_reply_text is None
    assert "浴室地板全濕了" in decision.owner_push_text
    assert OWNER_PUSH_URGENT_KEYWORDS_PREFIX not in decision.owner_push_text  # no keyword matched
    assert decision.log_payload["urgency_source"] == "llm"
    assert decision.log_payload["urgency_category"] == "water"
    assert decision.log_payload["urgency_matched_keywords"] == []


def test_keyword_hit_never_asks_the_llm():
    provider = FakeProvider(_out(is_urgent=False))
    decision = _service(provider).handle_message(message=_message("房間停電了"))

    assert decision.action_type == "push_owner_urgent"
    assert decision.log_payload["urgency_source"] == "keyword"
    assert provider.triggers == []


def test_emergency_with_booking_details_is_still_judged():
    # Codex review of 690bc1f: a head count or date must not hide an emergency.
    for text in ("4大人現在被鎖在外面", "12/20入住，現在門打不開"):
        provider = FakeProvider(_URGENT)
        decision = _service(provider).handle_message(message=_message(text))

        assert provider.triggers == [TYPE_9_MESSAGE_TRIAGE]
        assert decision.action_type == "push_owner_urgent"


def test_llm_not_urgent_falls_through_to_the_normal_flow():
    provider = FakeProvider(_out(is_urgent=False))
    decision = _service(provider, system_on=False).handle_message(message=_message("請問有停車位嗎"))

    assert provider.triggers[0] == TYPE_9_MESSAGE_TRIAGE
    assert decision.was_urgent is False
    assert decision.action_type != "push_owner_urgent"


def test_every_llm_failure_means_not_urgent():
    class _Down:
        def parse(self, **_):
            err = LLMTimeoutError("t")
            raise LLMFallbackExhaustedError("down", primary_error=err, fallback_error=err)

    def urgency(provider, enabled=None):
        triage = triage_message(
            raw_text="x", reference_year=2026, tenant_id=1, provider=provider, enabled=enabled
        )
        return None if triage is None else triage.urgency

    assert urgency(None) is None
    assert urgency(FakeProvider(_URGENT), enabled=False) is None
    assert urgency(_Down()) is None
    assert urgency(FakeProvider(None)) is None
    assert urgency(FakeProvider(_out(is_urgent=None))) is None
    assert urgency(FakeProvider(_out(is_urgent=False))) is None
    assert urgency(FakeProvider(_out(is_urgent=True))).category == "other"


def test_adapter_reads_only_a_real_boolean_and_known_category():
    out = openrouter_base._llm_output_from_dict(  # noqa: SLF001
        {"is_urgent": True, "urgency_category": "water"}
    )
    assert (out.is_urgent, out.urgency_category) == (True, "water")
    out = openrouter_base._llm_output_from_dict(  # noqa: SLF001
        {"is_urgent": "true", "urgency_category": "flood!!"}
    )
    assert (out.is_urgent, out.urgency_category) == (None, None)


def test_prompt_rules_out_cancellation_reasons_and_doubt():
    prompt = openrouter_base._build_system_prompt(2026, TYPE_9_MESSAGE_TRIAGE)  # noqa: SLF001
    assert "取消或改期的原因" in prompt
    assert "不確定 => false" in prompt
    assert '"is_urgent": "boolean"' in prompt
    other = openrouter_base._build_system_prompt(2026, "type_8_question_answer")  # noqa: SLF001
    assert "is_urgent" not in other
