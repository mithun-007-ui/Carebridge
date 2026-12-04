import os
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user_optional,
    get_current_user_required,
    hash_password,
    verify_password,
)
from app.data.demo_summaries import DEMO_DISCHARGE_SUMMARIES
from app.models.db_models import (
    CarePlan,
    Caregiver,
    Medication,
    MedicineReminder,
    User,
    VerificationReport,
)
from app.schemas.carebridge import (
    AcknowledgeAmbiguitiesRequest,
    CaregiverVerifyRequest,
    ClockTimeConfirmRequest,
    ReminderStatusUpdateRequest,
    TranslateRequest,
    UserLoginRequest,
    UserRegisterRequest,
    VoiceAskRequest,
)
from app.services.care_plan_pipeline import (
    process_discharge_summary_pipeline,
    serialize_care_plan_bundle,
)
from app.services.document_parser import extract_text_from_upload, validate_upload_security
from app.services.fidelity_engine import verify_translation_fidelity
from app.services.fridge_sheet_pdf import generate_fridge_sheet_pdf
from app.services.gemini_client import verify_gemini_connection
from app.services.translator import SUPPORTED_LANGUAGES, translate_care_plan
from app.services.voice_qa import answer_patient_question

settings = get_settings()
router = APIRouter(prefix="/api", tags=["CareBridge AI"])


@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "tagline": settings.APP_TAGLINE,
        "llm_configured": bool(settings.GEMINI_API_KEY or settings.OPENAI_API_KEY),
        "gemini_model": settings.GEMINI_MODEL,
    }


@router.get("/ai/status")
async def ai_connection_status():
    return await verify_gemini_connection()


@router.get("/languages")
def list_languages():
    return {"languages": [{"code": k, **v} for k, v in SUPPORTED_LANGUAGES.items()]}


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "preferred_language": user.preferred_language,
    }


@router.post("/auth/register")
def register_user(payload: UserRegisterRequest, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")
    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role if payload.role in {"patient", "caregiver", "clinician"} else "patient",
        preferred_language=payload.preferred_language if payload.preferred_language in SUPPORTED_LANGUAGES else "en",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email, user.role)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/auth/login")
def login_user(payload: UserLoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(user.id, user.email, user.role)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/auth/me")
def get_me(user: User = Depends(get_current_user_required)):
    return _serialize_user(user)


@router.get("/demo/samples")
def get_demo_samples():
    return {"samples": DEMO_DISCHARGE_SUMMARIES}


@router.post("/demo/load/{sample_id}")
async def load_demo_sample(
    sample_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    sample = next((s for s in DEMO_DISCHARGE_SUMMARIES if s["id"] == sample_id), None)
    if not sample:
        raise HTTPException(status_code=404, detail="Demo sample not found.")

    bundle = await process_discharge_summary_pipeline(
        db=db,
        raw_text=sample["raw_text"],
        filename=f"{sample['slug']}.txt",
        file_type="text/plain",
        storage_path=f"demo://{sample['id']}",
        extraction_method="synthetic_demo_document",
        is_demo=True,
        user_id=current_user.id if current_user else None,
        title_override=f"{sample['title']} (Demo)",
    )
    return bundle


def _authorize_care_plan_access(
    care_plan: Optional[CarePlan],
    current_user: Optional[User],
    db: Session,
    caregiver_code: Optional[str] = None,
) -> CarePlan:
    if not care_plan:
        raise HTTPException(status_code=404, detail="Care plan not found.")
    if care_plan.is_demo:
        return care_plan
    if care_plan.patient and care_plan.patient.user_id:
        if current_user and current_user.id == care_plan.patient.user_id:
            return care_plan
        if current_user:
            linked_caregiver = (
                db.query(Caregiver)
                .filter(Caregiver.patient_id == care_plan.patient_id, Caregiver.user_id == current_user.id)
                .first()
            )
            if linked_caregiver:
                return care_plan
        if caregiver_code:
            matching_caregiver = (
                db.query(Caregiver)
                .filter(Caregiver.patient_id == care_plan.patient_id, Caregiver.access_code == caregiver_code.strip())
                .first()
            )
            if matching_caregiver:
                return care_plan
        if not current_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication or caregiver access code required to access this private care plan.",
            )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this patient's care plan.",
        )
    return care_plan


