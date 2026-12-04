import json
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.core.config import get_settings
from app.services.gemini_client import gemini_generate_json

settings = get_settings()

NEEDS_CONFIRMATION_MSG = "Needs confirmation from healthcare professional."

ABBREVIATION_GLOSSARY = {
    "OD": "once a day",
    "BD": "twice a day",
    "BID": "twice a day",
    "TDS": "three times a day",
    "TID": "three times a day",
    "QID": "four times a day",
    "HS": "at bedtime",
    "AC": "before food",
    "PC": "after food",
    "SOS": "only when needed",
    "PRN": "only when needed",
    "SC": "injection under the skin",
    "SL": "place under the tongue",
    "IV": "given through a vein",
    "IM": "injection into a muscle",
    "PO": "by mouth",
    "NKDA": "no known drug allergies",
    "Tab.": "Tablet",
    "Cap.": "Capsule",
    "Inj.": "Injection",
    "Syp.": "Syrup",
}

MEDICAL_TERM_EXPLANATIONS = {
    "hyperglycemia": "High blood sugar level.",
    "hypoglycemia": "Dangerously low blood sugar level.",
    "peripheral neuropathy": "Nerve damage, often in the feet or hands, causing numbness or tingling.",
    "cholelithiasis": "Gallstones inside the gallbladder.",
    "laparoscopic cholecystectomy": "Keyhole surgery to remove the gallbladder using small cuts.",
    "acute coronary syndrome": "A sudden reduction in blood flow to the heart muscle.",
    "nstemi": "A type of heart attack caused by partial blockage of a heart artery.",
    "ptca": "A heart procedure using a tiny balloon and stent to open a blocked artery.",
    "drug-eluting stent": "A small mesh tube placed in a heart artery that slowly releases medicine to keep it open.",
    "lad": "Left Anterior Descending artery, one of the main blood vessels supplying the heart.",
    "urticaria": "Raised, itchy red skin welts (hives), often from an allergy.",
    "subcutaneous": "Given just under the skin, usually with a small short needle.",
    "sublingual": "Placed under the tongue to dissolve quickly.",
}


def _infer_slots_from_frequency(freq_text: str) -> Tuple[List[str], str]:
    normalized = freq_text.lower()
    if any(k in normalized for k in ["sos", "prn", "when needed", "if needed", "if chest pain", "if constipated"]):
        return ["as_needed"], "Only when needed (no fixed daily slot)"
    if any(k in normalized for k in ["qid", "four times"]):
        return ["morning", "afternoon", "evening", "night"], "4 times a day"
    if any(k in normalized for k in ["tds", "tid", "three times"]):
        return ["morning", "afternoon", "night"], "3 times a day"
    if any(k in normalized for k in ["bd", "bid", "twice"]):
        return ["morning", "night"], "Twice a day (Morning & Night)"
    if any(k in normalized for k in ["hs", "bedtime", "at night"]):
        return ["night"], "Once a day at bedtime"
    if "morning" in normalized or "before breakfast" in normalized:
        return ["morning"], "Once a day in the morning"
    if "after lunch" in normalized or "afternoon" in normalized:
        return ["afternoon"], "Once a day in the afternoon"
    if any(k in normalized for k in ["od", "once daily", "once a day"]):
        return ["morning"], "Once a day"
    return [], NEEDS_CONFIRMATION_MSG


def _extract_clock_times(line: str, slots: List[str]) -> Tuple[Dict[str, str], str]:
    match = re.search(r"\b(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm))\b", line)
    if match and slots:
        target_slot = slots[0] if slots[0] != "as_needed" else "night"
        return {target_slot: match.group(1).upper()}, "discharge_summary"
    return {}, "not_specified"


def _extract_duration_days(duration_text: str) -> Optional[int]:
    normalized = duration_text.lower()
    days_match = re.search(r"(\d+)\s*days?", normalized)
    if days_match:
        return int(days_match.group(1))
    weeks_match = re.search(r"(\d+)\s*weeks?", normalized)
    if weeks_match:
        return int(weeks_match.group(1)) * 7
    months_match = re.search(r"(\d+)\s*months?", normalized)
    if months_match:
        return int(months_match.group(1)) * 30
    return None


