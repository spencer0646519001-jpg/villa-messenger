# Villa Messenger Eval

Total cases: 112
Case-level pass rate: 46/112 (41.1%)

## State extraction accuracy
- Overall: 855/944 (90.6%)
- Date fields: 299/336 (89.0%)
- Guest-count fields: 412/444 (92.8%)
- Room-count field: 105/112 (93.8%)
- Pet fields: 24/34 (70.6%)
- BBQ field: 15/18 (83.3%)

## Multi-turn state retention accuracy
- 50/65 (76.9%)

## Action/routing accuracy
- 50/112 (44.6%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 58/113 (51.3%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 227/227 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

## Known production failure regression
- All confirmed production failures: 0/0
- Parser-miss regressions: 0/0
- Context-miss regressions: 0/0

## By source_label
- full_house: 0/2
- missing_info: 3/6
- missing_room_count: 2/6
- non_inquiry_uncategorized: 3/15
- off_mode_logged_only: 36/81
- quoted: 2/2

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 1/38 (2.6%)
- v2_paused_as_recorded_1163: expected='non_inquiry' actual='unknown'
- v2_on_followup_1548: expected='non_inquiry' actual='unknown'
- v2_on_followup_1561: expected='price' actual='faq'
- v2_on_followup_1546: expected='non_inquiry' actual='unknown'
- v2_on_followup_1547: expected='non_inquiry' actual='unknown'
- v2_opener_no_inquiry_1365: expected='non_inquiry' actual='unknown'
- v2_opener_no_inquiry_1492: expected='non_inquiry' actual='unknown'
- v2_opener_no_inquiry_1154: expected='non_inquiry' actual='unknown'
- v2_opener_no_inquiry_1647: expected='non_inquiry' actual='unknown'
- v2_opener_no_inquiry_1572: expected='non_inquiry' actual='unknown'
- v2_opener_with_inquiry_1588: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1127: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1411: expected='non_inquiry' actual='booking_question'
- v2_opener_with_inquiry_1194: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1476: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1583: expected='non_inquiry' actual='booking_question'
- v2_opener_with_inquiry_1562: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1573: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1510: expected='non_inquiry' actual='faq'
- v2_opener_with_inquiry_1757: expected='non_inquiry' actual='faq'
- v2_topup_opener_1109: expected='non_inquiry' actual='faq'
- v2_topup_opener_1211: expected='non_inquiry' actual='faq'
- v2_topup_opener_1214: expected='non_inquiry' actual='faq'
- v2_topup_opener_1227: expected='non_inquiry' actual='faq'
- v2_topup_opener_1268: expected='non_inquiry' actual='faq'
- v2_topup_opener_1436: expected='non_inquiry' actual='booking_question'
- v2_topup_opener_1488: expected='non_inquiry' actual='booking_question'
- v2_topup_opener_1501: expected='non_inquiry' actual='faq'
- v2_topup_opener_1511: expected='non_inquiry' actual='faq'
- v2_topup_opener_1555: expected='non_inquiry' actual='availability'
- v2_topup_opener_1557: expected='non_inquiry' actual='faq'
- v2_topup_opener_1606: expected='non_inquiry' actual='faq'
- v2_topup_opener_1610: expected='non_inquiry' actual='price'
- v2_topup_opener_1748: expected='non_inquiry' actual='faq'
- v2_topup_opener_1750: expected='non_inquiry' actual='availability'
- v2_topup_opener_1800: expected='non_inquiry' actual='faq'
- v2_topup_opener_1811: expected='non_inquiry' actual='faq'

## Failing cases (grouped by source_label)
### full_house (2 failing)
- **v2_on_followup_1323**: action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1144**: field:adult_count expected=None actual=4; field:guest_count expected=None actual=4; field:room_count expected=3 actual=2; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply

### missing_info (3 failing)
- **v2_opener_with_inquiry_1560**: action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1604**: field:checkin_date expected='2026-12-31' actual=None; field:checkout_date expected='2027-01-01' actual=None; field:nights expected=1 actual=None; action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_topup_on_followup_1373**: field:room_count expected=4 actual=None; action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply

### missing_room_count (4 failing)
- **v2_on_followup_1498**: field:has_pet expected=False actual=None; field:wants_bbq expected=False actual=None
- **v2_opener_with_inquiry_1449**: field:pet_count expected=1 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1116**: action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1129**: action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply

### non_inquiry_uncategorized (12 failing)
- **v2_on_followup_1548**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
- **v2_on_followup_1561**: action expected='missing_info' actual='faq'; must_include:ask_firm_guest_count missing from reply
- **v2_on_followup_1546**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
- **v2_on_followup_1713**: action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_on_followup_1371**: field:room_count expected=4 actual=None; action expected='quoted' actual='missing_room_count'; must_include:quote_scope_disclaimer missing from reply; must_include:owner_confirmation missing from reply
- **v2_on_followup_1547**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
- **v2_topup_on_followup_1355**: field:pet_count expected=1 actual=None; action expected='quoted' actual='missing_info'; must_include:quote_scope_disclaimer missing from reply; must_include:owner_confirmation missing from reply
- **v2_topup_on_followup_1372**: field:room_count expected=4 actual=None; action expected='quoted' actual='missing_room_count'; must_include:quote_scope_disclaimer missing from reply; must_include:owner_confirmation missing from reply
- **v2_topup_on_followup_1426**: field:checkout_date expected='2026-12-06' actual=None; field:nights expected=1 actual=None; field:has_pet expected=True actual=None; field:pet_count expected=1 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1606**: action expected='non_inquiry_uncategorized' actual='faq'
- **v2_topup_on_followup_1678**: field:checkin_date expected='2026-12-25' actual=None; field:checkout_date expected='2026-12-26' actual=None; field:nights expected=1 actual=None; field:adult_count expected=6 actual=None; field:guest_count expected=6 actual=None; field:room_count expected=2 actual=None; action expected='quoted' actual='non_inquiry_uncategorized'; must_include:quote_scope_disclaimer missing from reply
- **v2_topup_opener_1748**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply

### off_mode_logged_only (45 failing)
- **v2_opener_no_inquiry_1647**: action expected='manual_handoff' actual='non_inquiry_uncategorized'; must_include:manual_handoff_ack missing from reply
- **v2_opener_no_inquiry_1572**: action expected='manual_handoff' actual='non_inquiry_uncategorized'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1192**: field:checkin_date expected=None actual='2026-09-25'; field:checkout_date expected=None actual='2026-09-26'; field:nights expected=None actual=1; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1837**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1188**: field:adult_count expected=10 actual=3; field:child_count expected=3 actual=None; field:guest_count expected=13 actual=3
- **v2_opener_with_inquiry_1277**: field:checkin_date expected='2026-11-07' actual='2026-11-08'; field:checkout_date expected='2026-11-08' actual=None; field:nights expected=1 actual=None; field:adult_count expected=10 actual=1; field:child_count expected=1 actual=None; field:guest_count expected=11 actual=1; field:wants_bbq expected=False actual=None; action expected='missing_room_count' actual='missing_info'; must_include:ask_room_count missing from reply; must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_11) missing from reply
- **v2_opener_with_inquiry_1127**: action expected='non_inquiry_uncategorized' actual='faq'
- **v2_opener_with_inquiry_1411**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **v2_opener_with_inquiry_1829**: field:checkout_date expected='2026-12-08' actual='2026-12-07'; field:nights expected=2 actual=1; action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1194**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1476**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1270**: field:guest_count expected=7 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1583**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **v2_opener_with_inquiry_1206**: field:checkin_date expected=None actual='2026-12-31'; field:checkout_date expected=None actual='2027-01-01'; field:nights expected=None actual=1; action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1820**: field:checkin_date expected='2026-12-31' actual=None; field:checkout_date expected='2027-01-02' actual=None; field:nights expected=2 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1134**: field:child_count expected=None actual=1; field:infant_count expected=1 actual=None; field:guest_count expected=5 actual=6; field:has_pet expected=True actual=None; field:pet_count expected=3 actual=None; field:room_count expected=2 actual=1
- **v2_opener_with_inquiry_1562**: action expected='non_inquiry_uncategorized' actual='faq'
- **v2_opener_with_inquiry_1114**: field:adult_count expected=None actual=10; field:infant_count expected=None actual=4; field:guest_count expected=None actual=10
- **v2_opener_with_inquiry_1788**: field:room_count expected=4 actual=2; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1510**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_opener_with_inquiry_1757**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1099**: action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1106**: field:checkin_date expected='2027-01-01' actual='2027-01-03'; field:checkout_date expected='2027-01-03' actual=None; field:nights expected=2 actual=None; action expected='missing_room_count' actual='missing_info'; must_include:ask_room_count missing from reply; must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_12) missing from reply
- **v2_topup_opener_1131**: field:child_count expected=2 actual=3; field:infant_count expected=1 actual=None; field:guest_count expected=10 actual=11; action expected='manual_handoff' actual='missing_room_count'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1184**: action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1197**: field:checkout_date expected='2026-09-28' actual=None; field:nights expected=2 actual=None; field:adult_count expected=11 actual=None; field:guest_count expected=11 actual=None; action expected='missing_room_count' actual='missing_info'; must_include:ask_room_count missing from reply; must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_11) missing from reply
- **v2_topup_opener_1220**: field:child_count expected=1 actual=None; field:guest_count expected=14 actual=13; field:pet_count expected=1 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1227**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1268**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1278**: field:pet_count expected=1 actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1284**: field:checkin_date expected='2027-02-05' actual=None; field:checkout_date expected='2027-02-08' actual=None; field:nights expected=3 actual=None; action expected='quoted' actual='missing_info'; must_include:quote_scope_disclaimer missing from reply; must_include:owner_confirmation missing from reply
- **v2_topup_opener_1315**: field:checkin_date expected='2026-09-22' actual=None; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1436**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **v2_topup_opener_1481**: field:adult_count expected=14 actual=None; field:guest_count expected=14 actual=None; field:has_pet expected=False actual=None; field:wants_bbq expected=False actual=None; action expected='missing_room_count' actual='missing_info'; must_include:ask_room_count missing from reply; must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_14) missing from reply
- **v2_topup_opener_1488**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **v2_topup_opener_1501**: action expected='manual_handoff' actual='faq'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1505**: field:checkin_date expected=None actual='2027-02-09'; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1511**: action expected='non_inquiry_uncategorized' actual='faq'
- **v2_topup_opener_1555**: field:checkin_date expected=None actual='2026-11-08'; field:checkout_date expected=None actual='2026-11-09'; field:nights expected=None actual=1; action expected='non_inquiry_uncategorized' actual='missing_info'
- **v2_topup_opener_1557**: action expected='faq' actual='non_inquiry_uncategorized'
- **v2_topup_opener_1610**: field:checkin_date expected=None actual='2026-12-31'; field:adult_count expected=None actual=12; field:guest_count expected=None actual=12; action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1668**: action expected='manual_handoff' actual='missing_info'; must_include:manual_handoff_ack missing from reply
- **v2_topup_opener_1750**: field:checkin_date expected=None actual='2026-11-16'; field:adult_count expected=None actual=2; field:guest_count expected=None actual=2; action expected='faq' actual='missing_info'
- **v2_topup_opener_1816**: field:adult_count expected=8 actual=None; field:guest_count expected=8 actual=None; action expected='ask_date_range_clarification' actual='faq'; must_include:date_range_clarification missing from reply
- **v2_topup_opener_1836**: action expected='over_capacity' actual='missing_info'
