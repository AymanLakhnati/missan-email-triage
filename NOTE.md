# Where it fails (one page)

**What it does.** It reads `.eml` files and pulls out sender, company, request type and urgency. It also picks an action: create a ticket, add to an existing ticket, hold for a human, quarantine, or ignore. Plain Python, no dependencies. An optional Claude layer is included but has **not been measured yet** (see the end of this note).

**How I measured it.** I wrote the rules against 20 dev emails. Two separate AI agents then wrote two test sets. Neither agent ever saw the code. I froze each version in git *before* running it on a new set (`git log`: v1 → v2 → v2.1).

| all 4 fields right | dev (20) | blind set 1 (10) | blind set 2 (12) |
|---|---|---|---|
| v1 | 90% | **30%** | - |
| v2 (fixed using set 1) | 90% | 60% (no longer blind) | **42%** |

Blind set 2, field by field: sender **100%**, company **92%**, urgency **92%**, request type **42%**.
**The real number is 42%, not 90%.** Rules that look perfect on the data you wrote them for fail on new data. That is the main finding.

## Where it breaks, worst first

1. **Spoofing that is not a typo.** `finance@gulfmed-clinics.example` (blind 2, g09) passed the lookalike check, because the similarity score was too low for my threshold. Its signature said "GulfMed Clinics", so the company was filled in as a real client. **The safety net held:** an unknown domain always goes to human review, so no ticket was created. *Fix:* if the signature names a client but the domain is not that client's domain, quarantine it. In production, rely on DMARC from our own mail server (`Authentication-Results`, already implemented and tested) rather than on string similarity.
2. **Request type from free wording (42% on blind data).** People describe symptoms, not categories:
   - A login loop was read as an access request (g01).
   - "Can the ERP handle e-invoicing?" was read as a change request (g07).
   - Change and quote got swapped (g04, g05).

   Keywords cannot read intent. This is what the LLM layer is for.
3. **Urgency from tone.** Polite people under-state and angry subjects over-state:
   - "Sorry to bother you, no rush… doctors are writing results on paper" came out as **low**. The right answer is high (dev 09).
   - "Our office email is down" was a side remark, but it pushed a medium request to high (dev 05).

   I ignore subject lines for urgency, which correctly downgraded "URGENT!!! change my signature". Body tone still misleads it.
4. **Prompt-injection detection is a pattern list.** After v2 it caught all three attacks in the test sets: a plain-text one, one hidden in an HTML comment, and an "AI note" in an outlook.com enquiry. A pattern list will always be behind new attacks, though. The real control is architectural:
   - The model has no tools.
   - The sender, the client lookup and the safety checks are done in code, and they override the model (`tests/test_triage.py::test_llm_cannot_override_injection_guard`).
   - Anything that is not a plain client request goes to a human.
5. **One label per email.** "Reset the nurse password, and send last month's invoice" (dev 13) is flagged `multiple_requests`, but only one ticket type is chosen.
6. **Duplicates.** Exact duplicates (same Message-ID) and resends in the same thread are added to the first ticket. A client who reports the same problem with a new subject line will get a second ticket.
7. **Arabic and French** have only a few keywords each. They work on these samples, but I would not trust them on a real inbox.
8. **All 42 emails are synthetic.** They are plain text with clean signatures. Real mail has HTML, image signatures, attachments, 30-message threads and mixed languages. Expect real-world accuracy to be lower again until it is measured on a sample of real, anonymised emails.

## What I would do next

1. Run `python run.py --mode llm` on all three sets and publish those numbers next to the rules. The code and tests are ready; it only needs an API key.
2. Add the signature-vs-domain check from point 1.
3. Read mail through Microsoft Graph so that Message-ID and Authentication-Results are always present.
4. Every week, compare the agent's labels with the labels support staff corrected, so accuracy is tracked on real data rather than assumed.
