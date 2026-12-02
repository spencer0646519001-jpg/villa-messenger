# Villa Messenger Eval

Total cases: 50
Case-level pass rate: 31/50 (62.0%)

## State extraction accuracy
- Overall: 410/452 (90.7%)
- Date fields: 138/150 (92.0%)
- Guest-count fields: 187/200 (93.5%)
- Room-count field: 45/50 (90.0%)
- Pet fields: 23/34 (67.7%)
- BBQ field: 17/18 (94.4%)

## Multi-turn state retention accuracy
- 68/78 (87.2%)

## Action/routing accuracy
- 40/50 (80.0%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 17/30 (56.7%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 55/55 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

## Known production failure regression
- All confirmed production failures: 0/10
- Parser-miss regressions: 0/6
- Context-miss regressions: 0/4

## By source_label
- CONTEXT_MISS: 0/4
- LINKED_INQUIRY: 8/8
- MULTI_TURN: 7/10
- NON_INQUIRY: 5/6
- OFF_MODE_NATURAL_TRAFFIC: 2/2
- PARSER_MISS: 0/6
- TRUE_MISSING: 4/6
- TRUE_MISSING_ROOM_COUNT: 3/4
- full_house: 1/3
- urgent: 1/1

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 39/50 (78.0%)
- failure_345: expected='booking_question' actual='availability'
- failure_558: expected='availability' actual='booking_question'
- failure_681: expected='availability' actual='faq'
- control_500: expected='non_inquiry' actual='booking_question'
- control_708: expected='non_inquiry' actual='price'
- control_193: expected='price' actual='availability'
- candidate_426: expected='price' actual='availability'
- candidate_517: expected='booking_question' actual='availability'
- candidate_634: expected='price' actual='faq'
- candidate_10: expected='non_inquiry' actual='unknown'
- candidate_18: expected='non_inquiry' actual='unknown'

## Failing cases (grouped by source_label)
### CONTEXT_MISS (4 failing)
- **failure_161**: field:room_count expected=2 actual=4
- **failure_403**: field:pet_count expected=None actual=1; field:room_count expected=None actual=4; field:pet_type expected='dog' actual=None; field:needs_pet_count_confirmation expected=True actual=False; action expected='missing_info' actual='quoted'; must_include:ask_pet_count missing from reply
- **failure_404**: field:adult_count expected=8 actual=None; field:guest_count expected=8 actual=None; field:pet_type expected='dog' actual=None; field:needs_pet_count_confirmation expected=True actual=False; must_include:ask_pet_count missing from reply
- **failure_682**: field:adult_count expected=None actual=0; field:child_count expected=None actual=0; field:infant_count expected=None actual=0; field:guest_count expected=None actual=0

### MULTI_TURN (3 failing)
- **candidate_25**: field:room_count expected=None actual=4
- **candidate_26**: field:room_count expected=None actual=4
- **candidate_31**: field:has_pet expected=None actual=True

### NON_INQUIRY (1 failing)
- **candidate_10**: action expected='stale_context_reconfirm_then_missing_room_count' actual='missing_room_count'; must_include:stale_context_reconfirmation missing from reply

### PARSER_MISS (6 failing)
- **failure_326**: field:has_pet expected=False actual=None; field:pet_count expected=0 actual=None; field:wants_bbq expected=True actual=None
- **failure_345**: field:adult_count expected=None actual=9; field:child_count expected=None actual=4; field:guest_count expected=None actual=13; must_include:ask_firm_guest_count missing from reply
- **failure_402**: field:pet_count expected=None actual=1; field:needs_pet_count_confirmation expected=True actual=False; action expected='missing_info' actual='missing_room_count'; must_include:ask_pet_count missing from reply
- **failure_557**: field:checkin_date expected=None actual='2026-08-24'; field:checkout_date expected=None actual='2026-08-26'; field:nights expected=None actual=2; field:adult_count expected=None actual=20; field:guest_count expected=None actual=20; field:room_count expected=None actual=4; action expected='ask_date_range_clarification' actual='faq'; must_include:date_range_clarification missing from reply; must_include:ask_firm_guest_count missing from reply
- **failure_558**: field:checkin_date expected=None actual='2026-08-24'; field:checkout_date expected=None actual='2026-08-26'; field:nights expected=None actual=2; field:adult_count expected=None actual=20; field:guest_count expected=None actual=20; action expected='ask_date_range_clarification' actual='missing_room_count'; must_include:date_range_clarification missing from reply; must_include:ask_firm_guest_count missing from reply
- **failure_681**: field:checkin_date expected='2026-10-24' actual=None; field:checkout_date expected='2026-10-26' actual=None; field:nights expected=2 actual=None; action expected='missing_info' actual='faq'; must_include:ask_firm_guest_count missing from reply

### TRUE_MISSING (2 failing)
- **control_500**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **control_708**: action expected='non_inquiry_uncategorized' actual='missing_info'

### TRUE_MISSING_ROOM_COUNT (1 failing)
- **control_32**: must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_14) missing from reply

### full_house (2 failing)
- **candidate_517**: field:checkout_date expected=None actual='2026-08-18'; field:nights expected=None actual=3; action expected='assumed_single_night_full_house' actual='full_house'; must_include:disclose_assumed_one_night_range(8/15-8/16) missing from reply
- **candidate_634**: field:checkin_date expected='2026-09-05' actual=None; field:pet_count expected=0 actual=None; action expected='assumed_single_night_full_house' actual='non_inquiry_uncategorized'; must_include:disclose_assumed_one_night_range(9/5-9/6) missing from reply
