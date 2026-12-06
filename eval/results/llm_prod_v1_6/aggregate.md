# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 54

## Case-level pass
- per run: [54, 54, 54]
- mean 54.0/54, min 54/54, max 54/54

## flaky (0)

## stable_fail (0)

## LLM calls per run
- run 1: 185 calls, 0 empty/failed; latency mean 2.12s, p50 2.02s, p90 2.59s, max 7.16s
- run 2: 185 calls, 0 empty/failed, 2 answered by the fallback model; latency mean 2.14s, p50 2.05s, p90 2.66s, max 3.74s
- run 3: 185 calls, 0 empty/failed; latency mean 2.06s, p50 1.97s, p90 2.52s, max 3.49s

## vs baseline `eval/results/baseline_v1_6` (49/54 passed)
- Newly passing (every run): candidate_21, control_708, v2_on_followup_1546, v2_on_followup_1547, v2_on_followup_1548
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
