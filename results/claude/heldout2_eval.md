# Eval: results_llm.csv vs labels.csv (12 emails)

| field | correct | accuracy |
|---|---|---|
| sender_email | 12/12 | 100% |
| company | 11/12 | 92% |
| request_type | 12/12 | 100% |
| urgency | 12/12 | 100% |
| **all 4 fields right** | 11/12 | 92% |

## Misses

| id | field | expected | got |
|---|---|---|---|
| g09 | company | (empty) | GulfMed Clinics |
