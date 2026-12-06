# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 54

## Case-level pass
- per run: [54, 54, 54]
- mean 54.0/54, min 54/54, max 54/54

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 185 calls, 0 empty/failed; latency mean 1.94s, p50 1.9s, p90 2.25s, max 4.23s
- run 2: 185 calls, 0 empty/failed; latency mean 1.91s, p50 1.86s, p90 2.2s, max 2.63s
- run 3: 185 calls, 0 empty/failed; latency mean 2.02s, p50 1.95s, p90 2.39s, max 3.53s

## vs baseline `eval/results/llm_prod_v1_6` (54/54 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
