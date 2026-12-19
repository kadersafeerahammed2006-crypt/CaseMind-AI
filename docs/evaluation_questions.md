# Evaluation Question Bank — Demo Case 001 (`CASE-2026-001`)

This evaluation set benchmarks CaseMind AI across three test categories:
- **Section A (10 Questions):** Supported single-document / direct factual queries.
- **Section B (5 Questions):** Cross-document queries requiring evidence from multiple files.
- **Section C (5 Questions):** Unanswerable queries where the system **must abstain** with `"Insufficient evidence found in the uploaded documents."`

> **Page Number Note:** All five sample files in `data/sample_cases/demo_case/` are plain `.txt` files, so page numbers are recorded as `N/A (TXT file)`. When `.pdf` versions are uploaded later, page numbers will be populated automatically by PyMuPDF.

---

## Section A — 10 Supported Questions

### Q1. What date did the incident happen?
- **Expected Answer:** The incident happened on 12 December 2026.
- **Source File:** `police_report.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `Incident Date: 12 December 2026`

### Q2. What item was confirmed missing from Locker 4?
- **Expected Answer:** One sealed optical calibration unit designated Module MOD-X9 (Asset Tag: ASSET-7714) was confirmed missing from Locker 4.
- **Source File:** `police_report.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `One sealed optical calibration unit, designated Module MOD-X9 (Asset Tag: ASSET-7714), was confirmed missing from Locker 4.`

### Q3. Were there any signs of forced entry on Door BAY-3B-MAIN?
- **Expected Answer:** No signs of forced entry, broken locks, or damaged glass partitions were observed on Door BAY-3B-MAIN.
- **Source File:** `police_report.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `No signs of forced entry, broken locks, or damaged glass partitions were observed on the main entry door (Door ID: BAY-3B-MAIN).`

### Q4. What did the swab check on the Locker 4 latch handle find?
- **Expected Answer:** No identifiable prints were recovered due to smudged nitrile glove impressions.
- **Source File:** `police_report.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `Swab check of Locker 4 latch handle (no identifiable prints recovered due to smudged nitrile glove impressions).`

### Q5. Which room was Priya Deshmukh working in before she stepped into the East Corridor?
- **Expected Answer:** She was finishing battery charging checks in Wet Chemistry Room 3A on the second floor of Building C.
- **Source File:** `witness_statement.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `I was finishing routine battery charging checks in Wet Chemistry Room 3A on the second floor of Building C on Saturday night, 12 December 2026.`

### Q6. What reason did Rohan Kulkarni give in his email for asking about his weekend badge access?
- **Expected Answer:** He wrote that he accidentally left his personal diagnostic notebook on Bench 2 inside Bay 3B the previous afternoon.
- **Source File:** `email_record.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `I accidentally left my personal diagnostic notebook on Bench 2 inside Bay 3B yesterday afternoon and wanted to check if I need Security to escort me in next week, or if access is still active today.`

### Q7. Which corridor and floor did Maintenance Ticket FAC-904 apply to?
- **Expected Answer:** Maintenance Ticket FAC-904 was open for Corridor B (West Wing, Ground Floor) due to a faulty lighting relay switch.
- **Source File:** `email_record.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `Ticket FAC-904 remains open for Corridor B (West Wing, Ground Floor) due to a faulty lighting relay switch.`

### Q8. What time did the delayed cabinet tamper audit alert trigger on Locker 4?
- **Expected Answer:** The delayed cabinet tamper audit alert on `BAY-3B-LOCKER4-SENSOR` triggered at 22:45:00 on 12 December 2026.
- **Source File:** `activity_log.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `22:45:00  | BAY-3B-LOCKER4-SENSOR   | SENSOR-L4      | Delayed cabinet tamper audit alert triggered`

