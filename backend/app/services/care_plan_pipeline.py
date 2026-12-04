import os
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models.db_models import (
    Appointment,
    CarePlan,
    Caregiver,
    DischargeDocument,
    ExtractedMedicalInformation,
    Medication,
    MedicineReminder,
    Patient,
    VerificationReport,
    WarningSign,
)
from app.services.ai_extractor import extract_structured_care_data
from app.services.fidelity_engine import run_medical_fidelity_check
from app.services.timeline_builder import build_recovery_timeline


async def process_discharge_summary_pipeline(
    db: Session,
    raw_text: str,
    filename: str,
    file_type: str,
    storage_path: str,
    extraction_method: str,
    is_demo: bool = False,
    user_id: Optional[str] = None,
    title_override: Optional[str] = None,
) -> Dict[str, Any]:
    structured = await extract_structured_care_data(raw_text)
    patient_info = structured.get("patient_info", {})

    patient = Patient(
        user_id=user_id,
        full_name=patient_info.get("full_name") or "Patient",
        age=patient_info.get("age"),
        gender=patient_info.get("gender"),
        primary_condition=structured.get("diagnosis"),
        discharge_date=patient_info.get("discharge_date"),
        hospital_name=patient_info.get("hospital_name"),
        hospital_contact=patient_info.get("hospital_contact"),
        is_demo=is_demo,
    )
    db.add(patient)
    db.flush()

    doc = DischargeDocument(
        patient_id=patient.id,
        uploaded_by=user_id,
        filename=filename,
        file_type=file_type,
        storage_path=storage_path,
        raw_text=raw_text,
        extraction_method=extraction_method,
        is_demo=is_demo,
    )
    db.add(doc)
    db.flush()

    extracted_row = ExtractedMedicalInformation(
        document_id=doc.id,
        patient_info_json=patient_info,
        diagnosis=structured.get("diagnosis"),
        procedures_json=structured.get("procedures", []),
        allergies_json=structured.get("allergies", []),
        dietary_instructions_json=structured.get("dietary_instructions", []),
        activity_restrictions_json=structured.get("activity_restrictions", []),
        unresolved_ambiguities_json=structured.get("unresolved_ambiguities", []),
        raw_structured_json=structured,
        ai_mode=structured.get("ai_mode", "source_grounded_deterministic"),
    )
    db.add(extracted_row)

    meds_data = structured.get("medications", [])
    diet_data = structured.get("dietary_instructions", [])
    act_data = structured.get("activity_restrictions", [])
    appt_data = structured.get("appointments", [])
    warn_data = structured.get("warning_signs", [])

    timeline = build_recovery_timeline(
        discharge_date_str=patient_info.get("discharge_date") or "",
        medications=meds_data,
        dietary_instructions=diet_data,
        activity_restrictions=act_data,
        appointments=appt_data,
    )

    fidelity_report = run_medical_fidelity_check(raw_text, structured)
    has_unresolved = fidelity_report.get("has_unresolved_ambiguities", False)

    care_plan = CarePlan(
        patient_id=patient.id,
        document_id=doc.id,
        title=title_override or f"{patient.full_name} — Recovery Care Plan",
        summary_simple_english=structured.get("summary_simple_english", ""),
        reading_level="Class 8 English",
        status="needs_review" if has_unresolved else "published",
        ambiguities_acknowledged=not has_unresolved,
        translations_json={},
        daily_timeline_json=timeline,
        is_demo=is_demo,
    )
    db.add(care_plan)
    db.flush()

    for m in meds_data:
        med = Medication(
            care_plan_id=care_plan.id,
            name=m["name"],
            dosage=m["dosage"],
            frequency=m["frequency"],
            duration=m["duration"],
            duration_days=m.get("duration_days"),
            food_instruction=m["food_instruction"],
            slots_json=m.get("slots", []),
            specific_clock_times_json=m.get("specific_clock_times", {}),
            clock_time_source=m.get("clock_time_source", "not_specified"),
            simple_explanation=m["simple_explanation"],
            original_line=m["original_line"],
            needs_confirmation=bool(m.get("needs_confirmation", False)),
            confirmation_reason=m.get("confirmation_reason"),
        )
        db.add(med)
        db.flush()

        # Generate Day 1..N reminders (up to 7 days tracker)
        max_day = min(m.get("duration_days") or 3, 7)
        slots = m.get("slots") or ["as_needed"]
        clock_times = m.get("specific_clock_times") or {}
        for day_num in range(1, max_day + 1):
            for slot in slots:
                reminder = MedicineReminder(
                    medication_id=med.id,
                    care_plan_id=care_plan.id,
                    day_number=day_num,
                    slot=slot,
                    confirmed_clock_time=clock_times.get(slot),
                    status="pending",
                )
                db.add(reminder)

    for a in appt_data:
        appt = Appointment(
            care_plan_id=care_plan.id,
            department_or_doctor=a["department_or_doctor"],
            appointment_date=a["appointment_date"],
            appointment_time=a.get("appointment_time"),
            location=a.get("location"),
            purpose=a.get("purpose"),
            original_line=a["original_line"],
            needs_confirmation=bool(a.get("needs_confirmation", False)),
        )
        db.add(appt)

    for w in warn_data:
        ws = WarningSign(
            care_plan_id=care_plan.id,
            severity=w["severity"],
            title=w["title"],
            simple_instruction=w["simple_instruction"],
            original_line=w["original_line"],
            action_required=w["action_required"],
        )
        db.add(ws)

    ver_report = VerificationReport(
        care_plan_id=care_plan.id,
        language_code="en",
        overall_status=fidelity_report["overall_status"],
        checks_json=fidelity_report["checks"],
        discrepancies_json=fidelity_report["discrepancies"],
        side_by_side_json=fidelity_report["side_by_side"],
        disclaimer=fidelity_report["disclaimer"],
    )
    db.add(ver_report)

    caregiver = Caregiver(
        patient_id=patient.id,
        user_id=user_id,
        caregiver_name="Primary Family Caregiver",
        relationship_label="Family Member",
        access_code="CARE-2026" if is_demo else f"CARE-{secrets.randbelow(9000)+1000}",
        can_acknowledge_schedule=True,
    )
    db.add(caregiver)

    db.commit()
    return serialize_care_plan_bundle(db, care_plan.id)


