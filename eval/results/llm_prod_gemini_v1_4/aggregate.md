# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [50, 50, 50]
- mean 50.0/50, min 50/50, max 50/50

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 39 calls, 0 empty/failed; latency mean 1.85s, p50 1.67s, p90 2.33s, max 5.79s
- run 2: 39 calls, 0 empty/failed; latency mean 1.96s, p50 1.72s, p90 2.8s, max 3.11s
- run 3: 39 calls, 0 empty/failed; latency mean 1.95s, p50 1.82s, p90 2.67s, max 2.91s

## vs baseline `C:\Users\Spencer\AppData\Local\Temp/c13` (49/50 passed)
- Newly passing (every run): candidate_21
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
