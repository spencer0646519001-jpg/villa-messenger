# Villa Messenger Eval — aggregate

LLM: deepseek:@preset/deepseek  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [38, 39, 39]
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
- run 1: 41 calls, 0 empty/failed; latency mean 6.08s, p50 4.52s, p90 14.3s, max 17.17s
- run 2: 41 calls, 0 empty/failed; latency mean 6.35s, p50 4.79s, p90 13.25s, max 18.2s
- run 3: 41 calls, 0 empty/failed; latency mean 7.15s, p50 5.94s, p90 14.11s, max 20.14s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