def serialize_care_plan_bundle(db: Session, care_plan_id: str) -> Dict[str, Any]:
    cp = db.query(CarePlan).filter(CarePlan.id == care_plan_id).first()
    if not cp:
        raise ValueError("Care plan not found")

    patient = cp.patient
    doc = cp.document
    extracted = doc.extracted_info
    meds = db.query(Medication).filter(Medication.care_plan_id == cp.id).all()
    reminders = db.query(MedicineReminder).filter(MedicineReminder.care_plan_id == cp.id).all()
    appts = db.query(Appointment).filter(Appointment.care_plan_id == cp.id).all()
    warnings = db.query(WarningSign).filter(WarningSign.care_plan_id == cp.id).all()
    reports = (
        db.query(VerificationReport)
        .filter(VerificationReport.care_plan_id == cp.id)
        .order_by(VerificationReport.created_at.desc())
        .all()
    )
    caregivers = db.query(Caregiver).filter(Caregiver.patient_id == patient.id).all()

    return {
        "care_plan": {
            "id": cp.id,
            "title": cp.title,
            "summary_simple_english": cp.summary_simple_english,
            "reading_level": cp.reading_level,
            "status": cp.status,
            "ambiguities_acknowledged": cp.ambiguities_acknowledged,
            "translations": cp.translations_json or {},
            "daily_timeline": cp.daily_timeline_json or [],
            "is_demo": cp.is_demo,
            "created_at": cp.created_at.isoformat() if cp.created_at else None,
            "disclaimer": "CAREBRIDGE AI supports understanding of hospital discharge instructions and does not replace a healthcare professional.",
        },
        "patient": {
            "id": patient.id,
            "full_name": patient.full_name,
            "age": patient.age,
            "gender": patient.gender,
            "primary_condition": patient.primary_condition,
            "discharge_date": patient.discharge_date,
            "hospital_name": patient.hospital_name,
            "hospital_contact": patient.hospital_contact,
            "is_demo": patient.is_demo,
        },
        "document": {
            "id": doc.id,
            "filename": doc.filename,
            "file_type": doc.file_type,
            "extraction_method": doc.extraction_method,
            "raw_text": doc.raw_text,
            "is_demo": doc.is_demo,
        },
        "extracted_info": {
            "diagnosis": extracted.diagnosis if extracted else patient.primary_condition,
            "procedures": extracted.procedures_json if extracted else [],
            "allergies": extracted.allergies_json if extracted else [],
            "dietary_instructions": extracted.dietary_instructions_json if extracted else [],
            "activity_restrictions": extracted.activity_restrictions_json if extracted else [],
            "unresolved_ambiguities": extracted.unresolved_ambiguities_json if extracted else [],
            "ai_mode": extracted.ai_mode if extracted else "source_grounded_deterministic",
        },
        "medications": [
            {
                "id": m.id,
                "name": m.name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "duration": m.duration,
                "duration_days": m.duration_days,
                "food_instruction": m.food_instruction,
                "slots": m.slots_json or [],
                "specific_clock_times": m.specific_clock_times_json or {},
                "clock_time_source": m.clock_time_source,
                "simple_explanation": m.simple_explanation,
                "original_line": m.original_line,
                "needs_confirmation": m.needs_confirmation,
                "confirmation_reason": m.confirmation_reason,
            }
            for m in meds
        ],
        "reminders": [
            {
                "id": r.id,
                "medication_id": r.medication_id,
                "day_number": r.day_number,
                "slot": r.slot,
                "confirmed_clock_time": r.confirmed_clock_time,
                "status": r.status,
                "taken_at": r.taken_at.isoformat() if r.taken_at else None,
            }
            for r in reminders
        ],
        "appointments": [
            {
                "id": a.id,
                "department_or_doctor": a.department_or_doctor,
                "appointment_date": a.appointment_date,
                "appointment_time": a.appointment_time,
                "location": a.location,
                "purpose": a.purpose,
                "original_line": a.original_line,
                "needs_confirmation": a.needs_confirmation,
            }
            for a in appts
        ],
        "warning_signs": [
            {
                "id": w.id,
                "severity": w.severity,
                "title": w.title,
                "simple_instruction": w.simple_instruction,
                "original_line": w.original_line,
                "action_required": w.action_required,
            }
            for w in warnings
        ],
        "verification_reports": [
            {
                "id": vr.id,
                "care_plan_id": vr.care_plan_id,
                "language_code": vr.language_code,
                "overall_status": vr.overall_status,
                "has_unresolved_ambiguities": any(
                    c.get("status") in {"FAIL", "UNVERIFIED"} for c in (vr.checks_json or [])
                )
                or bool(extracted.unresolved_ambiguities_json if extracted else False),
                "checks": vr.checks_json or [],
                "discrepancies": vr.discrepancies_json or [],
                "side_by_side": vr.side_by_side_json or [],
                "disclaimer": vr.disclaimer,
                "created_at": vr.created_at.isoformat() if vr.created_at else None,
            }
            for vr in reports
        ],
        "caregivers": [
            {
                "id": c.id,
                "caregiver_name": c.caregiver_name,
                "relationship": c.relationship_label,
                "access_code_hint": c.access_code if cp.is_demo else f"{c.access_code[:5]}****",
                "access_code": c.access_code if cp.is_demo else None,
            }
            for c in caregivers
        ],
    }

