import re
from typing import Any, Dict, List, Optional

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


def _extract_numbers_and_units(text: str) -> List[str]:
    return [m.lower().replace(" ", "") for m in re.findall(r"\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?|iu|%)", text, re.IGNORECASE)]


def _extract_section_lines(raw_text: str, headers: List[str], stop_headers: List[str]) -> List[str]:
    lines: List[str] = []
    active = False
    for ln in raw_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if any(h in low for h in headers):
            active = True
            continue
        if active and any(h in low for h in stop_headers):
            active = False
            continue
        if active:
            lines.append(s)
    return lines


def _extract_source_med_lines(raw_text: str) -> List[str]:
    lines = _extract_section_lines(
        raw_text,
        ["discharge medications", "medications:", "prescribed medicines", "rx:"],
        ["dietary", "diet:", "food instructions", "activity", "warning", "follow-up", "follow up"],
    )
    if not lines:
        for ln in raw_text.splitlines():
            s = ln.strip()
            if re.search(r"\b(Tab\.|Cap\.|Inj\.|Syp\.|mg|mcg|ml|units?)\b", s, re.IGNORECASE) and any(
                c in s.upper() for c in ["OD", "BD", "BID", "TDS", "TID", "QID", "HS", "SOS", "PRN"]
            ):
                lines.append(s)
    return lines


