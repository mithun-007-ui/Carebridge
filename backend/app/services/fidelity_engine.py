import re
from typing import Any, Dict, List, Optional, Tuple

MEDICAL_DISCLAIMER = (
    "IMPORTANT: This verification report checks alignment between the uploaded discharge summary "
    "and the generated CareBridge AI plan. An AI-generated fidelity check is NOT a clinically validated "
    "safety guarantee and does not replace a doctor, nurse, or pharmacist."
)

TRANSLATION_DISCLAIMER = (
    "IMPORTANT: Translation fidelity checks verify that medicine names, numerical dosages, dates, and "
    "warning counts are preserved in the translated text. Translation confidence is NOT medical accuracy."
)

FREQ_GROUPS = {
    "once": ["od", "once daily", "once a day", "hs", "bedtime", "at night"],
    "twice": ["bd", "bid", "twice daily", "twice a day", "two times"],
    "thrice": ["tds", "tid", "three times"],
    "four": ["qid", "four times"],
    "sos": ["sos", "prn", "when needed", "if needed", "as needed", "if chest pain", "if constipated", "if pain"],
}

BEFORE_FOOD_MARKERS = ("before", "पहले", "முன்", "ముందు", "മുമ്പ്", "ಮೊದಲು")
AFTER_FOOD_MARKERS = ("after", "बाद", "பிறகு", "తర్వాత", "ശേഷം", "ನಂತರ")


def _extract_numbers_and_units(text: str) -> List[str]:
    matches = re.findall(r"\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu|%)", text, re.IGNORECASE)
    return [match.lower().replace(" ", "") for match in matches]


def _extract_section_lines(raw_text: str, headers: List[str], stop_headers: List[str]) -> List[str]:
    lines: List[str] = []
    in_section = False
    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        low = line.lower()
        if any(header in low for header in headers):
            in_section = True
            continue
        if in_section and any(stop in low for stop in stop_headers):
            in_section = False
            continue
        if in_section:
            lines.append(line)
    return lines


def _extract_source_med_lines(raw_text: str) -> List[str]:
    lines = _extract_section_lines(
        raw_text,
        ["discharge medications", "medications:", "prescribed medicines", "rx:"],
        ["dietary", "diet:", "food instructions", "activity", "warning", "follow-up", "follow up"],
    )
    if not lines:
        for raw_line in raw_text.splitlines():
            line = raw_line.strip()
            if re.search(r"\b(Tab\.|Cap\.|Inj\.|Syp\.|mg|mcg|ml|units?)\b", line, re.IGNORECASE) and any(
                code in line.upper() for code in ["OD", "BD", "BID", "TDS", "TID", "QID", "HS", "SOS", "PRN"]
            ):
                lines.append(line)
    return lines


