"""The LLM may fill what the rules could not READ, never what the rules read and
deliberately left open so the reply asks the customer
(docs/design_llm_no_guess_2026-12.md, root cause A). Every case here is a real
eval regression where an LLM guess replaced a deliberate "please confirm".

Each test also asserts the LLM was actually consulted -- otherwise "the rule
value survived" would pass for the wrong reason."""

from datetime import date

from app.adapters.llm.fake_provider import FakeProvider
from app.domain.inquiry_parser import parse_inquiry
from app.domain.llm_fallback import llm_fallback_parse
from app.domain.llm_provider import LLMOutput

_REFERENCE = date(2026, 7, 1)


def _out(**overrides) -> LLMOutput:
    values = dict(
        intent="booking", checkin_date=None, checkout_date=None, adult_count=None,
        child_count=None, infant_count=None, pet_count=None, has_pet=None,
        last_message_text=None, is_booking_intent=True, needs_clarification=False,
        clarification_reason=None,
    )
    values.update(overrides)
    return LLMOutput(**values)


def _run(text: str, llm: LLMOutput):
    provider = FakeProvider(llm)
    inquiry = parse_inquiry(text, reference_date=_REFERENCE)
    merged = llm_fallback_parse(
        inquiry, text, reference_date=_REFERENCE, is_quote_relevant=True,
        tenant_id=1, provider=provider, enabled=True,
    )
    assert provider.calls, "LLM was never consulted -- this test would prove nothing"
    return merged


def test_ranged_guest_count_is_not_filled_by_llm():
    merged = _run("想問10/24～26，8～12人包棟", _out(
        checkin_date="2026-10-24", checkout_date="2026-10-26", adult_count=12,
    ))

    assert merged.guests.adult_count is None
    assert merged.guests.unresolved_reason == "range"
    # dates were READ by the rules, and the LLM agrees -- unaffected
    assert merged.dates.checkout_date == "2026-10-26"


def test_unitless_form_range_is_not_filled_by_llm():
    text = "入住日期：9/26\n入住人數：9-13（待確認）\n是否有寵物：否\n是否烤肉：是（會有2位訪客）"
    merged = _run(text, _out(checkin_date="2026-09-26", adult_count=9))

    assert merged.guests.adult_count is None
    assert merged.guests.unresolved_reason == "range"


def test_enumerated_days_are_not_turned_into_a_stay_by_llm():
    text = "入住日期：8/15、16、17\n入住人數：5大2小\n是否有寵物：否\n是否烤肉：是"
    merged = _run(text, _out(checkin_date="2026-08-15", checkout_date="2026-08-18"))

    assert merged.dates.checkin_date == "2026-08-15"
    assert merged.dates.checkout_date is None
    assert merged.dates.unresolved_reason == "enumerated"


def test_two_candidate_ranges_are_not_picked_by_llm():
    text = "入住日期：8/24-8/26、8/25-8/27\n入住人數：20左右\n是否有寵物：0隻"
    merged = _run(text, _out(checkin_date="2026-08-24", checkout_date="2026-08-26", adult_count=20))

    assert (merged.dates.checkin_date, merged.dates.checkout_date) == (None, None)
    assert merged.dates.unresolved_reason == "multiple_ranges"
    assert merged.guests.adult_count is None


def test_unstated_pet_count_is_not_filled_by_llm():
    # Not the eval's form wording: a filled-in form no longer reaches the LLM
    # at all (step 3). A free-text booking that asks a pet question still does.
    text = "8/10入住 8/12退房 8人 會帶四個月小狗 可以帶狗嗎"
    merged = _run(text, _out(checkin_date="2026-08-10", checkout_date="2026-08-12", pet_count=1, has_pet=True))

    assert merged.pets.has_pet is True
    assert merged.pets.pet_count is None
    assert merged.pets.needs_pet_count_confirmation is True


# ---- what must keep working: the LLM still fills what the rules could NOT read ----


def test_dates_the_rules_cannot_read_are_still_filled_by_llm():
    text = "13人 下週五住到禮拜天"
    merged = _run(text, _out(checkin_date="2026-07-10", checkout_date="2026-07-12"))

    assert merged.dates.unresolved_reason is None
    assert (merged.dates.checkin_date, merged.dates.checkout_date) == ("2026-07-10", "2026-07-12")


