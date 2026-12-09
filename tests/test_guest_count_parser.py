import pytest

from app.domain.guest_count_parser import has_labeled_guest_count, parse_guest_counts


@pytest.mark.parametrize(
    ("text", "expected_count"),
    [
        ("4人", 4),
        ("四人", 4),
        ("4位", 4),
        ("總共4位", 4),
        ("請問暑假四個人多少錢", 4),
    ],
)
def test_parse_total_guest_count(text: str, expected_count: int) -> None:
    result = parse_guest_counts(text)

    assert result.guest_count == expected_count
    assert result.adult_count == expected_count
    assert result.child_count is None
    assert result.confidence == "high"


@pytest.mark.parametrize(
    "text",
    [
        "8～12人", "8-12人", "8到12人", "8~12位", "20人左右", "20人上下",
        "大概20人", "差不多20人",
        # Codex review of commit 115c28b (P2): unit-bearing lower bound and
        # 至 as a separator used to fall through to a firm 8 or 12.
        "8人～12人", "8位到12位", "8至12人",
    ],
)
def test_ranged_or_approximate_total_guest_count_stays_unresolved(text: str) -> None:
    # eval failure_681/failure_682/failure_558 regression: a ranged or
    # approximate total count used to silently resolve to one end of the
    # range / the approximate figure instead of staying unresolved so the
    # reply can ask for a firm number.
    result = parse_guest_counts(text)

    assert result.guest_count is None
    assert result.adult_count is None


@pytest.mark.parametrize(
    ("text", "adults", "children", "total"),
    [
        ("2大2小", 2, 2, 4),
        ("兩大兩小", 2, 2, 4),
        ("大人2位小孩1位", 2, 1, 3),
        ("8大2小", 8, 2, 10),
        ("12大2小", 12, 2, 14),
        # "N個大人" was not read, so "大人\n3" became 3 adults (eval v2 1188)
        ("10個大人\n3個小孩", 10, 3, 13),
        ("十個大人三個小孩", 10, 3, 13),
        ("2個大人1個小孩", 2, 1, 3),
        ("2位大3位小", 2, 3, 5),
    ],
)
def test_parse_adults_and_children(text: str, adults: int, children: int, total: int) -> None:
    result = parse_guest_counts(text)

    assert result.adult_count == adults
    assert result.child_count == children
    assert result.guest_count == total
    assert result.needs_child_confirmation is True
    assert result.confidence == "high"


def test_infants_are_not_counted_as_guests() -> None:
    result = parse_guest_counts("2大1嬰兒")

    assert result.adult_count == 2
    assert result.infant_count == 1
    assert result.guest_count == 2
    assert result.needs_infant_confirmation is True
    assert result.confidence == "high"


def test_missing_guest_count_is_low_confidence() -> None:
    result = parse_guest_counts("請問還有房嗎")

    assert result.guest_count is None
    assert result.confidence == "low"


def test_number_wei_label_word_order() -> None:
    # "N位大人/小孩/嬰兒" -- number-然後-"位"-然後-label, distinct from the
    # already-covered "大人N位" / "N大人" orders.
    result = parse_guest_counts("8位大人1位嬰兒")

    assert result.adult_count == 8
    assert result.infant_count == 1
    assert result.guest_count == 8
    assert result.needs_infant_confirmation is True
    assert result.confidence == "high"


def test_number_wei_child_word_order() -> None:
    result = parse_guest_counts("2位大人3位小孩")

    assert result.adult_count == 2
    assert result.child_count == 3
    assert result.guest_count == 5


def test_label_theft_guard_survives_whitespace_gap() -> None:
    # Regression: a space between 大人's own "2位" and the following 小孩
    # label used to break the label-theft guard (it only matched labels
    # directly adjacent to the stolen number), letting 小孩 steal the "2"
    # that already belongs to 大人 instead of reading its own "1位".
    result = parse_guest_counts("大人 2位小孩 1位")

    assert result.adult_count == 2
    assert result.child_count == 1
    assert result.guest_count == 3


@pytest.mark.parametrize("text", ["10大2小", "8大4小 4人2間", "大人10位 開4間", "2小孩", "嬰兒1"])
def test_has_labeled_guest_count_true_for_bound_labels(text: str) -> None:
    assert has_labeled_guest_count(text) is True


@pytest.mark.parametrize(
    "text",
    ["4人2間 2人2間，帶小型犬1隻", "4人2間 2人2間，帶1小型犬", "4人房2間 大概",
     "4人", "全部", "小型犬1隻", "2大型犬", "1小狗"],
)
def test_has_labeled_guest_count_false_for_stray_characters(text: str) -> None:
    # Codex review of 0623791 (P1): a lone 大/小 ("小型犬", "大概") must not
    # count as an explicit headcount.
    assert has_labeled_guest_count(text) is False


@pytest.mark.parametrize(
    ("text", "adults", "children"),
    [("8大 帶1小型犬", 8, None), ("10大2小 1小狗", 10, 2), ("6大 2大型犬", 6, None),
     ("8大 帶1小隻狗", 8, None), ("8大 帶1小毛孩", 8, None), ("8大2小 1大隻狗", 8, 2)],
)
def test_pet_size_words_are_not_guest_labels(text: str, adults: int, children: int | None) -> None:
    # Codex review of 9d6b6de: "1小型犬" used to read as one child.
    result = parse_guest_counts(text)
    assert result.adult_count == adults
    assert result.child_count == children


@pytest.mark.parametrize(
    ("text", "total"),
    [("入住日期：9/5\n入住人數：7\n是否有寵物：無", 7), ("入住人數： 十\n", 10),
     ("入住人數：7\n是否烤肉：是（會有2位訪客）", 7)],
)
def test_form_label_bare_number_is_the_total(text: str, total: int) -> None:
    # eval candidate_634: the 入住人數 field already says the number is people.
    result = parse_guest_counts(text)
    assert (result.adult_count, result.guest_count, result.unresolved_reason) == (total, total, None)


@pytest.mark.parametrize(
    ("text", "reason"),
    [("入住人數：9-13\n", "range"), ("入住人數：20左右\n", "approximate"),
     ("入住人數：7（待確認）\n", None)],
)
def test_form_label_number_with_more_after_it_is_not_a_firm_total(text: str, reason: str | None) -> None:
    result = parse_guest_counts(text)
    assert result.guest_count is None
    assert result.unresolved_reason == reason


def test_form_label_bare_number_does_not_override_explicit_adults_and_children() -> None:
    result = parse_guest_counts("入住人數：7\n5大2小")
    assert (result.adult_count, result.child_count, result.guest_count) == (5, 2, 7)


@pytest.mark.parametrize("text", ["訂單編號：7\n", "人數：8\n", "小孩人數：2\n", "寵物人數：2\n"])
def test_bare_number_without_the_full_booking_label_is_not_a_headcount(text: str) -> None:
    # Codex review of e484dc5 (P1): only OUR form's 入住人數 field, not any 人數.
    assert parse_guest_counts(text).guest_count is None


@pytest.mark.parametrize("text", ["想訂一個大房間", "一個小家庭入住", "想找一個小房間"])
def test_one_ge_big_or_small_thing_is_not_a_guest(text: str) -> None:
    # Codex review of b501baa: 個 counts people only before 大人/小孩
    result = parse_guest_counts(text)
    assert (result.adult_count, result.child_count, result.guest_count) == (None, None, None)
