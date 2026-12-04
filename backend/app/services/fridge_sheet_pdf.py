import io
import re
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _core_drug_token(name: str) -> str:
    cleaned = re.sub(r"^\d+[\.\)]\s*", "", str(name or "").strip()).lstrip("-•* ").strip()
    cleaned = re.sub(r"^(Tab\.|Cap\.|Inj\.|Syp\.|Drop)\s*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.split()[0].lower() if cleaned else ""


def _esc(val: Any) -> str:
    return escape(str(val or ""))


def _find_conflict_durations_text(med: Dict[str, Any], side_note: str, ambig_texts: List[str]) -> Optional[str]:
    combined = " ".join([str(med.get("confirmation_reason") or ""), side_note, *ambig_texts])
    if "conflicting instructions" not in combined.lower() and "conflict" not in combined.lower():
        return None

    found: List[str] = []
    for match in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", combined, re.IGNORECASE):
        normalized = re.sub(r"\s+", " ", match.strip().lower())
        if normalized not in found:
            found.append(normalized)

    if len(found) > 1:
        return (
            "Duration requires healthcare professional confirmation. "
            f"The original document contains conflicting instructions: {' and '.join(found)}. "
            "Do not assume either duration is correct."
        )
    return None


def _build_pdf_styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "CBTitle",
            parent=base["Heading1"],
            fontSize=15,
            leading=19,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "CBSub",
            parent=base["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#0F766E"),
            spaceAfter=5,
        ),
        "warn_banner": ParagraphStyle(
            "CBWarnBanner",
            parent=base["Normal"],
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#7C2D12"),
        ),
        "section": ParagraphStyle(
            "CBSection",
            parent=base["Heading2"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=6,
            spaceAfter=3,
        ),
        "body": ParagraphStyle(
            "CBBody",
            parent=base["Normal"],
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#1E293B"),
        ),
        "footer": ParagraphStyle(
            "CBFoot",
            parent=base["Normal"],
            fontSize=7.5,
            textColor=colors.HexColor("#475569"),
        ),
    }


def _build_unresolved_notice(styles: Dict[str, ParagraphStyle]) -> Table:
    notice_table = Table(
        [
            [
                Paragraph(
                    "<b>IMPORTANT — UNRESOLVED INSTRUCTIONS REQUIRE HEALTHCARE PROFESSIONAL CONFIRMATION:</b> "
                    "This care sheet is <b>NOT</b> a verified final care sheet. Items marked <b>[NEEDS CONFIRMATION]</b> "
                    "contain missing details, missing SOS limits, or conflicting source instructions. "
                    "Do not guess or assume any instruction.",
                    styles["warn_banner"],
                )
            ]
        ],
        colWidths=[186 * mm],
    )
    notice_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor("#D97706")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return notice_table


def _build_patient_summary_table(patient: Dict[str, Any], body_style: ParagraphStyle) -> Table:
    hospital_contact = _esc(patient.get("hospital_contact") or "Not provided in discharge summary")
    rows = [
        [
            Paragraph(f"<b>Patient:</b> {_esc(patient.get('full_name', 'N/A'))}", body_style),
            Paragraph(f"<b>Discharge Date:</b> {_esc(patient.get('discharge_date', 'N/A'))}", body_style),
        ],
        [
            Paragraph(f"<b>Condition:</b> {_esc(patient.get('primary_condition', 'N/A'))}", body_style),
            Paragraph(f"<b>Hospital Contact:</b> {hospital_contact}", body_style),
        ],
    ]
    patient_table = Table(rows, colWidths=[93 * mm, 93 * mm])
    patient_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F9FF")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#0D9488")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return patient_table


