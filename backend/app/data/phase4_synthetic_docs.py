"""10 Additional Synthetic Hospital Discharge Documents for Phase 4 Real-World Testing (NOT REAL PATIENTS)."""

PHASE4_SYNTHETIC_DOCS = [
    {
        "id": "p4-01-diabetes",
        "kind": "text",
        "title": "1. Complex Diabetes Discharge Summary",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: City Endocrine Centre (Simulated)
Hospital Contact: 044-0000-1101
Patient Name: Narayanan Swamy
Age / Gender: 71 Years / Male
Discharge Date: 2026-12-02
Primary Diagnosis: Type 2 Diabetes Mellitus with Diabetic Nephropathy Stage 2 and Hypertension
Procedures Performed: Basal-Bolus Insulin Titration, Urine Microalbumin Test
Allergies: No known drug allergies (NKDA)

Discharge Medications:
1. Tab. Sitagliptin 50 mg - 1 tab OD PC (Once daily after breakfast) for 30 days.
2. Tab. Telmisartan 40 mg - 1 tab OD (Once daily in the morning) for 30 days.
3. Inj. Regular Insulin 6 units - SC TDS AC (15 minutes before breakfast, lunch, and dinner) for 14 days.
4. Tab. Atorvastatin 20 mg - 1 tab OD HS at 9:30 PM (Once daily at bedtime) for 30 days.

Dietary Instructions:
- Restrict simple sugars, white rice excess, and high-salt snacks (<5g salt/day).
- Maintain consistent carbohydrate portions across three meals.

Activity Restrictions:
- Walk 15 minutes twice daily with cushioned diabetic footwear; never walk barefoot.

Warning Signs:
- [RED - IMMEDIATE] Blood glucose below 70 mg/dL with dizziness or sweating: Take 15 g glucose immediately and seek emergency medical help.
- [ORANGE - PROMPT] Persistent swelling in ankles or reduced urine output: Contact nephrology/diabetes clinic within 24 hours.

Follow-up Appointment:
- Diabetes & Renal Clinic on 2026-12-16 at 09:00 AM, Block C Room 12.
""",
    },
    {
        "id": "p4-02-cardiac",
        "kind": "text",
        "title": "2. Post-CABG Cardiac Discharge Summary",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: Metro Heart Institute (Simulated)
Patient Name: Fatima Begum
Age / Gender: 62 Years / Female
Discharge Date: 2026-12-01
Primary Diagnosis: Coronary Artery Disease - Status Post CABG (3 Grafts)
Procedures Performed: Off-Pump Coronary Artery Bypass Grafting
Allergies: Aspirin intolerance? (Needs review if documented; none confirmed)

Discharge Medications:
1. Tab. Clopidogrel 75 mg - 1 tab OD PC (Once daily after lunch) for 365 days.
2. Tab. Bisoprolol 2.5 mg - 1 tab OD (Once daily in the morning) for 90 days.
3. Tab. Rosuvastatin 20 mg - 1 tab OD HS (Once daily at bedtime) for 90 days.
4. Tab. Furosemide 20 mg - 1 tab OD (Once daily in the morning) for 14 days.

Dietary Instructions:
- Low-sodium (<4g/day), low-fat cardiac diet; fluid intake limited to 1.5 liters/day.

Activity Restrictions:
- Sternal precautions: Do not lift >2 kg or push/pull with arms for 6 weeks; sleep on back.

Warning Signs:
- [RED - IMMEDIATE] Chest pain, sudden breathlessness, palpitations, or sternal clicking/oozing: Go to cardiac emergency immediately.
- [ORANGE - PROMPT] Rapid weight gain >1.5 kg in 2 days or leg swelling: Contact cardiac team promptly.

Follow-up Appointment:
- Cardiothoracic Surgery OPD on 2026-12-11 at 10:00 AM.
""",
    },
    {
        "id": "p4-03-postop-ortho",
        "kind": "text",
        "title": "3. Post-Operative Total Knee Replacement",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: Apex Ortho & Rehab (Simulated)
Patient Name: Gurpreet Singh
Age / Gender: 66 Years / Male
Discharge Date: 2026-12-02
Primary Diagnosis: Severe Osteoarthritis Right Knee - Status Post Right Total Knee Arthroplasty
Procedures Performed: Cemented Right Total Knee Replacement under Spinal Anesthesia
Allergies: None known

Discharge Medications:
1. Tab. Apixaban 2.5 mg - 1 tab BD PC (Twice daily after food for clot prevention) for 14 days.
2. Tab. Paracetamol 650 mg - 1 tab TDS PC (Three times daily after food for pain) for 7 days.
3. Cap. Pantoprazole 40 mg - 1 cap OD AC (Once daily before breakfast) for 14 days.

Dietary Instructions:
- High-protein, calcium-rich diet with adequate hydration to prevent constipation.

Activity Restrictions:
- Walk with walker support as taught by physiotherapist; perform ankle pumps hourly; keep knee dressing dry.

Warning Signs:
- [RED - IMMEDIATE] Calf pain/swelling, sudden chest pain, or shortness of breath: Seek emergency care immediately.
- [ORANGE - PROMPT] Fever >100.4 F, increasing knee redness, or foul-smelling wound drainage: Contact orthopedic team promptly.

Follow-up Appointment:
- Orthopedics OPD on 2026-12-16 at 11:30 AM for staple removal.
""",
    },
    {
        "id": "p4-04-respiratory",
        "kind": "text",
        "title": "4. Respiratory COPD Exacerbation Summary",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: Pulmonary Care Hospital (Simulated)
Patient Name: Subhash Chatterjee
Age / Gender: 69 Years / Male
Discharge Date: 2026-12-02
Primary Diagnosis: Acute Exacerbation of Chronic Obstructive Pulmonary Disease (COPD)
Procedures Performed: Nebulization Therapy, Chest X-Ray, Arterial Blood Gas Monitoring
Allergies: Codeine (severe nausea)

Discharge Medications:
1. Tab. Prednisolone 20 mg - 1 tab OD PC (Once daily after breakfast) for 5 days.
2. Tab. Azithromycin 500 mg - 1 tab OD (Once daily) for 3 days.
3. Budesonide + Formoterol Inhaler 200 mcg - 2 puffs BD (Twice daily; rinse mouth after use) for 30 days.
4. Salbutamol Inhaler 100 mcg - 2 puffs SOS (Only when needed for sudden wheezing or breathlessness; max puffs unclear).

Dietary Instructions:
- Eat small, frequent, high-protein meals; avoid cold drinks if they trigger cough.

Activity Restrictions:
- Avoid smoke, dust, and incense fumes; practice pursed-lip breathing and rest between tasks.

Warning Signs:
- [RED - IMMEDIATE] Severe shortness of breath at rest, bluish lips/nails, or confusion: Seek emergency care immediately.
- [ORANGE - PROMPT] Increased yellow/green sputum or fever: Contact pulmonology clinic promptly.

Follow-up Appointment:
- Pulmonology Clinic on 2026-12-12 at 09:45 AM.
""",
    },
    {
        "id": "p4-05-maternal",
        "kind": "text",
        "title": "5. Maternal Post-Cesarean Recovery Summary",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: Mother & Child Care Centre (Simulated)
Patient Name: Ananya Verma
Age / Gender: 29 Years / Female
Discharge Date: 2026-12-03
Primary Diagnosis: Post-Lower Segment Cesarean Section (LSCS) Maternal Recovery
Procedures Performed: Elective LSCS under Spinal Anesthesia
Allergies: No known drug allergies

Discharge Medications:
1. Tab. Ferrous Ascorbate 100 mg - 1 tab OD PC (Once daily after lunch) for 60 days.
2. Tab. Calcium Carbonate 500 mg - 1 tab BD PC (Twice daily after food) for 60 days.
3. Tab. Ibuprofen 400 mg - 1 tab TDS PC (Three times daily after food for incision pain) for 5 days.

Dietary Instructions:
- Nutritious iron-rich and fiber-rich diet; drink 3 liters of water daily while breastfeeding.

Activity Restrictions:
- Do not lift anything heavier than the baby for 6 weeks; keep abdominal incision clean and dry; short indoor walks encouraged.

Warning Signs:
- [RED - IMMEDIATE] Heavy vaginal bleeding soaking more than 1 pad per hour, severe headache, vision changes, or fever >101 F: Go to emergency immediately.
- [ORANGE - PROMPT] Redness, warmth, or pus at C-section scar, or painful breast lump with fever: Contact obstetrics clinic promptly.

Follow-up Appointment:
- Obstetrics Postnatal Clinic on 2026-12-10 at 10:30 AM.
""",
    },
    {
        "id": "p4-06-multipage-pdf",
        "kind": "multipage_pdf",
        "title": "6. Multi-Page Discharge Summary (2-Page PDF)",
        "page1": [
            "SYNTHETIC MULTI-PAGE DISCHARGE SUMMARY - NOT A REAL PATIENT",
            "Hospital: Metro General Hospital (Simulated)",
            "Patient Name: Karthik Subramanian",
            "Age / Gender: 58 Years / Male",
            "Discharge Date: 2026-12-02",
            "Primary Diagnosis: Acute Pyelonephritis (Kidney Infection) - Resolved",
            "Procedures Performed: IV Ceftriaxone Course, Renal Ultrasound",
            "Allergies: Sulfonamides",
            "Dietary Instructions:",
            "- Drink 2.5 liters of clean water daily unless advised otherwise.",
            "- Low-spice balanced home meals.",
        ],
        "page2": [
            "PAGE 2 - MEDICATIONS, WARNINGS & FOLLOW-UP",
            "Discharge Medications:",
            "1. Tab. Cefixime 200 mg - 1 tab BD PC (Twice daily after food) for 7 days.",
            "2. Tab. Paracetamol 500 mg - 1 tab SOS for fever (Exact duration not specified).",
            "Activity Restrictions:",
            "- Rest for 3 days; avoid strenuous exercise for 1 week.",
            "Warning Signs:",
            "- [RED - IMMEDIATE] High fever with chills, severe back/flank pain, or inability to pass urine: Go to emergency.",
            "Follow-up Appointment:",
            "- Urology & Medicine OPD on 2026-12-14 at 11:00 AM.",
        ],
    },
    {
        "id": "p4-07-docx-table",
        "kind": "docx_table",
        "title": "7. Complex Medicine Table (DOCX)",
        "header_lines": [
            "SYNTHETIC TABLE DISCHARGE SUMMARY - NOT A REAL PATIENT",
            "Patient Name: Priya Menon",
            "Discharge Date: 2026-12-02",
            "Primary Diagnosis: Hypothyroidism & Iron Deficiency Anemia",
            "Allergies: None known",
        ],
        "table_rows": [
            ["Medicine", "Dosage", "Frequency", "Food Rule", "Duration"],
            ["Tab. Levothyroxine", "50 mcg", "OD (Once daily in morning)", "Before breakfast (AC)", "90 days"],
            ["Tab. Ferrous Sulfate", "200 mg", "BD (Twice daily)", "After food (PC)", "60 days"],
            ["Tab. Folic Acid", "5 mg", "OD (Once daily)", "After food (PC)", "60 days"],
        ],
        "footer_lines": [
            "Dietary Instructions:",
            "- Take Levothyroxine 30 minutes before tea/coffee or breakfast; keep 4 hours gap from iron tablets.",
            "Warning Signs:",
            "- [ORANGE - PROMPT] Racing heartbeat, tremors, or severe fatigue: Contact endocrinology clinic.",
            "Follow-up Appointment:",
            "- Endocrinology OPD on 2026-12-30 at 09:30 AM.",
        ],
    },
    {
        "id": "p4-08-handwritten-style-img",
        "kind": "handwritten_png",
        "title": "8. Handwritten-Style Simulated Annotation Image",
        "lines": [
            "SYNTHETIC DISCHARGE NOTE (SIMULATED ANNOTATION)",
            "Patient Name: Ramesh Nair",
            "Discharge Date: 2026-12-03",
            "Primary Diagnosis: Acute Viral Gastroenteritis",
            "Discharge Medications:",
            "1. ORS Oral Rehydration Solution - 200 ml after each loose stool for 3 days.",
            "2. Cap. Racecadotril 100 mg - 1 cap TDS AC for 3 days.",
            "Warning Signs:",
            "- [RED - IMMEDIATE] Dry mouth, no urine for 8 hours, or blood in stool: Go to ER.",
            "Follow-up Appointment:",
            "- General Clinic on 2026-12-06 at 10:00 AM.",
        ],
    },
    {
        "id": "p4-09-low-quality-scan",
        "kind": "low_quality_png",
        "title": "9. Low-Quality Blurry Scanned Document (Expect Rejection)",
        "lines": [
            "Patient Name: Unreadable Blur",
            "Tab. Amoxicillin ??? mg - BD",
        ],
    },
    {
        "id": "p4-10-multi-appointments",
        "kind": "text",
        "title": "10. Multiple Follow-Up Appointments Summary",
        "raw_text": """SYNTHETIC TEST RECORD - NOT A REAL PATIENT
Hospital: Multispecialty Care Centre (Simulated)
Patient Name: Krishnan Iyer
Age / Gender: 65 Years / Male
Discharge Date: 2026-12-01
Primary Diagnosis: Post-Stroke Secondary Prevention with Type 2 Diabetes
Procedures Performed: Brain MRI, Carotid Doppler, Swallow Assessment
Allergies: Penicillin

Discharge Medications:
1. Tab. Aspirin 75 mg - 1 tab OD PC (Once daily after lunch) for 90 days.
2. Tab. Clopidogrel 75 mg - 1 tab OD PC (Once daily after lunch) for 21 days.
3. Tab. Atorvastatin 40 mg - 1 tab OD HS (Once daily at bedtime) for 90 days.
4. Tab. Metformin 500 mg - 1 tab BD PC (Twice daily after food) for 90 days.

Dietary Instructions:
- Soft, easy-to-swallow low-salt and low-sugar diet as cleared by speech therapist.

Activity Restrictions:
- Supervised walking only with caregiver nearby to prevent falls.

Warning Signs:
- [RED - IMMEDIATE] Sudden facial droop, arm weakness, slurred speech, or vision loss: Call emergency immediately.
- [ORANGE - PROMPT] Coughing or choking while swallowing liquids: Contact speech therapy / neurology clinic promptly.

Follow-up Appointment:
- Neurology OPD with Dr. R. Menon on 2026-12-08 at 10:00 AM, Neuro Wing. Purpose: Stroke recovery review.
- Physiotherapy & Swallow Clinic on 2026-12-12 at 02:30 PM, Rehab Block. Purpose: Gait and swallow reassessment.
- Diabetes & Lipid Clinic on 2026-12-22 at 09:30 AM, Room 105. Purpose: Fasting sugar and lipid panel.
""",
    },
]

