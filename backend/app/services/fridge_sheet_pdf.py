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
    combined = " ".join(
        [
            str(med.get("confirmation_reason") or ""),
            side_note,
            *ambig_texts,
        ]
    )
    if "conflicting instructions" in combined.lower() or "conflict" in combined.lower():
        found = []
        for d in re.findall(r"(\d+\s*(?:days?|weeks?|months?))", combined, re.IGNORECASE):
            nd = re.sub(r"\s+", " ", d.strip().lower())
            if nd not in found:
                found.append(nd)
        if len(found) > 1:
            return (
                "Duration requires healthcare professional confirmation. "
                f"The original document contains conflicting instructions: {' and '.join(found)}. "
                "Do not assume either duration is correct."
            )
    return None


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
    """
    Generate a clean, high-contrast printable Fridge Sheet PDF.
    Reads actual verification status of every medication, never silently selects
    one side of a conflicting duration, preserves SOS limits warnings, and
    never labels an unresolved plan as a verified final care sheet.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=10 * mm,
        bottomMargin=10 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CBTitle",
        parent=styles["Heading1"],
        fontSize=15,
        leading=19,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "CBSub",
        parent=styles["Normal"],
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#0F766E"),
        spaceAfter=5,
    )
    warn_banner_style = ParagraphStyle(
        "CBWarnBanner",
        parent=styles["Normal"],
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#7C2D12"),
    )
    sec_style = ParagraphStyle(
        "CBSection",
        parent=styles["Heading2"],
        fontSize=11,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=6,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "CBBody",
        parent=styles["Normal"],
        fontSize=9,
        leading=12.5,
        textColor=colors.HexColor("#1E293B"),
    )

    reports = verification_reports or []
    en_report = next((r for r in reports if r.get("language_code") == "en"), reports[0] if reports else None)
    side_by_side = (en_report or {}).get("side_by_side", [])
    report_checks = (en_report or {}).get("checks", [])
    ambigs = unresolved_ambiguities or []

    # Map medication verification status from actual verification report
    med_sbs_map: Dict[str, Dict[str, Any]] = {}
    for row in side_by_side:
        if row.get("category") == "Medication":
            key = str(row.get("original_instruction") or "").strip().lower()
            if key:
                med_sbs_map[key] = row

    has_check_issues = any(c.get("status") in {"FAIL", "UNVERIFIED"} for c in report_checks)
    has_med_issues = any(m.get("needs_confirmation") for m in medications)
    has_unresolved = bool(
        care_plan.get("status") != "published"
        or (en_report and en_report.get("has_unresolved_ambiguities"))
        or ambigs
        or has_check_issues
        or has_med_issues
    )

    story = []

    demo_tag = " [DEMO DATA - SYNTHETIC PATIENT]" if care_plan.get("is_demo") else ""
    status_tag = (
        " [REVIEW REQUIRED — NOT A VERIFIED FINAL CARE SHEET]"
        if has_unresolved
        else " [SOURCE VERIFICATION COMPLETED]"
    )
    story.append(Paragraph(f"CAREBRIDGE AI — MY RECOVERY FRIDGE SHEET{demo_tag}", title_style))
    story.append(
        Paragraph(
            f"From Medical Instructions to Everyday Understanding{status_tag}",
            sub_style,
        )
    )

    if has_unresolved:
        notice_tbl = Table(
            [
                [
                    Paragraph(
                        "<b>IMPORTANT — UNRESOLVED INSTRUCTIONS REQUIRE HEALTHCARE PROFESSIONAL CONFIRMATION:</b> "
                        "This care sheet is <b>NOT</b> a verified final care sheet. Items marked <b>[NEEDS CONFIRMATION]</b> "
                        "contain missing details, missing SOS limits, or conflicting source instructions. "
                        "Do not guess or assume any instruction.",
                        warn_banner_style,
                    )
                ]
            ],
            colWidths=[186 * mm],
        )
        notice_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF3C7")),
                    ("BOX", (0, 0), (-1, -1), 1.2, colors.HexColor("#D97706")),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(notice_tbl)
        story.append(Spacer(1, 4))

    # Patient & Condition Summary Box
    hospital_contact = _esc(patient.get("hospital_contact") or "Not provided in discharge summary")
    patient_rows = [
        [
            Paragraph(f"<b>Patient:</b> {_esc(patient.get('full_name', 'N/A'))}", body_style),
            Paragraph(f"<b>Discharge Date:</b> {_esc(patient.get('discharge_date', 'N/A'))}", body_style),
        ],
        [
            Paragraph(f"<b>Condition:</b> {_esc(patient.get('primary_condition', 'N/A'))}", body_style),
            Paragraph(f"<b>Hospital Contact:</b> {hospital_contact}", body_style),
        ],
    ]
    p_table = Table(patient_rows, colWidths=[93 * mm, 93 * mm])
    p_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0F9FF")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#0D9488")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(p_table)

    # Medicines Table
    story.append(Paragraph("1. Daily Medicines Schedule", sec_style))
    med_rows = [
        [
            Paragraph("<b>Medicine &amp; Dose</b>", body_style),
            Paragraph("<b>When to Take</b>", body_style),
            Paragraph("<b>Food Rule</b>", body_style),
            Paragraph("<b>Duration &amp; Verification</b>", body_style),
        ]
    ]
    unresolved_row_indices: List[int] = []
    for idx, m in enumerate(medications, start=1):
        orig_key = str(m.get("original_line") or "").strip().lower()
        sbs_entry = med_sbs_map.get(orig_key, {})
        sbs_status = sbs_entry.get("preservation_status", "")
        sbs_note = str(sbs_entry.get("note") or "")

        med_token = _core_drug_token(m.get("name", ""))
        matching_ambigs = [
            str(a.get("issue") or "")
            for a in ambigs
            if med_token and med_token == _core_drug_token(str(a.get("item_name", "")))
        ]
        is_unresolved = bool(
            m.get("needs_confirmation")
            or sbs_status in {"NEEDS_CONFIRMATION", "UNVERIFIED"}
            or matching_ambigs
        )

        slots = ", ".join(s.replace("_", " ").title() for s in m.get("slots", [])) or m.get("frequency", "")
        freq_html = f"{_esc(m['frequency'])}<br/>({_esc(slots)})"
        reason_combined = " ".join([str(m.get("confirmation_reason") or ""), sbs_note, *matching_ambigs]).strip()

        # SOS missing limit preservation
        is_sos = bool(re.search(r"\b(?:sos|prn)\b|when needed|as needed", f"{m.get('frequency', '')} {orig_key}", re.IGNORECASE))
        if is_sos and is_unresolved and (
            "maximum daily dose" in reason_combined.lower()
            or "repeat interval" in reason_combined.lower()
            or "sos" in reason_combined.lower()
            or "unclear" in reason_combined.lower()
        ):
            freq_html += (
                "<br/><b><font color='#B45309'>Note: Maximum daily dose and repeat interval require "
                "healthcare professional confirmation.</font></b>"
            )

        # Duration conflict / confirmation rendering — NEVER show one side of a conflict as confirmed
        conflict_msg = _find_conflict_durations_text(m, sbs_note, matching_ambigs)
        if conflict_msg:
            dur_html = f"<b><font color='#B91C1C'>[NEEDS CONFIRMATION]</font></b><br/>{_esc(conflict_msg)}"
        elif is_unresolved and (
            "Needs confirmation" in str(m.get("duration", ""))
            or "duration" in reason_combined.lower()
        ):
            dur_html = (
                "<b><font color='#B45309'>[NEEDS CONFIRMATION]</font></b><br/>"
                "Duration requires healthcare professional confirmation."
            )
            if reason_combined:
                dur_html += f"<br/><i>{_esc(reason_combined)}</i>"
        else:
            dur_html = f"<b>{_esc(m['duration'])}</b>"
            if not is_unresolved:
                dur_html += "<br/><font color='#047857'>VERIFIED</font>"

        name_prefix = "<b><font color='#B45309'>[NEEDS CONFIRMATION]</font></b><br/>" if is_unresolved else ""
        src_line = m.get("original_line") or ""
        src_html = f"<br/><font size='7.5' color='#475569'>Source: {_esc(src_line)}</font>" if src_line else ""

        if is_unresolved:
            unresolved_row_indices.append(idx)

        med_rows.append(
            [
                Paragraph(f"{name_prefix}<b>{_esc(m['name'])}</b><br/>{_esc(m['dosage'])}{src_html}", body_style),
                Paragraph(freq_html, body_style),
                Paragraph(_esc(m["food_instruction"]), body_style),
                Paragraph(dur_html, body_style),
            ]
        )

    m_table = Table(med_rows, colWidths=[50 * mm, 44 * mm, 42 * mm, 50 * mm])
    m_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D9488")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#0F766E")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]
    for r_idx in unresolved_row_indices:
        m_styles.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#FFFBEB")))
    m_table.setStyle(TableStyle(m_styles))
    story.append(m_table)

    # Diet & Activity Side by Side
    story.append(Paragraph("2. Food &amp; Activity Rules", sec_style))
    diet_html = "<br/>".join(f"• {_esc(d)}" for d in dietary_instructions) or "• None specified in summary."
    act_html = "<br/>".join(f"• {_esc(a)}" for a in activity_restrictions) or "• None specified in summary."
    da_table = Table(
        [
            [Paragraph("<b>Food Instructions</b>", body_style), Paragraph("<b>Activity Instructions</b>", body_style)],
            [Paragraph(diet_html, body_style), Paragraph(act_html, body_style)],
        ],
        colWidths=[93 * mm, 93 * mm],
    )
    da_table.setStyle(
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
    story.append(da_table)

    # Warning Signs
    story.append(Paragraph("3. Warning Signs — When to Get Help", sec_style))
    warn_rows = []
    for w in warning_signs:
        sev = w.get("severity", "BLUE")
        warn_rows.append(
            [
                Paragraph(f"<b>[{_esc(sev)}]</b>", body_style),
                Paragraph(f"<b>{_esc(w['title'])}</b>: {_esc(w['simple_instruction'])} <i>({_esc(w['action_required'])})</i>", body_style),
            ]
        )
    if warn_rows:
        w_table = Table(warn_rows, colWidths=[22 * mm, 164 * mm])
        ts = [
            ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#DC2626")),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]
        for idx, w in enumerate(warning_signs):
            sev = w.get("severity", "BLUE")
            bg = colors.HexColor("#FEF2F2") if sev == "RED" else colors.HexColor("#FFF7ED") if sev == "ORANGE" else colors.HexColor("#EFF6FF")
            ts.append(("BACKGROUND", (0, idx), (-1, idx), bg))
        w_table.setStyle(TableStyle(ts))
        story.append(w_table)

    # Next Appointment (no duplicated confirmation text; explicit "Time not specified in source")
    story.append(Paragraph("4. Next Hospital Appointment", sec_style))
    for a in appointments:
        appt_date = str(a.get("appointment_date") or "").strip()
        if not appt_date or "needs confirmation" in appt_date.lower():
            date_str = "Needs confirmation from healthcare professional."
        else:
            date_str = appt_date

        raw_time = str(a.get("appointment_time") or "").strip()
        if not raw_time or "needs confirmation" in raw_time.lower():
            time_str = "Time not specified in source"
        else:
            time_str = raw_time

        loc_part = f" • {_esc(a['location'])}" if a.get("location") else ""
        story.append(
            Paragraph(
                f"• <b>{_esc(a['department_or_doctor'])}</b> — Date: <b>{_esc(date_str)}</b> • Time: {_esc(time_str)}{loc_part}",
                body_style,
            )
        )
    if not appointments:
        story.append(Paragraph("• Needs confirmation from healthcare professional.", body_style))

    story.append(Spacer(1, 5))
    story.append(
        Paragraph(
            "<i>Disclaimer: CAREBRIDGE AI helps you understand your hospital discharge summary and does not replace your doctor, nurse, or pharmacist.</i>",
            ParagraphStyle("Foot", parent=styles["Normal"], fontSize=7.5, textColor=colors.HexColor("#475569")),
        )
    )

    doc.build(story)
    return buffer.getvalue()
