import React, { useState } from 'react';
import {
  Activity,
  Calendar,
  FileText,
  Globe,
  Pill,
  Printer,
  ShieldAlert,
  ShieldCheck,
  Utensils,
} from 'lucide-react';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { FridgeSheetModal } from '../components/FridgeSheetModal';
import { WarningBanner } from '../components/WarningBanner';
import { LANGUAGES, useCare } from '../context/CareContext';
import { LanguageCode } from '../types/carebridge';

export const CarePlanPage: React.FC = () => {
  const { activeBundle, language, setLanguage, translating } = useCare();
  const [fridgeOpen, setFridgeOpen] = useState(false);

  if (!activeBundle) {
    return <EmptyPlanState title="No Care Plan Generated Yet" />;
  }

  const { care_plan, patient, extracted_info, medications, warning_signs, appointments } = activeBundle;
  const translated = language !== 'en' ? care_plan.translations?.[language] : null;

  const displaySummary = translated ? translated.plan.summary : care_plan.summary_simple_english;
  const displayMeds = translated ? translated.plan.medications : medications;
  const displayDiet = translated ? translated.plan.dietary_instructions : extracted_info.dietary_instructions;
  const displayActivity = translated ? translated.plan.activity_restrictions : extracted_info.activity_restrictions;
  const displayWarnings = translated ? translated.plan.warning_signs : warning_signs;
  const displayAppts = translated ? translated.plan.appointments : appointments;

  return (
    <div className="space-y-6">
      {/* Header & Language Switcher */}
      <div className="rounded-3xl bg-skycare-50 border border-skycare-200 p-6 sm:p-8 shadow-soft space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-2">
              <span className="px-3 py-1 rounded-full bg-tealcare-600 text-white text-xs font-extrabold uppercase">
                {care_plan.reading_level}
              </span>
              {care_plan.status !== 'published' && (
                <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold">
                  <ShieldAlert className="w-3.5 h-3.5" /> Draft Pending Ambiguity Review
                </span>
              )}
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">{care_plan.title}</h1>
            <p className="text-navy-700 font-medium mt-1">
              Diagnosis: <strong>{extracted_info.diagnosis}</strong> • Allergies:{' '}
              <strong>{extracted_info.allergies.join(', ') || 'None documented'}</strong>
            </p>
          </div>

          <button
            type="button"
            onClick={() => setFridgeOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-3.5 rounded-xl bg-tealcare-600 text-white font-extrabold text-sm hover:bg-tealcare-700 shadow-sm shrink-0"
          >
            <Printer className="w-4 h-4" />
            Printable Fridge Sheet / PDF
          </button>
        </div>

        {/* Language Pills */}
        <div className="bg-white rounded-2xl border border-skycare-200 p-4 space-y-2.5">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="flex items-center gap-2 text-sm font-extrabold text-navy-900">
              <Globe className="w-4 h-4 text-tealcare-700" />
              Read Care Plan in Your Preferred Language:
            </span>
            {translating && <span className="text-xs font-bold text-tealcare-700">Translating & verifying...</span>}
          </div>
          <div className="flex flex-wrap gap-2">
            {LANGUAGES.map((l) => (
              <button
                key={l.code}
                type="button"
                disabled={translating}
                onClick={() => setLanguage(l.code as LanguageCode)}
                className={`px-4 py-2 rounded-xl text-sm font-bold border transition ${
                  language === l.code
                    ? 'bg-tealcare-600 text-white border-tealcare-600'
                    : 'bg-slate-50 text-navy-800 border-slate-200 hover:bg-skycare-50'
                }`}
              >
                {l.native} ({l.name})
              </button>
            ))}
          </div>
          {translated && (
            <div className="flex items-center gap-2 text-xs font-bold text-emeraldcare-700 pt-1">
              <ShieldCheck className="w-4 h-4" />
              {translated.fidelity.overall_status} — Translation confidence is checked separately and is not a clinical
              accuracy guarantee.
            </div>
          )}
        </div>
      </div>

      {/* Plain Language Summary */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-2">
        <h2 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
          <FileText className="w-5 h-5 text-tealcare-600" />
          What Your Hospital Summary Means
        </h2>
        <p className="text-base sm:text-lg text-navy-800 leading-relaxed">{displaySummary}</p>
      </section>

      {/* Medicines Explained */}
      <section className="space-y-3">
        <h2 className="text-2xl font-extrabold text-navy-900 flex items-center gap-2">
          <Pill className="w-6 h-6 text-tealcare-600" />
          Your Medicines (Preserved Exactly as Written)
        </h2>
        <div className="grid md:grid-cols-2 gap-4">
          {displayMeds.map((m) => (
            <div
              key={m.id}
              className={`rounded-2xl border p-5 shadow-soft bg-white space-y-2.5 ${
                m.needs_confirmation ? 'border-amber-400 bg-amber-50/30' : 'border-slate-200'
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-lg font-extrabold text-navy-900">{m.name}</h3>
                  <div className="text-sm font-bold text-tealcare-700">
                    Dose: {m.dosage} • Duration: {m.duration}
                  </div>
                </div>
                {m.needs_confirmation && (
                  <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold">
                    Needs Confirmation
                  </span>
                )}
              </div>
              <p className="text-base text-navy-800">{m.simple_explanation}</p>
              <div className="text-xs text-slate-500 bg-slate-50 rounded-xl p-2.5 font-mono break-words">
                Source: {m.original_line}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Food & Activity */}
      <div className="grid md:grid-cols-2 gap-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h3 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
            <Utensils className="w-5 h-5 text-emeraldcare-600" /> Food & Diet Instructions
          </h3>
          <ul className="space-y-2 text-base text-navy-800 list-disc pl-5">
            {displayDiet.map((d, idx) => (
              <li key={idx}>{d}</li>
            ))}
          </ul>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h3 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
            <Activity className="w-5 h-5 text-tealcare-600" /> Activity & Rest Rules
          </h3>
          <ul className="space-y-2 text-base text-navy-800 list-disc pl-5">
            {displayActivity.map((a, idx) => (
              <li key={idx}>{a}</li>
            ))}
          </ul>
        </div>
      </div>

      {/* Appointments */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
        <h3 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
          <Calendar className="w-5 h-5 text-tealcare-700" /> Follow-Up Visits
        </h3>
        <div className="grid md:grid-cols-2 gap-3">
          {displayAppts.map((a) => (
            <div key={a.id} className="rounded-xl bg-skycare-50 border border-skycare-200 p-4">
              <div className="font-extrabold text-navy-900">{a.department_or_doctor}</div>
              <div className="text-sm font-bold text-tealcare-700 mt-1">
                {a.appointment_date} •{' '}
                {a.appointment_time && !a.appointment_time.toLowerCase().includes('needs confirmation')
                  ? a.appointment_time
                  : 'Time not specified in source'}
              </div>
              {a.location && <div className="text-sm text-navy-700 mt-1">{a.location}</div>}
              {a.purpose && <div className="text-sm text-navy-800 mt-1">{a.purpose}</div>}
            </div>
          ))}
        </div>
      </section>

      {/* Warning Signs */}
      <WarningBanner
        warnings={displayWarnings}
        hospitalName={patient.hospital_name}
        hospitalContact={patient.hospital_contact}
      />

      <FridgeSheetModal bundle={activeBundle} open={fridgeOpen} onClose={() => setFridgeOpen(false)} />
    </div>
  );
};

