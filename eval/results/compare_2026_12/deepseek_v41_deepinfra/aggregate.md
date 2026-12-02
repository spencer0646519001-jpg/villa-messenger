# Villa Messenger Eval — aggregate

LLM: model:deepseek/deepseek-v4.1-flash route={'only': ['deepinfra'], 'allow_fallbacks': False}  |  runs: 3  |  cases: 50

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
- run 1: 41 calls, 0 empty/failed; latency mean 6.3s, p50 3.39s, p90 15.37s, max 27.58s
- run 2: 41 calls, 0 empty/failed; latency mean 7.32s, p50 4.13s, p90 17.59s, max 28.71s
- run 3: 41 calls, 0 empty/failed; latency mean 7.35s, p50 3.72s, p90 20.94s, max 28.68s

## vs baseline `eval/results/baseline_v1_4` (38/50 passed)
- Newly passing (every run): candidate_21
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
