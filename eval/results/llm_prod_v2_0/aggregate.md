# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 112

## Case-level pass
- per run: [50, 50, 50]
- mean 50.0/112, min 50/112, max 50/112

## flaky (0)

## stable_fail (62)
- v2_on_followup_1323 (0/3)
- v2_on_followup_1498 (0/3)
- v2_on_followup_1546 (0/3)
- v2_on_followup_1547 (0/3)
- v2_on_followup_1548 (0/3)
- v2_on_followup_1561 (0/3)
- v2_on_followup_1713 (0/3)
- v2_opener_no_inquiry_1572 (0/3)
- v2_opener_no_inquiry_1647 (0/3)
- v2_opener_with_inquiry_1114 (0/3)
- v2_opener_with_inquiry_1116 (0/3)
- v2_opener_with_inquiry_1127 (0/3)
- v2_opener_with_inquiry_1134 (0/3)
- v2_opener_with_inquiry_1188 (0/3)
- v2_opener_with_inquiry_1192 (0/3)
- v2_opener_with_inquiry_1194 (0/3)
- v2_opener_with_inquiry_1206 (0/3)
- v2_opener_with_inquiry_1270 (0/3)
- v2_opener_with_inquiry_1411 (0/3)
- v2_opener_with_inquiry_1449 (0/3)
- v2_opener_with_inquiry_1476 (0/3)
- v2_opener_with_inquiry_1510 (0/3)
- v2_opener_with_inquiry_1560 (0/3)
- v2_opener_with_inquiry_1562 (0/3)
- v2_opener_with_inquiry_1583 (0/3)
- v2_opener_with_inquiry_1604 (0/3)
- v2_opener_with_inquiry_1757 (0/3)
- v2_opener_with_inquiry_1788 (0/3)
- v2_opener_with_inquiry_1820 (0/3)
- v2_opener_with_inquiry_1829 (0/3)
- v2_opener_with_inquiry_1837 (0/3)
- v2_topup_on_followup_1355 (0/3)
- v2_topup_on_followup_1372 (0/3)
- v2_topup_on_followup_1373 (0/3)
- v2_topup_on_followup_1426 (0/3)
- v2_topup_on_followup_1678 (0/3)
- v2_topup_opener_1099 (0/3)
- v2_topup_opener_1129 (0/3)
- v2_topup_opener_1131 (0/3)
- v2_topup_opener_1144 (0/3)
- v2_topup_opener_1184 (0/3)
- v2_topup_opener_1197 (0/3)
- v2_topup_opener_1220 (0/3)
- v2_topup_opener_1227 (0/3)
- v2_topup_opener_1268 (0/3)
- v2_topup_opener_1278 (0/3)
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
- v2_topup_opener_1668 (0/3)
- v2_topup_opener_1748 (0/3)
- v2_topup_opener_1750 (0/3)
- v2_topup_opener_1816 (0/3)
- v2_topup_opener_1836 (0/3)

## LLM calls per run
- run 1: 54 calls, 0 empty/failed, 1 answered by the fallback model; latency mean 2.57s, p50 2.27s, p90 3.91s, max 7.14s
- run 2: 54 calls, 0 empty/failed; latency mean 2.2s, p50 2.09s, p90 2.65s, max 3.88s
- run 3: 54 calls, 0 empty/failed; latency mean 1.99s, p50 1.85s, p90 2.21s, max 3.96s

## vs baseline `eval/results/baseline_v2_0` (46/112 passed)
- Newly passing (every run): v2_on_followup_1371, v2_opener_with_inquiry_1277, v2_topup_opener_1106, v2_topup_opener_1284
- Newly failing (every run): (none)
- Passed before, now flaky: (none)
