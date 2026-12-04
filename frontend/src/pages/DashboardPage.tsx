import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  AlertOctagon,
  Calendar,
  CheckCircle2,
  Clock,
  FileText,
  Pill,
  Printer,
  ShieldAlert,
  ShieldCheck,
  Utensils,
} from 'lucide-react';
import { api } from '../api/client';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { FridgeSheetModal } from '../components/FridgeSheetModal';
import { WarningBanner } from '../components/WarningBanner';
import { useCare } from '../context/CareContext';

const SLOT_ORDER: Array<{ key: 'morning' | 'afternoon' | 'evening' | 'night' | 'as_needed'; label: string }> = [
  { key: 'morning', label: 'Morning' },
  { key: 'afternoon', label: 'Afternoon' },
  { key: 'evening', label: 'Evening' },
  { key: 'night', label: 'Night' },
  { key: 'as_needed', label: 'When Needed (SOS)' },
];

export const DashboardPage: React.FC = () => {
  const { activeBundle, refreshActiveBundle, notify } = useCare();
  const [fridgeOpen, setFridgeOpen] = useState(false);

  if (!activeBundle) {
    return <EmptyPlanState title="Your Patient Dashboard Is Ready" />;
  }

  const { patient, care_plan, medications, reminders, appointments, warning_signs, extracted_info } = activeBundle;

  const day1Reminders = reminders.filter((r) => r.day_number === 1);
  const takenCount = day1Reminders.filter((r) => r.status === 'taken').length;
  const progressPct = day1Reminders.length > 0 ? Math.round((takenCount / day1Reminders.length) * 100) : 0;

  const medById = Object.fromEntries(medications.map((m) => [m.id, m]));

  const toggleTaken = async (remId: string, currentStatus: string) => {
    const next = currentStatus === 'taken' ? 'pending' : 'taken';
    try {
      await api.updateReminderStatus(remId, next);
      await refreshActiveBundle();
      notify('success', next === 'taken' ? 'Marked medicine as taken.' : 'Reset to pending.');
    } catch (err: any) {
      notify('error', err?.message || 'Could not update reminder.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Patient Summary Header */}
      <div className="rounded-3xl bg-skycare-50 border border-skycare-200 p-5 sm:p-8 shadow-soft">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="space-y-2 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-3 py-1 rounded-full bg-tealcare-600 text-white text-xs font-extrabold uppercase">
                Patient Dashboard
              </span>
              {care_plan.is_demo && (
                <span className="px-3 py-1 rounded-full bg-amber-100 text-amber-900 border border-amber-300 text-xs font-extrabold">
                  DEMO DATA — SIMULATED PATIENT
                </span>
              )}
              <Link
                to="/verification"
                className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold ${
                  care_plan.status === 'published'
                    ? 'bg-emeraldcare-50 text-emeraldcare-700 border border-emeraldcare-600/30'
                    : 'bg-amber-50 text-amber-900 border border-amber-400'
                }`}
              >
                {care_plan.status === 'published' ? (
                  <ShieldCheck className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                ) : (
                  <ShieldAlert className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                )}
                {care_plan.status === 'published' ? 'Fidelity Verified' : 'Review Ambiguities Needed'}
              </Link>
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900 break-words">{patient.full_name}</h1>
            <p className="text-sm sm:text-base font-semibold text-navy-700 break-words">
              Condition: <span className="text-navy-900">{patient.primary_condition}</span> • Discharged:{' '}
              <span className="text-navy-900">{patient.discharge_date || 'Not specified'}</span>
            </p>
          </div>

          <div className="flex flex-col sm:flex-row flex-wrap gap-3 shrink-0">
            <button
              type="button"
              onClick={() => setFridgeOpen(true)}
              className="w-full sm:w-auto min-h-[48px] inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-tealcare-600 text-white font-bold text-sm hover:bg-tealcare-700 shadow-sm"
            >
              <Printer className="w-4 h-4" aria-hidden="true" />
              Fridge Sheet PDF
            </button>
            <Link
              to="/voice"
              className="w-full sm:w-auto min-h-[48px] inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-white border border-tealcare-600 text-tealcare-700 font-bold text-sm hover:bg-tealcare-50"
            >
              Listen to Care Plan
            </Link>
          </div>
        </div>

        {/* Responsive Quick Summary Stat Cards */}
        <div className="mt-5 grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-white rounded-2xl border border-skycare-200 p-3.5">
            <div className="text-xs font-bold text-slate-600">Prescribed Medicines</div>
            <div className="text-2xl font-extrabold text-navy-900 mt-0.5">{medications.length}</div>
          </div>
          <div className="bg-white rounded-2xl border border-skycare-200 p-3.5">
            <div className="text-xs font-bold text-slate-600">Today’s Doses Taken</div>
            <div className="text-2xl font-extrabold text-emeraldcare-700 mt-0.5">
              {takenCount}/{day1Reminders.length}
            </div>
          </div>
          <div className="bg-white rounded-2xl border border-skycare-200 p-3.5">
            <div className="text-xs font-bold text-slate-600">Follow-Up Visits</div>
            <div className="text-2xl font-extrabold text-tealcare-700 mt-0.5">{appointments.length}</div>
          </div>
          <div className="bg-white rounded-2xl border border-skycare-200 p-3.5">
            <div className="text-xs font-bold text-slate-600">Warning Alerts</div>
            <div className="text-2xl font-extrabold text-red-700 mt-0.5">{warning_signs.length}</div>
          </div>
        </div>

        {/* Visual Recovery Checklist Progress */}
        <div className="mt-4 bg-white rounded-2xl border border-skycare-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-bold text-navy-900 mb-2">
            <span>Today’s Medicine Checklist Progress</span>
            <span className="text-tealcare-700">
              {takenCount} of {day1Reminders.length} doses marked taken ({progressPct}%)
            </span>
          </div>
          <div className="w-full h-3.5 bg-slate-100 rounded-full overflow-hidden">
            <div
              className="h-full bg-emeraldcare-600 transition-all duration-300 rounded-full"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>
      </div>

      {/* Ambiguity Alert Banner if unresolved */}
      {extracted_info.unresolved_ambiguities.length > 0 && !care_plan.ambiguities_acknowledged && (
        <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <ShieldAlert className="w-6 h-6 text-amber-700 shrink-0 mt-0.5" />
            <div>
              <h2 className="font-extrabold text-amber-950">
                {extracted_info.unresolved_ambiguities.length} Item(s) Need Healthcare Professional Confirmation
              </h2>
              <p className="text-sm text-amber-900">
                The Fidelity Engine detected missing or unclear details in the discharge summary. Please review them
                before publishing your final care plan.
              </p>
            </div>
          </div>
          <Link
            to="/verification"
            className="px-5 py-2.5 rounded-xl bg-amber-600 text-white font-bold text-sm hover:bg-amber-700 shrink-0 text-center"
          >
            Review in Fidelity Engine
          </Link>
        </div>
      )}

      {/* Prominent Section: Today's Care Plan */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-extrabold text-navy-900 flex items-center gap-2">
            <Pill className="w-6 h-6 text-tealcare-600" />
            Today’s Care Plan
          </h2>
          <Link to="/medications" className="text-sm font-bold text-tealcare-700 hover:underline">
            Open Full Medicine Scheduler →
          </Link>
        </div>

        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4">
          {SLOT_ORDER.filter((s) => s.key !== 'as_needed' || day1Reminders.some((r) => r.slot === 'as_needed')).map(
            (slotObj) => {
              const slotRems = day1Reminders.filter((r) => r.slot === slotObj.key);
              return (
                <div key={slotObj.key} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft flex flex-col">
                  <div className="flex items-center justify-between mb-3 pb-2 border-b border-slate-100">
                    <h3 className="font-extrabold text-navy-900 text-lg">{slotObj.label}</h3>
                    <Clock className="w-4 h-4 text-tealcare-600" />
                  </div>
                  {slotRems.length === 0 ? (
                    <p className="text-sm text-slate-500">No medicines listed for {slotObj.label.toLowerCase()}.</p>
                  ) : (
                    <div className="space-y-3">
                      {slotRems.map((rem) => {
                        const med = medById[rem.medication_id];
                        if (!med) return null;
                        const isTaken = rem.status === 'taken';
                        return (
                          <div
                            key={rem.id}
                            className={`rounded-xl p-3 border transition ${
                              isTaken ? 'bg-emeraldcare-50 border-emeraldcare-600/40' : 'bg-slate-50 border-slate-200'
                            }`}
                          >
                            <div className="font-bold text-navy-900 text-sm">{med.name}</div>
                            <div className="text-xs font-semibold text-tealcare-700">
                              {med.dosage} • {med.food_instruction}
                            </div>
                            <div className="text-xs text-slate-600 mt-1">
                              {rem.confirmed_clock_time
                                ? `Time: ${rem.confirmed_clock_time}`
                                : 'No clock time in summary'}
                            </div>
                            <button
                              type="button"
                              onClick={() => toggleTaken(rem.id, rem.status)}
                              className={`mt-2.5 w-full py-2 rounded-lg text-xs font-extrabold inline-flex items-center justify-center gap-1.5 transition ${
                                isTaken
                                  ? 'bg-emeraldcare-600 text-white'
                                  : 'bg-white border border-tealcare-600 text-tealcare-700 hover:bg-tealcare-50'
                              }`}
                            >
                              <CheckCircle2 className="w-3.5 h-3.5" />
                              {isTaken ? 'Taken' : 'Mark as Taken'}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            }
          )}
        </div>
      </section>

      {/* Food, Activity, and Appointments */}
      <div className="grid lg:grid-cols-3 gap-5">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h3 className="flex items-center gap-2 text-lg font-extrabold text-navy-900">
            <Utensils className="w-5 h-5 text-emeraldcare-600" /> Food Instructions
          </h3>
          <ul className="space-y-2 text-sm text-navy-800 list-disc pl-5">
            {extracted_info.dietary_instructions.length > 0 ? (
              extracted_info.dietary_instructions.map((d, i) => <li key={i}>{d}</li>)
            ) : (
              <li>No specific food restrictions documented.</li>
            )}
          </ul>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h3 className="flex items-center gap-2 text-lg font-extrabold text-navy-900">
            <Activity className="w-5 h-5 text-tealcare-600" /> Activity Instructions
          </h3>
          <ul className="space-y-2 text-sm text-navy-800 list-disc pl-5">
            {extracted_info.activity_restrictions.length > 0 ? (
              extracted_info.activity_restrictions.map((a, i) => <li key={i}>{a}</li>)
            ) : (
              <li>No specific activity restrictions documented.</li>
            )}
          </ul>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h3 className="flex items-center gap-2 text-lg font-extrabold text-navy-900">
            <Calendar className="w-5 h-5 text-tealcare-700" /> Upcoming Appointments
          </h3>
          {appointments.length > 0 ? (
            <div className="space-y-3">
              {appointments.map((a) => (
                <div key={a.id} className="rounded-xl bg-skycare-50 border border-skycare-200 p-3.5 text-sm">
                  <div className="font-extrabold text-navy-900">{a.department_or_doctor}</div>
                  <div className="font-bold text-tealcare-700 mt-0.5">
                    {a.appointment_date} •{' '}
                    {a.appointment_time && !a.appointment_time.toLowerCase().includes('needs confirmation')
                      ? a.appointment_time
                      : 'Time not specified in source'}
                  </div>
                  {a.location && <div className="text-navy-700 text-xs mt-1">{a.location}</div>}
                  {a.purpose && <div className="text-navy-700 text-xs mt-1">{a.purpose}</div>}
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-navy-700">Needs confirmation from healthcare professional.</p>
          )}
        </div>
      </div>

      {/* Important Warnings Section */}
      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-2xl font-extrabold text-navy-900 flex items-center gap-2">
            <AlertOctagon className="w-6 h-6 text-red-600" />
            Important Warning Signs
          </h2>
          <Link to="/care-plan" className="inline-flex items-center gap-1.5 text-sm font-bold text-tealcare-700 hover:underline">
            <FileText className="w-4 h-4" /> Full Care Plan
          </Link>
        </div>
        <WarningBanner
          warnings={warning_signs}
          hospitalName={patient.hospital_name}
          hospitalContact={patient.hospital_contact}
        />
      </section>

      <FridgeSheetModal bundle={activeBundle} open={fridgeOpen} onClose={() => setFridgeOpen(false)} />
    </div>
  );
};

