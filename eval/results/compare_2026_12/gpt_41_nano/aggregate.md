# Villa Messenger Eval — aggregate

LLM: model:openai/gpt-4.1-nano  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [36, 37, 37]
- mean 36.67/50, min 36/50, max 37/50

## flaky (1)
- candidate_21 (2/3)

## stable_fail (13)
- candidate_10 (0/3)
- candidate_25 (0/3)
- candidate_26 (0/3)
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
- run 1: 38 calls, 0 empty/failed; latency mean 2.51s, p50 2.24s, p90 3.18s, max 7.64s
- run 2: 38 calls, 0 empty/failed; latency mean 2.12s, p50 2.19s, p90 2.46s, max 3.35s
- run 3: 38 calls, 0 empty/failed; latency mean 2.21s, p50 2.23s, p90 2.55s, max 3.44s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): candidate_25, candidate_26
- Passed before, now flaky: (none)
