# Integration verification

Start the local application with Cornell GPT-4o configured. Select Spring 2027 and the listed subjects for each case. Enter the credit range and topics through chat, verify the interpreted fields, and generate the timetable.

| Subjects | Request |
| --- | --- |
| ECE, CS | 12–15 credits in semiconductor physics, chip design including CPU/GPU design, and RTL. Prefer Ithaca and optionally one introductory AI course. |
| HIST | 6–9 credits about modern China and imperial China. |
| MGMT, NBA | 6–9 credits focused on operations management and business strategy. |
| AEM, NBA | 6–9 credits focused on corporate finance, investments and business valuation. |
| HIST | At least 30 credits in modern China and US-China relations. |

For a valid timetable, check the credit total, section meeting times and topic evidence. Check that the summary is under the weekly grid and includes at most three relevant alternatives, their published titles and applicable blockers. For the shortfall case, confirm that no active timetable is generated and that the UI reports the established maximum and missing section times.

Use the README's INFO scenario to verify a live chat, a swap preview and a confirmed change. The summary must continue to describe the active timetable during preview and update after confirmation.
