from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class UserRegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    role: str = "patient"
    preferred_language: str = "en"


class UserLoginRequest(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]


class MedicationItem(BaseModel):
    id: Optional[str] = None
    name: str
    dosage: str
    frequency: str
    duration: str
    duration_days: Optional[int] = None
    food_instruction: str
    slots: List[str] = Field(default_factory=list)
    specific_clock_times: Dict[str, str] = Field(default_factory=dict)
    clock_time_source: str = "not_specified"
    simple_explanation: str
    original_line: str
    needs_confirmation: bool = False
    confirmation_reason: Optional[str] = None


class AppointmentItem(BaseModel):
    id: Optional[str] = None
    department_or_doctor: str
    appointment_date: str
    appointment_time: Optional[str] = None
    location: Optional[str] = None
    purpose: Optional[str] = None
    original_line: str
    needs_confirmation: bool = False


class WarningSignItem(BaseModel):
    id: Optional[str] = None
    severity: str  # RED | ORANGE | BLUE
    title: str
    simple_instruction: str
    original_line: str
    action_required: str


class AmbiguityItem(BaseModel):
    field: str
    item_name: str
    issue: str
    recommendation: str = "Needs confirmation from healthcare professional."


class FidelityCheckItem(BaseModel):
    criterion: str
    status: str  # PASS | FAIL | UNVERIFIED
    details: str


class SideBySideComparisonItem(BaseModel):
    category: str
    original_instruction: str
    simplified_instruction: str
    preservation_status: str  # VERIFIED | NEEDS_CONFIRMATION | UNVERIFIED
    note: Optional[str] = None


class VerificationReportResponse(BaseModel):
    id: Optional[str] = None
    care_plan_id: str
    language_code: str
    overall_status: str
    has_unresolved_ambiguities: bool
    checks: List[FidelityCheckItem]
    discrepancies: List[str]
    side_by_side: List[SideBySideComparisonItem]
    disclaimer: str


class TranslateRequest(BaseModel):
    language_code: str  # en | ta | te | hi | ml | kn


class ReminderStatusUpdateRequest(BaseModel):
    status: str  # pending | taken | missed


class ClockTimeConfirmRequest(BaseModel):
    slot: str
    clock_time: str


class VoiceAskRequest(BaseModel):
    care_plan_id: str
    question: str
    language_code: str = "en"


class CaregiverVerifyRequest(BaseModel):
    care_plan_id: str
    access_code: str


class AcknowledgeAmbiguitiesRequest(BaseModel):
    acknowledged_by: str
    clinician_or_patient_note: Optional[str] = None

