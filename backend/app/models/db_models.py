import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=gen_uuid)
    email = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    full_name = Column(String, nullable=False)
    role = Column(String, nullable=False, default="patient")  # patient | caregiver | clinician | demo
    preferred_language = Column(String, nullable=False, default="en")
    created_at = Column(DateTime, default=utc_now, nullable=False)

    patients = relationship("Patient", back_populates="user")


class Patient(Base):
    __tablename__ = "patients"

    id = Column(String, primary_key=True, default=gen_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    full_name = Column(String, nullable=False)
    age = Column(Integer, nullable=True)
    gender = Column(String, nullable=True)
    primary_condition = Column(String, nullable=True)
    discharge_date = Column(String, nullable=True)
    hospital_name = Column(String, nullable=True)
    hospital_contact = Column(String, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="patients")
    documents = relationship("DischargeDocument", back_populates="patient", cascade="all, delete-orphan")
    care_plans = relationship("CarePlan", back_populates="patient", cascade="all, delete-orphan")
    caregivers = relationship("Caregiver", back_populates="patient", cascade="all, delete-orphan")


class DischargeDocument(Base):
    __tablename__ = "discharge_documents"

    id = Column(String, primary_key=True, default=gen_uuid)
    patient_id = Column(String, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    uploaded_by = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    storage_path = Column(String, nullable=False)
    raw_text = Column(Text, nullable=False)
    extraction_method = Column(String, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    patient = relationship("Patient", back_populates="documents")
    extracted_info = relationship("ExtractedMedicalInformation", back_populates="document", uselist=False, cascade="all, delete-orphan")
    care_plans = relationship("CarePlan", back_populates="document", cascade="all, delete-orphan")


class ExtractedMedicalInformation(Base):
    __tablename__ = "extracted_medical_information"

    id = Column(String, primary_key=True, default=gen_uuid)
    document_id = Column(String, ForeignKey("discharge_documents.id", ondelete="CASCADE"), nullable=False)
    patient_info_json = Column(JSON, nullable=False, default=dict)
    diagnosis = Column(Text, nullable=True)
    procedures_json = Column(JSON, nullable=False, default=list)
    allergies_json = Column(JSON, nullable=False, default=list)
    dietary_instructions_json = Column(JSON, nullable=False, default=list)
    activity_restrictions_json = Column(JSON, nullable=False, default=list)
    unresolved_ambiguities_json = Column(JSON, nullable=False, default=list)
    raw_structured_json = Column(JSON, nullable=False, default=dict)
    ai_mode = Column(String, nullable=False, default="deterministic")
    created_at = Column(DateTime, default=utc_now, nullable=False)

    document = relationship("DischargeDocument", back_populates="extracted_info")


class CarePlan(Base):
    __tablename__ = "care_plans"

    id = Column(String, primary_key=True, default=gen_uuid)
    patient_id = Column(String, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    document_id = Column(String, ForeignKey("discharge_documents.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, nullable=False)
    summary_simple_english = Column(Text, nullable=False)
    reading_level = Column(String, nullable=False, default="Class 8 English")
    status = Column(String, nullable=False, default="needs_review")  # draft | needs_review | published
    ambiguities_acknowledged = Column(Boolean, default=False, nullable=False)
    translations_json = Column(JSON, nullable=False, default=dict)
    daily_timeline_json = Column(JSON, nullable=False, default=list)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    patient = relationship("Patient", back_populates="care_plans")
    document = relationship("DischargeDocument", back_populates="care_plans")
    medications = relationship("Medication", back_populates="care_plan", cascade="all, delete-orphan")
    reminders = relationship("MedicineReminder", back_populates="care_plan", cascade="all, delete-orphan")
    appointments = relationship("Appointment", back_populates="care_plan", cascade="all, delete-orphan")
    warning_signs = relationship("WarningSign", back_populates="care_plan", cascade="all, delete-orphan")
    verification_reports = relationship("VerificationReport", back_populates="care_plan", cascade="all, delete-orphan")


class Medication(Base):
    __tablename__ = "medications"

    id = Column(String, primary_key=True, default=gen_uuid)
    care_plan_id = Column(String, ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    dosage = Column(String, nullable=False)
    frequency = Column(String, nullable=False)
    duration = Column(String, nullable=False)
    duration_days = Column(Integer, nullable=True)
    food_instruction = Column(String, nullable=False)
    slots_json = Column(JSON, nullable=False, default=list)
    specific_clock_times_json = Column(JSON, nullable=False, default=dict)
    clock_time_source = Column(String, nullable=False, default="not_specified")
    simple_explanation = Column(Text, nullable=False)
    original_line = Column(Text, nullable=False)
    needs_confirmation = Column(Boolean, default=False, nullable=False)
    confirmation_reason = Column(Text, nullable=True)

    care_plan = relationship("CarePlan", back_populates="medications")
    reminders = relationship("MedicineReminder", back_populates="medication", cascade="all, delete-orphan")


class MedicineReminder(Base):
    __tablename__ = "medicine_reminders"

    id = Column(String, primary_key=True, default=gen_uuid)
    medication_id = Column(String, ForeignKey("medications.id", ondelete="CASCADE"), nullable=False)
    care_plan_id = Column(String, ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False)
    day_number = Column(Integer, nullable=False, default=1)
    slot = Column(String, nullable=False)  # morning | afternoon | evening | night | as_needed
    confirmed_clock_time = Column(String, nullable=True)
    status = Column(String, nullable=False, default="pending")  # pending | taken | missed
    taken_at = Column(DateTime, nullable=True)

    medication = relationship("Medication", back_populates="reminders")
    care_plan = relationship("CarePlan", back_populates="reminders")


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(String, primary_key=True, default=gen_uuid)
    care_plan_id = Column(String, ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False)
    department_or_doctor = Column(String, nullable=False)
    appointment_date = Column(String, nullable=False)
    appointment_time = Column(String, nullable=True)
    location = Column(String, nullable=True)
    purpose = Column(Text, nullable=True)
    original_line = Column(Text, nullable=False)
    needs_confirmation = Column(Boolean, default=False, nullable=False)

    care_plan = relationship("CarePlan", back_populates="appointments")


class WarningSign(Base):
    __tablename__ = "warning_signs"

    id = Column(String, primary_key=True, default=gen_uuid)
    care_plan_id = Column(String, ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False)
    severity = Column(String, nullable=False)  # RED | ORANGE | BLUE
    title = Column(String, nullable=False)
    simple_instruction = Column(Text, nullable=False)
    original_line = Column(Text, nullable=False)
    action_required = Column(Text, nullable=False)

    care_plan = relationship("CarePlan", back_populates="warning_signs")


class Caregiver(Base):
    __tablename__ = "caregivers"

    id = Column(String, primary_key=True, default=gen_uuid)
    patient_id = Column(String, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    caregiver_name = Column(String, nullable=False)
    relationship_label = Column(String, nullable=False)
    access_code = Column(String, nullable=False)
    can_acknowledge_schedule = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    patient = relationship("Patient", back_populates="caregivers")


class VerificationReport(Base):
    __tablename__ = "verification_reports"

    id = Column(String, primary_key=True, default=gen_uuid)
    care_plan_id = Column(String, ForeignKey("care_plans.id", ondelete="CASCADE"), nullable=False)
    language_code = Column(String, nullable=False, default="en")
    overall_status = Column(String, nullable=False)
    checks_json = Column(JSON, nullable=False, default=list)
    discrepancies_json = Column(JSON, nullable=False, default=list)
    side_by_side_json = Column(JSON, nullable=False, default=list)
    disclaimer = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    care_plan = relationship("CarePlan", back_populates="verification_reports")

