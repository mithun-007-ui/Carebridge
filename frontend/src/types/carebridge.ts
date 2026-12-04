export type LanguageCode = 'en' | 'ta' | 'te' | 'hi' | 'ml' | 'kn';

export interface LanguageOption {
  code: LanguageCode;
  name: string;
  native: string;
  speech_lang: string;
}

export interface UserInfo {
  id: string;
  email: string;
  full_name: string;
  role: string;
  preferred_language: LanguageCode;
}

export interface Medication {
  id: string;
  name: string;
  dosage: string;
  frequency: string;
  duration: string;
  duration_days: number | null;
  food_instruction: string;
  slots: string[];
  specific_clock_times: Record<string, string>;
  clock_time_source: string;
  simple_explanation: string;
  original_line: string;
  needs_confirmation: boolean;
  confirmation_reason: string | null;
}

export interface MedicineReminder {
  id: string;
  medication_id: string;
  day_number: number;
  slot: 'morning' | 'afternoon' | 'evening' | 'night' | 'as_needed';
  confirmed_clock_time: string | null;
  status: 'pending' | 'taken' | 'missed';
  taken_at: string | null;
}

export interface Appointment {
  id: string;
  department_or_doctor: string;
  appointment_date: string;
  appointment_time: string | null;
  location: string | null;
  purpose: string | null;
  original_line: string;
  needs_confirmation: boolean;
}

export interface WarningSign {
  id: string;
  severity: 'RED' | 'ORANGE' | 'BLUE';
  title: string;
  simple_instruction: string;
  original_line: string;
  action_required: string;
}

export interface FidelityCheck {
  criterion: string;
  status: 'PASS' | 'FAIL' | 'UNVERIFIED';
  details: string;
}

export interface SideBySideItem {
  category: string;
  original_instruction: string;
  simplified_instruction: string;
  preservation_status: 'VERIFIED' | 'NEEDS_CONFIRMATION' | 'UNVERIFIED';
  note?: string;
}

export interface VerificationReport {
  id: string;
  care_plan_id: string;
  language_code: string;
  overall_status: string;
  has_unresolved_ambiguities: boolean;
  checks: FidelityCheck[];
  discrepancies: string[];
  side_by_side: SideBySideItem[];
  disclaimer: string;
  created_at?: string;
}

export interface AmbiguityItem {
  field: string;
  item_name: string;
  issue: string;
  recommendation: string;
}

export interface TimelineDay {
  day_number: number;
  date_label: string;
  active_medications: {
    name: string;
    dosage: string;
    frequency: string;
    food_instruction: string;
    needs_confirmation: boolean;
  }[];
  dietary_instructions: string[];
  activity_restrictions: string[];
  appointments: Appointment[];
  documented_notes: string[];
}

export interface TranslatedPlanBundle {
  plan: {
    language_code: LanguageCode;
    language_name: string;
    summary: string;
    medications: Medication[];
    dietary_instructions: string[];
    activity_restrictions: string[];
    warning_signs: WarningSign[];
    appointments: Appointment[];
    translation_mode: string;
  };
  fidelity: VerificationReport;
}

export interface CarePlanBundle {
  care_plan: {
    id: string;
    title: string;
    summary_simple_english: string;
    reading_level: string;
    status: 'draft' | 'needs_review' | 'published';
    ambiguities_acknowledged: boolean;
    translations: Record<string, TranslatedPlanBundle>;
    daily_timeline: TimelineDay[];
    is_demo: boolean;
    created_at: string | null;
    disclaimer: string;
  };
  patient: {
    id: string;
    full_name: string;
    age: number | null;
    gender: string | null;
    primary_condition: string | null;
    discharge_date: string | null;
    hospital_name: string | null;
    hospital_contact: string | null;
    is_demo: boolean;
  };
  document: {
    id: string;
    filename: string;
    file_type: string;
    extraction_method: string;
    raw_text: string;
    is_demo: boolean;
  };
  extracted_info: {
    diagnosis: string;
    procedures: string[];
    allergies: string[];
    dietary_instructions: string[];
    activity_restrictions: string[];
    unresolved_ambiguities: AmbiguityItem[];
    ai_mode: string;
  };
  medications: Medication[];
  reminders: MedicineReminder[];
  appointments: Appointment[];
  warning_signs: WarningSign[];
  verification_reports: VerificationReport[];
  caregivers: {
    id: string;
    caregiver_name: string;
    relationship: string;
    access_code_hint: string;
    access_code: string | null;
  }[];
}

export interface DemoSample {
  id: string;
  slug: string;
  title: string;
  category: string;
  badge: string;
  short_description: string;
  raw_text: string;
}

