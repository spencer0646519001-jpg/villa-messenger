# Villa Messenger Eval — aggregate

LLM: deepseek:@preset/deepseek  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [35, 34, 34]
- mean 34.33/50, min 34/50, max 35/50

## flaky (1)
- failure_681 (1/3)

## stable_fail (15)
- candidate_10 (0/3)
- candidate_31 (0/3)
- candidate_517 (0/3)
- candidate_634 (0/3)
- control_32 (0/3)
- control_500 (0/3)
- control_708 (0/3)
- failure_161 (0/3)
- failure_326 (0/3)
- failure_345 (0/3)
- failure_402 (0/3)
- failure_403 (0/3)
- failure_404 (0/3)
- failure_557 (0/3)
- failure_558 (0/3)

## LLM calls per run
- run 1: 48 calls, 0 empty/failed
- run 2: 50 calls, 0 empty/failed
- run 3: 46 calls, 0 empty/failed

## vs baseline `eval/results/baseline_v1_2` (39/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): candidate_517, candidate_634, failure_345, failure_402
- Passed before, now flaky: failure_681
