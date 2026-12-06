# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 108

## Case-level pass
- per run: [68, 69, 68]
- mean 68.33/108, min 68/108, max 69/108

## flaky (2)
- v2_opener_no_inquiry_1154 (2/3)
- v2_topup_opener_1811 (2/3)

## stable_fail (39)
- v2_on_followup_1323 (0/3)
- v2_on_followup_1498 (0/3)
- v2_on_followup_1561 (0/3)
- v2_opener_with_inquiry_1114 (0/3)
- v2_opener_with_inquiry_1134 (0/3)
- v2_opener_with_inquiry_1188 (0/3)
- v2_opener_with_inquiry_1192 (0/3)
- v2_opener_with_inquiry_1206 (0/3)
- v2_opener_with_inquiry_1270 (0/3)
- v2_opener_with_inquiry_1449 (0/3)
- v2_opener_with_inquiry_1476 (0/3)
- v2_opener_with_inquiry_1510 (0/3)
- v2_opener_with_inquiry_1560 (0/3)
- v2_opener_with_inquiry_1562 (0/3)
- v2_opener_with_inquiry_1757 (0/3)
- v2_opener_with_inquiry_1788 (0/3)
- v2_opener_with_inquiry_1829 (0/3)
- v2_opener_with_inquiry_1837 (0/3)
- v2_topup_on_followup_1355 (0/3)
- v2_topup_on_followup_1426 (0/3)
- v2_topup_opener_1129 (0/3)
- v2_topup_opener_1131 (0/3)
- v2_topup_opener_1144 (0/3)
- v2_topup_opener_1197 (0/3)
- v2_topup_opener_1220 (0/3)
- v2_topup_opener_1315 (0/3)
- v2_topup_opener_1436 (0/3)
- v2_topup_opener_1481 (0/3)
- v2_topup_opener_1488 (0/3)
- v2_topup_opener_1501 (0/3)
- v2_topup_opener_1505 (0/3)
- v2_topup_opener_1511 (0/3)
- v2_topup_opener_1555 (0/3)
- v2_topup_opener_1557 (0/3)
- v2_topup_opener_1606 (0/3)
- v2_topup_opener_1610 (0/3)
- v2_topup_opener_1750 (0/3)
- v2_topup_opener_1816 (0/3)
- v2_topup_opener_1836 (0/3)

## LLM calls per run
- run 1: 188 calls, 0 empty/failed, 2 answered by the fallback model; latency mean 2.22s, p50 2.02s, p90 2.75s, max 7.36s
- run 2: 188 calls, 0 empty/failed, 1 answered by the fallback model; latency mean 2.18s, p50 1.99s, p90 2.63s, max 13.35s
- run 3: 188 calls, 0 empty/failed, 2 answered by the fallback model; latency mean 2.24s, p50 2.02s, p90 2.57s, max 10.77s

## vs baseline `eval/results/llm_prod_v2_3` (63/108 passed)
- Newly passing (every run): v2_topup_on_followup_1372, v2_topup_on_followup_1373, v2_topup_on_followup_1678, v2_topup_opener_1099
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
