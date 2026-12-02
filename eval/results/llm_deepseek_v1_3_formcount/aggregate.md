# Villa Messenger Eval — aggregate

LLM: deepseek:@preset/deepseek  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [38, 39, 39]
- mean 38.67/50, min 38/50, max 39/50

## flaky (1)
- control_159 (2/3)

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
- run 1: 40 calls, 0 empty/failed
- run 2: 40 calls, 0 empty/failed
- run 3: 40 calls, 1 empty/failed

## vs baseline `eval/results/llm_deepseek_v1_3` (37/50 passed)
- Newly passing (every run): candidate_25, candidate_634
- Newly failing (every run): (none)
- Passed before, now flaky: control_159
