# Villa Messenger Eval — aggregate

LLM: model:openai/gpt-4o-mini  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [36, 35, 35]
- mean 35.33/50, min 35/50, max 36/50

## flaky (1)
- failure_681 (1/3)

## stable_fail (14)
- candidate_10 (0/3)
- candidate_21 (0/3)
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
- run 1: 40 calls, 0 empty/failed; latency mean 2.98s, p50 2.68s, p90 4.42s, max 5.74s
- run 2: 40 calls, 0 empty/failed; latency mean 2.93s, p50 2.63s, p90 4.37s, max 5.08s
- run 3: 40 calls, 0 empty/failed; latency mean 2.93s, p50 2.74s, p90 4.28s, max 4.79s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): candidate_25, candidate_26
- Passed before, now flaky: failure_681
