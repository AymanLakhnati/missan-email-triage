# Where it fails (one page)

**What it does.** It reads `.eml` files and pulls out sender, company, request type and urgency. It also picks an action: create a ticket, add to an existing ticket, hold for a human, quarantine, or ignore. Plain Python, no dependencies. An optional Claude layer handles the fuzzy fields; the code guards still decide.

**How I measured it.** I wrote the rules against 20 dev emails. Two separate AI agents then wrote two test sets. Neither agent ever saw the code. I froze each version in git *before* running it on a new set (`git log`: v1 → v2 → v2.1).

| all 4 fields right | dev (20) | blind set 1 (10) | blind set 2 (12) |
|---|---|---|---|
| v1 | 90% | **30%** | - |
| v2 (fixed using set 1) | 90% | 60% (no longer blind) | **42%** |
| v2 + Claude | 90% | **100%** | **92%** |

With rules alone, blind set 2 field by field was: sender **100%**, company **92%**, urgency **92%**, request type **42%**. Rules that look perfect on the data you wrote them for fail on new data. Request type was the weak field, so that is where I added Claude: it went to **100%** on both blind sets.

## Where it breaks, worst first

1. **Spoofing that is not a typo (still the one blind-set miss with Claude).** `finance@gulfmed-clinics.example` (blind 2, g09) passed the lookalike check, because the similarity score was too low for my threshold. Its signature said "GulfMed Clinics", so the company was filled in as a real client. **The safety net held:** an unknown domain always goes to human review, so no ticket was created. With Claude on, the model also trusted the signature and filled in the company; the email was still quarantined. *Fix:* if the signature names a client but the domain is not that client's domain, quarantine it. In production, rely on DMARC from our own mail server (`Authentication-Results`, already implemented and tested) rather than on string similarity.
2. **Request type from free wording (rules: 42% on blind data; with Claude: 100%).** People describe symptoms, not categories:
   - A login loop was read as an access request (g01).
   - "Can the ERP handle e-invoicing?" was read as a change request (g07).
   - Change and quote got swapped (g04, g05).

   Keywords cannot read intent; Claude fixed all of these. The cost: when rules and Claude disagree, a person decides, so on blind set 2 five correct emails went to review instead of becoming tickets automatically. That is the right default until the disagreement rate is measured on real mail.
   Remaining dev misses with Claude: dev 20 (an access request from a third party, which Claude labelled suspicious; it goes to a person either way) and dev 10 (urgency low vs medium, flagged low confidence).
3. **Urgency from tone.** Polite people under-state and angry subjects over-state:
   - "Sorry to bother you, no rush… doctors are writing results on paper" came out as **low**. The right answer is high (dev 09).
   - "Our office email is down" was a side remark, but it pushed a medium request to high (dev 05).

   I ignore subject lines for urgency, which correctly downgraded "URGENT!!! change my signature". Body tone still misleads the rules; Claude got both of these right.
4. **Prompt-injection detection is a pattern list.** After v2 it caught all three attacks in the test sets: a plain-text one, one hidden in an HTML comment, and an "AI note" in an outlook.com enquiry. A pattern list will always be behind new attacks, though. The real control is architectural:
   - The model has no tools.
   - The sender, the client lookup and the safety checks are done in code, and they override the model (`tests/test_triage.py::test_llm_cannot_override_injection_guard`).
   - Anything that is not a plain client request goes to a human.
5. **One label per email.** "Reset the nurse password, and send last month's invoice" (dev 13) is flagged `multiple_requests`, but only one ticket type is chosen.
6. **Duplicates.** The API stores tickets in SQLite with a unique index on Message-ID, so the same email sent twice gives one ticket, even after a restart. What still gets through:
   - A client who reports the same problem with a new subject line gets a second ticket.
   - Follow-ups in the same thread ("any update??") are only linked when they arrive in the same batch. Sent in a later request, they get their own ticket.
   - Without a Message-ID, the key is a fingerprint of sender, date, subject and body. If a mail server changes any of these on the way, the copy looks new. If the date is missing too, two identical messages count as one.
   - Emails held for a human are not tickets yet, so a retry of one is held again.
   - SQLite is one file on one machine. With several API servers, the same unique index belongs in Postgres.
7. **Arabic and French** have only a few keywords each. They work on these samples, but I would not trust them on a real inbox.
8. **All 42 emails are synthetic.** They are plain text with clean signatures. Real mail has HTML, image signatures, attachments, 30-message threads and mixed languages. Expect real-world accuracy to be lower again until it is measured on a sample of real, anonymised emails.

## What I would do next

1. Measure the Claude layer on real, anonymised mail, and track how often it disagrees with the rules (each disagreement costs a person's time).
2. Add the signature-vs-domain check from point 1.
3. Save the thread key with each ticket, so follow-ups in later requests are linked too.
4. Read mail through Microsoft Graph so that Message-ID and Authentication-Results are always present.
5. Every week, compare the agent's labels with the labels support staff corrected, so accuracy is tracked on real data rather than assumed.