def test_pet_count_is_still_filled_when_the_rules_saw_no_pet_at_all():
    text = "下週五住到禮拜天 8人 家裡兩隻柯基也會一起"
    merged = _run(text, _out(checkin_date="2026-07-10", checkout_date="2026-07-12", pet_count=2, has_pet=True))

    assert merged.pets.pet_count == 2
    assert merged.pets.has_pet is True


def test_known_tradeoff_rules_see_the_pet_but_not_its_count_so_the_reply_asks():
    # Accepted 2026-12-02 (Spencer: "沒寫數量就追問"): once the rules have SEEN a
    # pet and found no count, an unusual way of stating the count ("兩個") is
    # asked again rather than trusted to the LLM -- the same guard is what stops
    # "四個月小狗" from becoming 1 dog. Asking costs one turn; a wrong pet fee
    # does not. If this shows up in real traffic, teach the rule parser "N個".
    text = "8/10入住 8/12退房 8人 毛孩兩個也會一起"
    merged = _run(text, _out(checkin_date="2026-08-10", checkout_date="2026-08-12", pet_count=2, has_pet=True))

    assert merged.pets.pet_count is None
    assert merged.pets.needs_pet_count_confirmation is True


def test_vague_total_with_only_a_child_count_stays_unresolved():
    # Codex review of af445d4 (P1): the 2 children used to become a quotable
    # party of 2 (rules alone), and the LLM's adult guess then made it 12.
    text = "想問10/24～26，8～12人，其中2小"
    merged = _run(text, _out(checkin_date="2026-10-24", checkout_date="2026-10-26", adult_count=10, child_count=2))

    assert merged.guests.unresolved_reason == "range"
    assert (merged.guests.adult_count, merged.guests.child_count, merged.guests.guest_count) == (None, None, None)
    assert "guest_count" in merged.missing_fields


def test_explicit_adult_and_child_counts_win_over_a_rough_range():
    inquiry = parse_inquiry("10/24入住10/26退房 8~10人 6大4小 有空房嗎", reference_date=_REFERENCE)

    assert inquiry.guests.unresolved_reason is None
    assert (inquiry.guests.adult_count, inquiry.guests.child_count, inquiry.guests.guest_count) == (6, 4, 10)


def test_every_trigger_prompt_forbids_guessing():
    # Second line of defence only -- the merge guards above are what actually
    # hold; a model may ignore its prompt. Every trigger gets the same rules.
    from app.adapters.llm import openrouter_base
    from app.domain import llm_fallback

    triggers = [v for k, v in vars(llm_fallback).items() if k.startswith("TYPE_") and isinstance(v, str)]
    assert len(triggers) == 8
    for trigger in triggers:
        prompt = openrouter_base._build_system_prompt(2026, trigger)  # noqa: SLF001
        assert "不准猜" in prompt
        assert "8～12人" in prompt
        assert "四個月小狗" in prompt
        assert "8/15、16、17" in prompt
        # Codex review of 1b48d71 (P1): the ban must not reach the fuzzy-date
        # translation the LLM exists for, or it would stop filling dates the
        # rules cannot read.
        assert "下週五住到禮拜天" in prompt
        assert "需要你推測的數字或日期" not in prompt


# ---- step 3: the LINE form's own field labels are not an FAQ question ----

_FORM = (
    "哈囉，歡迎來枕123民宿😊\n\n請告知您想詢問的問題，欲訂房請提供以下資訊，有專人為您服務，謝謝。\n"
    "聯絡人：王小明\n聯絡電話：[PHONE]\n入住日期：8/10-8/12\n入住人數：8人\n"
    "是否有寵物(僅限小型寵物，每隻酌收NT500)：{pet}\n是否烤肉(酌收清潔費NT1,000)：{bbq}\n幾台車：2"
)


def _collides(text: str) -> bool:
    from app.domain.llm_fallback import _has_faq_booking_collision

    return _has_faq_booking_collision(text)


def test_filled_in_form_is_not_an_faq_collision_because_of_its_labels():
    assert _collides(_FORM.format(pet="無", bbq="是")) is False
    assert _collides(_FORM.format(pet="四個月小狗", bbq="")) is False  # unanswered field too


def test_a_real_faq_question_inside_a_form_answer_still_collides():
    assert _collides(_FORM.format(pet="可以帶狗嗎？", bbq="否")) is True
    assert _collides(_FORM.format(pet="無", bbq="是") + "\n\n想問假日包棟價格") is True


def test_free_text_booking_with_faq_question_still_collides():
    assert _collides("8/10-8/12 8人 可以帶狗嗎") is True


