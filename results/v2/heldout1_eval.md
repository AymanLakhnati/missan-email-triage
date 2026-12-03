# Eval: results_rules.csv vs labels.csv (10 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 10/10 | 100% |
| company | 9/10 | 90% |
| request_type | 10/10 | 100% |
| urgency | 7/10 | 70% |
| **all 4 fields right** | 6/10 | 60% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| h06 | urgency | low | medium |
| h07 | urgency | medium | high |
| h09 | company | CloudVault Systems | (empty) |
| h10 | urgency | low | medium |
