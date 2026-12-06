import pytest

from app.domain.pet_parser import parse_pet_count_answer, parse_pets


@pytest.mark.parametrize(
    "text",
    [
        "毛孩",
        "毛小孩",
        "狗",
        "狗狗",
        "小狗",
        "帶毛孩",
        "帶狗",
    ],
)
def test_parse_dog_mentions_without_count(text: str) -> None:
    result = parse_pets(text)

    assert result.has_pet is True
    assert result.pet_type == "dog"
    assert result.pet_count is None
    assert result.needs_pet_count_confirmation is True


@pytest.mark.parametrize(
    ("text", "expected_count"),
    [
        ("一隻毛孩", 1),
        ("帶一隻毛孩", 1),
        ("兩隻狗", 2),
        ("2隻狗", 2),
        ("帶2隻狗", 2),
        ("1毛孩", 1),
    ],
)
def test_parse_pet_count(text: str, expected_count: int) -> None:
    result = parse_pets(text)

    assert result.has_pet is True
    assert result.pet_type == "dog"
    assert result.pet_count == expected_count
    assert result.needs_pet_count_confirmation is False


def test_generic_pet_mentions_need_count_and_type_confirmation() -> None:
    result = parse_pets("會帶寵物")

    assert result.has_pet is True
    assert result.pet_type is None
    assert result.pet_count is None
    assert result.needs_pet_count_confirmation is True


def test_a_pet_policy_question_alone_does_not_record_a_pet() -> None:
    # Spencer's gold decision (eval candidate_31, replaces the 2026-08 rule that
    # "可以帶寵物嗎" meant a pet is coming): a question is not a statement. The
    # FAQ path answers it; has_pet stays unstated until the customer says so.
    for text in ("可以帶寵物嗎", "可以帶寵物對嗎", "能帶狗狗嗎？", "可以帶大狗嗎"):
        result = parse_pets(text)
        assert result.mentioned is False, text


def test_a_statement_next_to_a_pet_question_still_records_the_pet() -> None:
    assert parse_pets("會帶四個月小狗 可以帶狗嗎").has_pet is True
    assert parse_pets("可以帶兩隻狗嗎").pet_count == 2


def test_zero_and_stays_home_answers_mean_no_pet() -> None:
    for text in ("是否有寵物(僅限小型寵物，每隻酌收NT500)：0隻", "是否有寵物：0", "毛孩這次不來", "狗狗不會一起"):
        result = parse_pets(text)
        assert (result.has_pet, result.mentioned) == (False, True), text
    # a later clause about something else is not the pet staying home
    assert parse_pets("狗狗很乖，不來也沒關係").has_pet is True


def test_no_pet_mention() -> None:
    result = parse_pets("請問四個人多少錢")

    assert result.has_pet is False
    assert result.pet_count is None
    assert result.needs_pet_count_confirmation is False


@pytest.mark.parametrize(
    "text",
    [
        "是否有寵物(僅限小型寵物,每隻酌收NT500):否",
        "是否有寵物:否",
        "沒有帶寵物",
        "不帶寵物",
        "不需要寵物",
        "不要寵物",
        "不要帶狗",
    ],
)
def test_labeled_or_natural_pet_negation_is_no_pet(text: str) -> None:
    result = parse_pets(text)

    assert result.has_pet is False
    assert result.pet_count is None
    assert result.needs_pet_count_confirmation is False
    assert result.mentioned is True


def test_mentioned_false_when_no_pet_mention() -> None:
    # Callers rely on mentioned=False to avoid clobbering an existing has_pet
    # flag on a message that never brought up pets at all.
    assert parse_pets("請問四個人多少錢").mentioned is False


def test_pet_negation_yields_to_explicit_count() -> None:
    result = parse_pets("沒有帶大狗但有帶1隻小狗")

    assert result.has_pet is True
    assert result.pet_count == 1


@pytest.mark.parametrize(
    "text",
    [
        "是否有寵物 (僅限小型寵物,每隻酌收 NT500):四個月小狗",
        "是否有寵物 (僅限小型寵物,每隻酌收 NT500):是",
        "是否有寵物:有養狗",
    ],
)
def test_shi_fou_label_is_not_misread_as_negation(text: str) -> None:
    # Regression: "是否有寵物" contains "否" (as part of "是否" = "whether"),
    # which must NOT be treated as a negation answer regardless of what the
    # customer actually filled in after the colon.
    result = parse_pets(text)

    assert result.has_pet is True
    assert result.needs_pet_count_confirmation is True


def test_shi_fou_label_with_explicit_negation_answer_is_still_no_pet() -> None:
    result = parse_pets("是否有寵物:否")

    assert result.has_pet is False


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1隻", 1),
        ("1只", 1),
        ("1", 1),
        ("一隻", 1),
        ("2隻", 2),
        ("  3隻  ", 3),
    ],
)
def test_parse_pet_count_answer(text: str, expected: int) -> None:
    assert parse_pet_count_answer(text) == expected


@pytest.mark.parametrize("text", ["", "沒有", "1隻狗", "幾隻都可以"])
def test_parse_pet_count_answer_rejects_non_bare_answers(text: str) -> None:
    # Repeating the pet noun, or anything not a bare number(+unit), is not a
    # contextual count answer -- parse_pets() already handles those cases.
    assert parse_pet_count_answer(text) is None


def test_describing_the_dog_is_not_leaving_it_home() -> None:
    # Codex review of ab340df: the stays-home phrase must end the clause.
    for text in ("狗狗不會跟陌生人亂跑", "狗狗不會一起睡床上"):
        assert parse_pets(text).has_pet is True, text
    assert parse_pets("狗狗不會一起了").has_pet is False


def test_a_size_word_between_count_and_pet_keeps_the_count() -> None:
    # "一隻大狗" lost its count; with 大狗 now a pets-FAQ word the reply could
    # never take the count (Codex review of ab340df).
    assert parse_pets("一隻大狗").pet_count == 1
    assert parse_pets("兩隻中型狗").pet_count == 2


@pytest.mark.parametrize(
    "text, count",
    [
        ("5/1 兩大，會帶 1 隻貓", 1),
        ("是否有寵物：一隻貓貓", 1),
        ("兩隻貓咪", 2),
        ("有帶貓咪", None),
    ],
)
def test_cats_are_pets(text: str, count: int | None) -> None:
    # Codex review of 061406a: cats are accepted now, so the rules must see
    # them even with the LLM down -- or the pet fee and the confirmation drop.
    result = parse_pets(text)
    assert (result.has_pet, result.pet_count, result.pet_type) == (True, count, "cat")


def test_cat_permission_question_and_negation_are_not_a_pet() -> None:
    assert parse_pets("可以帶貓嗎").has_pet is False
    assert parse_pets("沒有帶貓").has_pet is False


@pytest.mark.parametrize("text", ["1隻狗和1隻貓", "2隻狗1隻貓", "不是2隻狗，是1隻狗"])
def test_two_pet_counts_in_one_message_ask_instead_of_guessing(text: str) -> None:
    # Codex reviews of 6020007 / 61a2008: the first count undercharges a list,
    # the sum overcharges a correction. Ask the guest.
    result = parse_pets(text)
    assert (result.has_pet, result.pet_count, result.needs_pet_count_confirmation) == (True, None, True)
