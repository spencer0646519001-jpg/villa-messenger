"""
LLM providers for eval runs: the same adapters production builds, wrapped so a
run can report how many LLM calls it made and how many came back empty.

  none      rule-based only (the default; never touches the network)
  prod      exactly what the deployed app builds from .env
            (build_llm_provider_from_env: primary, plus fallback if enabled)
  deepseek  one provider, model from LLM_PRIMARY_MODEL (default DeepSeek V4 Flash)
  openai    one provider, model from LLM_FALLBACK_MODEL (default gpt-4o-mini)
  model:<openrouter id>
            any OpenRouter model, e.g. model:qwen/qwen3.8-flash, for comparing
            candidates on the same gold set. Timeout: LLM_TIMEOUT_SECONDS.

route_only / route_sort pick WHICH HOST serves the model (OpenRouter's
"provider" routing: only these providers, or fastest first) -- e.g. keep a
DeepSeek model off China-hosted providers. Production never sets them.

Each run also reports per-call latency and, for prod, how often the fallback
model had to answer.

Anything other than "none" sends the gold set's (already anonymized) customer
text to OpenRouter -- the same text production already sends for real.
"""

from __future__ import annotations

import logging
import os
import statistics
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from app.domain.llm_provider import LLMOutput, LLMProvider

LLM_CHOICES: tuple[str, ...] = ("none", "prod", "deepseek", "openai")

_ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
# Each single-model choice reads the env vars production reads for that model's
# slot in the provider chain (deepseek = primary, openai = fallback), so a slow
# reply that production would wait for is not scored as a timeout here.
_MODEL_ENV_BY_CHOICE = {"deepseek": "LLM_PRIMARY_MODEL", "openai": "LLM_FALLBACK_MODEL"}
_MODEL_PREFIX = "model:"
_FALLBACK_LOGGER = "app.adapters.llm.fallback_provider"
_TIMEOUT_ENV_BY_CHOICE = {
    "deepseek": ("LLM_TIMEOUT_SECONDS", 5.0),
    "openai": ("LLM_FALLBACK_TIMEOUT_SECONDS", 8.0),
}


