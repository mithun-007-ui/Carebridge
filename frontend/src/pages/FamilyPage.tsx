import React, { useState } from 'react';
import { Calendar, Globe, Lock, Pill, Printer, ShieldCheck, Users } from 'lucide-react';
import { api } from '../api/client';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { FridgeSheetModal } from '../components/FridgeSheetModal';
import { WarningBanner } from '../components/WarningBanner';
import { LANGUAGES, useCare } from '../context/CareContext';
import { LanguageCode } from '../types/carebridge';

export const FamilyPage: React.FC = () => {
  const { activeBundle, language, setLanguage, notify } = useCare();
  const [accessCode, setAccessCode] = useState('');
  const [unlocked, setUnlocked] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [fridgeOpen, setFridgeOpen] = useState(false);

  if (!activeBundle) {
    return <EmptyPlanState title="Family Care Mode Needs a Care Plan" />;
  }

  const { care_plan, patient, medications, reminders, appointments, warning_signs, caregivers } = activeBundle;
  const isAuthorizedView = care_plan.is_demo || unlocked;

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    setVerifying(true);
    try {
      await api.verifyFamilyAccess(care_plan.id, accessCode);
      sessionStorage.setItem('carebridge_caregiver_code', accessCode.trim());
      setUnlocked(true);
      notify('success', 'Caregiver access verified.');
    } catch (err: any) {
      notify('error', err?.message || 'Invalid caregiver access code.');
    } finally {
      setVerifying(false);
    }
  };

  if (!isAuthorizedView) {
    return (
      <div className="max-w-lg mx-auto my-8 rounded-3xl border border-slate-200 bg-white p-8 shadow-soft space-y-5 text-center">
        <div className="w-14 h-14 mx-auto rounded-2xl bg-navy-900 text-white flex items-center justify-center">
          <Lock className="w-7 h-7" />
        </div>
        <h1 className="text-2xl font-extrabold text-navy-900">Caregiver Authorization Required</h1>
        <p className="text-sm text-navy-700">
          To protect real patient records, enter the family caregiver access code or sign in as an authorized caregiver.
          {caregivers[0]?.access_code_hint && (
            <span className="block mt-1 font-mono text-xs text-slate-500">
              Registered caregiver hint: {caregivers[0].access_code_hint}
            </span>
          )}
        </p>
        <form onSubmit={handleVerify} className="space-y-3">
          <input
            type="text"
            required
            value={accessCode}
            onChange={(e) => setAccessCode(e.target.value)}
            placeholder="Enter Caregiver Access Code (e.g. CARE-1234)"
            className="w-full px-4 py-3 rounded-xl border border-slate-300 text-center font-bold"
          />
          <button
            type="submit"
            disabled={verifying}
            className="w-full py-3.5 rounded-xl bg-tealcare-600 text-white font-extrabold hover:bg-tealcare-700"
          >
            {verifying ? 'Verifying...' : 'Unlock Family Care Dashboard'}
          </button>
        </form>
      </div>
    );
  }

  const translated = language !== 'en' ? care_plan.translations?.[language]?.plan : null;
  const displayMeds = translated ? translated.medications : medications;
  const displayWarnings = translated ? translated.warning_signs : warning_signs;
  const day1Reminders = reminders.filter((r) => r.day_number === 1);
  const takenCount = day1Reminders.filter((r) => r.status === 'taken').length;

  return (
    <div className="space-y-6">
      <div className="rounded-3xl bg-skycare-50 border border-skycare-200 p-6 sm:p-8 shadow-soft flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-navy-900 text-white text-xs font-extrabold uppercase">
            <Users className="w-3.5 h-3.5" /> Family Care Mode
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
            Caring for {patient.full_name}
          </h1>
          <p className="text-navy-700 font-semibold">
            {patient.primary_condition} • {takenCount} of {day1Reminders.length} today’s doses taken
          </p>
          {care_plan.is_demo && (
            <p className="text-xs font-bold text-amber-800">
              Simulated Demo Caregiver View (Demo Access Code: {caregivers[0]?.access_code || 'CARE-2026'})
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-white border border-skycare-200 rounded-xl px-3 py-2">
            <Globe className="w-4 h-4 text-tealcare-700" />
            <select
              aria-label="Caregiver translation language"
              value={language}
              onChange={(e) => setLanguage(e.target.value as LanguageCode)}
              className="bg-transparent text-sm font-bold"
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.native} ({l.name})
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={() => setFridgeOpen(true)}
            className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-tealcare-600 text-white font-extrabold text-sm hover:bg-tealcare-700"
          >
            <Printer className="w-4 h-4" />
            Print / Download Fridge Sheet
          </button>
        </div>
      </div>

      {/* Caregiver Overview Cards */}
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h2 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
            <Pill className="w-5 h-5 text-tealcare-600" /> Medicine Schedule Checklist
          </h2>
          <div className="space-y-2.5">
            {displayMeds.map((m) => (
              <div key={m.id} className="rounded-xl bg-slate-50 border border-slate-200 p-3.5">
                <div className="font-extrabold text-navy-900">
                  {m.name} ({m.dosage})
                </div>
                <div className="text-sm text-navy-700 mt-0.5">{m.simple_explanation}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-4">
          <h2 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
            <Calendar className="w-5 h-5 text-tealcare-700" /> Appointments & Allergies
          </h2>
          {appointments.map((a) => (
            <div key={a.id} className="rounded-xl bg-skycare-50 border border-skycare-200 p-4">
              <div className="font-extrabold text-navy-900">{a.department_or_doctor}</div>
              <div className="text-sm font-bold text-tealcare-700">
                {a.appointment_date} •{' '}
                {a.appointment_time && !a.appointment_time.toLowerCase().includes('needs confirmation')
                  ? a.appointment_time
                  : 'Time not specified in source'}
              </div>
              {a.location && <div className="text-xs text-navy-700 mt-1">{a.location}</div>}
            </div>
          ))}
          <div className="rounded-xl bg-emeraldcare-50 border border-emeraldcare-600/30 p-4 text-sm">
            <div className="font-extrabold text-emeraldcare-700 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" /> Documented Allergies
            </div>
            <div className="font-semibold text-navy-900 mt-1">
              {activeBundle.extracted_info.allergies.join(', ') || 'None documented'}
            </div>
          </div>
        </div>
      </div>

      <WarningBanner
        warnings={displayWarnings}
        hospitalName={patient.hospital_name}
        hospitalContact={patient.hospital_contact}
      />

      <FridgeSheetModal bundle={activeBundle} open={fridgeOpen} onClose={() => setFridgeOpen(false)} />
    </div>
  );
};

