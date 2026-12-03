import pytest

from app.domain.inquiry_intent import parse_inquiry_intent


@pytest.mark.parametrize("text", ["多少錢", "價格", "價錢", "費用", "報價"])
def test_price_intent(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "price"


@pytest.mark.parametrize("text", ["有房嗎", "空房", "還有房", "可訂", "有空"])
def test_availability_intent(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "availability"


@pytest.mark.parametrize("text", ["我要訂房", "想預訂", "幫我保留"])
def test_booking_question_intent(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "booking_question"


def test_price_is_preferred_when_price_and_availability_appear() -> None:
    result = parse_inquiry_intent("5/12還有房嗎多少錢")

    assert result.is_inquiry is True
    assert result.inquiry_type == "price"


def test_unknown_non_inquiry() -> None:
    result = parse_inquiry_intent("好的謝謝")

    assert result.is_inquiry is False
    assert result.inquiry_type == "unknown"


def test_other_question_can_be_faq() -> None:
    result = parse_inquiry_intent("可以烤肉嗎")

    assert result.is_inquiry is True
    assert result.inquiry_type == "faq"


@pytest.mark.parametrize(
    "text",
    ["12人 7/10號可以嗎?", "14人 7/10可以嗎", "7/10號可以嗎?", "12人可以嗎"],
)
def test_booking_signal_with_generic_faq_term_is_availability(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "availability"


@pytest.mark.parametrize("text", ["7/10可以帶寵物嗎", "12人可以烤肉嗎"])
def test_explicit_faq_topic_with_booking_signal_stays_faq(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "faq"


@pytest.mark.parametrize("text", ["可以帶寵物嗎", "有什麼設備"])
def test_pure_explicit_faq_topic_stays_faq(text: str) -> None:
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "faq"


def test_booking_equivalent_topic_with_booking_signals_is_availability() -> None:
    result = parse_inquiry_intent("您好,請問8/15是否還可以包棟嗎?人數9位,謝謝")

    assert result.is_inquiry is True
    assert result.inquiry_type == "availability"


def test_any_booking_equivalent_topic_wins_rule_fallback_collision() -> None:
    result = parse_inquiry_intent("8/15 包棟可以帶寵物嗎 9人")

    assert result.inquiry_type == "availability"


def test_structured_form_reply_is_booking_question_not_faq() -> None:
    text = (
        "哈囉,歡迎來枕123民宿😊\n"
        "請告知您想詢問的問題,欲訂房請提供以下資訊,有專人為您服務,謝謝。\n"
        "聯絡人:林小姐\n"
        "聯絡電話:0912345678\n"
        "入住日期:8/15\n"
        "入住人數:8位大人1位嬰兒\n"
        "是否有寵物(僅限小型寵物,每隻酌收NT500):否\n"
        "是否烤肉(酌收清潔費NT1,000):是\n"
        "幾台車:2-3台"
    )
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "booking_question"


def test_structured_form_reply_without_booking_keyword_is_booking_question() -> None:
    # Same shape as above but WITHOUT the "欲訂房" boilerplate line, so the
    # _BOOKING_TERMS short-circuit can't fire -- only the field-line shape
    # (label:value x3+ with a real date/guest-count signal) can catch this.
    text = (
        "聯絡人:林小姐\n"
        "聯絡電話:0912345678\n"
        "入住日期:8/15\n"
        "入住人數:8位大人1位嬰兒\n"
        "是否有寵物(僅限小型寵物,每隻酌收NT500):否\n"
        "是否烤肉(酌收清潔費NT1,000):是\n"
        "幾台車:2-3台"
    )
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "booking_question"


@pytest.mark.parametrize(
    "text",
    ["「8/10入住 8/11退房」", "8/8入住 8/9退房", "8/10入住8/12退房", "10/24入住10/26退房"],
)
def test_bare_full_date_range_is_booking_question(text: str) -> None:
    # eval failure_161/control_427/failure_404/failure_682 regression: a
    # message that states both checkin and checkout dates with no other
    # keyword used to fall all the way through to is_inquiry=False/"unknown".
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "booking_question"


@pytest.mark.parametrize("text", ["/紀錄", "/狀態"])
def test_command_prefix_is_non_inquiry(text: str) -> None:
    # eval candidate_19/candidate_20 regression: internal command syntax
    # leaking into the guest channel is not customer content at all.
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is False
    assert result.inquiry_type == "non_inquiry"


def test_unlabeled_form_reply_is_booking_question_not_pets_faq() -> None:
    # eval candidate_25/26 regression: no field labels at all (name/phone/dates/
    # headcount/pet-status each on its own bare line). Before the unlabeled-line
    # detector, "無寵物" hit the "pets" FAQ topic (not booking-equivalent) and
    # the whole turn -- despite carrying a full date range -- got locked into
    # inquiry_type="faq", so conversation_states never opened for it.
    text = "王小明\n[PHONE]\n8/8-8/9\n6位\n無寵物"
    result = parse_inquiry_intent(text)

    assert result.is_inquiry is True
    assert result.inquiry_type == "booking_question"


def test_a_declined_booking_is_not_a_booking() -> None:
    # eval control_500; real messages: "沒有說要訂", "這次沒有要訂房"
    for text in ("房東妳好，我們這次沒有要訂房。\n下次有機會再光顧，謝謝", "我只是先了解看看 沒有說要訂", "不訂了 謝謝"):
        assert parse_inquiry_intent(text).is_inquiry is False, text
    assert parse_inquiry_intent("想訂房 8/10 6人").inquiry_type == "booking_question"
    assert parse_inquiry_intent("不用訂金嗎").inquiry_type == "faq"  # 訂金 is the deposit


def test_breakage_compensation_goes_to_the_owner_not_pricing() -> None:
    # eval control_708: 多少錢 here is about damages, not a room price
    result = parse_inquiry_intent("老闆對不起 剛剛不小心打破了你的大玻璃杯 請問這樣需要賠償多少錢呢")
    assert result.is_inquiry is False


def test_an_incident_mentioned_next_to_a_booking_still_books() -> None:
    # Codex review of ab340df: only an incident-only message goes to the owner.
    result = parse_inquiry_intent("上次弄壞的杯子已經賠償了，這次想訂房 8/10 六人")
    assert result.inquiry_type == "booking_question"


def test_a_date_or_head_count_inside_an_incident_is_still_an_incident() -> None:
    # Codex review of eabf597: only an explicit booking word lets it through.
    for text in ("8/10入住時打破杯子，請問要賠多少錢", "剛剛6個人不小心打破玻璃杯，請問要賠多少錢"):
        assert parse_inquiry_intent(text).is_inquiry is False, text