def _simplify_food_instruction(line: str) -> str:
    lower_line = line.lower()
    if "before breakfast" in lower_line:
        return "Take before breakfast (15 minutes before eating if written)."
    if re.search(r"\bac\b", lower_line) or "before food" in lower_line or "before meal" in lower_line:
        return "Take before food."
    if re.search(r"\bpc\b", lower_line) or "after food" in lower_line or "after lunch" in lower_line or "after meal" in lower_line:
        if "after lunch" in lower_line:
            return "Take after lunch."
        return "Take after food."
    return "Food timing not specified — confirm with your doctor or pharmacist if needed."


def _has_max_dose_or_interval(text: str) -> bool:
    return bool(
        re.search(
            r"(max(?:imum)?\s*\d+|not\s+more\s+than\s*\d+|up\s+to\s*\d+|every\s+\d+\s*(?:hrs?|hours?)|q\d+h)",
            text,
            re.IGNORECASE,
        )
    )


def _extract_duration_and_reasons(rest: str, clean: str, ambiguity_reasons: List[str]) -> str:
    all_durations = [d.strip().lower() for d in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", rest, re.IGNORECASE)]
    dur_match = re.search(
        r"(?:for\s+)?(\d+\s*(?:days?|weeks?|months?)|long-term[^;\)]*|ongoing[^;\)]*)",
        rest,
        re.IGNORECASE,
    )
    if len(set(all_durations)) > 1:
        ambiguity_reasons.append(f"Conflicting durations ({', '.join(all_durations)}) found in discharge summary.")
        return NEEDS_CONFIRMATION_MSG
    if "not specified" in clean.lower() or "unclear" in clean.lower():
        ambiguity_reasons.append("Treatment duration or repeat limit is not clearly specified in the discharge summary.")
        return NEEDS_CONFIRMATION_MSG
    if dur_match:
        return dur_match.group(1).strip().rstrip(".")
    ambiguity_reasons.append("Duration of medicine is missing in the discharge summary.")
    return NEEDS_CONFIRMATION_MSG


def _parse_medication_line(line: str) -> Dict[str, Any]:
    clean = re.sub(r"^\d+[\.\)]\s*", "", line.strip()).lstrip("-•* ").strip()
    parts = [p.strip() for p in re.split(r"\s+-\s+", clean, maxsplit=1)]
    med_name = parts[0] if parts else clean
    rest = parts[1] if len(parts) > 1 else clean

    dose_pattern = r"(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu|%))"
    dose_match = re.search(dose_pattern, med_name, re.IGNORECASE) or re.search(dose_pattern, clean, re.IGNORECASE)
    dosage = dose_match.group(1) if dose_match else NEEDS_CONFIRMATION_MSG

    ambiguity_reasons: List[str] = []
    if re.search(r"\b(?:q\.?d\.?|q\.?o\.?d\.?|ut\s+dict|as\s+directed)\b", clean, re.IGNORECASE) or "?" in clean:
        ambiguity_reasons.append("Ambiguous medical abbreviation or unclear dosing instruction detected.")
    if re.search(r"\b\d+\s*u\b", clean, re.IGNORECASE):
        ambiguity_reasons.append("Ambiguous 'U' unit abbreviation (could be misread) — confirm exact units with healthcare professional.")
    if re.search(r"\b(SOS|PRN)\b", clean, re.IGNORECASE):
        if not re.search(
            r"(pain|fever|constipat|chest|vomit|nausea|breath|wheez|headache|allerg|anxiet|sleep)",
            clean,
            re.IGNORECASE,
        ):
            ambiguity_reasons.append("As-needed (SOS/PRN) trigger symptom is not specified.")
        if not _has_max_dose_or_interval(clean):
            ambiguity_reasons.append(
                "Maximum daily dose and repeat interval require healthcare professional confirmation."
            )

    duration = _extract_duration_and_reasons(rest, clean, ambiguity_reasons)
    if dosage == NEEDS_CONFIRMATION_MSG:
        ambiguity_reasons.append("Medicine dosage is missing or unclear.")

    code_match = re.search(r"\b(OD|BD|BID|TDS|TID|QID|HS|SOS|PRN)\b", rest, re.IGNORECASE)
    freq_match = re.search(
        r"\(([^)]*(?:daily|day|bedtime|morning|lunch|constipated|chest pain|needed)[^)]*)\)",
        rest,
        re.IGNORECASE,
    )
    if freq_match:
        phrase = freq_match.group(1).strip()
        if code_match and code_match.group(1).upper() not in phrase.upper():
            frequency = f"{code_match.group(1).upper()} ({phrase})"
        else:
            frequency = phrase
    elif code_match:
        code = code_match.group(1).upper()
        frequency = f"{code} ({ABBREVIATION_GLOSSARY.get(code, code)})"
    else:
        frequency = NEEDS_CONFIRMATION_MSG
        ambiguity_reasons.append("How often to take this medicine is unclear.")

    slots, slot_human = _infer_slots_from_frequency(f"{rest} {frequency}")
    if not slots:
        ambiguity_reasons.append("Exact daily schedule slot could not be confirmed from the discharge summary.")

    specific_clock_times, clock_source = _extract_clock_times(clean, slots)
    food_instruction = _simplify_food_instruction(clean)

    if ambiguity_reasons:
        simple_explanation = (
            f"Take {med_name} as written ({slot_human}). {food_instruction} "
            f"Important: {' '.join(ambiguity_reasons)} {NEEDS_CONFIRMATION_MSG}"
        )
    else:
        simple_explanation = f"Take {med_name} ({dosage}) {slot_human.lower()} for {duration}. {food_instruction}"

    return {
        "name": med_name,
        "dosage": dosage,
        "frequency": frequency,
        "duration": duration,
        "duration_days": _extract_duration_days(duration),
        "food_instruction": food_instruction,
        "slots": slots,
        "specific_clock_times": specific_clock_times,
        "clock_time_source": clock_source,
        "simple_explanation": simple_explanation,
        "original_line": clean,
        "needs_confirmation": len(ambiguity_reasons) > 0,
        "confirmation_reason": " ".join(ambiguity_reasons) if ambiguity_reasons else None,
    }


def _core_drug_token_extractor(med_name: str) -> str:
    cleaned = re.sub(r"^\d+[\.\)]\s*", "", med_name.strip()).lstrip("-•* ").strip()
    cleaned = re.sub(r"^(Tab\.|Cap\.|Inj\.|Syp\.|Drop)\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split()[0].lower() if cleaned else ""


def _apply_cross_document_safety_checks(
    medications: List[Dict[str, Any]],
    unresolved_ambiguities: List[Dict[str, str]],
    raw_text: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, str]]]:
    """Scan across the full document for duration conflicts, missing SOS limits, and LLM-flagged ambiguities."""
    ambiguities = [dict(item) for item in (unresolved_ambiguities or [])]
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

    for medication in medications:
        token = _core_drug_token_extractor(medication.get("name", ""))
        reasons: List[str] = []
        if medication.get("confirmation_reason"):
            reasons.append(medication["confirmation_reason"])

        # Flag conflicting durations across separate sections (e.g., table vs. footer note)
        if token and len(token) >= 3:
            matching_lines = [line for line in lines if token in line.lower()]
            found_durations: List[str] = []
            for line in matching_lines:
                for duration_str in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", line, re.IGNORECASE):
                    normalized = re.sub(r"\s+", " ", duration_str.strip().lower())
                    if normalized not in found_durations:
                        found_durations.append(normalized)

            if len(found_durations) > 1:
                conflict_msg = (
                    "Duration requires healthcare professional confirmation. "
                    f"The original document contains conflicting instructions: {' and '.join(found_durations)}. "
                    "Do not assume either duration is correct."
                )
                medication["duration"] = NEEDS_CONFIRMATION_MSG
                medication["duration_days"] = None
                medication["needs_confirmation"] = True
                if conflict_msg not in " ".join(reasons):
                    reasons.append(conflict_msg)
                already_flagged = any(
                    token in a.get("item_name", "").lower() and "conflict" in a.get("issue", "").lower()
                    for a in ambiguities
                )
                if not already_flagged:
                    ambiguities.append(
                        {
                            "field": "medication",
                            "item_name": medication["name"],
                            "issue": conflict_msg,
                            "recommendation": NEEDS_CONFIRMATION_MSG,
                        }
                    )

        # Verify SOS/PRN instructions state a max daily dose or repeat interval
        freq_and_orig = f"{medication.get('frequency', '')} {medication.get('original_line', '')}".lower()
        if re.search(r"\b(?:sos|prn)\b|when needed|as needed", freq_and_orig):
            matching_text = " ".join(
                [medication.get("original_line", "")]
                + ([line for line in lines if token and len(token) >= 3 and token in line.lower()])
            )
            if not _has_max_dose_or_interval(matching_text):
                sos_msg = "Maximum daily dose and repeat interval require healthcare professional confirmation."
                medication["needs_confirmation"] = True
                if sos_msg not in " ".join(reasons):
                    reasons.append(sos_msg)
                already_flagged = any(
                    token in a.get("item_name", "").lower()
                    and ("sos" in a.get("issue", "").lower() or "maximum" in a.get("issue", "").lower())
                    for a in ambiguities
                )
                if not already_flagged:
                    ambiguities.append(
                        {
                            "field": "medication",
                            "item_name": medication["name"],
                            "issue": f"SOS/as-needed medicine lacks maximum daily dose or repeat interval. {sos_msg}",
                            "recommendation": NEEDS_CONFIRMATION_MSG,
                        }
                    )

        for ambiguity in ambiguities:
            if token and len(token) >= 3 and token in ambiguity.get("item_name", "").lower():
                issue_text = ambiguity.get("issue", "")
                medication["needs_confirmation"] = True
                if issue_text and issue_text not in " ".join(reasons):
                    reasons.append(issue_text)
                if "conflict" in issue_text.lower() or "duration" in issue_text.lower():
                    if "Needs confirmation" not in str(medication.get("duration", "")):
                        medication["duration"] = NEEDS_CONFIRMATION_MSG
                        medication["duration_days"] = None

        if reasons:
            medication["confirmation_reason"] = " ".join(reasons)
            medication["needs_confirmation"] = True

    return medications, ambiguities