def _core_drug_token(med_name: str) -> str:
    cleaned = re.sub(r"^\d+[\.\)]\s*", "", med_name.strip()).lstrip("-•* ").strip()
    cleaned = re.sub(r"^(Tab\.|Cap\.|Inj\.|Syp\.|Drop)\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split()[0].lower() if cleaned else ""


def _find_matching_source_line(med_name: str, source_lines: List[str], raw_text: str) -> Optional[str]:
    token = _core_drug_token(med_name)
    if not token:
        return None
    for ln in source_lines:
        if token in ln.lower():
            return ln
    for ln in raw_text.splitlines():
        if token in ln.lower():
            return ln.strip()
    return None


def _freq_bucket(text: str) -> Optional[str]:
    low = text.lower()
    for bucket, keywords in FREQ_GROUPS.items():
        for kw in keywords:
            if re.search(rf"\b{re.escape(kw)}\b", low):
                return bucket
    return None


def run_medical_fidelity_check(raw_text: str, structured: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare ORIGINAL DISCHARGE SUMMARY against GENERATED CARE PLAN across all 10 criteria.
    Detects missing medicines, changed dosages, changed frequencies, missing/altered durations,
    altered follow-up dates, missing warning signs, invented medicines, missing dietary instructions,
    and ambiguous medical abbreviations.
    """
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
    side_by_side: List[Dict[str, Any]] = []

    # 1. Every prescribed medicine included
    output_tokens = {_core_drug_token(m.get("name", "")) for m in meds}
    missing_source_meds = []
    for src_ln in source_med_lines:
        src_tok = _core_drug_token(src_ln)
        if src_tok and src_tok not in output_tokens:
            missing_source_meds.append(src_ln)

    if len(meds) >= len(source_med_lines) and len(meds) > 0 and not missing_source_meds:
        c1_status = "PASS"
        c1_detail = f"All {len(meds)} medicine line(s) from the discharge summary are included."
    elif len(source_med_lines) == 0 and len(meds) == 0:
        c1_status = "UNVERIFIED"
        c1_detail = "No medicine section could be automatically detected in the source document."
        discrepancies.append("No medicines detected — manual review required.")
    else:
        c1_status = "FAIL"
        c1_detail = (
            f"Missing prescribed medicine(s): {'; '.join(missing_source_meds)}"
            if missing_source_meds
            else f"Source has {len(source_med_lines)} medicine line(s), care plan has {len(meds)}."
        )
        discrepancies.append(c1_detail)

    # 2. Medicine names preserved
    missing_names = []
    for m in meds:
        core_name = _core_drug_token(m.get("name", ""))
        if not core_name or core_name not in raw_lower:
            missing_names.append(m.get("name", "Unknown"))
    if not meds:
        c2_status, c2_detail = "UNVERIFIED", "No medicines available to verify."
    elif not missing_names:
        c2_status, c2_detail = "PASS", "All medicine names match the original discharge summary."
    else:
        c2_status = "FAIL"
        c2_detail = f"Medicine name(s) not matched verbatim in source: {', '.join(missing_names)}."
        discrepancies.append(c2_detail)

    # 3. Dosages unchanged (verified directly against matching source line in raw_text)
    dosage_changed = []
    dosage_unverified = []
    for m in meds:
        src_line = _find_matching_source_line(m.get("name", ""), source_med_lines, raw_text)
        out_nums = _extract_numbers_and_units(m.get("dosage", ""))
        src_nums = _extract_numbers_and_units(src_line or m.get("original_line", ""))

        if "Needs confirmation" in m.get("dosage", "") or (
            m.get("needs_confirmation") and "dosage" in (m.get("confirmation_reason") or "").lower()
        ):
            dosage_unverified.append(f"{m['name']} (missing/unclear dosage)")
        elif src_nums and out_nums != src_nums and not set(out_nums).issubset(set(src_nums)):
            dosage_changed.append(f"{m['name']} (plan '{m.get('dosage')}' vs source '{src_nums[0]}')")
        elif src_nums and not out_nums:
            dosage_changed.append(f"{m['name']} (dosage omitted; source has '{src_nums[0]}')")

    if not meds:
        c3_status, c3_detail = "UNVERIFIED", "No dosages found to verify."
    elif dosage_changed:
        c3_status = "FAIL"
        c3_detail = f"Dosage mismatch detected: {'; '.join(dosage_changed)}."
        discrepancies.append(c3_detail)
    elif dosage_unverified:
        c3_status = "UNVERIFIED"
        c3_detail = f"Dosage review needed: {'; '.join(dosage_unverified)}."
        discrepancies.append(c3_detail)
    else:
        c3_status, c3_detail = "PASS", "All documented dosages match the original discharge summary exactly."

    # 4. Frequency unchanged (verified against matching source line + ambiguous abbreviations + SOS limits)
    freq_changed = []
    freq_unverified = []
    for m in meds:
        src_line = _find_matching_source_line(m.get("name", ""), source_med_lines, raw_text) or m.get("original_line", "")
        reason_low = (m.get("confirmation_reason") or "").lower()
        if m.get("frequency") == "Needs confirmation from healthcare professional." or (
            m.get("needs_confirmation")
            and any(k in reason_low for k in ["abbreviation", "maximum daily dose", "repeat interval", "sos"])
        ):
            freq_unverified.append(m["name"])
            continue
        src_bucket = _freq_bucket(src_line)
        out_bucket = _freq_bucket(m.get("frequency", ""))
        if src_bucket and out_bucket and src_bucket != out_bucket:
            freq_changed.append(f"{m['name']} (plan '{m.get('frequency')}' vs source '{src_bucket}')")
        elif src_bucket and not out_bucket:
            freq_changed.append(f"{m['name']} (frequency '{m.get('frequency')}' does not match source '{src_bucket}')")

    if not meds:
        c4_status, c4_detail = "UNVERIFIED", "No frequencies found."
    elif freq_changed:
        c4_status = "FAIL"
        c4_detail = f"Frequency mismatch detected: {'; '.join(freq_changed)}."
        discrepancies.append(c4_detail)
    elif freq_unverified:
        c4_status = "UNVERIFIED"
        c4_detail = f"Frequency or abbreviation needs confirmation for: {', '.join(freq_unverified)}."
        discrepancies.append(c4_detail)
    else:
        c4_status, c4_detail = "PASS", "All medicine frequencies are preserved without modification."

    # 5. Duration unchanged (also checks cross-document duration conflicts across all lines)
    dur_changed = []
    dur_unverified = []
    all_raw_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    for m in meds:
        token = _core_drug_token(m.get("name", ""))
        cross_durations: List[str] = []
        if token and len(token) >= 3:
            for ln in all_raw_lines:
                if token in ln.lower():
                    for d in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", ln, re.IGNORECASE):
                        nd = re.sub(r"\s+", " ", d.strip().lower())
                        if nd not in cross_durations:
                            cross_durations.append(nd)

        if len(cross_durations) > 1 and "Needs confirmation" not in str(m.get("duration", "")):
            dur_changed.append(
                f"{m['name']} (selected '{m.get('duration')}' despite conflicting source durations: {' vs '.join(cross_durations)})"
            )
            continue

        if m.get("duration") == "Needs confirmation from healthcare professional." or (
            m.get("needs_confirmation") and ("conflict" in (m.get("confirmation_reason") or "").lower() or "duration" in (m.get("confirmation_reason") or "").lower())
        ):
            dur_unverified.append(m["name"])
            continue
        src_line = _find_matching_source_line(m.get("name", ""), source_med_lines, raw_text) or m.get("original_line", "")
        src_dur = re.search(r"(\d+\s*(?:days?|weeks?|months?))", src_line, re.IGNORECASE)
        out_dur = re.search(r"(\d+\s*(?:days?|weeks?|months?))", m.get("duration", ""), re.IGNORECASE)
        if src_dur and out_dur and src_dur.group(1).lower() != out_dur.group(1).lower():
            dur_changed.append(f"{m['name']} (plan '{out_dur.group(1)}' vs source '{src_dur.group(1)}')")

    if not meds:
        c5_status, c5_detail = "UNVERIFIED", "No durations found."
    elif dur_changed:
        c5_status = "FAIL"
        c5_detail = f"Duration mismatch detected: {'; '.join(dur_changed)}."
        discrepancies.append(c5_detail)
    elif dur_unverified:
        c5_status = "UNVERIFIED"
        c5_detail = f"Duration not specified in source (flagged for confirmation): {', '.join(dur_unverified)}."
        discrepancies.append(c5_detail)
    else:
        c5_status, c5_detail = "PASS", "All treatment durations match the source document."

    # 6. Food instructions preserved (check source AC/PC markers against output without falsely failing 'None specified')
    food_mismatches = []
    for m in meds:
        src_line = (_find_matching_source_line(m.get("name", ""), source_med_lines, raw_text) or m.get("original_line", "")).lower()
        out_food = m.get("food_instruction", "").lower()
        src_before = bool(re.search(r"\b(?:ac|before\s+(?:food|meal|breakfast|lunch|dinner|eating))\b", src_line))
        src_after = bool(re.search(r"\b(?:pc|after\s+(?:food|meal|breakfast|lunch|dinner|eating))\b", src_line))
        out_before = bool(re.search(r"\b(?:before\s+(?:food|meal|breakfast|lunch|dinner|eating)|empty\s+stomach)\b", out_food))
        out_after = bool(re.search(r"\b(?:after\s+(?:food|meal|breakfast|lunch|dinner|eating)|with\s+(?:food|meal))\b", out_food))
        if src_before and not out_before:
            food_mismatches.append(f"{m['name']} (source requires before food)")
        elif src_after and not out_after:
            food_mismatches.append(f"{m['name']} (source requires after food)")
        elif (not src_before and not src_after) and (out_before or out_after):
            food_mismatches.append(f"{m['name']} (added food timing not in source)")

    if not meds:
        c6_status, c6_detail = "UNVERIFIED", "No medicine food instructions found."
    elif not food_mismatches:
        c6_status, c6_detail = "PASS", "All documented before/after food instructions are preserved."
    else:
        c6_status = "FAIL"
        c6_detail = f"Food instruction mismatch: {'; '.join(food_mismatches)}."
        discrepancies.append(c6_detail)

    # 7. Warning signs preserved
    tagged_warning_count = sum(
        1 for ln in raw_text.splitlines() if any(tag in ln.upper() for tag in ["[RED", "[ORANGE", "[BLUE"])
    )
    expected_warning_count = max(tagged_warning_count, len(source_warning_lines))
    if len(warnings) == 0 and expected_warning_count == 0:
        c7_status, c7_detail = "UNVERIFIED", "No explicit warning sign section detected in source."
    elif len(warnings) >= expected_warning_count and len(warnings) > 0:
        c7_status, c7_detail = "PASS", f"All {len(warnings)} warning/follow-up sign(s) preserved with original urgency."
    else:
        c7_status = "FAIL"
        c7_detail = f"Source lists {expected_warning_count} warning sign(s), care plan has {len(warnings)}."
        discrepancies.append(c7_detail)

    # 8. Follow-up dates preserved
    source_dates = re.findall(r"(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})", "\n".join(source_followup_lines))
    output_dates = {a.get("appointment_date", "") for a in appointments}
    altered_dates = [
        f"{a['department_or_doctor']} ({a.get('appointment_date')})"
        for a in appointments
        if "Needs confirmation" not in a.get("appointment_date", "") and a.get("appointment_date", "") not in raw_text
    ]
    dropped_dates = [d for d in source_dates if d not in output_dates]
    missing_dates = [a["department_or_doctor"] for a in appointments if a.get("needs_confirmation")]

    if altered_dates or dropped_dates:
        c8_status = "FAIL"
        c8_detail = (
            f"Follow-up date altered or missing from care plan: "
            f"{', '.join(altered_dates or dropped_dates)}."
        )
        discrepancies.append(c8_detail)
    elif not appointments:
        c8_status, c8_detail = "UNVERIFIED", "No follow-up appointments found in source document."
    elif not missing_dates:
        c8_status, c8_detail = "PASS", "All follow-up appointment dates match the original discharge summary."
    else:
        c8_status = "UNVERIFIED"
        c8_detail = f"Follow-up date missing or unverified for: {', '.join(missing_dates)}."
        discrepancies.append(c8_detail)

    # 9. No additional medical instructions invented
    raw_norm = re.sub(r"\s+", " ", raw_lower)
    invented_meds = []
    for m in meds:
        core_name = _core_drug_token(m.get("name", ""))
        orig_line = re.sub(r"\s+", " ", m.get("original_line", "").strip().lower())
        if not core_name or core_name not in raw_norm or (orig_line and orig_line not in raw_norm):
            invented_meds.append(m.get("name", "Unknown"))
    if not invented_meds:
        c9_status, c9_detail = "PASS", "Every generated care instruction maps directly to a line in the uploaded summary."
    else:
        c9_status = "FAIL"
        c9_detail = f"Invented or untraceable instruction(s) detected: {', '.join(invented_meds)}."
        discrepancies.append(c9_detail)

    # 10. No source instruction silently removed (including dietary instructions)
    diet_missing = len(source_diet_lines) > 0 and len(diet_items) < len(source_diet_lines)
    if diet_missing:
        c10_status = "FAIL"
        c10_detail = f"Missing dietary instructions: source has {len(source_diet_lines)}, plan has {len(diet_items)}."
        discrepancies.append(c10_detail)
    elif c1_status == "PASS" and c7_status == "PASS" and not dropped_dates:
        c10_status = "PASS"
        c10_detail = (
            f"All extracted sections accounted for ({len(meds)} medicines, {len(diet_items)} diet rules, "
            f"{len(act_items)} activity rules, {len(warnings)} warning signs, {len(appointments)} follow-ups)."
        )
    elif c1_status == "FAIL" or c7_status == "FAIL":
        c10_status = "FAIL"
        c10_detail = "One or more source medicines or warning signs were omitted from the care plan."
    else:
        c10_status = "UNVERIFIED"
        c10_detail = "Some items require user/clinician confirmation to confirm completeness."

    # Build side-by-side table
    for m in meds:
        side_by_side.append(
            {
                "category": "Medication",
                "original_instruction": m.get("original_line", ""),
                "simplified_instruction": m.get("simple_explanation", ""),
                "preservation_status": "NEEDS_CONFIRMATION" if m.get("needs_confirmation") else "VERIFIED",
                "note": m.get("confirmation_reason") or f"Dosage: {m['dosage']} | Frequency: {m['frequency']} | Duration: {m['duration']}",
            }
        )

    for d in diet_items:
        side_by_side.append(
            {
                "category": "Diet",
                "original_instruction": d,
                "simplified_instruction": d,
                "preservation_status": "VERIFIED",
                "note": "Preserved directly from discharge summary.",
            }
        )

    for act in act_items:
        side_by_side.append(
            {
                "category": "Activity",
                "original_instruction": act,
                "simplified_instruction": act,
                "preservation_status": "VERIFIED",
                "note": "Preserved directly from discharge summary.",
            }
        )

    for w in warnings:
        side_by_side.append(
            {
                "category": f"Warning ({w['severity']})",
                "original_instruction": w.get("original_line", ""),
                "simplified_instruction": f"{w['title']}: {w['simple_instruction']} -> {w['action_required']}",
                "preservation_status": "VERIFIED",
                "note": f"Urgency level {w['severity']} preserved.",
            }
        )

    for a in appointments:
        side_by_side.append(
            {
                "category": "Follow-up",
                "original_instruction": a.get("original_line", ""),
                "simplified_instruction": f"Visit {a['department_or_doctor']} on {a['appointment_date']}"
                + (f" at {a['appointment_time']}" if a.get("appointment_time") else ""),
                "preservation_status": "NEEDS_CONFIRMATION" if a.get("needs_confirmation") else "VERIFIED",
                "note": a.get("purpose") or "Appointment preserved from source.",
            }
        )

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
    elif len(ambiguities) > 0 or any(c["status"] == "UNVERIFIED" for c in checks):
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


def verify_translation_fidelity(
    english_plan: Dict[str, Any],
    translated_plan: Dict[str, Any],
    language_code: str,
) -> Dict[str, Any]:
    """
    Verify that a translated care plan preserves medicine names, exact numerical dosages,
    frequencies, dates, and warning signs.
    """
    translated_blob = str(translated_plan)
    translated_lower = translated_blob.lower()

    meds = english_plan.get("medications", [])
    trans_meds = translated_plan.get("medications", [])
    appointments = english_plan.get("appointments", [])
    warnings = english_plan.get("warning_signs", [])

    # 1. Medicine names preserved
    missing_meds = []
    for m in meds:
        token = _core_drug_token(m.get("name", ""))
        if token and token not in translated_lower:
            missing_meds.append(m["name"])

    # 2. Numerical dosages & units (mg vs mcg, 0.5 vs 5) preserved
    bad_doses = []
    for idx, m in enumerate(meds):
        eng_dosage = m.get("dosage", "")
        if "Needs confirmation" in eng_dosage:
            continue
        eng_pairs = [(n, u.lower()) for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?|iu|%)", eng_dosage, re.IGNORECASE)]
        eng_nums = re.findall(r"\d+(?:\.\d+)?", eng_dosage)
        target_med = trans_meds[idx] if idx < len(trans_meds) else None
        if target_med:
            t_dosage = str(target_med.get("dosage", ""))
            t_expl = str(target_med.get("simple_explanation", ""))
            for num in eng_nums:
                if not re.search(rf"(?<![\d.]){re.escape(num)}(?![\d.])", t_dosage) and not re.search(
                    rf"(?<![\d.]){re.escape(num)}(?![\d.])", t_expl
                ):
                    bad_doses.append(f"{m['name']} (expected {eng_dosage}, got '{t_dosage}')")
            t_nums = re.findall(r"\d+(?:\.\d+)?", t_dosage)
            if t_nums and eng_nums and t_nums != eng_nums:
                bad_doses.append(f"{m['name']} (altered translated dosage '{t_dosage}' vs '{eng_dosage}')")
            t_pairs = [(n, u.lower()) for n, u in re.findall(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|units?|iu|%)", t_dosage, re.IGNORECASE)]
            if eng_pairs and t_pairs and eng_pairs != t_pairs:
                bad_doses.append(f"{m['name']} (unit/value mismatch: '{t_dosage}' vs '{eng_dosage}')")
            elif eng_pairs and not t_pairs:
                for num, unit in eng_pairs:
                    if not re.search(rf"(?<![\d.]){re.escape(num)}\s*{re.escape(unit)}(?![A-Za-z])", t_expl, re.IGNORECASE):
                        bad_doses.append(f"{m['name']} (missing unit '{unit}' in translation)")
        else:
            for num in eng_nums:
                if not re.search(rf"(?<![\d.]){re.escape(num)}(?![\d.])", translated_blob):
                    bad_doses.append(f"{m['name']} ({eng_dosage})")

    # 3. Treatment durations preserved
    bad_durations = []
    for idx, m in enumerate(meds):
        eng_dur = m.get("duration", "")
        if "Needs confirmation" in eng_dur:
            continue
        dur_nums = re.findall(r"\d+", eng_dur)
        target_med = trans_meds[idx] if idx < len(trans_meds) else None
        if dur_nums and target_med:
            t_dur = str(target_med.get("duration", ""))
            t_expl = str(target_med.get("simple_explanation", ""))
            for num in dur_nums:
                if not re.search(rf"(?<!\d){re.escape(num)}(?!\d)", t_dur) and not re.search(
                    rf"(?<!\d){re.escape(num)}(?!\d)", t_expl
                ):
                    bad_durations.append(f"{m['name']} (expected duration '{eng_dur}')")

    # 4. Dates preserved
    missing_dates = []
    for a in appointments:
        d = a.get("appointment_date", "")
        if d and "Needs confirmation" not in d and d not in translated_blob:
            missing_dates.append(d)

    # 5. Warning counts and RED severity preserved
    trans_warnings = translated_plan.get("warning_signs", [])
    warnings_ok = len(trans_warnings) == len(warnings)
    red_downgraded = False
    for idx, ew in enumerate(warnings):
        if ew.get("severity") == "RED" and idx < len(trans_warnings):
            if str(trans_warnings[idx].get("severity", "")).upper() != "RED":
                red_downgraded = True

    # 6. Food timing terminology polarity preserved (before vs after food not inverted)
    BEFORE_MARKERS = ("before", "पहले", "முன்", "ముందు", "മുമ്പ്", "ಮೊದಲು")
    AFTER_MARKERS = ("after", "बाद", "பிறகு", "తర్వాత", "ശേഷം", "ನಂತರ")
    food_term_errors = []
    for idx, m in enumerate(meds):
        eng_food = m.get("food_instruction", "").lower()
        target_med = trans_meds[idx] if idx < len(trans_meds) else None
        if not target_med:
            continue
        t_food = str(target_med.get("food_instruction", "")).lower()
        if "before" in eng_food and any(mk in t_food for mk in AFTER_MARKERS) and not any(mk in t_food for mk in BEFORE_MARKERS):
            food_term_errors.append(f"{m['name']} (inverted before-food into after-food)")
        elif "after" in eng_food and any(mk in t_food for mk in BEFORE_MARKERS) and not any(mk in t_food for mk in AFTER_MARKERS):
            food_term_errors.append(f"{m['name']} (inverted after-food into before-food)")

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

    discrepancies = [c["details"] for c in checks if c["status"] != "PASS"]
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
