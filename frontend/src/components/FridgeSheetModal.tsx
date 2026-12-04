import React, { useEffect, useState } from 'react';
import { Download, Printer, X, Pill, Utensils, Activity, AlertOctagon, Calendar, Phone } from 'lucide-react';
import { CarePlanBundle } from '../types/carebridge';
import { api } from '../api/client';
import { useCare } from '../context/CareContext';

interface Props {
  bundle: CarePlanBundle;
  open: boolean;
  onClose: () => void;
}

function coreDrugToken(name: string): string {
  return name
    .trim()
    .replace(/^\d+[.)]\s*/, '')
    .replace(/^(Tab\.|Cap\.|Inj\.|Syp\.|Drop)\s*/i, '')
    .split(/\s+/)[0]
    .toLowerCase();
}

export const FridgeSheetModal: React.FC<Props> = ({ bundle, open, onClose }) => {
  const { notify } = useCare();
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const { patient, care_plan, medications, extracted_info, warning_signs, appointments, verification_reports } = bundle;
  const enReport = verification_reports.find((r) => r.language_code === 'en') || verification_reports[0];
  const ambigs = extracted_info.unresolved_ambiguities || [];
  const hasUnresolved =
    care_plan.status !== 'published' ||
    Boolean(enReport?.has_unresolved_ambiguities) ||
    ambigs.length > 0 ||
    medications.some((m) => m.needs_confirmation);

  const sideBySideMap = new Map(
    (enReport?.side_by_side || [])
      .filter((r) => r.category === 'Medication')
      .map((r) => [r.original_instruction.trim().toLowerCase(), r])
  );

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      await api.downloadFridgeSheetPdf(care_plan.id, patient.full_name);
      notify('success', 'Downloaded Fridge Sheet PDF.');
    } catch (err: any) {
      notify('error', err?.message || 'Could not download PDF.');
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="fridge-sheet-modal-title"
      className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-2 sm:p-4"
    >
      <div className="bg-white rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col shadow-2xl border border-slate-200 overflow-hidden">
        {/* Sticky Toolbar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-4 sm:px-6 py-3.5 bg-slate-50 border-b border-slate-200 shrink-0 no-print">
          <div className="min-w-0">
            <h2 id="fridge-sheet-modal-title" className="text-base sm:text-lg font-extrabold text-navy-900">
              One-Page Printable Fridge Sheet
            </h2>
            <p className="text-xs sm:text-sm text-navy-700">
              Designed with large, high-contrast text to place on your refrigerator.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              disabled={downloading}
              onClick={handleDownloadPdf}
              className="flex-1 sm:flex-none min-h-[44px] inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-tealcare-600 text-white font-bold text-sm hover:bg-tealcare-700 disabled:opacity-60"
            >
              <Download className="w-4 h-4" aria-hidden="true" />
              {downloading ? 'Preparing PDF...' : 'Download PDF'}
            </button>
            <button
              type="button"
              onClick={() => window.print()}
              className="flex-1 sm:flex-none min-h-[44px] inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-navy-900 text-white font-bold text-sm hover:bg-navy-800"
            >
              <Printer className="w-4 h-4" aria-hidden="true" />
              Print Sheet
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close fridge sheet"
              className="min-h-[44px] min-w-[44px] inline-flex items-center justify-center rounded-xl border border-slate-300 hover:bg-slate-100"
            >
              <X className="w-5 h-5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Scrollable Printable Sheet */}
        <div id="fridge-sheet-printable" className="p-4 sm:p-8 space-y-5 bg-white text-navy-900 overflow-y-auto">
          <div className="flex flex-wrap items-start justify-between gap-4 border-b-2 border-tealcare-600 pb-4">
            <div>
              <div className="text-xs font-extrabold uppercase tracking-wider text-tealcare-700">
                CAREBRIDGE AI • RECOVERY FRIDGE SHEET {care_plan.is_demo ? '• DEMO DATA' : ''}{' '}
                {hasUnresolved ? '• REVIEW REQUIRED (NOT FINAL)' : '• SOURCE VERIFIED'}
              </div>
              <h1 className="text-2xl font-extrabold text-navy-900 mt-1">{patient.full_name}</h1>
              <p className="text-base font-semibold text-navy-700">{patient.primary_condition}</p>
            </div>
            <div className="bg-skycare-50 border border-skycare-200 rounded-xl px-4 py-3 text-sm space-y-1">
              <div>
                <strong>Discharge Date:</strong> {patient.discharge_date || 'Not specified'}
              </div>
              <div className="flex items-center gap-1.5">
                <Phone className="w-4 h-4 text-tealcare-700" />
                <strong>Hospital Contact:</strong>{' '}
                {patient.hospital_contact || 'Not listed in discharge summary'}
              </div>
            </div>
          </div>

          {hasUnresolved && (
            <div className="rounded-xl border-2 border-amber-500 bg-amber-50 p-4 text-sm text-amber-950 font-semibold">
              <strong>IMPORTANT — UNRESOLVED INSTRUCTIONS REQUIRE HEALTHCARE PROFESSIONAL CONFIRMATION:</strong> This
              sheet is <strong>NOT</strong> a verified final care sheet. Do not assume conflicting durations or missing
              SOS dose limits.
            </div>
          )}

          {/* Medicine Schedule: Mobile Cards + Desktop/Print Table */}
          <div>
            <h3 className="flex items-center gap-2 text-lg font-extrabold text-navy-900 mb-2">
              <Pill className="w-5 h-5 text-tealcare-600" aria-hidden="true" /> Daily Medicines & Duration
            </h3>

            {/* Mobile Cards (< md, hidden during print) */}
            <div className="md:hidden print:hidden space-y-3">
              {medications.map((m) => {
                const sbs = sideBySideMap.get((m.original_line || '').trim().toLowerCase());
                const medToken = coreDrugToken(m.name);
                const matchingAmbigs = ambigs.filter(
                  (a) => medToken && medToken === coreDrugToken(a.item_name)
                );
                const combinedReason = [m.confirmation_reason, sbs?.note, ...matchingAmbigs.map((a) => a.issue)]
                  .filter(Boolean)
                  .join(' ');
                const isUnresolved = Boolean(
                  m.needs_confirmation ||
                    sbs?.preservation_status === 'NEEDS_CONFIRMATION' ||
                    sbs?.preservation_status === 'UNVERIFIED' ||
                    matchingAmbigs.length > 0
                );
                const hasConflict = /conflict/i.test(combinedReason);
                const isSosMissingLimit =
                  /\b(sos|prn)\b|when needed|as needed/i.test(`${m.frequency} ${m.original_line}`) && isUnresolved;

                return (
                  <div
                    key={m.id}
                    className={`rounded-xl border p-3.5 space-y-2 text-sm ${
                      isUnresolved ? 'border-amber-400 bg-amber-50/70' : 'border-slate-200 bg-white'
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="font-extrabold text-navy-900">
                        {m.name} <span className="text-tealcare-700">({m.dosage})</span>
                      </div>
                      {isUnresolved ? (
                        <span className="px-2 py-0.5 rounded bg-amber-600 text-white text-[10px] font-extrabold">
                          NEEDS CONFIRMATION
                        </span>
                      ) : (
                        <span className="px-2 py-0.5 rounded bg-emeraldcare-50 text-emeraldcare-700 text-[10px] font-extrabold">
                          VERIFIED
                        </span>
                      )}
                    </div>
                    <div>
                      <strong>Schedule:</strong> {m.frequency}
                    </div>
                    {isSosMissingLimit && (
                      <div className="text-xs text-amber-900 font-bold">
                        Maximum daily dose and repeat interval require healthcare professional confirmation.
                      </div>
                    )}
                    <div>
                      <strong>Food:</strong> {m.food_instruction}
                    </div>
                    <div>
                      <strong>Duration:</strong>{' '}
                      {hasConflict || isUnresolved ? (
                        <span className="text-xs font-bold text-red-800">{combinedReason || m.duration}</span>
                      ) : (
                        m.duration
                      )}
                    </div>
                    {m.original_line && (
                      <div className="text-[11px] font-mono text-slate-600 break-words">Source: {m.original_line}</div>
                    )}
                  </div>
                );
              })}
            </div>

            {/* Desktop & Printable Table */}
            <div className="hidden md:block print:block overflow-x-auto border border-slate-300 rounded-xl">
              <table className="w-full text-left text-sm">
                <thead className="bg-tealcare-600 text-white">
                  <tr>
                    <th className="p-3 font-bold">Medicine & Dose</th>
                    <th className="p-3 font-bold">Schedule</th>
                    <th className="p-3 font-bold">Food Instruction</th>
                    <th className="p-3 font-bold">Duration & Verification</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {medications.map((m) => {
                    const sbs = sideBySideMap.get((m.original_line || '').trim().toLowerCase());
                    const medToken = coreDrugToken(m.name);
                    const matchingAmbigs = ambigs.filter(
                      (a) => medToken && medToken === coreDrugToken(a.item_name)
                    );
                    const combinedReason = [m.confirmation_reason, sbs?.note, ...matchingAmbigs.map((a) => a.issue)]
                      .filter(Boolean)
                      .join(' ');
                    const isUnresolved = Boolean(
                      m.needs_confirmation ||
                        sbs?.preservation_status === 'NEEDS_CONFIRMATION' ||
                        sbs?.preservation_status === 'UNVERIFIED' ||
                        matchingAmbigs.length > 0
                    );
                    const hasConflict = /conflict/i.test(combinedReason);
                    const isSosMissingLimit =
                      /\b(sos|prn)\b|when needed|as needed/i.test(`${m.frequency} ${m.original_line}`) &&
                      isUnresolved;

                    return (
                      <tr key={m.id} className={isUnresolved ? 'bg-amber-50/70' : ''}>
                        <td className="p-3 font-bold align-top">
                          {isUnresolved && (
                            <span className="inline-block mb-1 px-2 py-0.5 rounded bg-amber-600 text-white text-[10px] font-extrabold">
                              NEEDS CONFIRMATION
                            </span>
                          )}
                          <div>
                            {m.name} <span className="text-tealcare-700">({m.dosage})</span>
                          </div>
                          {m.original_line && (
                            <div className="text-[11px] font-mono font-normal text-slate-600 mt-1">
                              Source: {m.original_line}
                            </div>
                          )}
                        </td>
                        <td className="p-3 font-medium align-top">
                          {m.frequency}
                          {isSosMissingLimit && (
                            <div className="text-xs text-amber-900 font-bold mt-1">
                              Maximum daily dose and repeat interval require healthcare professional confirmation.
                            </div>
                          )}
                          {Object.keys(m.specific_clock_times || {}).length > 0 && (
                            <div className="text-xs text-tealcare-700 font-bold mt-1">
                              Time: {Object.values(m.specific_clock_times).join(', ')}
                            </div>
                          )}
                        </td>
                        <td className="p-3 align-top">{m.food_instruction}</td>
                        <td className="p-3 font-semibold align-top">
                          {hasConflict ? (
                            <div className="text-xs text-red-800 font-bold space-y-1">
                              <div>[NEEDS CONFIRMATION]</div>
                              <div>{combinedReason}</div>
                            </div>
                          ) : isUnresolved &&
                            (m.duration.toLowerCase().includes('needs confirmation') ||
                              /duration/i.test(combinedReason)) ? (
                            <div className="text-xs text-amber-900 font-bold">
                              Duration requires healthcare professional confirmation. {combinedReason}
                            </div>
                          ) : (
                            <div>
                              {m.duration}
                              {!isUnresolved && (
                                <div className="text-[11px] text-emeraldcare-700 font-extrabold">VERIFIED</div>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Food & Activity */}
          <div className="grid sm:grid-cols-2 gap-4">
            <div className="rounded-xl border border-emeraldcare-600/40 bg-emeraldcare-50/50 p-4">
              <h4 className="flex items-center gap-2 font-extrabold text-navy-900 mb-2">
                <Utensils className="w-4 h-4 text-emeraldcare-600" /> Food Instructions
              </h4>
              <ul className="text-sm space-y-1.5 list-disc pl-4">
                {extracted_info.dietary_instructions.map((d, i) => (
                  <li key={i}>{d}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-xl border border-tealcare-600/40 bg-tealcare-50/50 p-4">
              <h4 className="flex items-center gap-2 font-extrabold text-navy-900 mb-2">
                <Activity className="w-4 h-4 text-tealcare-600" /> Activity Instructions
              </h4>
              <ul className="text-sm space-y-1.5 list-disc pl-4">
                {extracted_info.activity_restrictions.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* Warning Signs */}
          <div className="rounded-xl border-2 border-red-400 bg-red-50/50 p-4">
            <h4 className="flex items-center gap-2 font-extrabold text-red-900 mb-2">
              <AlertOctagon className="w-5 h-5 text-red-600" /> Emergency Warning Signs
            </h4>
            <div className="space-y-1.5 text-sm">
              {warning_signs.map((w) => (
                <div key={w.id} className="flex items-start gap-2">
                  <span
                    className={`px-2 py-0.5 rounded text-xs font-extrabold shrink-0 ${
                      w.severity === 'RED'
                        ? 'bg-red-600 text-white'
                        : w.severity === 'ORANGE'
                        ? 'bg-amber-600 text-white'
                        : 'bg-tealcare-600 text-white'
                    }`}
                  >
                    {w.severity}
                  </span>
                  <span>
                    <strong>{w.title}:</strong> {w.simple_instruction}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Next Appointment */}
          <div className="rounded-xl border border-skycare-200 bg-skycare-50 p-4 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-extrabold text-navy-900">
              <Calendar className="w-5 h-5 text-tealcare-700" /> Next Hospital Appointment:
            </div>
            <div className="text-sm font-bold text-navy-900">
              {appointments.length > 0
                ? appointments
                    .map((a) => {
                      const timeText =
                        a.appointment_time && !a.appointment_time.toLowerCase().includes('needs confirmation')
                          ? a.appointment_time
                          : 'Time not specified in source';
                      return `${a.department_or_doctor} — Date: ${a.appointment_date} • ${timeText}`;
                    })
                    .join(' | ')
                : 'Needs confirmation from healthcare professional.'}
            </div>
          </div>

          <p className="text-xs text-slate-500 text-center pt-1">
            CAREBRIDGE AI supports understanding of hospital discharge instructions and does not replace a healthcare
            professional.
          </p>
        </div>
      </div>
    </div>
  );
};

