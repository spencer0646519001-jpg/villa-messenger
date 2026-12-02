# Villa Messenger Eval — aggregate

LLM: openai:openai/gpt-4o-mini  |  runs: 3  |  cases: 50

## Case-level pass
- per run: [35, 35, 34]
- mean 34.67/50, min 34/50, max 35/50

## flaky (2)
- candidate_517 (1/3)
- failure_681 (1/3)

## stable_fail (14)
- candidate_10 (0/3)
- candidate_25 (0/3)
- candidate_26 (0/3)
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
- run 1: 39 calls, 0 empty/failed
- run 2: 39 calls, 0 empty/failed
- run 3: 39 calls, 0 empty/failed

## vs baseline `eval/results/baseline_v1_2` (39/50 passed)
- Newly passing (every run): (none)
- Newly failing (every run): candidate_25, candidate_26, candidate_634
- Passed before, now flaky: candidate_517, failure_681