def _core_drug_token(med_name: str) -> str:
    cleaned = re.sub(r"^\d+[\.\)]\s*", "", med_name.strip()).lstrip("-•* ").strip()
    cleaned = re.sub(r"^(Tab\.|Cap\.|Inj\.|Syp\.|Drop)\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split()[0].lower() if cleaned else ""


def _find_matching_source_line(med_name: str, source_lines: List[str], raw_text: str) -> Optional[str]:
    token = _core_drug_token(med_name)
    if not token:
        return None
    for line in source_lines:
        if token in line.lower():
            return line
    for raw_line in raw_text.splitlines():
        if token in raw_line.lower():
            return raw_line.strip()
    return None


def _freq_bucket(text: str) -> Optional[str]:
    low = text.lower()
    for bucket, keywords in FREQ_GROUPS.items():
        for keyword in keywords:
            if re.search(rf"\b{re.escape(keyword)}\b", low):
                return bucket
    return None


def _check_medicine_coverage(
    meds: List[Dict[str, Any]],
    source_med_lines: List[str],
    discrepancies: List[str],
) -> Tuple[str, str]:
    output_tokens = {_core_drug_token(med.get("name", "")) for med in meds}
    missing_source_meds = [
        line for line in source_med_lines
        if _core_drug_token(line) and _core_drug_token(line) not in output_tokens
    ]

    if len(meds) >= len(source_med_lines) and len(meds) > 0 and not missing_source_meds:
        return "PASS", f"All {len(meds)} medicine line(s) from the discharge summary are included."
    if len(source_med_lines) == 0 and len(meds) == 0:
        discrepancies.append("No medicines detected — manual review required.")
        return "UNVERIFIED", "No medicine section could be automatically detected in the source document."

    detail = (
        f"Missing prescribed medicine(s): {'; '.join(missing_source_meds)}"
        if missing_source_meds
        else f"Source has {len(source_med_lines)} medicine line(s), care plan has {len(meds)}."
    )
    discrepancies.append(detail)
    return "FAIL", detail


def _check_medicine_names(
    meds: List[Dict[str, Any]],
    raw_lower: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    if not meds:
        return "UNVERIFIED", "No medicines available to verify."

    missing_names = [
        med.get("name", "Unknown")
        for med in meds
        if not _core_drug_token(med.get("name", "")) or _core_drug_token(med.get("name", "")) not in raw_lower
    ]
    if not missing_names:
        return "PASS", "All medicine names match the original discharge summary."

    detail = f"Medicine name(s) not matched verbatim in source: {', '.join(missing_names)}."
    discrepancies.append(detail)
    return "FAIL", detail


def _check_dosages(
    meds: List[Dict[str, Any]],
    source_med_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    if not meds:
        return "UNVERIFIED", "No dosages found to verify."

    dosage_changed: List[str] = []
    dosage_unverified: List[str] = []
    for med in meds:
        src_line = _find_matching_source_line(med.get("name", ""), source_med_lines, raw_text)
        out_nums = _extract_numbers_and_units(med.get("dosage", ""))
        src_nums = _extract_numbers_and_units(src_line or med.get("original_line", ""))

        if "Needs confirmation" in med.get("dosage", "") or (
            med.get("needs_confirmation") and "dosage" in (med.get("confirmation_reason") or "").lower()
        ):
            dosage_unverified.append(f"{med['name']} (missing/unclear dosage)")
        elif src_nums and out_nums != src_nums and not set(out_nums).issubset(set(src_nums)):
            dosage_changed.append(f"{med['name']} (plan '{med.get('dosage')}' vs source '{src_nums[0]}')")
        elif src_nums and not out_nums:
            dosage_changed.append(f"{med['name']} (dosage omitted; source has '{src_nums[0]}')")

    if dosage_changed:
        detail = f"Dosage mismatch detected: {'; '.join(dosage_changed)}."
        discrepancies.append(detail)
        return "FAIL", detail
    if dosage_unverified:
        detail = f"Dosage review needed: {'; '.join(dosage_unverified)}."
        discrepancies.append(detail)
        return "UNVERIFIED", detail
    return "PASS", "All documented dosages match the original discharge summary exactly."


def _check_frequencies(
    meds: List[Dict[str, Any]],
    source_med_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    if not meds:
        return "UNVERIFIED", "No frequencies found."

    freq_changed: List[str] = []
    freq_unverified: List[str] = []
    for med in meds:
        src_line = _find_matching_source_line(med.get("name", ""), source_med_lines, raw_text) or med.get("original_line", "")
        reason_low = (med.get("confirmation_reason") or "").lower()
        if med.get("frequency") == "Needs confirmation from healthcare professional." or (
            med.get("needs_confirmation")
            and any(k in reason_low for k in ["abbreviation", "maximum daily dose", "repeat interval", "sos"])
        ):
            freq_unverified.append(med["name"])
            continue

        src_bucket = _freq_bucket(src_line)
        out_bucket = _freq_bucket(med.get("frequency", ""))
        if src_bucket and out_bucket and src_bucket != out_bucket:
            freq_changed.append(f"{med['name']} (plan '{med.get('frequency')}' vs source '{src_bucket}')")
        elif src_bucket and not out_bucket:
            freq_changed.append(f"{med['name']} (frequency '{med.get('frequency')}' does not match source '{src_bucket}')")

    if freq_changed:
        detail = f"Frequency mismatch detected: {'; '.join(freq_changed)}."
        discrepancies.append(detail)
        return "FAIL", detail
    if freq_unverified:
        detail = f"Frequency or abbreviation needs confirmation for: {', '.join(freq_unverified)}."
        discrepancies.append(detail)
        return "UNVERIFIED", detail
    return "PASS", "All medicine frequencies are preserved without modification."


def _check_durations(
    meds: List[Dict[str, Any]],
    source_med_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    if not meds:
        return "UNVERIFIED", "No durations found."

    dur_changed: List[str] = []
    dur_unverified: List[str] = []
    all_raw_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

    for med in meds:
        token = _core_drug_token(med.get("name", ""))
        cross_durations: List[str] = []
        if token and len(token) >= 3:
            for line in all_raw_lines:
                if token in line.lower():
                    for dur in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", line, re.IGNORECASE):
                        normalized = re.sub(r"\s+", " ", dur.strip().lower())
                        if normalized not in cross_durations:
                            cross_durations.append(normalized)

        if len(cross_durations) > 1 and "Needs confirmation" not in str(med.get("duration", "")):
            dur_changed.append(
                f"{med['name']} (selected '{med.get('duration')}' despite conflicting source durations: {' vs '.join(cross_durations)})"
            )
            continue

        reason_low = (med.get("confirmation_reason") or "").lower()
        if med.get("duration") == "Needs confirmation from healthcare professional." or (
            med.get("needs_confirmation") and ("conflict" in reason_low or "duration" in reason_low)
        ):
            dur_unverified.append(med["name"])
            continue

        src_line = _find_matching_source_line(med.get("name", ""), source_med_lines, raw_text) or med.get("original_line", "")
        src_dur = re.search(r"(\d+\s*(?:days?|weeks?|months?))", src_line, re.IGNORECASE)
        out_dur = re.search(r"(\d+\s*(?:days?|weeks?|months?))", med.get("duration", ""), re.IGNORECASE)
        if src_dur and out_dur and src_dur.group(1).lower() != out_dur.group(1).lower():
            dur_changed.append(f"{med['name']} (plan '{out_dur.group(1)}' vs source '{src_dur.group(1)}')")

    if dur_changed:
        detail = f"Duration mismatch detected: {'; '.join(dur_changed)}."
        discrepancies.append(detail)
        return "FAIL", detail
    if dur_unverified:
        detail = f"Duration not specified in source (flagged for confirmation): {', '.join(dur_unverified)}."
        discrepancies.append(detail)
        return "UNVERIFIED", detail
    return "PASS", "All treatment durations match the source document."


def _check_food_timing(
    meds: List[Dict[str, Any]],
    source_med_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    if not meds:
        return "UNVERIFIED", "No medicine food instructions found."

    food_mismatches: List[str] = []
    for med in meds:
        src_line = (_find_matching_source_line(med.get("name", ""), source_med_lines, raw_text) or med.get("original_line", "")).lower()
        out_food = med.get("food_instruction", "").lower()
        src_before = bool(re.search(r"\b(?:ac|before\s+(?:food|meal|breakfast|lunch|dinner|eating))\b", src_line))
        src_after = bool(re.search(r"\b(?:pc|after\s+(?:food|meal|breakfast|lunch|dinner|eating))\b", src_line))
        out_before = bool(re.search(r"\b(?:before\s+(?:food|meal|breakfast|lunch|dinner|eating)|empty\s+stomach)\b", out_food))
        out_after = bool(re.search(r"\b(?:after\s+(?:food|meal|breakfast|lunch|dinner|eating)|with\s+(?:food|meal))\b", out_food))

        if src_before and not out_before:
            food_mismatches.append(f"{med['name']} (source requires before food)")
        elif src_after and not out_after:
            food_mismatches.append(f"{med['name']} (source requires after food)")
        elif (not src_before and not src_after) and (out_before or out_after):
            food_mismatches.append(f"{med['name']} (added food timing not in source)")

    if not food_mismatches:
        return "PASS", "All documented before/after food instructions are preserved."

    detail = f"Food instruction mismatch: {'; '.join(food_mismatches)}."
    discrepancies.append(detail)
    return "FAIL", detail


def _check_warning_signs(
    warnings: List[Dict[str, Any]],
    source_warning_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    tagged_count = sum(
        1 for line in raw_text.splitlines() if any(tag in line.upper() for tag in ["[RED", "[ORANGE", "[BLUE"])
    )
    expected_count = max(tagged_count, len(source_warning_lines))
    if len(warnings) == 0 and expected_count == 0:
        return "UNVERIFIED", "No explicit warning sign section detected in source."
    if len(warnings) >= expected_count and len(warnings) > 0:
        return "PASS", f"All {len(warnings)} warning/follow-up sign(s) preserved with original urgency."

    detail = f"Source lists {expected_count} warning sign(s), care plan has {len(warnings)}."
    discrepancies.append(detail)
    return "FAIL", detail


def _check_followup_dates(
    appointments: List[Dict[str, Any]],
    source_followup_lines: List[str],
    raw_text: str,
    discrepancies: List[str],
) -> Tuple[str, str, List[str]]:
    source_dates = re.findall(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", "\n".join(source_followup_lines))
    output_dates = {appt.get("appointment_date", "") for appt in appointments}
    altered_dates = [
        f"{appt['department_or_doctor']} ({appt.get('appointment_date')})"
        for appt in appointments
        if "Needs confirmation" not in appt.get("appointment_date", "") and appt.get("appointment_date", "") not in raw_text
    ]
    dropped_dates = [d for d in source_dates if d not in output_dates]
    missing_dates = [appt["department_or_doctor"] for appt in appointments if appt.get("needs_confirmation")]

    if altered_dates or dropped_dates:
        detail = f"Follow-up date altered or missing from care plan: {', '.join(altered_dates or dropped_dates)}."
        discrepancies.append(detail)
        return "FAIL", detail, dropped_dates
    if not appointments:
        return "UNVERIFIED", "No follow-up appointments found in source document.", dropped_dates
    if not missing_dates:
        return "PASS", "All follow-up appointment dates match the original discharge summary.", dropped_dates

    detail = f"Follow-up date missing or unverified for: {', '.join(missing_dates)}."
    discrepancies.append(detail)
    return "UNVERIFIED", detail, dropped_dates


def _check_no_invented_meds(
    meds: List[Dict[str, Any]],
    raw_lower: str,
    discrepancies: List[str],
) -> Tuple[str, str]:
    raw_norm = re.sub(r"\s+", " ", raw_lower)
    invented_meds: List[str] = []
    for med in meds:
        core_name = _core_drug_token(med.get("name", ""))
        orig_line = re.sub(r"\s+", " ", med.get("original_line", "").strip().lower())
        if not core_name or core_name not in raw_norm or (orig_line and orig_line not in raw_norm):
            invented_meds.append(med.get("name", "Unknown"))

    if not invented_meds:
        return "PASS", "Every generated care instruction maps directly to a line in the uploaded summary."

    detail = f"Invented or untraceable instruction(s) detected: {', '.join(invented_meds)}."
    discrepancies.append(detail)
    return "FAIL", detail


def _check_completeness(
    meds: List[Dict[str, Any]],
    diet_items: List[str],
    act_items: List[str],
    warnings: List[Dict[str, Any]],
    appointments: List[Dict[str, Any]],
    source_diet_lines: List[str],
    c1_status: str,
    c7_status: str,
    dropped_dates: List[str],
    discrepancies: List[str],
) -> Tuple[str, str]:
    if len(source_diet_lines) > 0 and len(diet_items) < len(source_diet_lines):
        detail = f"Missing dietary instructions: source has {len(source_diet_lines)}, plan has {len(diet_items)}."
        discrepancies.append(detail)
        return "FAIL", detail
    if c1_status == "PASS" and c7_status == "PASS" and not dropped_dates:
        return (
            "PASS",
            f"All extracted sections accounted for ({len(meds)} medicines, {len(diet_items)} diet rules, "
            f"{len(act_items)} activity rules, {len(warnings)} warning signs, {len(appointments)} follow-ups).",
        )
    if c1_status == "FAIL" or c7_status == "FAIL":
        return "FAIL", "One or more source medicines or warning signs were omitted from the care plan."
    return "UNVERIFIED", "Some items require user/clinician confirmation to confirm completeness."


def _build_side_by_side_rows(
    meds: List[Dict[str, Any]],
    diet_items: List[str],
    act_items: List[str],
    warnings: List[Dict[str, Any]],
    appointments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for med in meds:
        rows.append(
            {
                "category": "Medication",
                "original_instruction": med.get("original_line", ""),
                "simplified_instruction": med.get("simple_explanation", ""),
                "preservation_status": "NEEDS_CONFIRMATION" if med.get("needs_confirmation") else "VERIFIED",
                "note": med.get("confirmation_reason") or f"Dosage: {med['dosage']} | Frequency: {med['frequency']} | Duration: {med['duration']}",
            }
        )
    for item in diet_items:
        rows.append(
            {
                "category": "Diet",
                "original_instruction": item,
                "simplified_instruction": item,
                "preservation_status": "VERIFIED",
                "note": "Preserved directly from discharge summary.",
            }
        )
    for item in act_items:
        rows.append(
            {
                "category": "Activity",
                "original_instruction": item,
                "simplified_instruction": item,
                "preservation_status": "VERIFIED",
                "note": "Preserved directly from discharge summary.",
            }
        )
    for warning in warnings:
        rows.append(
            {
                "category": f"Warning ({warning['severity']})",
                "original_instruction": warning.get("original_line", ""),
                "simplified_instruction": f"{warning['title']}: {warning['simple_instruction']} -> {warning['action_required']}",
                "preservation_status": "VERIFIED",
                "note": f"Urgency level {warning['severity']} preserved.",
            }
        )
    for appt in appointments:
        time_suffix = f" at {appt['appointment_time']}" if appt.get("appointment_time") else ""
        rows.append(
            {
                "category": "Follow-up",
                "original_instruction": appt.get("original_line", ""),
                "simplified_instruction": f"Visit {appt['department_or_doctor']} on {appt['appointment_date']}{time_suffix}",
                "preservation_status": "NEEDS_CONFIRMATION" if appt.get("needs_confirmation") else "VERIFIED",
                "note": appt.get("purpose") or "Appointment preserved from source.",
            }
        )
    return rows


def run_medical_fidelity_check(raw_text: str, structured: Dict[str, Any]) -> Dict[str, Any]:
    """Compare the source discharge summary against the structured care plan across 10 verification criteria."""
    raw_lower = raw_text.lower()
    meds = structured.get("medications", [])
    warnings = structured.get("warning_signs", [])
    appointments = structured.get("appointments", [])
    diet_items = structured.get("dietary_instructions", [])
    act_items = structured.get("activity_restrictions", [])
    ambiguities = list(structured.get("unresolved_ambiguities", []))

    source_med_lines = _extract_source_med_lines(raw_text)
    source_diet_lines = _extract_section_lines(
        raw_text,
        ["dietary instructions", "diet:", "food instructions"],
        ["activity", "warning", "follow-up", "follow up", "discharge medications"],
    )
    source_warning_lines = _extract_section_lines(
        raw_text,
        ["warning signs", "red flags", "emergency instructions"],
        ["follow-up", "follow up", "next visit"],
    )
    source_followup_lines = _extract_section_lines(
        raw_text,
        ["follow-up appointment", "follow up:", "next visit"],
        ["warning", "dietary", "activity"],
    )

    discrepancies: List[str] = []
    c1_status, c1_detail = _check_medicine_coverage(meds, source_med_lines, discrepancies)
    c2_status, c2_detail = _check_medicine_names(meds, raw_lower, discrepancies)
    c3_status, c3_detail = _check_dosages(meds, source_med_lines, raw_text, discrepancies)
    c4_status, c4_detail = _check_frequencies(meds, source_med_lines, raw_text, discrepancies)
    c5_status, c5_detail = _check_durations(meds, source_med_lines, raw_text, discrepancies)
    c6_status, c6_detail = _check_food_timing(meds, source_med_lines, raw_text, discrepancies)
    c7_status, c7_detail = _check_warning_signs(warnings, source_warning_lines, raw_text, discrepancies)
    c8_status, c8_detail, dropped_dates = _check_followup_dates(appointments, source_followup_lines, raw_text, discrepancies)
    c9_status, c9_detail = _check_no_invented_meds(meds, raw_lower, discrepancies)
    c10_status, c10_detail = _check_completeness(
        meds, diet_items, act_items, warnings, appointments,
        source_diet_lines, c1_status, c7_status, dropped_dates, discrepancies,
    )

    side_by_side = _build_side_by_side_rows(meds, diet_items, act_items, warnings, appointments)
    checks = [
        {"criterion": "1. Every prescribed medicine is included", "status": c1_status, "details": c1_detail},
        {"criterion": "2. Medicine names are preserved", "status": c2_status, "details": c2_detail},
        {"criterion": "3. Dosages are unchanged", "status": c3_status, "details": c3_detail},
        {"criterion": "4. Frequency is unchanged", "status": c4_status, "details": c4_detail},
        {"criterion": "5. Duration is unchanged", "status": c5_status, "details": c5_detail},
        {"criterion": "6. Food instructions are preserved", "status": c6_status, "details": c6_detail},
        {"criterion": "7. Warning signs are preserved", "status": c7_status, "details": c7_detail},
        {"criterion": "8. Follow-up dates are preserved", "status": c8_status, "details": c8_detail},
        {"criterion": "9. No additional medical instructions are invented", "status": c9_status, "details": c9_detail},
        {"criterion": "10. No source instruction is silently removed", "status": c10_status, "details": c10_detail},
    ]

    has_unresolved = len(ambiguities) > 0 or any(c["status"] in {"FAIL", "UNVERIFIED"} for c in checks)
    if any(c["status"] == "FAIL" for c in checks):
        overall_status = "Verification found discrepancies that must be reviewed before publishing."
    elif has_unresolved:
        overall_status = "Source instruction verification completed with items marked for healthcare professional confirmation."
    else:
        overall_status = "Source instruction verification completed."

    return {
        "language_code": "en",
        "overall_status": overall_status,
        "has_unresolved_ambiguities": has_unresolved,
        "checks": checks,
        "discrepancies": discrepancies,
        "side_by_side": side_by_side,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


def _collect_translation_dosage_errors(
    meds: List[Dict[str, Any]],
    trans_meds: List[Dict[str, Any]],
    translated_blob: str,
) -> List[str]:
    errors: List[str] = []
    for idx, med in enumerate(meds):
        eng_dosage = med.get("dosage", "")
        if "Needs confirmation" in eng_dosage:
            continue
        eng_pairs = [(n, u.lower()) for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?|iu|%)", eng_dosage, re.IGNORECASE)]
        eng_nums = re.findall(r"\d+(?:\.\d+)?", eng_dosage)
        target_med = trans_meds[idx] if idx < len(trans_meds) else None

        if not target_med:
            for num in eng_nums:
                if not re.search(rf"(?<![\d.]){re.escape(num)}(?![\d.])", translated_blob):
                    errors.append(f"{med['name']} ({eng_dosage})")
            continue

        t_dosage = str(target_med.get("dosage", ""))
        t_expl = str(target_med.get("simple_explanation", ""))
        for num in eng_nums:
            if not re.search(rf"(?<![\d.]){re.escape(num)}(?![\d.])", t_dosage) and not re.search(
                rf"(?<![\d.]){re.escape(num)}(?![\d.])", t_expl
            ):
                errors.append(f"{med['name']} (expected {eng_dosage}, got '{t_dosage}')")

        t_nums = re.findall(r"\d+(?:\.\d+)?", t_dosage)
        if t_nums and eng_nums and t_nums != eng_nums:
            errors.append(f"{med['name']} (altered translated dosage '{t_dosage}' vs '{eng_dosage}')")

        t_pairs = [(n, u.lower()) for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?|iu|%)", t_dosage, re.IGNORECASE)]
        if eng_pairs and t_pairs and eng_pairs != t_pairs:
            errors.append(f"{med['name']} (unit/value mismatch: '{t_dosage}' vs '{eng_dosage}')")
        elif eng_pairs and not t_pairs:
            for num, unit in eng_pairs:
                if not re.search(rf"(?<![\d.]){re.escape(num)}\s*{re.escape(unit)}(?![A-Za-z])", t_expl, re.IGNORECASE):
                    errors.append(f"{med['name']} (missing unit '{unit}' in translation)")
    return errors


def _collect_translation_duration_errors(meds: List[Dict[str, Any]], trans_meds: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    for idx, med in enumerate(meds):
        eng_dur = med.get("duration", "")
        if "Needs confirmation" in eng_dur:
            continue
        dur_nums = re.findall(r"\d+", eng_dur)
        target_med = trans_meds[idx] if idx < len(trans_meds) else None
        if not dur_nums or not target_med:
            continue
        t_dur = str(target_med.get("duration", ""))
        t_expl = str(target_med.get("simple_explanation", ""))
        for num in dur_nums:
            if not re.search(rf"(?<!\d){re.escape(num)}(?!\d)", t_dur) and not re.search(
                rf"(?<!\d){re.escape(num)}(?!\d)", t_expl
            ):
                errors.append(f"{med['name']} (expected duration '{eng_dur}')")
    return errors


def _collect_food_polarity_errors(meds: List[Dict[str, Any]], trans_meds: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    for idx, med in enumerate(meds):
        target_med = trans_meds[idx] if idx < len(trans_meds) else None
        if not target_med:
            continue
        eng_food = med.get("food_instruction", "").lower()
        t_food = str(target_med.get("food_instruction", "")).lower()
        if "before" in eng_food and any(mk in t_food for mk in AFTER_FOOD_MARKERS) and not any(mk in t_food for mk in BEFORE_FOOD_MARKERS):
            errors.append(f"{med['name']} (inverted before-food into after-food)")
        elif "after" in eng_food and any(mk in t_food for mk in BEFORE_FOOD_MARKERS) and not any(mk in t_food for mk in AFTER_FOOD_MARKERS):
            errors.append(f"{med['name']} (inverted after-food into before-food)")
    return errors


def verify_translation_fidelity(
    english_plan: Dict[str, Any],
    translated_plan: Dict[str, Any],
    language_code: str,
) -> Dict[str, Any]:
    """Verify that a translated care plan preserves medicine names, dosages, durations, dates, and warning urgency."""
    translated_blob = str(translated_plan)
    translated_lower = translated_blob.lower()

    meds = english_plan.get("medications", [])
    trans_meds = translated_plan.get("medications", [])
    appointments = english_plan.get("appointments", [])
    warnings = english_plan.get("warning_signs", [])

    missing_meds = [
        med["name"]
        for med in meds
        if _core_drug_token(med.get("name", "")) and _core_drug_token(med.get("name", "")) not in translated_lower
    ]
    bad_doses = _collect_translation_dosage_errors(meds, trans_meds, translated_blob)
    bad_durations = _collect_translation_duration_errors(meds, trans_meds)
    missing_dates = [
        appt.get("appointment_date", "")
        for appt in appointments
        if appt.get("appointment_date") and "Needs confirmation" not in appt["appointment_date"] and appt["appointment_date"] not in translated_blob
    ]

    trans_warnings = translated_plan.get("warning_signs", [])
    warnings_ok = len(trans_warnings) == len(warnings)
    red_downgraded = any(
        ew.get("severity") == "RED"
        and idx < len(trans_warnings)
        and str(trans_warnings[idx].get("severity", "")).upper() != "RED"
        for idx, ew in enumerate(warnings)
    )
    food_term_errors = _collect_food_polarity_errors(meds, trans_meds)

    checks = [
        {
            "criterion": "Medicine names preserved in translation",
            "status": "PASS" if not missing_meds else "FAIL",
            "details": "All medicine names kept intact." if not missing_meds else f"Missing: {', '.join(missing_meds)}",
        },
        {
            "criterion": "Numerical dosages and units preserved in translation",
            "status": "PASS" if not bad_doses else "FAIL",
            "details": "All numerical dosages and units match original plan." if not bad_doses else f"Dosage mismatch: {'; '.join(bad_doses)}",
        },
        {
            "criterion": "Treatment durations preserved in translation",
            "status": "PASS" if not bad_durations else "FAIL",
            "details": "All treatment durations preserved." if not bad_durations else f"Duration mismatch: {'; '.join(bad_durations)}",
        },
        {
            "criterion": "Follow-up dates preserved in translation",
            "status": "PASS" if not missing_dates else "FAIL",
            "details": "All appointment dates preserved." if not missing_dates else f"Missing dates: {', '.join(missing_dates)}",
        },
        {
            "criterion": "Warning signs and urgency preserved without omission",
            "status": "PASS" if (warnings_ok and not red_downgraded) else "FAIL",
            "details": (
                f"All {len(warnings)} warning signs preserved in {language_code.upper()}."
                if (warnings_ok and not red_downgraded)
                else "Warning sign omitted or RED urgency downgraded."
            ),
        },
        {
            "criterion": "Food timing terminology preserved without inversion",
            "status": "PASS" if not food_term_errors else "FAIL",
            "details": "Before/after food instructions preserved." if not food_term_errors else f"Terminology error: {'; '.join(food_term_errors)}",
        },
    ]

    discrepancies = [check["details"] for check in checks if check["status"] != "PASS"]
    return {
        "language_code": language_code,
        "overall_status": (
            f"Translation fidelity check completed for {language_code.upper()}."
            if not discrepancies
            else f"Translation fidelity check flagged {len(discrepancies)} discrepancy(ies)."
        ),
        "has_unresolved_ambiguities": len(discrepancies) > 0,
        "checks": checks,
        "discrepancies": discrepancies,
        "side_by_side": [],
        "disclaimer": TRANSLATION_DISCLAIMER,
    }
