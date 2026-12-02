# Villa Messenger Eval — aggregate

LLM: deepseek:@preset/deepseek  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [38, 38, 38]
- mean 38.0/50, min 38/50, max 38/50

## flaky (0)

## stable_fail (12)
- candidate_10 (0/3)
- candidate_21 (0/3)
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
- run 1: 41 calls, 0 empty/failed
- run 2: 41 calls, 0 empty/failed
- run 3: 41 calls, 0 empty/failed

## vs baseline `eval/results/llm_deepseek_v1_3_formcount` (38/50 passed)
- Newly passing (every run): control_159
- Newly failing (every run): candidate_21
- Passed before, now flaky: (none)