def _build_medications_table(
    medications: List[Dict[str, Any]],
    med_sbs_map: Dict[str, Dict[str, Any]],
    ambiguities: List[Dict[str, Any]],
    body_style: ParagraphStyle,
) -> Table:
    rows = [
        [
            Paragraph("<b>Medicine &amp; Dose</b>", body_style),
            Paragraph("<b>When to Take</b>", body_style),
            Paragraph("<b>Food Rule</b>", body_style),
            Paragraph("<b>Duration &amp; Verification</b>", body_style),
        ]
    ]
    unresolved_rows: List[int] = []

    for row_index, med in enumerate(medications, start=1):
        orig_key = str(med.get("original_line") or "").strip().lower()
        sbs_entry = med_sbs_map.get(orig_key, {})
        sbs_status = sbs_entry.get("preservation_status", "")
        sbs_note = str(sbs_entry.get("note") or "")

        med_token = _core_drug_token(med.get("name", ""))
        matching_ambigs = [
            str(amb.get("issue") or "")
            for amb in ambiguities
            if med_token and med_token == _core_drug_token(str(amb.get("item_name", "")))
        ]
        is_unresolved = bool(
            med.get("needs_confirmation")
            or sbs_status in {"NEEDS_CONFIRMATION", "UNVERIFIED"}
            or matching_ambigs
        )

        slots = ", ".join(s.replace("_", " ").title() for s in med.get("slots", [])) or med.get("frequency", "")
        freq_html = f"{_esc(med['frequency'])}<br/>({_esc(slots)})"
        reason_combined = " ".join([str(med.get("confirmation_reason") or ""), sbs_note, *matching_ambigs]).strip()

        is_sos = bool(re.search(r"\b(?:sos|prn)\b|when needed|as needed", f"{med.get('frequency', '')} {orig_key}", re.IGNORECASE))
        if is_sos and is_unresolved and any(
            marker in reason_combined.lower() for marker in ("maximum daily dose", "repeat interval", "sos", "unclear")
        ):
            freq_html += (
                "<br/><b><font color='#B45309'>Note: Maximum daily dose and repeat interval require "
                "healthcare professional confirmation.</font></b>"
            )

        conflict_msg = _find_conflict_durations_text(med, sbs_note, matching_ambigs)
        if conflict_msg:
            duration_html = f"<b><font color='#B91C1C'>[NEEDS CONFIRMATION]</font></b><br/>{_esc(conflict_msg)}"
        elif is_unresolved and ("Needs confirmation" in str(med.get("duration", "")) or "duration" in reason_combined.lower()):
            duration_html = (
                "<b><font color='#B45309'>[NEEDS CONFIRMATION]</font></b><br/>"
                "Duration requires healthcare professional confirmation."
            )
            if reason_combined:
                duration_html += f"<br/><i>{_esc(reason_combined)}</i>"
        else:
            duration_html = f"<b>{_esc(med['duration'])}</b>"
            if not is_unresolved:
                duration_html += "<br/><font color='#047857'>VERIFIED</font>"

        name_prefix = "<b><font color='#B45309'>[NEEDS CONFIRMATION]</font></b><br/>" if is_unresolved else ""
        src_line = med.get("original_line") or ""
        src_html = f"<br/><font size='7.5' color='#475569'>Source: {_esc(src_line)}</font>" if src_line else ""

        if is_unresolved:
            unresolved_rows.append(row_index)

        rows.append(
            [
                Paragraph(f"{name_prefix}<b>{_esc(med['name'])}</b><br/>{_esc(med['dosage'])}{src_html}", body_style),
                Paragraph(freq_html, body_style),
                Paragraph(_esc(med["food_instruction"]), body_style),
                Paragraph(duration_html, body_style),
            ]
        )

    med_table = Table(rows, colWidths=[50 * mm, 44 * mm, 42 * mm, 50 * mm])
    table_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D9488")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#0F766E")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    for row_index in unresolved_rows:
        table_styles.append(("BACKGROUND", (0, row_index), (-1, row_index), colors.HexColor("#FFFBEB")))
    med_table.setStyle(TableStyle(table_styles))
    return med_table


def _build_diet_activity_table(
    dietary_instructions: List[str],
    activity_restrictions: List[str],
    body_style: ParagraphStyle,
) -> Table:
    diet_html = "<br/>".join(f"• {_esc(item)}" for item in dietary_instructions) or "• None specified in summary."
    activity_html = "<br/>".join(f"• {_esc(item)}" for item in activity_restrictions) or "• None specified in summary."
    table = Table(
        [
            [Paragraph("<b>Food Instructions</b>", body_style), Paragraph("<b>Activity Instructions</b>", body_style)],
            [Paragraph(diet_html, body_style), Paragraph(activity_html, body_style)],
        ],
        colWidths=[93 * mm, 93 * mm],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECFDF5")),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#059669")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _build_warnings_table(warning_signs: List[Dict[str, Any]], body_style: ParagraphStyle) -> Optional[Table]:
    if not warning_signs:
        return None
    rows = [
        [
            Paragraph(f"<b>[{_esc(warning.get('severity', 'BLUE'))}]</b>", body_style),
            Paragraph(f"<b>{_esc(warning['title'])}</b>: {_esc(warning['simple_instruction'])} <i>({_esc(warning['action_required'])})</i>", body_style),
        ]
        for warning in warning_signs
    ]
    table = Table(rows, colWidths=[22 * mm, 164 * mm])
    table_styles = [
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#DC2626")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    severity_bg = {
        "RED": colors.HexColor("#FEF2F2"),
        "ORANGE": colors.HexColor("#FFF7ED"),
        "BLUE": colors.HexColor("#EFF6FF"),
    }
    for idx, warning in enumerate(warning_signs):
        severity = warning.get("severity", "BLUE")
        table_styles.append(("BACKGROUND", (0, idx), (-1, idx), severity_bg.get(severity, severity_bg["BLUE"])))
    table.setStyle(TableStyle(table_styles))
    return table


