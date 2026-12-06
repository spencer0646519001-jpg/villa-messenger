# Villa Messenger Eval — aggregate

LLM: prod(openrouter)  |  runs: 3  |  cases: 108

## Case-level pass
- per run: [64, 64, 64]
- mean 64.0/108, min 64/108, max 64/108

## flaky (0)

## stable_fail (44)
- v2_on_followup_1323 (0/3)
- v2_on_followup_1498 (0/3)
- v2_on_followup_1561 (0/3)
- v2_opener_no_inquiry_1154 (0/3)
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
- v2_topup_opener_1811 (0/3)
- v2_topup_opener_1816 (0/3)
- v2_topup_opener_1836 (0/3)

## LLM calls per run
- run 1: 186 calls, 0 empty/failed, 3 answered by the fallback model; latency mean 2.27s, p50 2.07s, p90 2.69s, max 6.45s
- run 2: 186 calls, 0 empty/failed, 3 answered by the fallback model; latency mean 2.35s, p50 2.14s, p90 2.95s, max 7.89s
- run 3: 186 calls, 0 empty/failed, 3 answered by the fallback model; latency mean 2.37s, p50 2.13s, p90 2.84s, max 6.26s

## vs baseline `eval/results/baseline_v2_3` (51/108 passed)
- Newly passing (every run): v2_on_followup_1371, v2_opener_no_inquiry_1572, v2_opener_with_inquiry_1127, v2_opener_with_inquiry_1194, v2_opener_with_inquiry_1277, v2_opener_with_inquiry_1411, v2_opener_with_inquiry_1583, v2_opener_with_inquiry_1604, v2_opener_with_inquiry_1820, v2_topup_opener_1099, v2_topup_opener_1106, v2_topup_opener_1227, v2_topup_opener_1268, v2_topup_opener_1284, v2_topup_opener_1748
- Newly failing (every run): v2_opener_no_inquiry_1154, v2_topup_opener_1811
- Passed before, now flaky: (none)
