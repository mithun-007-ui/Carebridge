-- CAREBRIDGE AI — PostgreSQL / Supabase Database Schema
-- Includes all 11 core tables, foreign key relationships, and Row-Level Security (RLS) policies.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. users
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('patient', 'caregiver', 'clinician', 'demo')),
    preferred_language TEXT NOT NULL DEFAULT 'en',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. patients
CREATE TABLE IF NOT EXISTS patients (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE CASCADE,
    full_name TEXT NOT NULL,
    age INTEGER,
    gender TEXT,
    primary_condition TEXT,
    discharge_date DATE,
    hospital_name TEXT,
    hospital_contact TEXT,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. discharge_documents
CREATE TABLE IF NOT EXISTS discharge_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    extraction_method TEXT NOT NULL,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. extracted_medical_information
CREATE TABLE IF NOT EXISTS extracted_medical_information (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id UUID NOT NULL REFERENCES discharge_documents(id) ON DELETE CASCADE,
    patient_info_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    diagnosis TEXT,
    procedures_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    allergies_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    dietary_instructions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    activity_restrictions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    unresolved_ambiguities_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_structured_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    ai_mode TEXT NOT NULL DEFAULT 'deterministic',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. care_plans
CREATE TABLE IF NOT EXISTS care_plans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    document_id UUID NOT NULL REFERENCES discharge_documents(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    summary_simple_english TEXT NOT NULL,
    reading_level TEXT NOT NULL DEFAULT 'Class 8 English',
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'needs_review', 'published')),
    ambiguities_acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    translations_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    daily_timeline_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. medications
CREATE TABLE IF NOT EXISTS medications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    care_plan_id UUID NOT NULL REFERENCES care_plans(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    dosage TEXT NOT NULL,
    frequency TEXT NOT NULL,
    duration TEXT NOT NULL,
    duration_days INTEGER,
    food_instruction TEXT NOT NULL,
    slots_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    specific_clock_times_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    clock_time_source TEXT NOT NULL DEFAULT 'not_specified',
    simple_explanation TEXT NOT NULL,
    original_line TEXT NOT NULL,
    needs_confirmation BOOLEAN NOT NULL DEFAULT FALSE,
    confirmation_reason TEXT
);

-- 7. medicine_reminders
CREATE TABLE IF NOT EXISTS medicine_reminders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    medication_id UUID NOT NULL REFERENCES medications(id) ON DELETE CASCADE,
    care_plan_id UUID NOT NULL REFERENCES care_plans(id) ON DELETE CASCADE,
    day_number INTEGER NOT NULL DEFAULT 1,
    slot TEXT NOT NULL CHECK (slot IN ('morning', 'afternoon', 'evening', 'night', 'as_needed')),
    confirmed_clock_time TEXT,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'taken', 'missed')),
    taken_at TIMESTAMPTZ
);

-- 8. appointments
CREATE TABLE IF NOT EXISTS appointments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    care_plan_id UUID NOT NULL REFERENCES care_plans(id) ON DELETE CASCADE,
    department_or_doctor TEXT NOT NULL,
    appointment_date TEXT NOT NULL,
    appointment_time TEXT,
    location TEXT,
    purpose TEXT,
    original_line TEXT NOT NULL,
    needs_confirmation BOOLEAN NOT NULL DEFAULT FALSE
);

-- 9. warning_signs
CREATE TABLE IF NOT EXISTS warning_signs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    care_plan_id UUID NOT NULL REFERENCES care_plans(id) ON DELETE CASCADE,
    severity TEXT NOT NULL CHECK (severity IN ('RED', 'ORANGE', 'BLUE')),
    title TEXT NOT NULL,
    simple_instruction TEXT NOT NULL,
    original_line TEXT NOT NULL,
    action_required TEXT NOT NULL
);

-- 10. caregivers
CREATE TABLE IF NOT EXISTS caregivers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    caregiver_name TEXT NOT NULL,
    relationship TEXT NOT NULL,
    access_code TEXT NOT NULL,
    can_acknowledge_Schedule BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 11. verification_reports
CREATE TABLE IF NOT EXISTS verification_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    care_plan_id UUID NOT NULL REFERENCES care_plans(id) ON DELETE CASCADE,
    language_code TEXT NOT NULL DEFAULT 'en',
    overall_status TEXT NOT NULL,
    checks_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    discrepancies_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    side_by_side_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    disclaimer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Row-Level Security (RLS) for Supabase
ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
ALTER TABLE discharge_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE care_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE medications ENABLE ROW LEVEL SECURITY;
ALTER TABLE medicine_reminders ENABLE ROW LEVEL SECURITY;
ALTER TABLE appointments ENABLE ROW LEVEL SECURITY;
ALTER TABLE warning_signs ENABLE ROW LEVEL SECURITY;
ALTER TABLE caregivers ENABLE ROW LEVEL SECURITY;
ALTER TABLE verification_reports ENABLE ROW LEVEL SECURITY;

-- Example RLS Policies: Patient owns their record, or authorized caregiver has access, or record is public demo
CREATE POLICY patients_owner_or_demo ON patients
    FOR SELECT USING (is_demo = TRUE OR auth.uid() = user_id);

CREATE POLICY care_plans_access ON care_plans
    FOR SELECT USING (
        is_demo = TRUE
        OR EXISTS (SELECT 1 FROM patients p WHERE p.id = care_plans.patient_id AND p.user_id = auth.uid())
        OR EXISTS (SELECT 1 FROM caregivers c WHERE c.patient_id = care_plans.patient_id AND c.user_id = auth.uid())
    );

