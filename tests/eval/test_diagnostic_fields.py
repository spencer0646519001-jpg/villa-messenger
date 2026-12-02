from eval.replay import run_case
from eval.scoring import score_case


def _case(*, expected_inquiry_type: str, expected_action: str) -> dict:
    return {
        "case_id": "t-diagnostic",
        "pseudonymous_user_id": "guest_test_diagnostic",
        "session_gap_hours": 1,
        "history": [],
        "input": "8/10入住 8/11退房 4大2小 開2房 多少錢",
        "production_reference": {"system_state_at_time": "on"},
        "gold": {
            "expected_action": expected_action,
            "expected_fields": {"checkin_date": "2026-08-10", "inquiry_type": expected_inquiry_type},
        },
    }


def test_inquiry_type_mismatch_alone_does_not_fail_the_case():
    case = _case(expected_inquiry_type="not-what-the-app-says", expected_action="quoted")

    score = score_case(case, run_case(case))

    assert score.overall_passed is True
    assert [fs.field for fs in score.field_scores] == ["checkin_date"]
    [diagnostic] = score.diagnostic_field_scores
    assert diagnostic.field == "inquiry_type"
    assert diagnostic.passed is False
    assert not any("inquiry_type" in reason for reason in score.failure_reasons)


def test_wrong_action_still_fails_the_case():
    case = _case(expected_inquiry_type="not-what-the-app-says", expected_action="faq")

    score = score_case(case, run_case(case))

    assert score.overall_passed is False
    assert score.action_passed is False
