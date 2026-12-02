# Villa Messenger Eval — aggregate

LLM: deepseek:@preset/deepseek  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [38, 37, 38]
- mean 37.67/50, min 37/50, max 38/50

## flaky (1)
- candidate_25 (2/3)

## stable_fail (12)
- candidate_10 (0/3)
- candidate_31 (0/3)
- candidate_634 (0/3)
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
- run 1: 40 calls, 0 empty/failed
- run 2: 39 calls, 0 empty/failed
- run 3: 41 calls, 0 empty/failed

## vs baseline `eval/results/baseline_v1_3` (38/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): (none)
- Passed before, now flaky: candidate_25
