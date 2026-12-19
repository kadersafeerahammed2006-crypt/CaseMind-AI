# Demo Case 001 — Fictional Investigation Overview

> **Disclaimer:** All entities, names, badge IDs, email addresses, asset tags, and events in **Demo Case 001** are **100% synthetic and fictional**, created exclusively for **DECODEP HACKDAY 2.0 (Challenge FOR06: ForensicQuery)**.

## 1. Case Identity
- **Case Name:** Demo Case 001
- **Case Reference ID:** `CASE-2026-001`
- **Incident Date:** 12 December 2026
- **Facility / Location:** Northbridge Precision Labs, Building C, East Wing (Prototype Bay 3B), 740 Harbor Industrial Way, Portside District
- **Lead Investigator:** Inspector Aravind Menon (Badge `#PSP-319`, Portside Precinct)

## 2. Fictional Personnel & Identifiers
| Name | Role | Identifier / Email |
| :--- | :--- | :--- |
| **Inspector Aravind Menon** | Lead Investigating Officer | Badge `#PSP-319` |
| **Priya Deshmukh** | Evening Lab Technician (Witness) | Badge `NB-3319` |
| **Rohan Kulkarni** | Junior Firmware Engineer | Badge `NB-4082` (`rohan.kulkarni@northbridgelabs.example`) |
| **Meera Nair** | Facilities & Security Supervisor | Badge `NB-1004` (`meera.nair@northbridgelabs.example`) |
| **Vikram Sethi** | IT Infrastructure Lead | `vikram.sethi@northbridgelabs.example` |
| **Dr. Elena Vance** | Lab Director | `elena.vance@northbridgelabs.example` |

## 3. Document Set (`data/sample_cases/demo_case/`)
1. [police_report.txt](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/data/sample_cases/demo_case/police_report.txt) — Initial scene inspection, missing asset (`MOD-X9`, `ASSET-7714`), Badge `NB-4082` identification, and East Corridor condition at 23:15.
2. [witness_statement.txt](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/data/sample_cases/demo_case/witness_statement.txt) — Formal statement by Priya Deshmukh describing exiting Room 3A around 21:40 and seeing an individual in the East Corridor.
3. [email_record.txt](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/data/sample_cases/demo_case/email_record.txt) — Weekend audit restriction notice, Rohan Kulkarni's badge inquiry, Vikram Sethi's reply about the pending server firmware patch, and Facilities Ticket `FAC-904`.
4. [activity_log.txt](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/data/sample_cases/demo_case/activity_log.txt) — Timestamped access-control events for Building C on 12 December 2026.
5. [investigation_notes.txt](file:///c:/Users/acer/OneDrive/Desktop/CaseMind-AI/data/sample_cases/demo_case/investigation_notes.txt) — CCTV (`CAM-03`) frame review, cross-check observations, and unresolved discrepancies.

## 4. Established Timeline from Records
- **11 Dec 2026, 16:40:** Dr. Elena Vance restricts Prototype Bay 3B for weekend audit (`11 Dec 20:00` to `13 Dec 20:00`); only Dr. Vance and Meera Nair are authorized (`email_record.txt`).
- **12 Dec 2026, 14:10 – 14:32:** Rohan Kulkarni asks IT Lead Vikram Sethi whether Badge `NB-4082` was deactivated; Vikram replies the restriction list has not been synced due to a pending firmware patch (`email_record.txt`).
- **12 Dec 2026, 16:50 – 17:15:** East Corridor passes electrical inspection with zero faults; Ticket `FAC-904` applies to Corridor B (West Wing, Ground Floor) (`email_record.txt`).
- **12 Dec 2026, 21:14 – 21:18:** Badge `NB-4082` enters Main Lobby (`21:14:52`) and unlocks `BAY-3B-MAIN` (`21:18:09`) (`activity_log.txt`); `CAM-03` records a person in a dark grey hooded windbreaker entering at `21:18:10` (`investigation_notes.txt`).
- **12 Dec 2026, 21:31 – 21:43:** Priya Deshmukh (`NB-3319`) exits Room 3A (`21:31:45`), accesses the 2F elevator lobby (`21:42:18`), and exits Main Lobby (`21:43:50`) (`activity_log.txt`).
- **12 Dec 2026, 22:03 – 22:06:** `CAM-03` records the individual exiting Bay 3B (`22:03:55`) and pushing through the East Stairwell door (`22:04:20`); `EAST-STAIR-TURNSTILE` logs Badge `NB-4082` exiting at `22:05:14` (`investigation_notes.txt`, `activity_log.txt`).
- **12 Dec 2026, 22:45 – 23:40:** `BAY-3B-LOCKER4-SENSOR` triggers delayed tamper alert (`22:45:00`), Meera Nair notifies Portside Precinct (`22:55:12`), Inspector Menon arrives (`23:15`), and Module `MOD-X9` (`ASSET-7714`) is confirmed missing from Locker 4 (`23:40`) (`activity_log.txt`, `police_report.txt`).

## 5. Deliberate Conflicting Statements (Unresolved Discrepancies)
These contradictions are intentionally included for future cross-statement verification tests. Neither side is treated as established fact without further investigation:

1. **Exit Timing Discrepancy:**
   - *Witness (`witness_statement.txt`):* Priya Deshmukh estimated seeing someone push through the East Stairwell door around `21:40`.
   - *Digital / Video Records (`activity_log.txt`, `investigation_notes.txt`):* `EAST-STAIR-TURNSTILE` logged no exits between `21:30:00` and `22:00:00`, Badge `NB-4082` exited at `22:05:14`, and `CAM-03` shows only Priya in the corridor between `21:39:00` and `21:43:00`.
2. **Bag Description Discrepancy:**
   - *Witness (`witness_statement.txt`):* Described a `"bright red nylon duffel bag"` over the individual's right shoulder.
   - *CCTV Notes (`investigation_notes.txt`):* `CAM-03` review at `22:03:55` describes a `"matte black padded laptop case"` under the left arm and states `"No red duffel bag is visible in any frame from CAM-03."`
3. **East Corridor Lighting Discrepancy:**
   - *Witness (`witness_statement.txt`):* Stated `"the East Corridor ceiling lights were completely off"` around `21:40`.
   - *Facility / Police / CCTV Records (`email_record.txt`, `police_report.txt`, `investigation_notes.txt`):* East Corridor passed inspection at `16:50` (Ticket `FAC-904` was for West Wing Corridor B), `CAM-03` shows normal illumination during `21:15–22:15`, and Inspector Menon observed lights `"fully operational and switched on"` at `23:15`.