def test_blank_bbq_field_in_a_form_does_not_reach_the_llm():
    # Codex review of 220f421 (P1): with TYPE_3 fixed, the label "是否烤肉" on an
    # unanswered field still fired TYPE_5 and let the LLM decide the BBQ fee.
    text = _FORM.format(pet="無", bbq="")
    provider = FakeProvider(_out(wants_bbq=True))
    inquiry = parse_inquiry(text, reference_date=_REFERENCE)
    merged = llm_fallback_parse(
        inquiry, text, reference_date=_REFERENCE, is_quote_relevant=True,
        tenant_id=1, provider=provider, enabled=True,
    )

    assert provider.calls == []
    assert merged.bbq.mentioned is False


def test_ambiguous_bbq_answer_in_a_form_still_reaches_the_llm():
    # The customer's own answer mentions 烤肉 without a yes/no: that is genuine
    # ambiguity, so the LLM must still be asked (via TYPE_3 here -- the answer's
    # own 烤肉 is an FAQ word, and TYPE_3 is checked first).
    text = _FORM.format(pet="無", bbq="烤肉的話再看看")
    provider = FakeProvider(_out())
    inquiry = parse_inquiry(text, reference_date=_REFERENCE)
    assert inquiry.bbq.mentioned is False
    llm_fallback_parse(
        inquiry, text, reference_date=_REFERENCE, is_quote_relevant=True,
        tenant_id=1, provider=provider, enabled=True,
    )
    assert len(provider.calls) == 1


# ---- step 4: an LLM-found pet must reach the conversation state ----


def test_llm_found_pet_is_marked_mentioned_so_state_records_it():
    text = "下週五住到禮拜天 8人 家裡兩隻柯基也會一起"
    assert parse_inquiry(text, reference_date=_REFERENCE).pets.mentioned is False

    merged = _run(text, _out(checkin_date="2026-07-10", checkout_date="2026-07-12", pet_count=2, has_pet=True))

    assert (merged.pets.mentioned, merged.pets.has_pet, merged.pets.pet_count) == (True, True, 2)


def test_llm_has_pet_false_alone_cannot_wipe_an_earlier_pet():
    from app.domain.log_payload_to_state_slots import log_payload_to_state_slots

    text = "改成下週五住到禮拜天"
    merged = _run(text, _out(checkin_date="2026-07-10", checkout_date="2026-07-12", has_pet=False))

    assert merged.pets.mentioned is False
    slots = log_payload_to_state_slots(
        {"parsed_has_pet": merged.pets.has_pet if merged.pets.mentioned else None}
    )
    # No has_pet slot, and pet_count None (COALESCE: None never overwrites).
    assert "has_pet" not in slots
    assert slots.get("pet_count") is None


