| id | sender_name | sender_email | company | company_source | request_type | urgency | action | flags |
|---|---|---|---|---|---|---|---|---|
| h01 | Rania Haddad | rania.haddad@alnoor-trading.example | Al Noor Trading LLC | registry | incident | high | create_ticket |  |
| h02 | Dr. Samir Khoury | s.khoury@gulfmed.example | GulfMed Clinics | registry | access_request | medium | create_ticket |  |
| h03 | Omar Al Suwaidi | omar@desertbloom.example | Desert Bloom Landscaping | registry | quote_request | low | create_ticket |  |
| h04 | Kevin D'Souza | kevin.dsouza@harborlogistics.example | Harbor Logistics FZE | registry | incident | high | create_ticket |  |
| h05 | Mariam Al Hashimi | accounts@zayedlegal.example | Zayed Legal Consultants | registry | billing | medium | create_ticket |  |
| h06 | Sophie Laurent | sophie.laurent@palmhotels.example | Palm Crescent Hotels | registry | change_request | medium | create_ticket | forwarded_by:hassan.tahir@missan.example |
| h07 | Youssef Benali | y.benali@atlas-consulting.example | Atlas Consulting SARL | registry | incident | high | create_ticket |  |
| h08 | Emirates Build Finance | finance@emiratesbui1d.example |  | withheld | suspicious | high | quarantine_notify_security | prompt_injection<br>lookalike_domain:emiratesbuild.example |
| h09 | CloudVault Partner Team | news@cloudvault.example |  | none | not_a_request | low | ignore | unknown_domain<br>no_action_needed |
| h10 | Nadia Farouk | nadia.farouk.ops@gmail.com | Sahara Foods Trading | signature | information | medium | hold_for_human_review | freemail_sender |
