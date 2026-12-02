# Villa Messenger Eval — aggregate

LLM: model:anthropic/claude-haiku-5.5  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [39, 39, 39]
- mean 39.0/50, min 39/50, max 39/50

## flaky (0)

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
- run 1: 41 calls, 0 empty/failed; latency mean 3.62s, p50 3.25s, p90 4.99s, max 6.8s
- run 2: 41 calls, 0 empty/failed; latency mean 3.55s, p50 3.17s, p90 4.92s, max 5.7s
- run 3: 41 calls, 0 empty/failed; latency mean 3.59s, p50 3.12s, p90 4.89s, max 5.78s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): candidate_21
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