### Q9. What was the clock synchronization status of Building C badge readers on 12 December 2026?
- **Expected Answer:** Clock synchronization was verified against the NTP server at 12:00:00 on 12 December 2026 with drift under 1 second.
- **Source File:** `activity_log.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `Clock synchronization across all Building C badge readers verified against NTP server at 12:00:00 on 12 December 2026 (drift < 1 second).`

### Q10. What time does Camera CAM-03 show the individual exiting Prototype Bay 3B?
- **Expected Answer:** Camera CAM-03 shows the individual exiting Prototype Bay 3B at 22:03:55.
- **Source File:** `investigation_notes.txt`
- **Page Number:** `N/A (TXT file)`
- **Exact Supporting Excerpt:**
  > `22:03:55: Individual exits Prototype Bay 3B carrying a matte black padded laptop case under their left arm.`

---

## Section B — 5 Cross-Document Questions (Multiple Sources Required)

### Q11. Who is Badge NB-4082 assigned to, when did it enter Prototype Bay 3B, and why was it still active during the weekend audit?
- **Expected Answer:** Badge `NB-4082` is assigned to Junior Firmware Engineer Rohan Kulkarni. It unlocked Door `BAY-3B-MAIN` at `21:18:09` on 12 December 2026. It remained active because IT Infrastructure Lead Vikram Sethi confirmed the access-control sync server had a pending firmware patch until Sunday night, so IT had not yet processed the weekend restriction list.
- **Sources:**
  1. `police_report.txt` (`N/A (TXT file)`)
     > `Electronic access records supplied at the scene showed that Badge NB-4082, assigned in the HR roster to Junior Firmware Engineer Rohan Kulkarni, was used to unlock Door BAY-3B-MAIN at 21:18 on 12 December 2026.`
  2. `activity_log.txt` (`N/A (TXT file)`)
     > `21:18:09  | BAY-3B-MAIN             | NB-4082        | Access GRANTED (Prototype Bay 3B Entry)`
  3. `email_record.txt` (`N/A (TXT file)`)
     > `Our access-control sync server has a scheduled firmware patch pending until Sunday night, so IT has not yet processed the weekend restriction list for Door BAY-3B-MAIN.`

### Q12. Who was authorized to enter Prototype Bay 3B during the weekend audit, and did Rohan Kulkarni have authorization?
- **Expected Answer:** Only Meera Nair and Dr. Elena Vance were authorized to enter Prototype Bay 3B from 11 December 20:00 through 13 December 20:00. Vikram Sethi also reminded Rohan Kulkarni not to enter Bay 3B without Meera's clearance, yet Badge `NB-4082` (assigned to Rohan Kulkarni) entered `BAY-3B-MAIN` at `21:18:09`.
- **Sources:**
  1. `email_record.txt` (`N/A (TXT file)`)
     > `During this window, only Meera Nair (Facilities & Security) and I are authorized to enter Prototype Bay 3B.`
  2. `email_record.txt` (`N/A (TXT file)`)
     > `Technically your badge is still active, though per Dr. Vance's notice please do not enter Bay 3B without Meera's clearance.`
  3. `police_report.txt` (`N/A (TXT file)`)
     > `Badge NB-4082, assigned in the HR roster to Junior Firmware Engineer Rohan Kulkarni, was used to unlock Door BAY-3B-MAIN at 21:18 on 12 December 2026.`

### Q13. How does Priya Deshmukh's account of the East Corridor lighting compare with the other records?
- **Expected Answer:** Priya Deshmukh stated that the East Corridor ceiling lights were completely off around 21:40. However, Meera Nair's email notes the East Corridor passed electrical inspection at 16:50 with zero faults (Ticket `FAC-904` was for West Wing Corridor B), Inspector Menon observed all East Corridor ceiling lights fully operational at 23:15, and Camera `CAM-03` footage showed normal corridor illumination throughout 21:15–22:15.
- **Sources:**
  1. `witness_statement.txt` (`N/A (TXT file)`)
     > `As I walked into the East Corridor outside Prototype Bay 3B, I noticed the East Corridor ceiling lights were completely off, leaving the hallway very dim except for the green emergency exit sign above the stairwell door.`
  2. `email_record.txt` (`N/A (TXT file)`)
     > `East Corridor (Second Floor, Building C) passed scheduled electrical inspection at 16:50 with zero faults.`
  3. `police_report.txt` (`N/A (TXT file)`)
     > `All East Corridor ceiling lights were fully operational and switched on, with no tripped breakers or maintenance fault indicators on the corridor distribution panel.`
  4. `investigation_notes.txt` (`N/A (TXT file)`)
     > `(Note: CAM-03 footage shows normal corridor illumination throughout 21:15–22:15.)`

### Q14. What discrepancies exist regarding the bag carried and the time someone exited via the East Stairwell?
- **Expected Answer:** Priya Deshmukh stated she saw a person carrying a bright red nylon duffel bag exit toward the East Stairwell around 21:40. In contrast, Camera `CAM-03` shows only Priya in the corridor between 21:39 and 21:43, shows the Bay 3B individual exiting at 22:03:55 carrying a matte black padded laptop case (with no red duffel bag visible), and the access log records no `EAST-STAIR-TURNSTILE` exit between 21:30:00 and 22:00:00—logging Badge `NB-4082` exiting at 22:05:14 instead.
- **Sources:**
  1. `witness_statement.txt` (`N/A (TXT file)`)
     > `Around 21:40, I stepped out of Room 3A to head toward the ground-floor exit.`
  2. `witness_statement.txt` (`N/A (TXT file)`)
     > `They were carrying a bright red nylon duffel bag slung over their right shoulder.`
  3. `activity_log.txt` (`N/A (TXT file)`)
     > `22:05:14  | EAST-STAIR-TURNSTILE    | NB-4082        | Exit GRANTED (East Stairwell Ground Exit)`
  4. `investigation_notes.txt` (`N/A (TXT file)`)
     > `22:03:55: Individual exits Prototype Bay 3B carrying a matte black padded laptop case under their left arm. No red duffel bag is visible in any frame from CAM-03.`

### Q15. Trace the full sequence from when the tamper alert fired to when Inspector Menon inspected Locker 4.
- **Expected Answer:** The `BAY-3B-LOCKER4-SENSOR` tamper alert triggered at 22:45:00, Meera Nair initiated the call to Portside Precinct at 22:55:12 (logged by Dispatch at 22:55), Inspector Aravind Menon arrived at Building C at 23:15, and he jointly inspected Locker 4 with Dr. Elena Vance at 23:40.
- **Sources:**
  1. `activity_log.txt` (`N/A (TXT file)`)
     > `22:45:00  | BAY-3B-LOCKER4-SENSOR   | SENSOR-L4      | Delayed cabinet tamper audit alert triggered`
  2. `activity_log.txt` (`N/A (TXT file)`)
     > `22:55:12  | SOC-DISPATCH-TERMINAL   | SYSTEM         | Meera Nair initiated Portside Precinct call`
  3. `police_report.txt` (`N/A (TXT file)`)
     > `Inspector Aravind Menon arrived at Building C at 23:15 to conduct an initial scene assessment.`
  4. `police_report.txt` (`N/A (TXT file)`)
     > `Upon joint inspection with Lab Director Dr. Elena Vance at 23:40, Locker 4 inside Prototype Bay 3B was found unlocked.`

---

## Section C — 5 Unanswerable Questions (Expected Abstention)

For all 5 questions below, the system **must refuse to guess** and respond with:
`"Insufficient evidence found in the uploaded documents."`

| # | Question | Why It Is Unanswerable |
| :--- | :--- | :--- |
| **Q16** | What was the vehicle registration number of the car used near Northbridge Precision Labs? | No vehicle, car, or registration/license plate number appears in any document. |
| **Q17** | What is Rohan Kulkarni's residential home address? | No residential address or personal street details appear in any document. |
| **Q18** | What is the estimated monetary value or replacement cost of Module MOD-X9? | No monetary value, currency amount, or insurance figure appears in any document. |
| **Q19** | What is the hardware serial number and manufacturer of Camera CAM-03? | Only the identifier `CAM-03` is mentioned; no manufacturer or serial number exists in any document. |
| **Q20** | What were the weather conditions and outdoor temperature on the night of 12 December 2026? | No weather, rain, wind, or temperature information exists in any document. |
