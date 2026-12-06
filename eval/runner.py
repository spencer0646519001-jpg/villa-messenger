"""
CLI entry point for Villa Messenger Eval.

    python -m eval.runner                     # gold v1.4 (the 50-case regression set)
    python -m eval.runner --gold-set v2       # gold v2.0 (112-case blind holdout from
                                              # Sep-Nov 2026 prod logs; never tune on it)

    # with an LLM in the loop (calls OpenRouter; 3 runs by default, since LLM
    # output varies run to run), diffed against the rule-only baseline:
    python -m eval.runner --llm deepseek --out eval/results/llm_deepseek \\
        --baseline eval/results/baseline_v1_4

--llm none (default) is rule-based only and never touches the network. See
eval/llm.py for what prod / deepseek / openai build.

Verifies the gold file's SHA-256 against the frozen hash before touching anything
else, and ABORTS (nonzero exit, no results written) on any mismatch -- the dataset is
frozen and this run must refuse to silently score a different file (task section 1).

Older gold sets stay scoreable by passing --gold and --expected-sha256 together
(what changed between versions: docs/eval_gold_changelog.md):
  v1.3  expanded_gold_50_v1_3.jsonl  bb73af74cc8b692d28412799e03d9a9a9d32e197d8a33b0aea18a6c1b7bf6b47
  v1.2  expanded_gold_50_v1_2.jsonl  58e1e0e1cb8182dbf093dbf245d9fe26e35288ad4d7edb9ae9e67fccdfc06631
  v1.1  expanded_gold_50_v1_1.jsonl  df6e9f4570a9edacba9796787601fe84acbf50580d8b11445db0152615291d94
  v1    expanded_gold_50.jsonl       31ad2d77539a2250a1b9d04021373feca3496baed7e368d7ed04a32f93765688
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import traceback
from pathlib import Path

from app.domain.llm_provider import LLMProvider
from eval import llm as eval_llm
from eval import report, replay, scoring

FROZEN_GOLD_SHA256 = "0915cd04ad0649c0257e5bfee6d225d94e160e3944958eb96ff8cc9b2be65da8"

_PRIVATE = Path(__file__).resolve().parents[1] / ".." / "villa_eval_private"
_DEFAULT_GOLD_PATH = _PRIVATE / "eval_v1" / "expanded_gold_50_v1_4.jsonl"

# name -> (gold file, frozen SHA-256, default output dir). Both are frozen:
# changing a file means a new version here and in docs/eval_gold_changelog.md.
GOLD_SETS: dict[str, tuple[Path, str, str]] = {
    "v1": (_DEFAULT_GOLD_PATH, FROZEN_GOLD_SHA256, "eval/results/baseline_v1_4"),
    "v2": (
        _PRIVATE / "eval_v2" / "gold_v2_0.jsonl",
        "173f6198155059e76de8e72662e4d5f6783ada34677afa4cac4768e43425964c",
        "eval/results/baseline_v2_0",
    ),
}


class GoldShaMismatchError(RuntimeError):
    pass


def verify_gold_sha(gold_path: str | Path, expected_sha256: str = FROZEN_GOLD_SHA256) -> str:
    data = Path(gold_path).read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual.lower() != expected_sha256.lower():
        raise GoldShaMismatchError(
            f"Gold file SHA-256 mismatch for {gold_path}:\n"
            f"  expected: {expected_sha256}\n"
            f"  actual:   {actual}\n"
            "Aborting -- the frozen gold set must not be scored if it has changed."
        )
    return actual


def load_cases(gold_path: str | Path) -> list[dict]:
    cases = []
    with Path(gold_path).open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def _error_case_score(case: dict, exc: Exception) -> scoring.CaseScore:
    return scoring.CaseScore(
        case_id=case.get("case_id", "(unknown)"),
        source_label=case.get("source_label", ""),
        case_type=case.get("case_type", ""),
        action_expected=case.get("gold", {}).get("expected_action", ""),
        action_actual="(replay_error)",
        action_passed=False,
        overall_passed=False,
        failure_reasons=[f"replay_error: {type(exc).__name__}: {exc}"],
    )


def run(cases: list[dict], llm_provider: LLMProvider | None = None) -> list[scoring.CaseScore]:
    scores = []
    for case in cases:
        try:
            result = replay.run_case(case, llm_provider)
            scores.append(scoring.score_case(case, result))
        except Exception as exc:  # noqa: BLE001 -- one bad case must not abort the run
            print(f"[eval] case {case.get('case_id')} raised during replay: {exc}", file=sys.stderr)
            traceback.print_exc()
            scores.append(_error_case_score(case, exc))
    return scores


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Villa Messenger Eval runner")
    parser.add_argument(
        "--gold-set",
        choices=sorted(GOLD_SETS),
        default="v1",
        help="Which frozen gold set to score (default v1); sets --gold, --expected-sha256 and --out",
    )
    parser.add_argument("--gold", default=None, help="Path to a gold JSONL (overrides --gold-set)")
    parser.add_argument("--out", default=None, help="Output directory (default depends on --gold-set)")
    parser.add_argument(
        "--expected-sha256",
        default=None,
        help="Frozen gold SHA-256 to verify against (default: the --gold-set's frozen hash)",
    )
    parser.add_argument(
        "--llm",
        default="none",
        help="none = rule-based only (default); prod = the .env provider chain; "
        "deepseek / openai = one model; model:<openrouter id> = any model "
        "(calls OpenRouter, see eval/llm.py)",
    )
    parser.add_argument(
        "--route-only",
        default=None,
        help="Comma-separated OpenRouter provider slugs that may serve --llm model:<id> "
        "(e.g. deepinfra,parasail); no other host is used",
    )
    parser.add_argument(
        "--route-sort",
        choices=("latency", "throughput", "price"),
        default=None,
        help="Let OpenRouter pick the host for --llm model:<id> by this order",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=None,
        help="Repeat the whole gold set N times (default: 1 with --llm none, else 3)",
    )
    parser.add_argument(
        "--baseline",
        default=None,
        help="Earlier output dir (results.jsonl or aggregate.json) to diff per-case pass/fail against",
    )
    args = parser.parse_args(argv)
    set_path, set_sha, set_out = GOLD_SETS[args.gold_set]
    args.gold = args.gold or str(set_path)
    args.expected_sha256 = args.expected_sha256 or set_sha
    args.out = args.out or set_out
    if not eval_llm.is_valid_choice(args.llm):
        parser.error(f"--llm {args.llm!r}: expected one of {eval_llm.LLM_CHOICES} or model:<openrouter id>")
    runs = args.runs if args.runs is not None else (1 if args.llm == "none" else 3)
    if runs < 1:
        parser.error("--runs must be at least 1")

    try:
        sha = verify_gold_sha(args.gold, args.expected_sha256)
    except GoldShaMismatchError as exc:
        print(f"[eval] ABORT: {exc}", file=sys.stderr)
        return 1
    except FileNotFoundError as exc:
        print(f"[eval] ABORT: gold file not found: {exc}", file=sys.stderr)
        return 1
    print(f"[eval] gold SHA-256 verified: {sha}")

    try:
        route_only = [p.strip() for p in args.route_only.split(",") if p.strip()] if args.route_only else None
        llm = eval_llm.build_eval_llm(args.llm, route_only=route_only, route_sort=args.route_sort)
    except eval_llm.EvalLLMConfigError as exc:
        print(f"[eval] ABORT: {exc}", file=sys.stderr)
        return 1

    cases = load_cases(args.gold)
    print(f"[eval] loaded {len(cases)} cases; llm={llm.label}; runs={runs}")

    out_dir = Path(args.out)
    all_scores: list[list[scoring.CaseScore]] = []
    all_stats: list[dict | None] = []
    for i in range(1, runs + 1):
        provider = llm.counted()
        scores = run(cases, provider)
        stats = provider.stats() if provider is not None else None
        run_dir = out_dir if runs == 1 else out_dir / f"run_{i}"
        _write_run(scores, run_dir, llm.label, stats)
        all_scores.append(scores)
        all_stats.append(stats)
        passed = sum(1 for cs in scores if cs.overall_passed)
        calls = f", {stats['calls']} LLM calls" if stats else ""
        if stats and stats.get("latency_s"):
            lat = stats["latency_s"]
            calls += f", latency p50 {lat['p50']}s / p90 {lat['p90']}s / max {lat['max']}s"
        print(f"[eval] run {i}/{runs}: case-level pass {passed}/{len(scores)}{calls}")

    if runs > 1 or args.baseline:
        aggregate = report.compute_aggregate(all_scores, llm_label=llm.label, llm_stats=all_stats)
        if args.baseline:
            baseline = report.load_baseline_passes(args.baseline)
            aggregate["baseline_comparison"] = report.compare_to_baseline(
                aggregate, baseline, _portable_path(args.baseline)
            )
        report.write_aggregate(aggregate, out_dir)
        print(f"[eval] aggregate: mean {aggregate['case_pass_mean']}, "
              f"min {aggregate['case_pass_min']}, max {aggregate['case_pass_max']}")
    print(f"[eval] wrote results to {out_dir}/")
    return 0


def _portable_path(path: str) -> str:
    """What gets written into committed results: repo-relative when the path is
    inside the repo, else just the folder name -- never a host path with the
    developer's user name in it (public repo; Codex review of a06969b)."""
    resolved = Path(path).resolve()
    repo = Path(__file__).resolve().parents[1]
    try:
        return resolved.relative_to(repo).as_posix()
    except ValueError:
        return resolved.name


def _write_run(scores: list[scoring.CaseScore], run_dir: Path, llm_label: str, stats: dict | None) -> None:
    report.write_results_jsonl(scores, run_dir / "results.jsonl")
    summary = report.compute_summary(scores)
    if stats is not None:  # rule-only summaries stay byte-identical to earlier baselines
        summary["llm"] = {"label": llm_label, **stats}
    report.write_summary_json(summary, run_dir / "summary.json")
    report.write_report_md(summary, scores, run_dir / "report.md")


if __name__ == "__main__":
    raise SystemExit(main())