class _FallbackCounter(logging.Handler):
    """FallbackLLMProvider logs one WARNING each time the primary model fails
    and the fallback is tried; counting those records is how a run sees it
    without reaching into the provider."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.answered = 0
        self.both_failed = 0

    def emit(self, record: logging.LogRecord) -> None:
        message = record.getMessage()
        if "fallback triggered" not in message:
            return
        # Both models failing logs the same prefix; only a succeeded fallback
        # actually answered (Codex review of fa0351d, P1).
        if "final_status=succeeded" in message:
            self.answered += 1
        else:
            self.both_failed += 1


class CountingProvider:
    """Delegates to the real provider; counts calls, empty results, wall-clock
    latency, and fallbacks. The app only ever calls parse(), so that is all
    this exposes."""

    def __init__(self, inner: LLMProvider) -> None:
        self._inner = inner
        self.calls: Counter[str] = Counter()
        self.empty: Counter[str] = Counter()
        self.latencies_s: list[float] = []
        self._fallbacks = _FallbackCounter()

    def parse(
        self, *, raw_text: str, reference_year: int, trigger: str, tenant_id: int
    ) -> LLMOutput | None:
        self.calls[trigger] += 1
        logger = logging.getLogger(_FALLBACK_LOGGER)
        logger.addHandler(self._fallbacks)
        started = time.perf_counter()
        try:
            out = self._inner.parse(
                raw_text=raw_text, reference_year=reference_year, trigger=trigger, tenant_id=tenant_id
            )
        finally:
            self.latencies_s.append(time.perf_counter() - started)
            logger.removeHandler(self._fallbacks)
        if out is None:
            self.empty[trigger] += 1
        return out

    def stats(self) -> dict:
        return {
            "calls": sum(self.calls.values()),
            "empty_or_failed": sum(self.empty.values()),
            "fallbacks": self._fallbacks.answered,
            "fallback_also_failed": self._fallbacks.both_failed,
            "latency_s": _latency_summary(self.latencies_s),
            "by_trigger": {
                t: {"calls": n, "empty_or_failed": self.empty[t]} for t, n in sorted(self.calls.items())
            },
        }


def _latency_summary(latencies: list[float]) -> dict | None:
    if not latencies:
        return None
    # statistics' own median/quantiles, not hand-rolled indexes: an even
    # count's median is the midpoint (Codex review of fa0351d, P2).
    p90 = statistics.quantiles(latencies, n=10, method="inclusive")[8] if len(latencies) > 1 else latencies[0]
    return {
        "mean": round(statistics.fmean(latencies), 2),
        "p50": round(statistics.median(latencies), 2),
        "p90": round(p90, 2),
        "max": round(max(latencies), 2),
    }


@dataclass(frozen=True)
class EvalLLM:
    label: str
    provider: LLMProvider | None

    def counted(self) -> CountingProvider | None:
        """A fresh counter per run, around the same underlying provider."""
        return None if self.provider is None else CountingProvider(self.provider)


class EvalLLMConfigError(RuntimeError):
    pass


def is_valid_choice(choice: str) -> bool:
    return choice in LLM_CHOICES or (choice.startswith(_MODEL_PREFIX) and len(choice) > len(_MODEL_PREFIX))


def build_eval_llm(
    choice: str, *, route_only: list[str] | None = None, route_sort: str | None = None
) -> EvalLLM:
    if choice == "none":
        return EvalLLM(label="none", provider=None)
    if not is_valid_choice(choice):
        raise EvalLLMConfigError(
            f"unknown --llm {choice!r}; expected one of {LLM_CHOICES} or model:<openrouter id>"
        )
    routing = _routing(route_only, route_sort)
    if routing and choice == "prod":
        raise EvalLLMConfigError("--route-only/--route-sort score one model; use them with model:<id>, not prod")

    from dotenv import load_dotenv

    load_dotenv(_ENV_PATH)  # override=False: anything set in the shell wins
    from app.adapters import llm as adapters

    if choice == "prod":
        provider = adapters.build_llm_provider_from_env()
        if provider is None:
            raise EvalLLMConfigError(
                "--llm prod: build_llm_provider_from_env() returned None "
                "(check LLM_ENABLED and OPENROUTER_API_KEY in .env)"
            )
        return EvalLLM(label=f"prod({os.environ.get('LLM_PROVIDER', 'deepseek')})", provider=provider)

    # An explicit model choice means "score this model", whatever .env's switch says.
    os.environ["LLM_ENABLED"] = "true"
    if choice.startswith(_MODEL_PREFIX):
        return _build_any_model(choice[len(_MODEL_PREFIX):], routing)
    if routing:
        raise EvalLLMConfigError("--route-only/--route-sort need --llm model:<openrouter id>")
    timeout_env, timeout_default = _TIMEOUT_ENV_BY_CHOICE[choice]
    built = adapters._build_provider(
        provider_name=choice,
        provider_env_name="--llm",
        model_env_name=_MODEL_ENV_BY_CHOICE[choice],
        timeout_s=adapters._env_float(timeout_env, default=timeout_default),
    )
    if built is None:
        raise EvalLLMConfigError(f"--llm {choice}: provider could not be built (is OPENROUTER_API_KEY set?)")
    return EvalLLM(label=f"{choice}:{built.model}", provider=built.provider)


def _routing(route_only: list[str] | None, route_sort: str | None) -> dict | None:
    routing: dict = {}
    if route_only:
        routing["only"] = list(route_only)
        routing["allow_fallbacks"] = False  # "only" must mean only, or the score lies
    if route_sort:
        routing["sort"] = route_sort
    return routing or None


def _build_any_model(model: str, routing: dict | None) -> EvalLLM:
    from app.adapters import llm as adapters
    from app.adapters.llm.openrouter_base import OpenRouterProviderBase

    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise EvalLLMConfigError(f"--llm model:{model}: OPENROUTER_API_KEY is not set")
    provider = OpenRouterProviderBase(
        api_key=api_key,
        model=model,
        timeout_s=adapters._env_float("LLM_TIMEOUT_SECONDS", default=5.0),
        provider_routing=routing,
    )
    label = f"model:{model}"
    if routing:
        label += f" route={routing}"
    return EvalLLM(label=label, provider=provider)
