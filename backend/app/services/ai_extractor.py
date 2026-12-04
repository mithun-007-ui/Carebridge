import json
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx
from app.core.config import get_settings
from app.services.gemini_client import GeminiServiceError, gemini_generate_json

settings = get_settings()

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
    f = freq_text.lower()
    if any(k in f for k in ["sos", "prn", "when needed", "if needed", "if chest pain", "if constipated"]):
        return ["as_needed"], "Only when needed (no fixed daily slot)"
    if any(k in f for k in ["qid", "four times"]):
        return ["morning", "afternoon", "evening", "night"], "4 times a day"
    if any(k in f for k in ["tds", "tid", "three times"]):
        return ["morning", "afternoon", "night"], "3 times a day"
    if any(k in f for k in ["bd", "bid", "twice"]):
        return ["morning", "night"], "Twice a day (Morning & Night)"
    if any(k in f for k in ["hs", "bedtime", "at night"]):
        return ["night"], "Once a day at bedtime"
    if "morning" in f or "before breakfast" in f:
        return ["morning"], "Once a day in the morning"
    if "after lunch" in f or "afternoon" in f:
        return ["afternoon"], "Once a day in the afternoon"
    if any(k in f for k in ["od", "once daily", "once a day"]):
        return ["morning"], "Once a day"
    return [], "Needs confirmation from healthcare professional."


def _extract_clock_times(line: str, slots: List[str]) -> Tuple[Dict[str, str], str]:
    match = re.search(r"\b(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm))\b", line)
    if match and slots:
        target_slot = slots[0] if slots[0] != "as_needed" else "night"
        return {target_slot: match.group(1).upper()}, "discharge_summary"
    return {}, "not_specified"


def _extract_duration_days(duration_text: str) -> Optional[int]:
    d = duration_text.lower()
    m_days = re.search(r"(\d+)\s*days?", d)
    if m_days:
        return int(m_days.group(1))
    m_weeks = re.search(r"(\d+)\s*weeks?", d)
    if m_weeks:
        return int(m_weeks.group(1)) * 7
    m_months = re.search(r"(\d+)\s*months?", d)
    if m_months:
        return int(m_months.group(1)) * 30
    return None


def _simplify_food_instruction(line: str) -> str:
    l = line.lower()
    if "before breakfast" in l:
        return "Take before breakfast (15 minutes before eating if written)."
    if re.search(r"\bac\b", l) or "before food" in l or "before meal" in l:
        return "Take before food."
    if re.search(r"\bpc\b", l) or "after food" in l or "after lunch" in l or "after meal" in l:
        if "after lunch" in l:
            return "Take after lunch."
        return "Take after food."
    return "Food timing not specified — confirm with your doctor or pharmacist if needed."


