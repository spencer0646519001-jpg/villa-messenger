"""LLM mode of the eval: the provider must reach every place production uses it
(InquiryService, the room-count resolver, the off-topic gate), and the runner's
multi-run / baseline output must hold together. Never touches the network."""

import hashlib
import json

from app.domain.llm_fallback import (
    TYPE_4_STATE_CONTINUATION_JUDGMENT,
    TYPE_7_ROOM_COUNT_ANSWER,
)
from app.domain.llm_provider import LLMOutput
from eval import runner
from eval.llm import CountingProvider
from eval.replay import run_case


def _out(**overrides) -> LLMOutput:
    fields = dict(
        intent=None, checkin_date=None, checkout_date=None, adult_count=None,
        child_count=None, infant_count=None, pet_count=None, has_pet=None,
        last_message_text=None, is_booking_intent=None, needs_clarification=False,
        clarification_reason=None,
    )
    fields.update(overrides)
    return LLMOutput(**fields)


class _ByTrigger:
    """Answers only the triggers it is given; everything else gets None, so the
    rest of the pipeline runs on its rules."""

    def __init__(self, outputs: dict[str, LLMOutput]) -> None:
        self._outputs = outputs

    def parse(self, *, raw_text: str, reference_year: int, trigger: str, tenant_id: int):
        return self._outputs.get(trigger)


def _case(case_id: str, turns: list[str]) -> dict:
    *history, final = turns
    return {
        "case_id": case_id,
        "pseudonymous_user_id": f"guest_{case_id}",
        "session_gap_hours": 1,
        "history": [{"role": "user", "content": t} for t in history],
        "input": final,
        "production_reference": {"system_state_at_time": "on"},
        "gold": {"expected_action": "quoted", "expected_fields": {}},
    }


_ROOM_TURNS = ["8/10入住 8/12退房 有空房嗎", "8大4小", "全部"]


def test_room_count_answer_reaches_the_llm_resolver():
    provider = CountingProvider(_ByTrigger({TYPE_7_ROOM_COUNT_ANSWER: _out(room_count=4)}))

    with_llm = run_case(_case("t-room-llm", _ROOM_TURNS), provider)
    without_llm = run_case(_case("t-room-rules", _ROOM_TURNS))

    assert provider.calls[TYPE_7_ROOM_COUNT_ANSWER] >= 1
    assert with_llm.final_state["room_count"] == 4
    assert with_llm.final_state["adult_count"] == 8
    assert without_llm.final_state["room_count"] is None


_OFF_TOPIC_TURNS = ["8/10入住 8/12退房 8大4小 有空房嗎", "我跟朋友說一下"]


def test_off_topic_message_reaches_the_llm_gate():
    provider = CountingProvider(
        _ByTrigger({TYPE_4_STATE_CONTINUATION_JUDGMENT: _out(is_booking_intent=False)})
    )

    with_llm = run_case(_case("t-off-llm", _OFF_TOPIC_TURNS), provider)
    without_llm = run_case(_case("t-off-rules", _OFF_TOPIC_TURNS))

    assert provider.calls[TYPE_4_STATE_CONTINUATION_JUDGMENT] == 1
    # LLM says "not continuing": stop re-asking the customer, tell the owner.
    assert with_llm.final_composed.text is None
    assert with_llm.final_composed.owner_push_text is not None
    assert without_llm.final_composed.text is not None


def test_counting_provider_reports_empty_results():
    provider = CountingProvider(_ByTrigger({}))
    run_case(_case("t-count", _ROOM_TURNS), provider)

    stats = provider.stats()
    assert stats["calls"] >= 1
    assert stats["empty_or_failed"] == stats["calls"]


def _write_gold(tmp_path) -> tuple[str, str]:
    case = _case("t-cli", ["8/10入住 8/11退房 4大2小 開2房 多少錢"])
    case["source_label"] = "TEST"
    case["case_type"] = "control"
    data = (json.dumps(case, ensure_ascii=False) + "\n").encode("utf-8")
    gold = tmp_path / "gold.jsonl"
    gold.write_bytes(data)
    return str(gold), hashlib.sha256(data).hexdigest()


def test_runner_multi_run_writes_per_run_dirs_and_baseline_diff(tmp_path):
    gold, sha = _write_gold(tmp_path)
    baseline = tmp_path / "baseline"
    baseline.mkdir()
    (baseline / "results.jsonl").write_text(
        json.dumps({"case_id": "t-cli", "overall_passed": False}) + "\n", encoding="utf-8"
    )
    out = tmp_path / "out"

    code = runner.main([
        "--gold", gold, "--expected-sha256", sha, "--out", str(out),
        "--runs", "2", "--baseline", str(baseline),
    ])

    assert code == 0
    assert (out / "run_1" / "results.jsonl").exists()
    assert (out / "run_2" / "results.jsonl").exists()
    aggregate = json.loads((out / "aggregate.json").read_text(encoding="utf-8"))
    assert aggregate["runs"] == 2
    assert aggregate["per_case"]["t-cli"] == {"passed_runs": 2, "runs": 2, "status": "stable_pass"}
    assert aggregate["baseline_comparison"]["newly_passing"] == ["t-cli"]
    assert "llm" not in json.loads((out / "run_1" / "summary.json").read_text(encoding="utf-8"))


def test_single_model_choice_uses_its_production_timeout(monkeypatch):
    from eval.llm import build_eval_llm

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "5")
    monkeypatch.setenv("LLM_FALLBACK_TIMEOUT_SECONDS", "8")
    monkeypatch.setenv("LLM_ENABLED", "true")  # build_eval_llm forces this on; restore after

    assert build_eval_llm("deepseek").provider._timeout_s == 5
    assert build_eval_llm("openai").provider._timeout_s == 8
