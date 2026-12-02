# Villa Messenger Eval — aggregate

LLM: model:google/gemini-2.5-flash-lite  |  runs: 3  |  cases: 50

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
- run 1: 41 calls, 0 empty/failed; latency mean 1.45s, p50 1.32s, p90 1.61s, max 3.67s
- run 2: 41 calls, 0 empty/failed; latency mean 1.36s, p50 1.36s, p90 1.53s, max 1.96s
- run 3: 41 calls, 0 empty/failed; latency mean 1.31s, p50 1.24s, p90 1.58s, max 1.82s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): candidate_21
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
