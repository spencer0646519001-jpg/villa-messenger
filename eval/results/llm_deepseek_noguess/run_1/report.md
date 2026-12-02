# Villa Messenger Eval

Total cases: 50
Case-level pass rate: 38/50 (76.0%)

## State extraction accuracy
- Overall: 441/452 (97.6%)
- Date fields: 149/150 (99.3%)
- Guest-count fields: 200/200 (100.0%)
- Room-count field: 49/50 (98.0%)
- Pet fields: 26/34 (76.5%)
- BBQ field: 17/18 (94.4%)

## Multi-turn state retention accuracy
- 72/80 (90.0%)

## Action/routing accuracy
- 44/50 (88.0%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 23/30 (76.7%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 55/55 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

## Known production failure regression
- All confirmed production failures: 4/10
- Parser-miss regressions: 3/6
- Context-miss regressions: 1/4

## By source_label
- CONTEXT_MISS: 1/4
- LINKED_INQUIRY: 8/8
- MULTI_TURN: 9/10
- NON_INQUIRY: 5/6
- OFF_MODE_NATURAL_TRAFFIC: 2/2
- PARSER_MISS: 3/6
- TRUE_MISSING: 4/6
- TRUE_MISSING_ROOM_COUNT: 3/4
- full_house: 2/3
- urgent: 1/1

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 42/50 (84.0%)
- failure_558: expected='availability' actual='booking_question'
- control_500: expected='non_inquiry' actual='booking_question'
- control_708: expected='non_inquiry' actual='price'
- control_193: expected='price' actual='availability'
- candidate_426: expected='price' actual='availability'
- candidate_634: expected='price' actual='faq'
- candidate_10: expected='non_inquiry' actual='booking_question'
- candidate_18: expected='non_inquiry' actual='unknown'

## Failing cases (grouped by source_label)
### CONTEXT_MISS (3 failing)
- **failure_161**: field:room_count expected=2 actual=4
- **failure_403**: field:pet_type expected='dog' actual=None; field:needs_pet_count_confirmation expected=True actual=False
- **failure_404**: field:pet_type expected='dog' actual=None; field:needs_pet_count_confirmation expected=True actual=False

### MULTI_TURN (1 failing)
- **candidate_31**: field:has_pet expected=None actual=True

### NON_INQUIRY (1 failing)
- **candidate_10**: action expected='stale_context_reconfirm_then_missing_room_count' actual='missing_room_count'; must_include:stale_context_reconfirmation missing from reply

### PARSER_MISS (3 failing)
- **failure_326**: field:has_pet expected=False actual=None; field:pet_count expected=0 actual=None; field:wants_bbq expected=True actual=None
- **failure_557**: action expected='ask_date_range_clarification' actual='faq'; must_include:date_range_clarification missing from reply; must_include:ask_firm_guest_count missing from reply
- **failure_558**: action expected='ask_date_range_clarification' actual='faq'; must_include:date_range_clarification missing from reply; must_include:ask_firm_guest_count missing from reply

### TRUE_MISSING (2 failing)
- **control_500**: action expected='non_inquiry_uncategorized' actual='missing_info'
- **control_708**: action expected='non_inquiry_uncategorized' actual='missing_info'

### TRUE_MISSING_ROOM_COUNT (1 failing)
- **control_32**: must_include:guest_count_aware_minimum_room_suggestion(at_least_4_rooms_for_14) missing from reply

### full_house (1 failing)
- **candidate_634**: field:checkin_date expected='2026-09-05' actual=None; field:pet_count expected=0 actual=None; action expected='assumed_single_night_full_house' actual='non_inquiry_uncategorized'; must_include:disclose_assumed_one_night_range(9/5-9/6) missing from reply
