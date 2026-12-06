# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 54

## Case-level pass
- per run: [54, 54, 54]
- mean 54.0/54, min 54/54, max 54/54

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 185 calls, 0 empty/failed; latency mean 2.15s, p50 2.09s, p90 2.65s, max 4.17s
- run 2: 185 calls, 0 empty/failed; latency mean 1.88s, p50 1.84s, p90 2.17s, max 3.19s
- run 3: 185 calls, 0 empty/failed; latency mean 1.89s, p50 1.81s, p90 2.21s, max 11.2s

## vs baseline `eval/results/llm_prod_v1_6` (54/54 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
