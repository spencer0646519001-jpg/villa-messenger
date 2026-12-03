# Villa Messenger Eval

Total cases: 50
Case-level pass rate: 50/50 (100.0%)

## State extraction accuracy
- Overall: 452/452 (100.0%)
- Date fields: 150/150 (100.0%)
- Guest-count fields: 200/200 (100.0%)
- Room-count field: 50/50 (100.0%)
- Pet fields: 34/34 (100.0%)
- BBQ field: 18/18 (100.0%)

## Multi-turn state retention accuracy
- 80/80 (100.0%)

## Action/routing accuracy
- 50/50 (100.0%)

## Response-policy constraint pass rate (deterministic checks only)
- must_include: 31/31 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)
- must_not_claim: 55/55 (100.0%), 0 tag-checks NOT_DETERMINISTIC (excluded)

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
- urgent: 1/1

## Diagnostic: inquiry_type (NOT part of case pass/fail)
- 41/50 (82.0%)
- failure_557: expected='booking_question' actual='availability'
- failure_681: expected='availability' actual='booking_question'
- control_500: expected='non_inquiry' actual='unknown'
- control_708: expected='non_inquiry' actual='unknown'
- candidate_426: expected='price' actual='availability'
- candidate_517: expected='booking_question' actual='availability'
- candidate_10: expected='non_inquiry' actual='booking_question'
- candidate_18: expected='non_inquiry' actual='unknown'
- candidate_21: expected='availability' actual='booking_question'

## Failing cases (grouped by source_label)