def _parse_medication_line(line: str) -> Dict[str, Any]:
    clean = re.sub(r"^\d+[\.\)]\s*", "", line.strip()).lstrip("-•* ").strip()
    parts = [p.strip() for p in re.split(r"\s+-\s+", clean, maxsplit=1)]
    name_and_dose = parts[0] if parts else clean
    rest = parts[1] if len(parts) > 1 else clean

    # Extract dosage (e.g., 500 mg, 10 units, 15 ml, 1500 mcg, 0.5 mg)
    dose_match = re.search(r"(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu|%))", name_and_dose, re.IGNORECASE)
    if not dose_match:
        dose_match = re.search(r"(\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu|%))", clean, re.IGNORECASE)

    dosage = dose_match.group(1) if dose_match else "Needs confirmation from healthcare professional."
    med_name = name_and_dose
    if dose_match and dose_match.group(1) in name_and_dose:
        # Keep full brand/generic name cleanly
        med_name = name_and_dose

    ambiguity_reasons: List[str] = []
    # Detect ambiguous medical abbreviations (e.g., q.d., qod, as directed, ut dict, ambiguous 'u', 'BD/TDS', '?')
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
        has_max_or_interval = bool(
            re.search(
                r"(max(?:imum)?\s*\d+|not\s+more\s+than\s*\d+|up\s+to\s*\d+|every\s+\d+\s*(?:hrs?|hours?)|q\d+h)",
                clean,
                re.IGNORECASE,
            )
        )
        if not has_max_or_interval:
            ambiguity_reasons.append(
                "Maximum daily dose and repeat interval require healthcare professional confirmation."
            )

    # Extract duration (and detect conflicting durations in the same line)
    all_durations = [d.strip().lower() for d in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", rest, re.IGNORECASE)]
    dur_match = re.search(
        r"(?:for\s+)?(\d+\s*(?:days?|weeks?|months?)|long-term[^;\)]*|ongoing[^;\)]*)",
        rest,
        re.IGNORECASE,
    )
    if len(set(all_durations)) > 1:
        duration = "Needs confirmation from healthcare professional."
        ambiguity_reasons.append(f"Conflicting durations ({', '.join(all_durations)}) found in discharge summary.")
    elif "not specified" in clean.lower() or "unclear" in clean.lower():
        duration = "Needs confirmation from healthcare professional."
        ambiguity_reasons.append("Treatment duration or repeat limit is not clearly specified in the discharge summary.")
    elif dur_match:
        duration = dur_match.group(1).strip().rstrip(".")
    else:
        duration = "Needs confirmation from healthcare professional."
        ambiguity_reasons.append("Duration of medicine is missing in the discharge summary.")

    if dosage == "Needs confirmation from healthcare professional.":
        ambiguity_reasons.append("Medicine dosage is missing or unclear.")

    # Extract frequency phrase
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
        frequency = "Needs confirmation from healthcare professional."
        ambiguity_reasons.append("How often to take this medicine is unclear.")

    slots, slot_human = _infer_slots_from_frequency(f"{rest} {frequency}")
    if not slots:
        ambiguity_reasons.append("Exact daily schedule slot could not be confirmed from the discharge summary.")

    specific_clock_times, clock_source = _extract_clock_times(clean, slots)
    food_instruction = _simplify_food_instruction(clean)

    # Plain Class-8 English explanation
    form_word = "medicine"
    if clean.lower().startswith("tab"):
        form_word = "tablet"
    elif clean.lower().startswith("cap"):
        form_word = "capsule"
    elif clean.lower().startswith("inj"):
        form_word = "injection"
    elif clean.lower().startswith("syp"):
        form_word = "syrup"

    if ambiguity_reasons:
        simple_expl = (
            f"Take {med_name} as written ({slot_human}). {food_instruction} "
            f"Important: {' '.join(ambiguity_reasons)} Needs confirmation from healthcare professional."
        )
    else:
        simple_expl = (
            f"Take {med_name} ({dosage}) {slot_human.lower()} for {duration}. {food_instruction}"
        )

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
        "simple_explanation": simple_expl,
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
    """
    Detect cross-document duration conflicts (e.g. 5 days in medicine table vs 7 days in note),
    missing SOS max daily dose/repeat intervals, and sync LLM ambiguities onto medications.
    Never resolves conflicts automatically.
    """
    ambigs = [dict(a) for a in (unresolved_ambiguities or [])]
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

    for m in medications:
        token = _core_drug_token_extractor(m.get("name", ""))
        reasons: List[str] = []
        if m.get("confirmation_reason"):
            reasons.append(m["confirmation_reason"])

        # 1. Cross-document duration conflict scan across ALL lines mentioning this drug
        if token and len(token) >= 3:
            matching_lines = [ln for ln in lines if token in ln.lower()]
            found_durations: List[str] = []
            for ln in matching_lines:
                for d in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", ln, re.IGNORECASE):
                    norm_d = re.sub(r"\s+", " ", d.strip().lower())
                    if norm_d not in found_durations:
                        found_durations.append(norm_d)

            if len(found_durations) > 1:
                conflict_msg = (
                    f"Duration requires healthcare professional confirmation. "
                    f"The original document contains conflicting instructions: {' and '.join(found_durations)}. "
                    f"Do not assume either duration is correct."
                )
                m["duration"] = "Needs confirmation from healthcare professional."
                m["duration_days"] = None
                m["needs_confirmation"] = True
                if conflict_msg not in " ".join(reasons):
                    reasons.append(conflict_msg)
                if not any(token in (a.get("item_name", "").lower()) and "conflict" in (a.get("issue", "").lower()) for a in ambigs):
                    ambigs.append(
                        {
                            "field": "medication",
                            "item_name": m["name"],
                            "issue": conflict_msg,
                            "recommendation": "Needs confirmation from healthcare professional.",
                        }
                    )

        # 2. SOS / PRN missing max daily dose or repeat interval check
        freq_and_orig = f"{m.get('frequency', '')} {m.get('original_line', '')}".lower()
        if re.search(r"\b(?:sos|prn)\b|when needed|as needed", freq_and_orig):
            matching_text = " ".join(
                [m.get("original_line", "")]
                + ([ln for ln in lines if token and len(token) >= 3 and token in ln.lower()])
            )
            has_max_or_interval = bool(
                re.search(
                    r"(max(?:imum)?\s*\d+|not\s+more\s+than\s*\d+|up\s+to\s*\d+|every\s+\d+\s*(?:hrs?|hours?)|q\d+h)",
                    matching_text,
                    re.IGNORECASE,
                )
            )
            if not has_max_or_interval:
                sos_msg = "Maximum daily dose and repeat interval require healthcare professional confirmation."
                m["needs_confirmation"] = True
                if sos_msg not in " ".join(reasons):
                    reasons.append(sos_msg)
                if not any(token in (a.get("item_name", "").lower()) and ("sos" in a.get("issue", "").lower() or "maximum" in a.get("issue", "").lower()) for a in ambigs):
                    ambigs.append(
                        {
                            "field": "medication",
                            "item_name": m["name"],
                            "issue": f"SOS/as-needed medicine lacks maximum daily dose or repeat interval. {sos_msg}",
                            "recommendation": "Needs confirmation from healthcare professional.",
                        }
                    )

        # 3. Propagate any LLM-flagged ambiguity for this medication
        for a in ambigs:
            if token and len(token) >= 3 and token in (a.get("item_name", "").lower()):
                issue_txt = a.get("issue", "")
                m["needs_confirmation"] = True
                if issue_txt and issue_txt not in " ".join(reasons):
                    reasons.append(issue_txt)
                if "conflict" in issue_txt.lower() or "duration" in issue_txt.lower():
                    if "Needs confirmation" not in str(m.get("duration", "")):
                        m["duration"] = "Needs confirmation from healthcare professional."
                        m["duration_days"] = None

        if reasons:
            m["confirmation_reason"] = " ".join(reasons)
            m["needs_confirmation"] = True

    return medications, ambigs


def deterministic_extract(raw_text: str) -> Dict[str, Any]:
    """
    Source-grounded deterministic medical parser.
    Works 100% offline without external LLM keys while obeying all safety rules.
    """
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]

    def find_field(prefixes: List[str]) -> Optional[str]:
        for ln in lines:
            for p in prefixes:
                if ln.lower().startswith(p.lower()):
                    return ln.split(":", 1)[1].strip() if ":" in ln else ln
        return None

    patient_name = find_field(["Patient Name:", "Name:"]) or "Patient (Name not specified in document)"
    age_gender = find_field(["Age / Gender:", "Age/Gender:", "Age:"]) or ""
    age = None
    gender = None
    if age_gender:
        age_m = re.search(r"(\d{1,3})", age_gender)
        if age_m:
            age = int(age_m.group(1))
        if "female" in age_gender.lower():
            gender = "Female"
        elif "male" in age_gender.lower():
            gender = "Male"

    discharge_date = find_field(["Discharge Date:", "Date of Discharge:"]) or "Not specified"
    hospital_name = find_field(["Hospital:", "Hospital Name:"])
    hospital_contact = find_field(["Hospital Contact:", "Contact:", "Helpline:"])
    diagnosis = find_field(["Primary Diagnosis:", "Diagnosis:"]) or "Needs confirmation from healthcare professional."
    procedures_raw = find_field(["Procedures Performed:", "Procedures:", "Surgery:"])
    procedures = [p.strip() for p in procedures_raw.split(",")] if procedures_raw else []
    allergies_raw = find_field(["Allergies:", "Drug Allergies:"])
    allergies = [allergies_raw] if allergies_raw else []

    # Section scanner
    section = None
    med_lines: List[str] = []
    diet_lines: List[str] = []
    activity_lines: List[str] = []
    warning_lines: List[str] = []
    followup_lines: List[str] = []

    for ln in lines:
        low = ln.lower()
        if any(h in low for h in ["discharge medications", "medications:", "prescribed medicines", "rx:"]):
            section = "meds"
            continue
        elif any(h in low for h in ["dietary instructions", "diet:", "food instructions"]):
            section = "diet"
            continue
        elif any(h in low for h in ["activity restrictions", "activity:", "lifestyle instructions"]):
            section = "activity"
            continue
        elif any(h in low for h in ["warning signs", "red flags", "emergency instructions"]):
            section = "warnings"
            continue
        elif any(h in low for h in ["follow-up appointment", "follow up:", "next visit"]):
            section = "followup"
            continue
        elif any(
            low.startswith(p)
            for p in ["additional note", "note:", "notes:", "clinical note", "discharge advice", "special instruction"]
        ):
            section = "notes"
            continue

        if section == "meds":
            med_lines.append(ln)
        elif section == "diet":
            diet_lines.append(ln.lstrip("-•* ").strip())
        elif section == "activity":
            activity_lines.append(ln.lstrip("-•* ").strip())
        elif section == "warnings":
            warning_lines.append(ln.lstrip("-•* ").strip())
        elif section == "followup":
            followup_lines.append(ln.lstrip("-•* ").strip())

    # Fallback medication detection if headers weren't explicit
    if not med_lines:
        for ln in lines:
            if re.search(r"\b(Tab\.|Cap\.|Inj\.|Syp\.|mg|mcg|ml|units?)\b", ln, re.IGNORECASE) and any(
                c in ln.upper() for c in ["OD", "BD", "TDS", "QID", "HS", "SOS", "DAILY", "TWICE"]
            ):
                med_lines.append(ln)

    medications = [_parse_medication_line(ln) for ln in med_lines]

    ambiguities: List[Dict[str, str]] = []
    medications, ambiguities = _apply_cross_document_safety_checks(medications, ambiguities, raw_text)
    for m in medications:
        if m["needs_confirmation"] and not any(
            m["name"] == a.get("item_name") for a in ambiguities
        ):
            ambiguities.append(
                {
                    "field": "medication",
                    "item_name": m["name"],
                    "issue": m["confirmation_reason"] or "Incomplete medicine instruction.",
                    "recommendation": "Needs confirmation from healthcare professional.",
                }
            )

    if diagnosis == "Needs confirmation from healthcare professional.":
        ambiguities.append(
            {
                "field": "diagnosis",
                "item_name": "Primary Diagnosis",
                "issue": "Diagnosis was not clearly identified in the uploaded document.",
                "recommendation": "Needs confirmation from healthcare professional.",
            }
        )

    warning_signs: List[Dict[str, str]] = []
    for w in warning_lines:
        severity = "BLUE"
        action = "Follow this instruction and share updates at your next clinic visit."
        clean_w = w
        if w.upper().startswith("[RED"):
            severity = "RED"
            action = "Seek immediate emergency medical care."
            clean_w = re.sub(r"^\[RED[^\]]*\]\s*", "", w, flags=re.IGNORECASE)
        elif w.upper().startswith("[ORANGE"):
            severity = "ORANGE"
            action = "Contact your doctor or hospital clinic promptly."
            clean_w = re.sub(r"^\[ORANGE[^\]]*\]\s*", "", w, flags=re.IGNORECASE)
        elif w.upper().startswith("[BLUE"):
            severity = "BLUE"
            action = "General follow-up care instruction."
            clean_w = re.sub(r"^\[BLUE[^\]]*\]\s*", "", w, flags=re.IGNORECASE)
        else:
            low_w = w.lower()
            if any(k in low_w for k in ["chest pain", "emergency", "immediately", "fainting", "shortness of breath", "bleeding", "101", "below 70", "above 300", "yellowing"]):
                severity = "RED"
                action = "Seek immediate emergency medical care."
            elif any(k in low_w for k in ["redness", "swelling", "pus", "fever", "bruising", "24 hours", "promptly"]):
                severity = "ORANGE"
                action = "Contact your healthcare professional promptly."

        if ":" in clean_w:
            title_part, inst_part = clean_w.split(":", 1)
            title = title_part.strip()
            simple_inst = inst_part.strip()
        else:
            title = clean_w[:80]
            simple_inst = clean_w

        warning_signs.append(
            {
                "severity": severity,
                "title": title,
                "simple_instruction": simple_inst,
                "original_line": w,
                "action_required": action,
            }
        )

    appointments: List[Dict[str, Any]] = []
    for f_line in followup_lines:
        date_m = re.search(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", f_line)
        time_m = re.search(r"(\d{1,2}:\d{2}\s*(?:AM|PM|am|pm))", f_line)
        purpose_m = re.search(r"Purpose:\s*(.+)$", f_line, re.IGNORECASE)
        dept_part = f_line.split(" on ")[0].strip() if " on " in f_line else f_line
        location = None
        if "," in f_line:
            after_time = f_line.split(",", 1)[1]
            location = after_time.split("Purpose:")[0].strip().rstrip(".")
        appt_date = date_m.group(1) if date_m else "Needs confirmation from healthcare professional."
        appointments.append(
            {
                "department_or_doctor": dept_part,
                "appointment_date": appt_date,
                "appointment_time": time_m.group(1).upper() if time_m else None,
                "location": location,
                "purpose": purpose_m.group(1).strip() if purpose_m else None,
                "original_line": f_line,
                "needs_confirmation": date_m is None,
            }
        )
        if date_m is None:
            ambiguities.append(
                {
                    "field": "appointment",
                    "item_name": dept_part,
                    "issue": "Exact follow-up appointment date is missing.",
                    "recommendation": "Needs confirmation from healthcare professional.",
                }
            )

    # Simplify diagnosis terminology for Class 8 English summary
    diag_notes = []
    low_diag = diagnosis.lower()
    for term, plain in MEDICAL_TERM_EXPLANATIONS.items():
        if term in low_diag:
            diag_notes.append(f"{term.title()}: {plain}")

    summary_lines = [
        f"You were discharged on {discharge_date} after care for {diagnosis}.",
    ]
    if diag_notes:
        summary_lines.append("In simple words: " + " ".join(diag_notes))
    summary_lines.append(
        f"Your discharge summary lists {len(medications)} medicine(s), "
        f"{len(warning_signs)} warning or follow-up sign(s), and {len(appointments)} follow-up visit(s)."
    )
    if ambiguities:
        summary_lines.append(
            f"Please note: {len(ambiguities)} item(s) need confirmation from your healthcare professional before finalizing your plan."
        )

    return {
        "patient_info": {
            "full_name": patient_name,
            "age": age,
            "gender": gender,
            "discharge_date": discharge_date,
            "hospital_name": hospital_name,
            "hospital_contact": hospital_contact,
        },
        "diagnosis": diagnosis,
        "procedures": procedures,
        "allergies": allergies,
        "medications": medications,
        "dietary_instructions": diet_lines,
        "activity_restrictions": activity_lines,
        "warning_signs": warning_signs,
        "appointments": appointments,
        "unresolved_ambiguities": ambiguities,
        "summary_simple_english": " ".join(summary_lines),
        "ai_mode": "source_grounded_deterministic",
    }


def _normalize_structured_output(parsed: Dict[str, Any], raw_text: str) -> Dict[str, Any]:
    """Ensure LLM JSON output has every required field and safe defaults without inventing missing medical facts."""
    pinfo = parsed.get("patient_info") or {}
    normalized_meds: List[Dict[str, Any]] = []
    for m in parsed.get("medications") or []:
        slots = m.get("slots") or []
        if not slots:
            slots, _ = _infer_slots_from_frequency(str(m.get("frequency", "")))
        clock_times = m.get("specific_clock_times") or {}
        clock_source = m.get("clock_time_source") or ("discharge_summary" if clock_times else "not_specified")
        duration = m.get("duration") or "Needs confirmation from healthcare professional."
        dosage = m.get("dosage") or "Needs confirmation from healthcare professional."
        frequency = m.get("frequency") or "Needs confirmation from healthcare professional."
        needs_conf = bool(
            m.get("needs_confirmation")
            or "Needs confirmation" in str(dosage)
            or "Needs confirmation" in str(frequency)
            or "Needs confirmation" in str(duration)
        )
        normalized_meds.append(
            {
                "name": m.get("name") or "Needs confirmation from healthcare professional.",
                "dosage": dosage,
                "frequency": frequency,
                "duration": duration,
                "duration_days": m.get("duration_days") or _extract_duration_days(str(duration)),
                "food_instruction": m.get("food_instruction") or "Food timing not specified — confirm with your doctor or pharmacist if needed.",
                "slots": slots or ["as_needed"],
                "specific_clock_times": clock_times if isinstance(clock_times, dict) else {},
                "clock_time_source": clock_source,
                "simple_explanation": m.get("simple_explanation") or "",
                "original_line": m.get("original_line") or "",
                "needs_confirmation": needs_conf,
                "confirmation_reason": m.get("confirmation_reason"),
            }
        )

    normalized_warnings: List[Dict[str, Any]] = []
    for w in parsed.get("warning_signs") or []:
        sev = str(w.get("severity", "BLUE")).upper()
        if sev not in {"RED", "ORANGE", "BLUE"}:
            sev = "ORANGE"
        normalized_warnings.append(
            {
                "severity": sev,
                "title": w.get("title") or "Warning Sign",
                "simple_instruction": w.get("simple_instruction") or w.get("original_line") or "",
                "original_line": w.get("original_line") or w.get("simple_instruction") or "",
                "action_required": w.get("action_required") or "Contact your healthcare professional.",
            }
        )

    normalized_appts: List[Dict[str, Any]] = []
    for a in parsed.get("appointments") or []:
        appt_date = a.get("appointment_date") or a.get("date") or "Needs confirmation from healthcare professional."
        raw_time = a.get("appointment_time") or a.get("time")
        if raw_time and "needs confirmation" in str(raw_time).lower():
            raw_time = None
        dept = (
            a.get("department_or_doctor")
            or a.get("department")
            or a.get("doctor")
            or a.get("clinic")
            or "Follow-up Clinic"
        )
        normalized_appts.append(
            {
                "department_or_doctor": dept,
                "appointment_date": appt_date,
                "appointment_time": raw_time,
                "location": a.get("location"),
                "purpose": a.get("purpose"),
                "original_line": a.get("original_line") or "",
                "needs_confirmation": bool(a.get("needs_confirmation") or "Needs confirmation" in str(appt_date)),
            }
        )

    raw_ambigs = parsed.get("unresolved_ambiguities") or []
    normalized_meds, final_ambigs = _apply_cross_document_safety_checks(normalized_meds, raw_ambigs, raw_text)

    return {
        "patient_info": {
            "full_name": pinfo.get("full_name") or "Patient (Name not specified in document)",
            "age": pinfo.get("age"),
            "gender": pinfo.get("gender"),
            "discharge_date": pinfo.get("discharge_date") or "Not specified",
            "hospital_name": pinfo.get("hospital_name"),
            "hospital_contact": pinfo.get("hospital_contact"),
        },
        "diagnosis": parsed.get("diagnosis") or "Needs confirmation from healthcare professional.",
        "procedures": parsed.get("procedures") or [],
        "allergies": parsed.get("allergies") or [],
        "medications": normalized_meds,
        "dietary_instructions": parsed.get("dietary_instructions") or [],
        "activity_restrictions": parsed.get("activity_restrictions") or [],
        "warning_signs": normalized_warnings,
        "appointments": normalized_appts,
        "unresolved_ambiguities": final_ambigs,
        "summary_simple_english": parsed.get("summary_simple_english") or deterministic_extract(raw_text)["summary_simple_english"],
        "ai_mode": parsed.get("ai_mode") or "llm_structured_json",
    }


async def extract_structured_care_data(raw_text: str) -> Dict[str, Any]:
    """
    Use Gemini or OpenAI structured JSON extraction if API key is configured and LLM_PROVIDER != 'deterministic';
    otherwise use the deterministic source-grounded medical parser.
    Always falls back cleanly if an external API is unreachable.
    """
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

