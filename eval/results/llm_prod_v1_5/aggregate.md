# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 53

## Case-level pass
- per run: [53, 53, 52]
- mean 52.67/53, min 52/53, max 53/53

## flaky (1)
- control_708 (2/3)

## stable_fail (0)

## LLM calls per run
- run 1: 184 calls, 0 empty/failed; latency mean 1.92s, p50 1.81s, p90 2.25s, max 6.16s
- run 2: 184 calls, 0 empty/failed; latency mean 1.79s, p50 1.77s, p90 2.05s, max 2.65s
- run 3: 184 calls, 0 empty/failed; latency mean 1.81s, p50 1.78s, p90 2.08s, max 2.53s