def _parse_patient_metadata(lines: List[str]) -> Dict[str, Any]:
    def find_field(prefixes: List[str]) -> Optional[str]:
        for line in lines:
            for prefix in prefixes:
                if line.lower().startswith(prefix.lower()):
                    return line.split(":", 1)[1].strip() if ":" in line else line
        return None

    patient_name = find_field(["Patient Name:", "Name:"]) or "Patient (Name not specified in document)"
    age_gender = find_field(["Age / Gender:", "Age/Gender:", "Age:"]) or ""
    age = None
    gender = None
    if age_gender:
        age_match = re.search(r"(\d{1,3})", age_gender)
        if age_match:
            age = int(age_match.group(1))
        if "female" in age_gender.lower():
            gender = "Female"
        elif "male" in age_gender.lower():
            gender = "Male"

    procedures_raw = find_field(["Procedures Performed:", "Procedures:", "Surgery:"])
    allergies_raw = find_field(["Allergies:", "Drug Allergies:"])

    return {
        "patient_info": {
            "full_name": patient_name,
            "age": age,
            "gender": gender,
            "discharge_date": find_field(["Discharge Date:", "Date of Discharge:"]) or "Not specified",
            "hospital_name": find_field(["Hospital:", "Hospital Name:"]),
            "hospital_contact": find_field(["Hospital Contact:", "Contact:", "Helpline:"]),
        },
        "diagnosis": find_field(["Primary Diagnosis:", "Diagnosis:"]) or NEEDS_CONFIRMATION_MSG,
        "procedures": [p.strip() for p in procedures_raw.split(",")] if procedures_raw else [],
        "allergies": [allergies_raw] if allergies_raw else [],
    }