def test_llm_found_pet_end_to_end_lands_in_state():
    from eval.llm import CountingProvider
    from eval.replay import run_case

    class _Provider:
        def parse(self, *, raw_text, reference_year, trigger, tenant_id):
            return _out(checkin_date="2026-08-10", checkout_date="2026-08-12", adult_count=8,
                        pet_count=2, has_pet=True)

    case = {
        "case_id": "t-pet-state", "pseudonymous_user_id": "guest_t_pet_state", "session_gap_hours": 1,
        "history": [], "input": "8/10入住 住2晚 8人 家裡兩隻柯基也會一起",
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    provider = CountingProvider(_Provider())
    result = run_case(case, provider)

    assert provider.stats()["calls"] >= 1
    assert result.final_state["pet_count"] == 2
    assert result.final_state["has_pet"] in (1, True)


def test_llm_zero_pet_count_on_an_unrelated_turn_cannot_wipe_an_earlier_pet():
    # Codex review of 93636c9 (P1): has_pet=False + pet_count=0 filled in by
    # the model on a date-change turn zeroed the stored pet.
    from app.domain.log_payload_to_state_slots import log_payload_to_state_slots
    from app.services.inquiry_service import InquiryService

    merged = _run("改成下週五住到禮拜天", _out(
        checkin_date="2026-07-10", checkout_date="2026-07-12", has_pet=False, pet_count=0,
    ))
    log: dict = {}
    InquiryService._add_pet_and_bbq_fields_to_log(log, merged)  # noqa: SLF001
    slots = log_payload_to_state_slots(log)

    assert merged.pets.mentioned is False
    assert "has_pet" not in slots
    assert slots.get("pet_count") is None


# ---- a filled-in booking form stays a booking (eval candidate_634 / 517) ----

_NOT_A_BOOKING = dict(intent="faq", is_booking_intent=False)


def test_llm_not_a_booking_cannot_turn_a_filled_form_into_faq():
    text = _FORM.format(pet="無", bbq="是") + "\n\n想問假日包棟價格 謝謝！"
    merged = _run(text, _out(**_NOT_A_BOOKING))

    assert merged.intent.inquiry_type in ("price", "availability", "booking_question")
    assert merged.dates.checkin_date == "2026-08-10"
    assert merged.llm_rejected_booking_intent is False


def test_llm_not_a_booking_cannot_reject_a_filled_form_on_date_translation():
    text = _FORM.format(pet="無", bbq="是").replace("8/10-8/12", "8/10")
    merged = _run(text, _out(**_NOT_A_BOOKING))

    assert merged.intent.inquiry_type in ("price", "availability", "booking_question")
    assert merged.llm_rejected_booking_intent is False


def test_llm_not_a_booking_still_wins_on_plain_text():
    merged = _run("8/10-8/12 8人 想問包棟是什麼意思", _out(**_NOT_A_BOOKING))

    assert merged.intent.inquiry_type == "faq"


def test_llm_not_a_booking_still_wins_on_a_form_that_is_not_ours():
    text = "活動：公司會議\n日期：8/10\n人數：8\n包棟是什麼意思，沒有要訂房"
    merged = _run(text, _out(**_NOT_A_BOOKING))

    assert merged.intent.inquiry_type == "faq"


# ---- a date + head count with no keyword the rules know (live test 2026-12-03) ----

_KEYWORDLESS_BOOKING = "8/15，16，17想訂6人\n謝謝"


def _replay_keywordless(llm_result):
    from eval.llm import CountingProvider
    from eval.replay import run_case

    class _Provider:
        def parse(self, *, raw_text, reference_year, trigger, tenant_id):
            return llm_result

    case = {
        "case_id": "t-keywordless", "pseudonymous_user_id": "guest_t_keywordless", "session_gap_hours": 1,
        "history": [], "input": _KEYWORDLESS_BOOKING,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }
    provider = CountingProvider(_Provider())
    return run_case(case, provider), provider


def test_comma_listed_days_are_enumerated_not_a_stay():
    inquiry = parse_inquiry(_KEYWORDLESS_BOOKING, reference_date=_REFERENCE)
    assert (inquiry.dates.checkin_date, inquiry.dates.checkout_date) == ("2026-08-15", None)
    assert inquiry.dates.unresolved_reason == "enumerated"
    # a time, a head count, a thousands-separated price (Codex review of 88bba1e, P2)
    for not_a_list in ("8/15，16點入住 6人", "8/15，16人", "8/15,16,000元,6人"):
        assert parse_inquiry(not_a_list, reference_date=_REFERENCE).dates.unresolved_reason is None


def test_keywordless_booking_reaches_the_llm_and_its_stay_is_not_guessed():
    provider = FakeProvider(_out(checkin_date="2026-08-15", checkout_date="2026-08-18", adult_count=6))
    inquiry = parse_inquiry(_KEYWORDLESS_BOOKING, reference_date=_REFERENCE)
    assert not inquiry.intent.is_inquiry  # the rules alone can't tell
    merged = llm_fallback_parse(
        inquiry, _KEYWORDLESS_BOOKING, reference_date=_REFERENCE, is_quote_relevant=False,
        tenant_id=1, provider=provider, enabled=True,
    )
    assert provider.calls

    assert merged.intent.inquiry_type in ("price", "availability", "booking_question")
    assert (merged.dates.checkin_date, merged.dates.checkout_date) == ("2026-08-15", None)
    assert merged.guests.guest_count == 6


def test_keywordless_booking_gets_a_customer_reply_when_the_llm_says_booking():
    result, provider = _replay_keywordless(_out(checkin_date="2026-08-15", adult_count=6))

    assert provider.stats()["calls"] >= 1
    assert result.final_composed.text  # the customer is answered, not left on 已讀


def test_keywordless_message_the_llm_rejects_still_reaches_the_owner():
    result, provider = _replay_keywordless(_out(**_NOT_A_BOOKING))

    assert provider.stats()["calls"] >= 1
    assert result.final_decision.action_type == "push_to_owner_only"
    assert result.final_composed.owner_push_text


def test_keywordless_message_still_reaches_the_owner_when_the_llm_is_down():
    result, _ = _replay_keywordless(None)

    assert result.final_decision.action_type == "push_to_owner_only"
    assert result.final_composed.owner_push_text
