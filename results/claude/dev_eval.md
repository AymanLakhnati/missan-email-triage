# Eval: results_llm.csv vs labels.csv (20 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 20/20 | 100% |
| company | 20/20 | 100% |
| request_type | 19/20 | 95% |
| urgency | 19/20 | 95% |
| **all 4 fields right** | 18/20 | 90% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| 10 | urgency | medium | low |
| 20 | request_type | access_request | suspicious |