def _split_document_sections(lines: List[str]) -> Dict[str, List[str]]:
    sections: Dict[str, List[str]] = {
        "meds": [],
        "diet": [],
        "activity": [],
        "warnings": [],
        "followup": [],
    }
    current_section: Optional[str] = None

    for line in lines:
        low = line.lower()
        if any(h in low for h in ["discharge medications", "medications:", "prescribed medicines", "rx:"]):
            current_section = "meds"
            continue
        if any(h in low for h in ["dietary instructions", "diet:", "food instructions"]):
            current_section = "diet"
            continue
        if any(h in low for h in ["activity restrictions", "activity:", "lifestyle instructions"]):
            current_section = "activity"
            continue
        if any(h in low for h in ["warning signs", "red flags", "emergency instructions"]):
            current_section = "warnings"
            continue
        if any(h in low for h in ["follow-up appointment", "follow up:", "next visit"]):
            current_section = "followup"
            continue
        if any(
            low.startswith(prefix)
            for prefix in ["additional note", "note:", "notes:", "clinical note", "discharge advice", "special instruction"]
        ):
            current_section = "notes"
            continue

        if current_section in sections:
            value = line if current_section == "meds" else line.lstrip("-•* ").strip()
            sections[current_section].append(value)

    if not sections["meds"]:
        for line in lines:
            if re.search(r"\b(Tab\.|Cap\.|Inj\.|Syp\.|mg|mcg|ml|units?)\b", line, re.IGNORECASE) and any(
                marker in line.upper() for marker in ["OD", "BD", "TDS", "QID", "HS", "SOS", "DAILY", "TWICE"]
            ):
                sections["meds"].append(line)

    return sections


