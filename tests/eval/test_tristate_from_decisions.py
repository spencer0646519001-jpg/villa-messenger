from eval.replay import run_case
from eval.scoring import derive_actual_fields


def _case(case_id: str, turns: list[str]) -> dict:
    *history, final = turns
    return {
        "case_id": case_id,
        "pseudonymous_user_id": f"guest_{case_id}",
        "session_gap_hours": 1,
        "history": [{"role": "user", "content": t} for t in history],
        "input": final,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "", "expected_fields": {}},
    }


def _fields(case: dict) -> dict:
    return derive_actual_fields(run_case(case), case)


def test_pet_and_bbq_never_mentioned_stay_unknown():
    fields = _fields(_case("t-never", ["8/10入住 8/11退房 4大", "開2房"]))

    assert fields["has_pet"] is None
    assert fields["wants_bbq"] is None


def test_earlier_statement_survives_a_later_silent_turn():
    # Comma, not a space: "無寵物 要烤肉" currently leaks the pet negation into
    # BBQ (known parser bug, found 2026-12-02), which is not what this test is about.
    fields = _fields(_case("t-earlier", ["8/10入住 8/11退房 4大 無寵物，要烤肉", "開2房"]))

    assert fields["has_pet"] is False
    assert fields["wants_bbq"] is True


def test_later_statement_overwrites_earlier_one():
    fields = _fields(_case("t-overwrite", ["8/10入住 8/11退房 4大 有帶狗", "沒有寵物了 開2房"]))

    assert fields["has_pet"] is False


def test_pet_type_comes_from_the_final_turn_decision():
    case = _case("t-pet-type", ["8/10入住 8/11退房 4大 開2房 有帶狗"])

    result = run_case(case)
    fields = derive_actual_fields(result, case)

    assert fields["pet_type"] == result.final_decision.log_payload["parsed_pet_type"] == "dog"
    assert fields["needs_pet_count_confirmation"] is True
