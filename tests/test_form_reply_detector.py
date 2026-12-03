from app.domain.form_reply_detector import looks_like_structured_form_reply


def test_labeled_form_reply_still_matches() -> None:
    text = (
        "聯絡人:林小姐\n"
        "聯絡電話:0912345678\n"
        "入住日期:8/15\n"
        "入住人數:8位大人1位嬰兒\n"
        "是否有寵物(僅限小型寵物,每隻酌收NT500):否\n"
        "是否烤肉(酌收清潔費NT1,000):是\n"
        "幾台車:2-3台"
    )
    assert looks_like_structured_form_reply(text) is True


def test_unlabeled_form_reply_matches_real_regression_case() -> None:
    # eval candidate_25/26 (villa_eval_private/eval_v1/expanded_gold_50_v1_1.jsonl):
    # this exact line-by-line, no-label reply used to fall through to FAQ-topic
    # matching (hit the "pets" topic via 無寵物, which isn't booking-equivalent)
    # and get locked into inquiry_type="faq", so the whole turn's dates/guest
    # count/pet status never reached conversation_states.
    text = "王小明\n[PHONE]\n8/8-8/9\n6位\n無寵物"
    assert looks_like_structured_form_reply(text) is True


def test_unlabeled_short_question_is_not_a_form_reply() -> None:
    text = "8/8-8/9\n請問\n還有房嗎"
    assert looks_like_structured_form_reply(text) is False


def test_unlabeled_too_few_lines_is_not_a_form_reply() -> None:
    text = "8/8-8/9\n6位"
    assert looks_like_structured_form_reply(text) is False


def test_unlabeled_long_sentence_line_does_not_count_toward_threshold() -> None:
    # 3 lines total, but one reads as a real sentence (well over the short-line
    # cap) -- only 2 lines qualify as bare answers, under the 3-line minimum.
    text = "8/8-8/9\n6位\n這次是我第二次來,上次住得很開心還會再回來"
    assert looks_like_structured_form_reply(text) is False


def test_no_date_or_guest_signal_is_not_a_form_reply() -> None:
    text = "王小明\n[PHONE]\n無寵物\n沒有其他問題"
    assert looks_like_structured_form_reply(text) is False


def test_unlabeled_form_yes_no_lines_are_pet_then_bbq_answers():
    # eval failure_326: the template retyped without labels, in order.
    from app.domain.form_reply_detector import positional_pet_and_bbq_answers

    assert positional_pet_and_bbq_answers("王小明\n[PHONE]\n9/25\n10大2小\n否\n是\n3台車") == (False, True)
    assert positional_pet_and_bbq_answers("王小明\n[PHONE]\n9/25\n10大2小\n否") == (False, None)
    # not form-shaped: no name/phone lines before the dates, so 是 answers something else
    assert positional_pet_and_bbq_answers("8/10\n8人\n是") == (None, None)
    # a labeled form is read by its labels, never by position
    labeled = "聯絡人：王小明\n入住日期：9/25\n入住人數：10大2小\n是否有寵物：否\n是"
    assert positional_pet_and_bbq_answers(labeled) == (None, None)
