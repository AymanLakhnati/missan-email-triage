# Eval: results_rules.csv vs labels.csv (10 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 9/10 | 90% |
| company | 8/10 | 80% |
| request_type | 5/10 | 50% |
| urgency | 6/10 | 60% |
| **all 4 fields right** | 3/10 | 30% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| h01 | request_type | incident | access_request |
| h02 | request_type | access_request | unclear |
| h03 | request_type | quote_request | information |
| h06 | sender_email | sophie.laurent@palmhotels.example | hassan.tahir@missan.example |
| h06 | company | Palm Crescent Hotels | (empty) |
| h06 | request_type | change_request | unclear |
| h06 | urgency | low | medium |
| h07 | urgency | medium | high |
| h09 | company | CloudVault Systems | (empty) |
| h09 | request_type | not_a_request | access_request |
| h09 | urgency | low | medium |
| h10 | urgency | low | medium |
