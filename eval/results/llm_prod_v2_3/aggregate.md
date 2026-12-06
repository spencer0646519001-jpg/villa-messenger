# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 108

## Case-level pass
- per run: [64, 65, 67]
- mean 65.33/108, min 64/108, max 67/108

## flaky (4)
- v2_opener_no_inquiry_1154 (1/3)
- v2_opener_with_inquiry_1562 (2/3)
- v2_opener_with_inquiry_1583 (2/3)
- v2_topup_opener_1099 (2/3)

## stable_fail (41)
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
- v2_opener_with_inquiry_1757 (0/3)
- v2_opener_with_inquiry_1788 (0/3)
- v2_opener_with_inquiry_1829 (0/3)
- v2_opener_with_inquiry_1837 (0/3)
- v2_topup_on_followup_1355 (0/3)
- v2_topup_on_followup_1372 (0/3)
- v2_topup_on_followup_1373 (0/3)
- v2_topup_on_followup_1426 (0/3)
- v2_topup_on_followup_1678 (0/3)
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
- run 1: 186 calls, 0 empty/failed, 2 answered by the fallback model; latency mean 2.26s, p50 2.09s, p90 2.74s, max 7.86s
- run 2: 186 calls, 0 empty/failed, 5 answered by the fallback model; latency mean 2.1s, p50 1.94s, p90 2.45s, max 4.85s
- run 3: 186 calls, 0 empty/failed, 2 answered by the fallback model; latency mean 2.11s, p50 1.99s, p90 2.42s, max 4.72s

## vs baseline `eval/results/llm_prod_v2_3` (64/108 passed)
- Newly passing (every run): v2_topup_opener_1811
- Newly failing (every run): (none)
- Passed before, now flaky: v2_opener_with_inquiry_1583, v2_topup_opener_1099
