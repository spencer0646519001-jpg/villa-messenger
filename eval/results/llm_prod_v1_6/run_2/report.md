# Villa Messenger Eval

Total cases: 54
Case-level pass rate: 54/54 (100.0%)

## State extraction accuracy
- Overall: 487/487 (100.0%)
- Date fields: 162/162 (100.0%)
- Guest-count fields: 216/216 (100.0%)
- Room-count field: 54/54 (100.0%)
- Pet fields: 36/36 (100.0%)
- BBQ field: 19/19 (100.0%)

## Multi-turn state retention accuracy
- 79/79 (100.0%)

## Action/routing accuracy
- 54/54 (100.0%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 34/34 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 63/63 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

## Known production failure regression
- All confirmed production failures: 10/10
- Parser-miss regressions: 6/6
- Context-miss regressions: 4/4

## By source_label
- CONTEXT_MISS: 4/4
- LINKED_INQUIRY: 8/8
- MULTI_TURN: 10/10
- NON_INQUIRY: 6/6
- OFF_MODE_NATURAL_TRAFFIC: 2/2
- PARSER_MISS: 6/6
- TRUE_MISSING: 6/6
- TRUE_MISSING_ROOM_COUNT: 4/4
- full_house: 3/3
- non_inquiry_uncategorized: 3/3
- off_mode_logged_only: 1/1
- urgent: 1/1

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 40/53 (75.5%)
- failure_557: expected='booking_question' actual='availability'
- failure_558: expected='availability' actual='booking_question'
- failure_681: expected='availability' actual='booking_question'
- control_500: expected='non_inquiry' actual='unknown'
- control_708: expected='non_inquiry' actual='unknown'
- candidate_426: expected='price' actual='availability'
- candidate_517: expected='booking_question' actual='availability'
- candidate_10: expected='non_inquiry' actual='booking_question'
- candidate_18: expected='non_inquiry' actual='unknown'
- candidate_21: expected='availability' actual='booking_question'
- v2_on_followup_1548: expected='non_inquiry' actual='unknown'
- v2_on_followup_1546: expected='non_inquiry' actual='unknown'
- v2_on_followup_1547: expected='non_inquiry' actual='unknown'

## Failing cases (grouped by source_label)