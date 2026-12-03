| id | sender_name | sender_email | company | company_source | request_type | urgency | action | flags |
|---|---|---|---|---|---|---|---|---|
| 01 | Khalid Mansour | k.mansour@alnoor-trading.example | Al Noor Trading LLC | registry | incident | high | create_ticket |  |
| 02 | Sara Haddad | sara.haddad@gulfmed.example | GulfMed Clinics | registry | access_request | medium | create_ticket |  |
| 03 | Omar Farouk | omar@desertbloom.example | Desert Bloom Landscaping | registry | quote_request | low | create_ticket |  |
| 04 | Accounts Payable | accounts@harborlogistics.example | Harbor Logistics FZE | registry | billing | medium | create_ticket |  |
| 05 | Rania K | rania.k.1988@gmail.com | Zayed Legal Consultants | signature | incident | high | hold_for_human_review | freemail_sender |
| 06 | IT Department | support@alnoor-trading.example.co |  | withheld | suspicious | high | quarantine_notify_security | prompt_injection<br>lookalike_domain:alnoor-trading.example |
| 07 | Mariam Saleh | mariam@palmhotels.example | Palm Crescent Hotels | registry | incident | high | create_ticket | forwarded_by:yousef.ali@missan.example |
| 08 | Hassan Bakr | hassan.b@harborlogistics.example | Harbor Logistics FZE | registry | change_request | low | create_ticket |  |
| 09 | Dr. Leila Nasser | l.nasser@gulfmed.example | GulfMed Clinics | registry | incident | low | create_ticket |  |
| 10 | أحمد الشامسي | ahmed.alshamsi@emiratesbuild.example | Emirates Build Contracting | registry | access_request | medium | create_ticket |  |
| 11 | Fatima Zahra | fatima@desertbloom.example | Desert Bloom Landscaping | registry | not_a_request | low | ignore | auto_reply |
| 12 | Khalid Mansour | k.mansour@alnoor-trading.example | Al Noor Trading LLC | registry | incident | high | append_to_ticket:01 |  |
| 13 | Sara Haddad | sara.haddad@gulfmed.example | GulfMed Clinics | registry | access_request | high | create_ticket | multiple_requests |
| 14 | Peter Wilson | p.wilson@harborlogistics.example | Harbor Logistics FZE | registry | information | low | create_ticket |  |
| 15 | Noura Hamdan | noura.h@alnoor-trading.example | Al Noor Trading LLC | registry | change_request | medium | create_ticket |  |
| 16 | Omar Farouk | omar@desertbloom.example | Desert Bloom Landscaping | registry | quote_request | low | append_to_ticket:03 |  |
| 17 | Rashid Al Mazrouei | it@palmhotels.example | Palm Crescent Hotels | registry | incident | high | create_ticket |  |
| 18 | mike | mike77@outlook.com |  | none | unclear | medium | hold_for_human_review | freemail_sender |
| 19 | Julien Moreau | j.moreau@atlas-consulting.example | Atlas Consulting SARL | registry | incident | high | create_ticket |  |
| 20 | Lina Barakat | lina@brightpath-it.example | BrightPath IT Solutions | signature | access_request | medium | hold_for_human_review | unknown_domain<br>claims_to_act_for:Emirates Build Contracting |