def _parse_warning_sign(line: str) -> Dict[str, str]:
    severity = "BLUE"
    action = "Follow this instruction and share updates at your next clinic visit."
    clean = line

    if line.upper().startswith("[RED"):
        severity = "RED"
        action = "Seek immediate emergency medical care."
        clean = re.sub(r"^\[RED[^\]]*\]\s*", "", line, flags=re.IGNORECASE)
    elif line.upper().startswith("[ORANGE"):
        severity = "ORANGE"
        action = "Contact your doctor or hospital clinic promptly."
        clean = re.sub(r"^\[ORANGE[^\]]*\]\s*", "", line, flags=re.IGNORECASE)
    elif line.upper().startswith("[BLUE"):
        severity = "BLUE"
        action = "General follow-up care instruction."
        clean = re.sub(r"^\[BLUE[^\]]*\]\s*", "", line, flags=re.IGNORECASE)
    else:
        low = line.lower()
        if any(k in low for k in ["chest pain", "emergency", "immediately", "fainting", "shortness of breath", "bleeding", "101", "below 70", "above 300", "yellowing"]):
            severity = "RED"
            action = "Seek immediate emergency medical care."
        elif any(k in low for k in ["redness", "swelling", "pus", "fever", "bruising", "24 hours", "promptly"]):
            severity = "ORANGE"
            action = "Contact your healthcare professional promptly."

    if ":" in clean:
        title_part, inst_part = clean.split(":", 1)
        title = title_part.strip()
        simple_instruction = inst_part.strip()
    else:
        title = clean[:80]
        simple_instruction = clean

    return {
        "severity": severity,
        "title": title,
        "simple_instruction": simple_instruction,
        "original_line": line,
        "action_required": action,
    }


def _parse_appointment_line(line: str) -> Tuple[Dict[str, Any], Optional[Dict[str, str]]]:
    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", line)
    time_match = re.search(r"(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm))", line)
    purpose_match = re.search(r"Purpose:\s*(.+)$", line, re.IGNORECASE)
    department = line.split(" on ")[0].strip() if " on " in line else line

    location = None
    if "," in line:
        after_time = line.split(",", 1)[1]
        location = after_time.split("Purpose:")[0].strip().rstrip(".")

    appointment_date = date_match.group(1) if date_match else NEEDS_CONFIRMATION_MSG
    appointment = {
        "department_or_doctor": department,
        "appointment_date": appointment_date,
        "appointment_time": time_match.group(1).upper() if time_match else None,
        "location": location,
        "purpose": purpose_match.group(1).strip() if purpose_match else None,
        "original_line": line,
        "needs_confirmation": date_match is None,
    }
    ambiguity = (
        {
            "field": "appointment",
            "item_name": department,
            "issue": "Exact follow-up appointment date is missing.",
            "recommendation": NEEDS_CONFIRMATION_MSG,
        }
        if date_match is None
        else None
    )
    return appointment, ambiguity


