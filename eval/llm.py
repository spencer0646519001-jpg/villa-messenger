"""
LLM providers for eval runs: the same adapters production builds, wrapped so a
run can report how many LLM calls it made and how many came back empty.

  none      rule-based only (the default; never touches the network)
  prod      exactly what the deployed app builds from .env
            (build_llm_provider_from_env: primary, plus fallback if enabled)
  deepseek  one provider, model from LLM_PRIMARY_MODEL (default DeepSeek V4 Flash)
  openai    one provider, model from LLM_FALLBACK_MODEL (default gpt-4o-mini)

Anything other than "none" sends the gold set's (already anonymized) customer
text to OpenRouter -- the same text production already sends for real.
"""

from __future__ import annotations

import os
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
_TIMEOUT_ENV_BY_CHOICE = {
    "deepseek": ("LLM_TIMEOUT_SECONDS", 5.0),
    "openai": ("LLM_FALLBACK_TIMEOUT_SECONDS", 8.0),
}


class CountingProvider:
    """Delegates to the real provider; counts calls and empty results per trigger.
    The app only ever calls parse(), so that is all this exposes."""

    def __init__(self, inner: LLMProvider) -> None:
        self._inner = inner
        self.calls: Counter[str] = Counter()
        self.empty: Counter[str] = Counter()

    def parse(
        self, *, raw_text: str, reference_year: int, trigger: str, tenant_id: int
    ) -> LLMOutput | None:
        self.calls[trigger] += 1
        out = self._inner.parse(
            raw_text=raw_text, reference_year=reference_year, trigger=trigger, tenant_id=tenant_id
        )
        if out is None:
            self.empty[trigger] += 1
        return out

    def stats(self) -> dict:
        return {
            "calls": sum(self.calls.values()),
            "empty_or_failed": sum(self.empty.values()),
            "by_trigger": {
                t: {"calls": n, "empty_or_failed": self.empty[t]} for t, n in sorted(self.calls.items())
            },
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


def build_eval_llm(choice: str) -> EvalLLM:
    if choice == "none":
        return EvalLLM(label="none", provider=None)
    if choice not in LLM_CHOICES:
        raise EvalLLMConfigError(f"unknown --llm {choice!r}; expected one of {LLM_CHOICES}")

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