def generate_fridge_sheet_pdf(
    patient: Dict[str, Any],
    care_plan: Dict[str, Any],
    medications: List[Dict[str, Any]],
    dietary_instructions: List[str],
    activity_restrictions: List[str],
    warning_signs: List[Dict[str, Any]],
    appointments: List[Dict[str, Any]],
    verification_reports: Optional[List[Dict[str, Any]]] = None,
    unresolved_ambiguities: Optional[List[Dict[str, Any]]] = None,
) -> bytes:
    """Build a printable Fridge Sheet PDF reflecting exact medication verification status."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )
    styles = _build_pdf_styles()

    reports = verification_reports or []
    english_report = next((r for r in reports if r.get("language_code") == "en"), reports[0] if reports else None)
    side_by_side = (english_report or {}).get("side_by_side", [])
    report_checks = (english_report or {}).get("checks", [])
    ambiguities = unresolved_ambiguities or []

    med_sbs_map: Dict[str, Dict[str, Any]] = {
        str(row.get("original_instruction") or "").strip().lower(): row
        for row in side_by_side
        if row.get("category") == "Medication" and str(row.get("original_instruction") or "").strip()
    }

    has_unresolved = bool(
        care_plan.get("status") != "published"
        or (english_report and english_report.get("has_unresolved_ambiguities"))
        or ambiguities
        or any(check.get("status") in {"FAIL", "UNVERIFIED"} for check in report_checks)
        or any(med.get("needs_confirmation") for med in medications)
    )

    story = []
    demo_tag = " [DEMO DATA - SYNTHETIC PATIENT]" if care_plan.get("is_demo") else ""
    status_tag = (
        " [REVIEW REQUIRED — NOT A VERIFIED FINAL CARE SHEET]"
        if has_unresolved
        else " [SOURCE VERIFICATION COMPLETED]"
    )
    story.append(Paragraph(f"CAREBRIDGE AI — MY RECOVERY FRIDGE SHEET{demo_tag}", styles["title"]))
    story.append(Paragraph(f"From Medical Instructions to Everyday Understanding{status_tag}", styles["subtitle"]))

    if has_unresolved:
        story.append(_build_unresolved_notice(styles))
        story.append(Spacer(1, 4))

    story.append(_build_patient_summary_table(patient, styles["body"]))

    story.append(Paragraph("1. Daily Medicines Schedule", styles["section"]))
    story.append(_build_medications_table(medications, med_sbs_map, ambiguities, styles["body"]))

    story.append(Paragraph("2. Food &amp; Activity Rules", styles["section"]))
    story.append(_build_diet_activity_table(dietary_instructions, activity_restrictions, styles["body"]))

    story.append(Paragraph("3. Warning Signs — When to Get Help", styles["section"]))
    warnings_table = _build_warnings_table(warning_signs, styles["body"])
    if warnings_table:
        story.append(warnings_table)

    story.append(Paragraph("4. Next Hospital Appointment", styles["section"]))
    for appt in appointments:
        appt_date = str(appt.get("appointment_date") or "").strip()
        date_str = "Needs confirmation from healthcare professional." if (not appt_date or "needs confirmation" in appt_date.lower()) else appt_date
        raw_time = str(appt.get("appointment_time") or "").strip()
        time_str = "Time not specified in source" if (not raw_time or "needs confirmation" in raw_time.lower()) else raw_time
        location_suffix = f" • {_esc(appt['location'])}" if appt.get("location") else ""
        story.append(
            Paragraph(
                f"• <b>{_esc(appt['department_or_doctor'])}</b> — Date: <b>{_esc(date_str)}</b> • Time: {_esc(time_str)}{location_suffix}",
                styles["body"],
            )
        )
    if not appointments:
        story.append(Paragraph("• Needs confirmation from healthcare professional.", styles["body"]))

    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "<i>Disclaimer: CAREBRIDGE AI helps you understand your hospital discharge summary and does not replace your doctor, nurse, or pharmacist.</i>",
            styles["footer"],
        )
    )

    doc.build(story)
    return buffer.getvalue()
