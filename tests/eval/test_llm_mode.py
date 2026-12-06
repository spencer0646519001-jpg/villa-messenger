"""LLM mode of the eval: the provider must reach every place production uses it
(InquiryService, the room-count resolver, the off-topic gate), and the runner's
multi-run / baseline output must hold together. Never touches the network."""

import hashlib
import json

from app.domain.llm_fallback import (
    TYPE_4_STATE_CONTINUATION_JUDGMENT,
    TYPE_8_QUESTION_ANSWER,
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
    provider = CountingProvider(_ByTrigger({TYPE_8_QUESTION_ANSWER: _out(room_count=4, answer="value")}))

    with_llm = run_case(_case("t-room-llm", _ROOM_TURNS), provider)
    without_llm = run_case(_case("t-room-rules", _ROOM_TURNS))

    assert provider.calls[TYPE_8_QUESTION_ANSWER] >= 1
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


# ---- model comparison: any OpenRouter model, host routing, latency, fallbacks ----


def test_any_openrouter_model_with_host_routing(monkeypatch):
    from eval.llm import build_eval_llm

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "12")
    monkeypatch.setenv("LLM_ENABLED", "true")

    llm = build_eval_llm("model:deepseek/deepseek-v4-flash", route_only=["deepinfra", "parasail"])

    assert llm.provider._model == "deepseek/deepseek-v4-flash"
    assert llm.provider._timeout_s == 12
    assert llm.provider._extra_body == {
        "provider": {"only": ["deepinfra", "parasail"], "allow_fallbacks": False}
    }
    assert "deepinfra" in llm.label


def test_host_routing_is_refused_where_it_would_be_silently_ignored(monkeypatch):
    import pytest

    from eval.llm import EvalLLMConfigError, build_eval_llm

    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-not-used")
    monkeypatch.setenv("LLM_ENABLED", "true")
    for choice in ("prod", "deepseek"):
        with pytest.raises(EvalLLMConfigError):
            build_eval_llm(choice, route_sort="latency")
    with pytest.raises(EvalLLMConfigError):
        build_eval_llm("model:")


def test_runner_rejects_an_unknown_llm_choice():
    import pytest

    with pytest.raises(SystemExit):
        runner.main(["--llm", "gpt-whatever"])


def test_openrouter_request_carries_routing_only_when_asked(monkeypatch):
    import sys
    import types

    from app.adapters.llm.openrouter_base import OpenRouterProviderBase

    sent: list[dict] = []

    class _Completions:
        def create(self, **kwargs):
            sent.append(kwargs)
            message = types.SimpleNamespace(content="{}")
            return types.SimpleNamespace(choices=[types.SimpleNamespace(message=message)])

    class _OpenAI:
        def __init__(self, **_):
            self.chat = types.SimpleNamespace(completions=_Completions())

    monkeypatch.setitem(sys.modules, "openai", types.SimpleNamespace(OpenAI=_OpenAI))
    args = dict(raw_text="8/10 6人", reference_year=2026, trigger="t", tenant_id=1)

    OpenRouterProviderBase(api_key="k", model="m").parse(**args)  # what production builds
    OpenRouterProviderBase(api_key="k", model="m", provider_routing={"sort": "latency"}).parse(**args)

    assert sent[0]["extra_body"] is None
    assert sent[1]["extra_body"] == {"provider": {"sort": "latency"}}


def test_counting_provider_reports_latency_and_fallbacks():
    from app.adapters.llm.fallback_provider import FallbackLLMProvider, LLMProviderIdentity
    from app.domain.llm_provider import LLMHTTPError

    class _Down:
        def parse_strict(self, **_):
            raise LLMHTTPError("primary down")

    class _Up:
        def parse_strict(self, **_):
            return _out(intent="booking")

    chain = FallbackLLMProvider(
        primary_provider=_Down(), fallback_provider=_Up(),
        primary_identity=LLMProviderIdentity(provider="p", model="p"),
        fallback_identity=LLMProviderIdentity(provider="f", model="f"),
    )
    provider = CountingProvider(chain)
    for _ in range(2):
        provider.parse(raw_text="x", reference_year=2026, trigger="t", tenant_id=1)

    stats = provider.stats()
    assert stats["calls"] == 2
    assert stats["fallbacks"] == 2
    assert set(stats["latency_s"]) == {"mean", "p50", "p90", "max"}


def test_fallback_count_only_counts_answers_the_fallback_gave():
    from app.adapters.llm.fallback_provider import FallbackLLMProvider, LLMProviderIdentity
    from app.domain.llm_provider import LLMFallbackExhaustedError, LLMHTTPError

    class _Down:
        def parse_strict(self, **_):
            raise LLMHTTPError("down")

    chain = FallbackLLMProvider(
        primary_provider=_Down(), fallback_provider=_Down(),
        primary_identity=LLMProviderIdentity(provider="p", model="p"),
        fallback_identity=LLMProviderIdentity(provider="f", model="f"),
    )
    provider = CountingProvider(chain)
    try:
        provider.parse(raw_text="x", reference_year=2026, trigger="t", tenant_id=1)
    except LLMFallbackExhaustedError:
        pass

    stats = provider.stats()
    assert (stats["fallbacks"], stats["fallback_also_failed"]) == (0, 1)


def test_latency_median_of_an_even_count_is_the_midpoint():
    from eval.llm import _latency_summary

    assert _latency_summary([1.0, 9.0])["p50"] == 5.0
    assert _latency_summary([2.0])["p90"] == 2.0
    assert _latency_summary([float(i) for i in range(1, 11)])["p90"] == 9.1


def test_committed_results_never_carry_a_host_path(tmp_path):
    # Codex review of a06969b: a temp-dir baseline wrote C:\Users\<name>\... into
    # a committed aggregate.json in this public repo.
    gold, sha = _write_gold(tmp_path)
    baseline = tmp_path / "some_baseline"
    baseline.mkdir()
    (baseline / "results.jsonl").write_text(json.dumps({"case_id": "t-cli", "overall_passed": True}) + "\n", encoding="utf-8")
    out = tmp_path / "out"

    runner.main(["--gold", gold, "--expected-sha256", sha, "--out", str(out), "--baseline", str(baseline)])

    aggregate = json.loads((out / "aggregate.json").read_text(encoding="utf-8"))
    label = aggregate["baseline_comparison"]["baseline"]
    assert label.endswith("some_baseline")
    assert ":" not in label and not label.startswith("/")  # relative, no drive letter or host root


def test_baseline_from_a_smaller_gold_version_reports_its_own_case_count():
    # Codex review of b7fe524: a v1.4 (50-case) baseline was shown as "38/53".
    from eval.report import compare_to_baseline

    aggregate = {"per_case": {f"c{i}": {"status": "stable_pass"} for i in range(53)}}
    baseline = {f"c{i}": i < 38 for i in range(50)}
    cmp = compare_to_baseline(aggregate, baseline, "old")
    assert (cmp["baseline_passed"], cmp["baseline_total"]) == (38, 50)
