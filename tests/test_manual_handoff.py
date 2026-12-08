"""Messages staff must take: the LLM triage (TYPE_9) labels what a message asks
for, fixed rules decide the handover (docs/design_manual_handoff_2026-12.md).

Rule (Spencer 2026-12-06): the guest asks or requests something the system
can't answer -> handover (ack + owner push + pause); only informing /
greeting / thanking -> owner push only; an animal the tenant doesn't accept
-> handover. LLM off or failed -> today's flow, never a handover.
"""

from __future__ import annotations

from eval.replay import run_case

from app.adapters.llm import openrouter_base
from app.domain.llm_fallback import TYPE_9_MESSAGE_TRIAGE
from app.domain.llm_provider import LLMOutput
from app.domain.message_triage import MessageTriage, hand_over_reason
from app.domain.reply_text import MANUAL_REVIEW_MESSAGE, OWNER_PUSH_STUCK_HEADER


def _out(**kw) -> LLMOutput:
    base = dict(
        intent=None, checkin_date=None, checkout_date=None, adult_count=None,
        child_count=None, infant_count=None, pet_count=None, has_pet=None,
        last_message_text=None, is_booking_intent=None, needs_clarification=False,
        clarification_reason=None,
    )
    return LLMOutput(**{**base, **kw})


class TriageProvider:
    """Answers TYPE_9 with fixed labels; every other trigger gets no answer."""

    def __init__(self, triage: LLMOutput | None) -> None:
        self._triage = triage

    def parse(self, *, raw_text, reference_year, trigger, tenant_id):
        return self._triage if trigger == TYPE_9_MESSAGE_TRIAGE else None


def _run(text: str, triage: LLMOutput | None, *, mode: str = "on"):
    case = {
        "case_id": "t-handoff", "pseudonymous_user_id": "guest_t_handoff", "session_gap_hours": 24,
        "history": [], "input": text,
        "production_reference": {"system_state_at_time": mode},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    return run_case(case, llm_provider=TriageProvider(triage))


# ---- the rule (pure) -------------------------------------------------------

def test_the_rule():
    def reason(requests=(), species=(), allowed=("dog", "cat")):
        return hand_over_reason(MessageTriage(requests=requests, pet_species=species), allowed_species=allowed)

    assert reason(("booking_change",)) == "booking_change"
    assert reason(("booking", "unsupported")) == "unsupported"  # one unanswerable part is enough
    assert reason(("booking",), ("other",)) == "pet_species"
    assert reason(("booking",), ("dog", "cat")) is None
    assert reason(("booking",), ("unknown",)) is None  # a pet, kind not said: not a handover
    assert reason(("info_only",)) is None  # only informing: owner push, not a handover
    assert reason(("faq",)) is None
    assert reason(("booking",), ("other",), allowed=None) is None  # tenant set no list
    assert hand_over_reason(None, allowed_species=("dog",)) is None  # LLM off / failed


# ---- end to end through the production pipeline ----------------------------

def test_an_unanswerable_question_is_handed_over_and_the_bot_pauses():
    result = _run("請問有國旅補助嗎", _out(requests=["unsupported"]))
    composed = result.final_composed

    assert composed.text == MANUAL_REVIEW_MESSAGE
    assert composed.owner_push_text.startswith(OWNER_PUSH_STUCK_HEADER)
    assert "系統沒有答案" in composed.owner_push_text
    assert "自動恢復" in composed.owner_push_text  # the pause went in
    assert composed.pause_customer is not None
    assert result.final_decision.log_payload["action_taken"] == "manual_handoff"
    assert result.final_decision.log_payload["hand_over_reason"] == "unsupported"


def test_booking_business_is_handed_over_even_with_dates_in_it():
    result = _run("原本訂 12/20-12/21,可以改到 12/27 嗎", _out(requests=["booking_change"]))
    assert result.final_composed.text == MANUAL_REVIEW_MESSAGE
    assert "已訂房的事" in result.final_composed.owner_push_text


def test_an_animal_other_than_dog_or_cat_is_handed_over():
    result = _run("12/20-12/21 4大人 開2間 會帶一隻倉鼠", _out(requests=["booking"], pet_species=["other"]))
    assert result.final_composed.text == MANUAL_REVIEW_MESSAGE
    assert "目前接受:狗、貓" in result.final_composed.owner_push_text


def test_a_cat_is_not_handed_over():
    result = _run("12/20-12/21 4大人 開2間 會帶 1 隻貓", _out(requests=["booking"], pet_species=["cat"]))
    assert result.final_composed.text != MANUAL_REVIEW_MESSAGE


def test_only_informing_stays_an_owner_push_without_a_reply():
    result = _run("我們大概晚上七點到", _out(requests=["info_only"]))
    assert result.final_composed.text is None
    assert result.final_decision.log_payload["action_taken"] == "non_inquiry_uncategorized"


def test_off_mode_never_hands_over():
    result = _run("請問有國旅補助嗎", _out(requests=["unsupported"]), mode="off")
    assert result.final_composed.text is None
    assert result.final_composed.pause_customer is None


def test_no_triage_keeps_todays_flow():
    result = _run("請問有國旅補助嗎", None)
    assert result.final_composed.text != MANUAL_REVIEW_MESSAGE


# ---- the LLM boundary -------------------------------------------------------

def test_adapter_keeps_only_listed_labels():
    out = openrouter_base._llm_output_from_dict(  # noqa: SLF001
        {"requests": ["booking", "refund_now", 3, "unsupported"], "pet_species": ["cat", "dragon"]}
    )
    assert out.requests == ["booking", "unsupported"]
    assert out.pet_species == ["cat"]
    assert openrouter_base._llm_output_from_dict({"requests": "unsupported"}).requests == []  # noqa: SLF001


def test_triage_prompt_asks_for_labels_only_and_leans_to_staff_when_unsure():
    prompt = openrouter_base._build_system_prompt(2026, TYPE_9_MESSAGE_TRIAGE)  # noqa: SLF001
    assert '"requests": ["booking|faq|booking_change|unsupported|info_only"]' in prompt
    assert '"pet_species": ["dog|cat|other|unknown"]' in prompt
    assert "不確定某個問題算不算 \"faq\" 時,填 \"unsupported\"" in prompt  # Spencer: unsure -> staff
    assert "不要產生客人回覆" in prompt


def test_triage_prompt_keeps_open_inquiries_and_policy_questions_out_of_booking_change():
    # Codex review of 3f9da3e + Spencer 2026-12-06: changing dates mid-inquiry is
    # still booking; asking whether late checkout is allowed is the checkout FAQ;
    # "booked on another platform" is only informing.
    prompt = openrouter_base._build_system_prompt(2026, TYPE_9_MESSAGE_TRIAGE)  # noqa: SLF001
    assert "還在詢價、沒說已經訂好時,改日期、改人數、改房數也都是 \"booking\"" in prompt
    assert "客人明講已經訂好或付過訂金" in prompt
    assert "含問能不能延後退房" in prompt
    assert "在其他平台訂過" not in prompt
    # Codex review of c57163a: saying a booking exists, asking nothing, is only informing.
    assert "只是告知已經訂好(例如說在哪裡訂的),沒有要變更或處理任何事 => \"info_only\"" in prompt
