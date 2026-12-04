import secrets
from typing import Any, Dict, List, Optional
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


def _persist_medications_and_reminders(
    db: Session,
    care_plan_id: str,
    medications_data: List[Dict[str, Any]],
) -> None:
    for med_data in medications_data:
        medication = Medication(
            care_plan_id=care_plan_id,
            name=med_data["name"],
            dosage=med_data["dosage"],
            frequency=med_data["frequency"],
            duration=med_data["duration"],
            duration_days=med_data.get("duration_days"),
            food_instruction=med_data["food_instruction"],
            slots_json=med_data.get("slots", []),
            specific_clock_times_json=med_data.get("specific_clock_times", {}),
            clock_time_source=med_data.get("clock_time_source", "not_specified"),
            simple_explanation=med_data["simple_explanation"],
            original_line=med_data["original_line"],
            needs_confirmation=bool(med_data.get("needs_confirmation", False)),
            confirmation_reason=med_data.get("confirmation_reason"),
        )
        db.add(medication)
        db.flush()

        # Generate Day 1..N schedule reminders capped at a 7-day tracker window
        max_day = min(med_data.get("duration_days") or 3, 7)
        slots = med_data.get("slots") or ["as_needed"]
        clock_times = med_data.get("specific_clock_times") or {}
        for day_num in range(1, max_day + 1):
            for slot in slots:
                db.add(
                    MedicineReminder(
                        medication_id=medication.id,
                        care_plan_id=care_plan_id,
                        day_number=day_num,
                        slot=slot,
                        confirmed_clock_time=clock_times.get(slot),
                        status="pending",
                    )
                )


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

    document = DischargeDocument(
        patient_id=patient.id,
        uploaded_by=user_id,
        filename=filename,
        file_type=file_type,
        storage_path=storage_path,
        raw_text=raw_text,
        extraction_method=extraction_method,
        is_demo=is_demo,
    )
    db.add(document)
    db.flush()

    db.add(
        ExtractedMedicalInformation(
            document_id=document.id,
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
    )

    medications_data = structured.get("medications", [])
    diet_data = structured.get("dietary_instructions", [])
    activity_data = structured.get("activity_restrictions", [])
    appointments_data = structured.get("appointments", [])
    warnings_data = structured.get("warning_signs", [])

    timeline = build_recovery_timeline(
        discharge_date_str=patient_info.get("discharge_date") or "",
        medications=medications_data,
        dietary_instructions=diet_data,
        activity_restrictions=activity_data,
        appointments=appointments_data,
    )

    fidelity_report = run_medical_fidelity_check(raw_text, structured)
    has_unresolved = fidelity_report.get("has_unresolved_ambiguities", False)

    care_plan = CarePlan(
        patient_id=patient.id,
        document_id=document.id,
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

    _persist_medications_and_reminders(db, care_plan.id, medications_data)

    for appt_data in appointments_data:
        db.add(
            Appointment(
                care_plan_id=care_plan.id,
                department_or_doctor=appt_data["department_or_doctor"],
                appointment_date=appt_data["appointment_date"],
                appointment_time=appt_data.get("appointment_time"),
                location=appt_data.get("location"),
                purpose=appt_data.get("purpose"),
                original_line=appt_data["original_line"],
                needs_confirmation=bool(appt_data.get("needs_confirmation", False)),
            )
        )

    for warning_data in warnings_data:
        db.add(
            WarningSign(
                care_plan_id=care_plan.id,
                severity=warning_data["severity"],
                title=warning_data["title"],
                simple_instruction=warning_data["simple_instruction"],
                original_line=warning_data["original_line"],
                action_required=warning_data["action_required"],
            )
        )

    db.add(
        VerificationReport(
            care_plan_id=care_plan.id,
            language_code="en",
            overall_status=fidelity_report["overall_status"],
            checks_json=fidelity_report["checks"],
            discrepancies_json=fidelity_report["discrepancies"],
            side_by_side_json=fidelity_report["side_by_side"],
            disclaimer=fidelity_report["disclaimer"],
        )
    )

    db.add(
        Caregiver(
            patient_id=patient.id,
            user_id=user_id,
            caregiver_name="Primary Family Caregiver",
            relationship_label="Family Member",
            access_code="CARE-2026" if is_demo else f"CARE-{secrets.randbelow(9000) + 1000}",
            can_acknowledge_schedule=True,
        )
    )

    db.commit()
    return serialize_care_plan_bundle(db, care_plan.id)


def serialize_care_plan_bundle(db: Session, care_plan_id: str) -> Dict[str, Any]:
    care_plan = db.query(CarePlan).filter(CarePlan.id == care_plan_id).first()
    if not care_plan:
        raise ValueError("Care plan not found")

    patient = care_plan.patient
    document = care_plan.document
    extracted = document.extracted_info
    medications = db.query(Medication).filter(Medication.care_plan_id == care_plan.id).all()
    reminders = db.query(MedicineReminder).filter(MedicineReminder.care_plan_id == care_plan.id).all()
    appointments = db.query(Appointment).filter(Appointment.care_plan_id == care_plan.id).all()
    warnings = db.query(WarningSign).filter(WarningSign.care_plan_id == care_plan.id).all()
    reports = (
        db.query(VerificationReport)
        .filter(VerificationReport.care_plan_id == care_plan.id)
        .order_by(VerificationReport.created_at.desc())
        .all()
    )
    caregivers = db.query(Caregiver).filter(Caregiver.patient_id == patient.id).all()

    return {
        "care_plan": {
            "id": care_plan.id,
            "title": care_plan.title,
            "summary_simple_english": care_plan.summary_simple_english,
            "reading_level": care_plan.reading_level,
            "status": care_plan.status,
            "ambiguities_acknowledged": care_plan.ambiguities_acknowledged,
            "translations": care_plan.translations_json or {},
            "daily_timeline": care_plan.daily_timeline_json or [],
            "is_demo": care_plan.is_demo,
            "created_at": care_plan.created_at.isoformat() if care_plan.created_at else None,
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
            "id": document.id,
            "filename": document.filename,
            "file_type": document.file_type,
            "extraction_method": document.extraction_method,
            "raw_text": document.raw_text,
            "is_demo": document.is_demo,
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
                "id": med.id,
                "name": med.name,
                "dosage": med.dosage,
                "frequency": med.frequency,
                "duration": med.duration,
                "duration_days": med.duration_days,
                "food_instruction": med.food_instruction,
                "slots": med.slots_json or [],
                "specific_clock_times": med.specific_clock_times_json or {},
                "clock_time_source": med.clock_time_source,
                "simple_explanation": med.simple_explanation,
                "original_line": med.original_line,
                "needs_confirmation": med.needs_confirmation,
                "confirmation_reason": med.confirmation_reason,
            }
            for med in medications
        ],
        "reminders": [
            {
                "id": reminder.id,
                "medication_id": reminder.medication_id,
                "day_number": reminder.day_number,
                "slot": reminder.slot,
                "confirmed_clock_time": reminder.confirmed_clock_time,
                "status": reminder.status,
                "taken_at": reminder.taken_at.isoformat() if reminder.taken_at else None,
            }
            for reminder in reminders
        ],
        "appointments": [
            {
                "id": appt.id,
                "department_or_doctor": appt.department_or_doctor,
                "appointment_date": appt.appointment_date,
                "appointment_time": appt.appointment_time,
                "location": appt.location,
                "purpose": appt.purpose,
                "original_line": appt.original_line,
                "needs_confirmation": appt.needs_confirmation,
            }
            for appt in appointments
        ],
        "warning_signs": [
            {
                "id": warning.id,
                "severity": warning.severity,
                "title": warning.title,
                "simple_instruction": warning.simple_instruction,
                "original_line": warning.original_line,
                "action_required": warning.action_required,
            }
            for warning in warnings
        ],
        "verification_reports": [
            {
                "id": report.id,
                "care_plan_id": report.care_plan_id,
                "language_code": report.language_code,
                "overall_status": report.overall_status,
                "has_unresolved_ambiguities": any(
                    check.get("status") in {"FAIL", "UNVERIFIED"} for check in (report.checks_json or [])
                )
                or bool(extracted.unresolved_ambiguities_json if extracted else False),
                "checks": report.checks_json or [],
                "discrepancies": report.discrepancies_json or [],
                "side_by_side": report.side_by_side_json or [],
                "disclaimer": report.disclaimer,
                "created_at": report.created_at.isoformat() if report.created_at else None,
            }
            for report in reports
        ],
        "caregivers": [
            {
                "id": caregiver.id,
                "caregiver_name": caregiver.caregiver_name,
                "relationship": caregiver.relationship_label,
                "access_code_hint": caregiver.access_code if care_plan.is_demo else f"{caregiver.access_code[:5]}****",
                "access_code": caregiver.access_code if care_plan.is_demo else None,
            }
            for caregiver in caregivers
        ],
    }