def _build_simple_summary(
    discharge_date: str,
    diagnosis: str,
    medications_count: int,
    warnings_count: int,
    appointments_count: int,
    ambiguities_count: int,
) -> str:
    diag_notes = [
        f"{term.title()}: {plain}"
        for term, plain in MEDICAL_TERM_EXPLANATIONS.items()
        if term in diagnosis.lower()
    ]
    summary_lines = [f"You were discharged on {discharge_date} after care for {diagnosis}."]
    if diag_notes:
        summary_lines.append("In simple words: " + " ".join(diag_notes))
    summary_lines.append(
        f"Your discharge summary lists {medications_count} medicine(s), "
        f"{warnings_count} warning or follow-up sign(s), and {appointments_count} follow-up visit(s)."
    )
    if ambiguities_count:
        summary_lines.append(
            f"Please note: {ambiguities_count} item(s) need confirmation from your healthcare professional before finalizing your plan."
        )
    return " ".join(summary_lines)


def deterministic_extract(raw_text: str) -> Dict[str, Any]:
    """Offline source-grounded parser used when no external LLM is configured or available."""
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    metadata = _parse_patient_metadata(lines)
    sections = _split_document_sections(lines)

    medications = [_parse_medication_line(line) for line in sections["meds"]]
    medications, ambiguities = _apply_cross_document_safety_checks(medications, [], raw_text)

    for medication in medications:
        if medication["needs_confirmation"] and not any(medication["name"] == a.get("item_name") for a in ambiguities):
            ambiguities.append(
                {
                    "field": "medication",
                    "item_name": medication["name"],
                    "issue": medication["confirmation_reason"] or "Incomplete medicine instruction.",
                    "recommendation": NEEDS_CONFIRMATION_MSG,
                }
            )

    diagnosis = metadata["diagnosis"]
    if diagnosis == NEEDS_CONFIRMATION_MSG:
        ambiguities.append(
            {
                "field": "diagnosis",
                "item_name": "Primary Diagnosis",
                "issue": "Diagnosis was not clearly identified in the uploaded document.",
                "recommendation": NEEDS_CONFIRMATION_MSG,
            }
        )

    warning_signs = [_parse_warning_sign(line) for line in sections["warnings"]]

    appointments: List[Dict[str, Any]] = []
    for line in sections["followup"]:
        appointment, ambiguity = _parse_appointment_line(line)
        appointments.append(appointment)
        if ambiguity:
            ambiguities.append(ambiguity)

    summary = _build_simple_summary(
        discharge_date=metadata["patient_info"]["discharge_date"],
        diagnosis=diagnosis,
        medications_count=len(medications),
        warnings_count=len(warning_signs),
        appointments_count=len(appointments),
        ambiguities_count=len(ambiguities),
    )

    return {
        "patient_info": metadata["patient_info"],
        "diagnosis": diagnosis,
        "procedures": metadata["procedures"],
        "allergies": metadata["allergies"],
        "medications": medications,
        "dietary_instructions": sections["diet"],
        "activity_restrictions": sections["activity"],
        "warning_signs": warning_signs,
        "appointments": appointments,
        "unresolved_ambiguities": ambiguities,
        "summary_simple_english": summary,
        "ai_mode": "source_grounded_deterministic",
    }


