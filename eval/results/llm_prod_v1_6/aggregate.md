# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 54

## Case-level pass
- per run: [54, 54, 54]
- mean 54.0/54, min 54/54, max 54/54

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 185 calls, 0 empty/failed; latency mean 2.08s, p50 1.89s, p90 2.45s, max 12.78s
- run 2: 185 calls, 0 empty/failed; latency mean 2.02s, p50 1.9s, p90 2.32s, max 8.87s
- run 3: 185 calls, 0 empty/failed; latency mean 1.99s, p50 1.88s, p90 2.38s, max 7.05s

## vs baseline `eval/results/llm_prod_v1_6` (54/54 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
