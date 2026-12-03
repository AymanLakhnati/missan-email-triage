# Eval: results_rules.csv vs labels.csv (20 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 20/20 | 100% |
| company | 20/20 | 100% |
| request_type | 20/20 | 100% |
| urgency | 18/20 | 90% |
| **all 4 fields right** | 18/20 | 90% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| 05 | urgency | medium | high |
| 09 | urgency | high | low |