def _normalize_structured_output(parsed: Dict[str, Any], raw_text: str) -> Dict[str, Any]:
    """Ensure LLM JSON output includes all required fields without inventing missing medical facts."""
    patient_info = parsed.get("patient_info") or {}
    normalized_meds: List[Dict[str, Any]] = []
    for med in parsed.get("medications") or []:
        slots = med.get("slots") or []
        if not slots:
            slots, _ = _infer_slots_from_frequency(str(med.get("frequency", "")))
        clock_times = med.get("specific_clock_times") or {}
        clock_source = med.get("clock_time_source") or ("discharge_summary" if clock_times else "not_specified")
        duration = med.get("duration") or NEEDS_CONFIRMATION_MSG
        dosage = med.get("dosage") or NEEDS_CONFIRMATION_MSG
        frequency = med.get("frequency") or NEEDS_CONFIRMATION_MSG
        needs_conf = bool(
            med.get("needs_confirmation")
            or "Needs confirmation" in str(dosage)
            or "Needs confirmation" in str(frequency)
            or "Needs confirmation" in str(duration)
        )
        normalized_meds.append(
            {
                "name": med.get("name") or NEEDS_CONFIRMATION_MSG,
                "dosage": dosage,
                "frequency": frequency,
                "duration": duration,
                "duration_days": med.get("duration_days") or _extract_duration_days(str(duration)),
                "food_instruction": med.get("food_instruction") or "Food timing not specified — confirm with your doctor or pharmacist if needed.",
                "slots": slots or ["as_needed"],
                "specific_clock_times": clock_times if isinstance(clock_times, dict) else {},
                "clock_time_source": clock_source,
                "simple_explanation": med.get("simple_explanation") or "",
                "original_line": med.get("original_line") or "",
                "needs_confirmation": needs_conf,
                "confirmation_reason": med.get("confirmation_reason"),
            }
        )

    normalized_warnings: List[Dict[str, Any]] = []
    for warning in parsed.get("warning_signs") or []:
        severity = str(warning.get("severity", "BLUE")).upper()
        if severity not in {"RED", "ORANGE", "BLUE"}:
            severity = "ORANGE"
        normalized_warnings.append(
            {
                "severity": severity,
                "title": warning.get("title") or "Warning Sign",
                "simple_instruction": warning.get("simple_instruction") or warning.get("original_line") or "",
                "original_line": warning.get("original_line") or warning.get("simple_instruction") or "",
                "action_required": warning.get("action_required") or "Contact your healthcare professional.",
            }
        )

    normalized_appointments: List[Dict[str, Any]] = []
    for appt in parsed.get("appointments") or []:
        appt_date = appt.get("appointment_date") or appt.get("date") or NEEDS_CONFIRMATION_MSG
        raw_time = appt.get("appointment_time") or appt.get("time")
        if raw_time and "needs confirmation" in str(raw_time).lower():
            raw_time = None
        department = (
            appt.get("department_or_doctor")
            or appt.get("department")
            or appt.get("doctor")
            or appt.get("clinic")
            or "Follow-up Clinic"
        )
        normalized_appointments.append(
            {
                "department_or_doctor": department,
                "appointment_date": appt_date,
                "appointment_time": raw_time,
                "location": appt.get("location"),
                "purpose": appt.get("purpose"),
                "original_line": appt.get("original_line") or "",
                "needs_confirmation": bool(appt.get("needs_confirmation") or "Needs confirmation" in str(appt_date)),
            }
        )

    raw_ambiguities = parsed.get("unresolved_ambiguities") or []
    normalized_meds, final_ambiguities = _apply_cross_document_safety_checks(normalized_meds, raw_ambiguities, raw_text)

    return {
        "patient_info": {
            "full_name": patient_info.get("full_name") or "Patient (Name not specified in document)",
            "age": patient_info.get("age"),
            "gender": patient_info.get("gender"),
            "discharge_date": patient_info.get("discharge_date") or "Not specified",
            "hospital_name": patient_info.get("hospital_name"),
            "hospital_contact": patient_info.get("hospital_contact"),
        },
        "diagnosis": parsed.get("diagnosis") or NEEDS_CONFIRMATION_MSG,
        "procedures": parsed.get("procedures") or [],
        "allergies": parsed.get("allergies") or [],
        "medications": normalized_meds,
        "dietary_instructions": parsed.get("dietary_instructions") or [],
        "activity_restrictions": parsed.get("activity_restrictions") or [],
        "warning_signs": normalized_warnings,
        "appointments": normalized_appointments,
        "unresolved_ambiguities": final_ambiguities,
        "summary_simple_english": parsed.get("summary_simple_english") or deterministic_extract(raw_text)["summary_simple_english"],
        "ai_mode": parsed.get("ai_mode") or "llm_structured_json",
    }


