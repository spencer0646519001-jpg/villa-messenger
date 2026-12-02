# Villa Messenger Eval — aggregate

LLM: model:deepseek/deepseek-v4-flash route={'only': ['deepinfra'], 'allow_fallbacks': False}  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [39, 38, 39]
- mean 38.67/50, min 38/50, max 39/50

## flaky (1)
- candidate_21 (2/3)

## stable_fail (11)
- candidate_10 (0/3)
- candidate_31 (0/3)
- control_32 (0/3)
- control_500 (0/3)
- control_708 (0/3)
- failure_161 (0/3)
- failure_326 (0/3)
- failure_403 (0/3)
- failure_404 (0/3)
- failure_557 (0/3)
- failure_558 (0/3)

## LLM calls per run
- run 1: 41 calls, 0 empty/failed; latency mean 2.54s, p50 2.26s, p90 4.12s, max 5.35s
- run 2: 41 calls, 0 empty/failed; latency mean 2.11s, p50 2.0s, p90 2.69s, max 3.77s
- run 3: 42 calls, 0 empty/failed; latency mean 1.83s, p50 1.72s, p90 2.36s, max 4.32s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
