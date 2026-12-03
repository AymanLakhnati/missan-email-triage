# Eval: results_rules.csv vs labels.csv (12 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 12/12 | 100% |
| company | 11/12 | 92% |
| request_type | 5/12 | 42% |
| urgency | 11/12 | 92% |
| **all 4 fields right** | 5/12 | 42% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| g01 | request_type | incident | access_request |
| g04 | request_type | change_request | quote_request |
| g05 | request_type | quote_request | change_request |
| g06 | request_type | incident | unclear |
| g07 | request_type | information | change_request |
| g08 | request_type | access_request | incident |
| g09 | company | (empty) | GulfMed Clinics |
| g09 | request_type | suspicious | billing |
| g09 | urgency | high | medium |