def _get_authorized_care_plan(
    db: Session,
    plan_id: str,
    current_user: Optional[User],
    caregiver_code: Optional[str] = None,
) -> CarePlan:
    care_plan = db.query(CarePlan).filter(CarePlan.id == plan_id).first()
    return _authorize_care_plan_access(care_plan, current_user, db, caregiver_code)


@router.post("/documents/upload")
async def upload_discharge_document(
    file: Optional[UploadFile] = File(default=None),
    raw_text: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    if file is not None:
        content = await file.read()
        try:
            validate_upload_security(
                content,
                file.filename or "document.txt",
                file.content_type or "",
                max_bytes=settings.MAX_UPLOAD_BYTES,
            )
        except ValueError as exc:
            msg = str(exc)
            code = 413 if "exceeds the maximum" in msg else 415 if "Unsupported file format" in msg or "signature" in msg else 400
            raise HTTPException(status_code=code, detail=msg)
        safe_name = f"{uuid.uuid4()}_{os.path.basename(file.filename or 'discharge.txt')}"
        storage_path = os.path.join(settings.UPLOAD_DIR, safe_name)
        with open(storage_path, "wb") as f:
            f.write(content)
        try:
            extracted_text, extraction_method = await extract_text_from_upload(
                content, file.filename or "document.txt", file.content_type or ""
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        filename = os.path.basename(file.filename or "uploaded_summary")
        file_type = file.content_type or "application/octet-stream"
    elif raw_text and raw_text.strip():
        if len(raw_text.encode("utf-8")) > settings.MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Pasted text exceeds maximum allowed size.")
        extracted_text = raw_text.strip()
        extraction_method = "direct_text_input"
        filename = "pasted_discharge_summary.txt"
        file_type = "text/plain"
        storage_path = f"inline://{uuid.uuid4()}"
    else:
        raise HTTPException(status_code=400, detail="Please upload a file or paste discharge summary text.")

    bundle = await process_discharge_summary_pipeline(
        db=db,
        raw_text=extracted_text,
        filename=filename,
        file_type=file_type,
        storage_path=storage_path,
        extraction_method=extraction_method,
        is_demo=False,
        user_id=current_user.id if current_user else None,
    )
    return bundle


@router.post("/documents/process-text")
async def process_raw_text_demo(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    raw_text = (payload.get("raw_text") or "").strip()
    is_demo = bool(payload.get("is_demo", False))
    if not raw_text:
        raise HTTPException(status_code=400, detail="raw_text is required.")

    bundle = await process_discharge_summary_pipeline(
        db=db,
        raw_text=raw_text,
        filename=payload.get("filename") or "discharge_summary.txt",
        file_type="text/plain",
        storage_path=f"inline://{uuid.uuid4()}",
        extraction_method="direct_text_input",
        is_demo=is_demo,
        user_id=current_user.id if current_user else None,
    )
    return bundle


@router.get("/care-plans")
def list_care_plans(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    plans = db.query(CarePlan).order_by(CarePlan.created_at.desc()).limit(20).all()
    items = []
    for care_plan in plans:
        if not care_plan.is_demo and care_plan.patient.user_id and (not current_user or care_plan.patient.user_id != current_user.id):
            continue
        items.append(
            {
                "id": care_plan.id,
                "title": care_plan.title,
                "patient_name": care_plan.patient.full_name,
                "condition": care_plan.patient.primary_condition,
                "discharge_date": care_plan.patient.discharge_date,
                "status": care_plan.status,
                "is_demo": care_plan.is_demo,
                "created_at": care_plan.created_at.isoformat() if care_plan.created_at else None,
            }
        )
    return {"care_plans": items}


@router.get("/care-plans/{plan_id}")
def get_care_plan(
    plan_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    _get_authorized_care_plan(db, plan_id, current_user, x_caregiver_code)
    return serialize_care_plan_bundle(db, plan_id)


@router.delete("/care-plans/{plan_id}")
def delete_care_plan(
    plan_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    care_plan = _get_authorized_care_plan(db, plan_id, current_user)
    if care_plan.is_demo:
        raise HTTPException(status_code=400, detail="Built-in demo records cannot be deleted.")
    document = care_plan.document
    if document and document.storage_path and os.path.isfile(document.storage_path):
        try:
            os.remove(document.storage_path)
        except OSError:
            pass
    patient = care_plan.patient
    db.delete(care_plan)
    if document:
        db.delete(document)
    if patient:
        db.delete(patient)
    db.commit()
    return {"deleted": True, "care_plan_id": plan_id}


@router.post("/care-plans/{plan_id}/acknowledge-ambiguities")
def acknowledge_ambiguities(
    plan_id: str,
    payload: AcknowledgeAmbiguitiesRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    care_plan = _get_authorized_care_plan(db, plan_id, current_user, x_caregiver_code)
    latest_english_report = (
        db.query(VerificationReport)
        .filter(VerificationReport.care_plan_id == plan_id, VerificationReport.language_code == "en")
        .order_by(VerificationReport.created_at.desc())
        .first()
    )
    if latest_english_report and any(check.get("status") == "FAIL" for check in (latest_english_report.checks_json or [])):
        raise HTTPException(
            status_code=400,
            detail="Cannot publish this care plan because one or more source fidelity checks FAILED.",
        )
    care_plan.ambiguities_acknowledged = True
    care_plan.status = "published"
    db.commit()
    return serialize_care_plan_bundle(db, plan_id)


@router.post("/care-plans/{plan_id}/translate")
async def translate_plan_endpoint(
    plan_id: str,
    payload: TranslateRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    if payload.language_code not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=400, detail="Unsupported language code.")
    care_plan = _get_authorized_care_plan(db, plan_id, current_user, x_caregiver_code)
    bundle = serialize_care_plan_bundle(db, plan_id)
    english_input = {
        "summary_simple_english": bundle["care_plan"]["summary_simple_english"],
        "medications": bundle["medications"],
        "dietary_instructions": bundle["extracted_info"]["dietary_instructions"],
        "activity_restrictions": bundle["extracted_info"]["activity_restrictions"],
        "warning_signs": bundle["warning_signs"],
        "appointments": bundle["appointments"],
    }
    translated = await translate_care_plan(english_input, payload.language_code)
    fidelity = verify_translation_fidelity(english_input, translated, payload.language_code)

    translations = dict(care_plan.translations_json or {})
    translations[payload.language_code] = {
        "plan": translated,
        "fidelity": fidelity,
    }
    care_plan.translations_json = translations

    if payload.language_code != "en":
        db.add(
            VerificationReport(
                care_plan_id=care_plan.id,
                language_code=payload.language_code,
                overall_status=fidelity["overall_status"],
                checks_json=fidelity["checks"],
                discrepancies_json=fidelity["discrepancies"],
                side_by_side_json=[],
                disclaimer=fidelity["disclaimer"],
            )
        )
    db.commit()

    return {
        "care_plan_id": plan_id,
        "language_code": payload.language_code,
        "translation": translated,
        "fidelity": fidelity,
    }


@router.patch("/reminders/{reminder_id}")
def update_reminder_status(
    reminder_id: str,
    payload: ReminderStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    if payload.status not in {"pending", "taken", "missed"}:
        raise HTTPException(status_code=400, detail="Status must be pending, taken, or missed.")
    reminder = db.query(MedicineReminder).filter(MedicineReminder.id == reminder_id).first()
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    _authorize_care_plan_access(reminder.care_plan, current_user, db, x_caregiver_code)
    reminder.status = payload.status
    reminder.taken_at = datetime.now(timezone.utc) if payload.status == "taken" else None
    db.commit()
    return {
        "id": reminder.id,
        "status": reminder.status,
        "taken_at": reminder.taken_at.isoformat() if reminder.taken_at else None,
        "safety_note": (
            "Missed dose recorded. Never double up or take a missed dose without checking with your healthcare professional."
            if payload.status == "missed"
            else None
        ),
    }


@router.patch("/medications/{medication_id}/confirm-time")
def confirm_medication_clock_time(
    medication_id: str,
    payload: ClockTimeConfirmRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    medication = db.query(Medication).filter(Medication.id == medication_id).first()
    if not medication:
        raise HTTPException(status_code=404, detail="Medication not found.")
    _authorize_care_plan_access(medication.care_plan, current_user, db, x_caregiver_code)
    times = dict(medication.specific_clock_times_json or {})
    times[payload.slot] = payload.clock_time
    medication.specific_clock_times_json = times
    medication.clock_time_source = "patient_confirmed"

    reminders = (
        db.query(MedicineReminder)
        .filter(MedicineReminder.medication_id == medication_id, MedicineReminder.slot == payload.slot)
        .all()
    )
    for reminder in reminders:
        reminder.confirmed_clock_time = payload.clock_time
    db.commit()
    return {"medication_id": medication_id, "specific_clock_times": times, "clock_time_source": medication.clock_time_source}


@router.post("/voice/ask")
def voice_assistant_ask(
    payload: VoiceAskRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    _get_authorized_care_plan(db, payload.care_plan_id, current_user, x_caregiver_code)
    bundle = serialize_care_plan_bundle(db, payload.care_plan_id)

    qa_context = {
        "medications": bundle["medications"],
        "appointments": bundle["appointments"],
        "warning_signs": bundle["warning_signs"],
        "dietary_instructions": bundle["extracted_info"]["dietary_instructions"],
        "activity_restrictions": bundle["extracted_info"]["activity_restrictions"],
        "diagnosis": bundle["extracted_info"]["diagnosis"],
        "allergies": bundle["extracted_info"]["allergies"],
        "translations": bundle["care_plan"].get("translations", {}),
    }
    return answer_patient_question(payload.question, qa_context, payload.language_code)


@router.post("/family/verify-access")
def verify_family_access(
    payload: CaregiverVerifyRequest,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    care_plan = db.query(CarePlan).filter(CarePlan.id == payload.care_plan_id).first()
    if not care_plan:
        raise HTTPException(status_code=404, detail="Care plan not found.")
    if care_plan.is_demo:
        return {"authorized": True, "mode": "demo_simulated_patient", "bundle": serialize_care_plan_bundle(db, care_plan.id)}

    caregiver = (
        db.query(Caregiver)
        .filter(Caregiver.patient_id == care_plan.patient_id, Caregiver.access_code == payload.access_code.strip())
        .first()
    )
    is_owner = bool(current_user and care_plan.patient.user_id and care_plan.patient.user_id == current_user.id)
    is_linked_caregiver = bool(
        current_user
        and db.query(Caregiver)
        .filter(Caregiver.patient_id == care_plan.patient_id, Caregiver.user_id == current_user.id)
        .first()
    )
    if not caregiver and not is_owner and not is_linked_caregiver:
        raise HTTPException(status_code=403, detail="Invalid caregiver access code or insufficient permissions.")
    return {"authorized": True, "mode": "authenticated_caregiver", "bundle": serialize_care_plan_bundle(db, care_plan.id)}


@router.get("/care-plans/{plan_id}/fridge-sheet.pdf")
def download_fridge_sheet_pdf(
    plan_id: str,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
    x_caregiver_code: Optional[str] = Header(default=None),
):
    _get_authorized_care_plan(db, plan_id, current_user, x_caregiver_code)
    bundle = serialize_care_plan_bundle(db, plan_id)

    pdf_bytes = generate_fridge_sheet_pdf(
        patient=bundle["patient"],
        care_plan=bundle["care_plan"],
        medications=bundle["medications"],
        dietary_instructions=bundle["extracted_info"]["dietary_instructions"],
        activity_restrictions=bundle["extracted_info"]["activity_restrictions"],
        warning_signs=bundle["warning_signs"],
        appointments=bundle["appointments"],
        verification_reports=bundle["verification_reports"],
        unresolved_ambiguities=bundle["extracted_info"]["unresolved_ambiguities"],
    )
    safe_patient = "".join(c if c.isalnum() else "_" for c in bundle["patient"]["full_name"]).strip("_") or "patient"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="CareBridge_Fridge_Sheet_{safe_patient}.pdf"'},
    )

