"""The pre-commit PII guard: a public repo must never take a real customer's
name or phone number again (one name leaked 2026-08, cleaned 2026-12-03)."""

import importlib.util
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location(
    "check_no_customer_pii", Path(__file__).resolve().parents[1] / "scripts" / "check_no_customer_pii.py"
)
pii = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pii)

_NAMES = {"林測試"}  # stand-in for a name read from the private gold set


def test_a_customer_name_in_an_added_line_is_blocked():
    problems = pii.violations([("tests/test_x.py", 'text = "林測試\n[PHONE]"')], _NAMES)
    assert problems == ["tests/test_x.py: customer name 林**"]  # the report itself masks it


def test_a_real_mobile_number_is_blocked_in_either_format():
    # built at run time: a literal real-looking number here would trip the hook itself
    for number in ("09" + "87654321", "09" + "87-654-321"):
        assert pii.violations([("docs/a.md", f"電話 {number}")], set())


def test_the_homestays_own_number_and_test_fakes_pass():
    lines = [("cfg.json", '"phone": "0975-639-757"'), ("t.py", "0912345678"), ("t.py", "0912-345-678")]
    assert pii.violations(lines, set()) == []


def test_placeholders_pass():
    assert pii.violations([("t.py", "王小明 [GUEST_NAME] [PHONE]")], _NAMES) == []
