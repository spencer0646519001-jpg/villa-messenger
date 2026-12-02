# Villa Messenger Eval — aggregate

LLM: model:mistralai/mistral-small-2603  |  runs: 3  |  cases: 50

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
- run 1: 41 calls, 0 empty/failed; latency mean 1.79s, p50 1.53s, p90 2.37s, max 4.41s
- run 2: 41 calls, 0 empty/failed; latency mean 1.7s, p50 1.52s, p90 2.18s, max 3.36s
- run 3: 41 calls, 0 empty/failed; latency mean 1.66s, p50 1.57s, p90 2.05s, max 3.43s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): candidate_21
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