async def extract_structured_care_data(raw_text: str) -> Dict[str, Any]:
    """Extract structured care instructions via configured LLM, falling back to the deterministic parser."""
    provider = settings.LLM_PROVIDER.lower()
    if provider == "deterministic" or (not settings.GEMINI_API_KEY and not settings.OPENAI_API_KEY):
        return deterministic_extract(raw_text)

    system_prompt = (
        "You are CAREBRIDGE AI, a strict source-grounded clinical discharge summary parser. "
        "Convert the discharge summary into JSON. "
        "STRICT RULES:\n"
        "1. NEVER invent a medicine, dosage, frequency, duration, appointment, warning sign, or hospital contact.\n"
        "2. Preserve medicine names, numerical dosages, frequencies, durations, and dates verbatim.\n"
        "3. If dosage, frequency, duration, or instruction is missing, unclear, or uses an ambiguous abbreviation "
        "(e.g., q.d., qod, u, as directed, SOS without reason), set it to "
        "'Needs confirmation from healthcare professional.', set needs_confirmation=true, and add an entry to unresolved_ambiguities.\n"
        "4. Only populate specific_clock_times if an exact clock time (e.g. '9:00 PM') is in the source text; otherwise leave {} and clock_time_source='not_specified'.\n"
        "5. Write simple_explanation and summary_simple_english at a Class 8 English reading level.\n"
        "6. Classify warning_signs severity strictly as RED (immediate emergency), ORANGE (prompt doctor contact), or BLUE (general follow-up) without downgrading urgency.\n"
        "Return valid JSON matching this exact schema:\n"
        "- patient_info: {full_name, age, gender, discharge_date, hospital_name, hospital_contact}\n"
        "- diagnosis: string\n"
        "- procedures: [string]\n"
        "- allergies: [string]\n"
        "- medications: [{name, dosage, frequency, duration, duration_days, food_instruction, slots (['morning'|'afternoon'|'evening'|'night'|'as_needed']), specific_clock_times, clock_time_source, simple_explanation, original_line, needs_confirmation, confirmation_reason}]\n"
        "- dietary_instructions: [string]\n"
        "- activity_restrictions: [string]\n"
        "- warning_signs: [{severity ('RED'|'ORANGE'|'BLUE'), title, simple_instruction, original_line, action_required}]\n"
        "- appointments: [{department_or_doctor, appointment_date (YYYY-MM-DD verbatim from source), appointment_time, location, purpose, original_line, needs_confirmation}]\n"
        "- unresolved_ambiguities: [{field, item_name, issue, recommendation}]\n"
        "- summary_simple_english: string"
    )

    try:
        if settings.GEMINI_API_KEY and provider in {"auto", "gemini"}:
            parsed = await gemini_generate_json(
                parts=[{"text": f"{system_prompt}\n\nDISCHARGE SUMMARY:\n{raw_text}"}],
                temperature=0.0,
            )
            used_model = parsed.pop("_gemini_model_used", settings.GEMINI_MODEL)
            parsed["ai_mode"] = f"gemini_structured_json ({used_model})"
            return _normalize_structured_output(parsed, raw_text)

        if settings.OPENAI_API_KEY and provider in {"auto", "openai"}:
            headers = {
                "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": "gpt-4o-mini",
                "response_format": {"type": "json_object"},
                "temperature": 0.0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": raw_text},
                ],
            }
            async with httpx.AsyncClient(timeout=40.0) as client:
                resp = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                if resp.status_code == 200:
                    text = resp.json()["choices"][0]["message"]["content"]
                    parsed = json.loads(text)
                    parsed["ai_mode"] = "openai_structured_json"
                    return _normalize_structured_output(parsed, raw_text)
    except Exception:
        pass

    return deterministic_extract(raw_text)
