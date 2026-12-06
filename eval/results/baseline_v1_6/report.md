# Villa Messenger Eval

Total cases: 54
Case-level pass rate: 49/54 (90.7%)

## State extraction accuracy
- Overall: 484/487 (99.4%)
- Date fields: 161/162 (99.4%)
- Guest-count fields: 214/216 (99.1%)
- Room-count field: 54/54 (100.0%)
- Pet fields: 36/36 (100.0%)
- BBQ field: 19/19 (100.0%)

## Multi-turn state retention accuracy
- 80/80 (100.0%)

## Action/routing accuracy
- 49/54 (90.7%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 32/34 (94.1%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 63/63 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

## Known production failure regression
- All confirmed production failures: 10/10
- Parser-miss regressions: 6/6
- Context-miss regressions: 4/4

## By source_label
- CONTEXT_MISS: 4/4
- LINKED_INQUIRY: 8/8
- MULTI_TURN: 10/10
- NON_INQUIRY: 5/6
- OFF_MODE_NATURAL_TRAFFIC: 2/2
- PARSER_MISS: 6/6
- TRUE_MISSING: 5/6
- TRUE_MISSING_ROOM_COUNT: 4/4
- full_house: 3/3
- non_inquiry_uncategorized: 0/3
- off_mode_logged_only: 1/1
- urgent: 1/1

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 43/53 (81.1%)
- failure_558: expected='availability' actual='booking_question'
- control_500: expected='non_inquiry' actual='unknown'
- control_708: expected='non_inquiry' actual='unknown'
- candidate_426: expected='price' actual='availability'
- candidate_10: expected='non_inquiry' actual='unknown'
- candidate_18: expected='non_inquiry' actual='unknown'
- candidate_21: expected='availability' actual='unknown'
- v2_on_followup_1548: expected='non_inquiry' actual='unknown'
- v2_on_followup_1546: expected='non_inquiry' actual='unknown'
- v2_on_followup_1547: expected='non_inquiry' actual='unknown'

## Failing cases (grouped by source_label)
### NON_INQUIRY (1 failing)
- **candidate_21**: field:checkin_date expected='2026-08-03' actual=None; field:adult_count expected=12 actual=None; field:guest_count expected=12 actual=None; action expected='missing_info' actual='non_inquiry_uncategorized'; must_include:ask_checkout_date missing from reply

### TRUE_MISSING (1 failing)
- **control_708**: action expected='manual_handoff' actual='non_inquiry_uncategorized'; must_include:manual_handoff_ack missing from reply

### non_inquiry_uncategorized (3 failing)
- **v2_on_followup_1548**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
- **v2_on_followup_1546**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
- **v2_on_followup_1547**: action expected='urgent_push_owner' actual='non_inquiry_uncategorized'
