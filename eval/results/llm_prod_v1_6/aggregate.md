# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 54

## Case-level pass
- per run: [54, 54, 54]
- mean 54.0/54, min 54/54, max 54/54

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 185 calls, 0 empty/failed; latency mean 2.27s, p50 2.21s, p90 2.71s, max 6.45s
- run 2: 185 calls, 0 empty/failed; latency mean 2.03s, p50 1.91s, p90 2.44s, max 5.16s
- run 3: 185 calls, 0 empty/failed; latency mean 2.05s, p50 1.87s, p90 2.38s, max 16.69s

## vs baseline `eval/results/llm_prod_v1_6` (54/54 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
