import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, FileCheck2, ShieldAlert, ShieldCheck, XCircle, HelpCircle } from 'lucide-react';
import { api } from '../api/client';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { useCare } from '../context/CareContext';

export const VerificationPage: React.FC = () => {
  const { activeBundle, setActiveBundle, notify } = useCare();
  const [acknowledging, setAcknowledging] = useState(false);

  if (!activeBundle) {
    return <EmptyPlanState title="No Fidelity Report Loaded" />;
  }

  const { care_plan, verification_reports, extracted_info } = activeBundle;
  const englishReport = verification_reports.find((r) => r.language_code === 'en') || verification_reports[0];
  const translationReports = verification_reports.filter((r) => r.language_code !== 'en');
  const hasFailedChecks = Boolean(englishReport?.checks?.some((c) => c.status === 'FAIL'));

  const handleAcknowledgeAndPublish = async () => {
    setAcknowledging(true);
    try {
      const updated = await api.acknowledgeAmbiguities(care_plan.id, 'Patient / Caregiver Review');
      setActiveBundle(updated);
      notify('success', 'Ambiguities reviewed and care plan published.');
    } catch (err: any) {
      notify('error', err?.message || 'Could not publish care plan.');
    } finally {
      setAcknowledging(false);
    }
  };

  const statusBadge = (status: string) => {
    if (status === 'PASS' || status === 'VERIFIED') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emeraldcare-50 text-emeraldcare-700 border border-emeraldcare-600/30 text-xs font-extrabold">
          <CheckCircle2 className="w-3.5 h-3.5" /> {status}
        </span>
      );
    }
    if (status === 'FAIL') {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-red-50 text-red-800 border border-red-400 text-xs font-extrabold">
          <XCircle className="w-3.5 h-3.5" /> FAIL
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 text-amber-900 border border-amber-400 text-xs font-extrabold">
        <HelpCircle className="w-3.5 h-3.5" /> {status}
      </span>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="rounded-3xl bg-skycare-50 border border-skycare-200 p-6 sm:p-8 shadow-soft">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-tealcare-600 text-white text-xs font-extrabold uppercase">
              <ShieldCheck className="w-4 h-4" /> AI Medical Fidelity Engine
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900">
              Source Verification & Comparison Report
            </h1>
            <p className="text-base font-semibold text-navy-700">
              Overall Status: <span className="text-navy-900">{englishReport?.overall_status}</span>
            </p>
          </div>

          <div className="flex flex-wrap gap-3">
            {hasFailedChecks ? (
              <span className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-red-600 text-white font-extrabold text-sm">
                <XCircle className="w-4 h-4" />
                Discrepancies Detected — Cannot Verify
              </span>
            ) : care_plan.status !== 'published' ? (
              <button
                type="button"
                disabled={acknowledging}
                onClick={handleAcknowledgeAndPublish}
                className="px-5 py-3 rounded-xl bg-amber-600 text-white font-extrabold text-sm hover:bg-amber-700 shadow-sm"
              >
                {acknowledging ? 'Confirming...' : 'I Reviewed Unresolved Items — Publish Plan'}
              </button>
            ) : (
              <Link
                to="/care-plan"
                className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-emeraldcare-600 text-white font-extrabold text-sm hover:bg-emeraldcare-700"
              >
                <FileCheck2 className="w-4 h-4" />
                Care Plan Published — View Plan
              </Link>
            )}
          </div>
        </div>

        {/* Non-Clinical Guarantee Disclaimer */}
        <div className="mt-5 rounded-xl bg-white border border-slate-200 p-4 text-sm text-navy-800 font-medium">
          <strong>Safety Disclaimer:</strong> {englishReport?.disclaimer}
        </div>
      </div>

      {/* Discrepancies / Ambiguities Gate */}
      {(extracted_info.unresolved_ambiguities.length > 0 || (englishReport?.discrepancies?.length || 0) > 0) && (
        <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-6 space-y-3">
          <div className="flex items-center gap-2 font-extrabold text-amber-950 text-lg">
            <ShieldAlert className="w-6 h-6 text-amber-700" />
            Highlighted Ambiguities & Items Requiring Professional Confirmation
          </div>
          <div className="grid gap-3">
            {extracted_info.unresolved_ambiguities.map((a, idx) => (
              <div key={idx} className="bg-white rounded-xl p-4 border border-amber-200">
                <div className="font-extrabold text-navy-900">{a.item_name}</div>
                <div className="text-sm text-navy-800 mt-0.5">{a.issue}</div>
                <div className="text-sm font-bold text-amber-800 mt-1">{a.recommendation}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 10-Criteria Fidelity Checklist */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-4">
        <h2 className="text-xl font-extrabold text-navy-900">10-Point Source Preservation Checks</h2>
        <div className="grid md:grid-cols-2 gap-3">
          {englishReport?.checks.map((chk, idx) => (
            <div key={idx} className="rounded-xl border border-slate-200 p-4 flex items-start justify-between gap-3">
              <div>
                <div className="font-bold text-navy-900 text-sm">{chk.criterion}</div>
                <p className="text-xs text-navy-700 mt-1">{chk.details}</p>
              </div>
              {statusBadge(chk.status)}
            </div>
          ))}
        </div>
      </section>

      {/* Side-by-Side Comparison */}
      <section className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-6 shadow-soft space-y-4">
        <h2 className="text-xl font-extrabold text-navy-900">
          Original Discharge Summary vs. Generated Patient Care Plan
        </h2>

        {/* Mobile Card View (< md) */}
        <div className="md:hidden space-y-3">
          {englishReport?.side_by_side.map((row, i) => (
            <div key={i} className="rounded-xl border border-slate-200 p-4 space-y-2.5 bg-white">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-extrabold uppercase tracking-wide text-tealcare-700">
                  {row.category}
                </span>
                {statusBadge(row.preservation_status)}
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
                <div className="text-[11px] font-bold uppercase text-slate-500 mb-1">Original Instruction</div>
                <div className="font-mono text-xs text-navy-800 break-words">{row.original_instruction}</div>
              </div>
              <div>
                <div className="text-[11px] font-bold uppercase text-tealcare-700 mb-1">Simplified Output</div>
                <div className="text-sm font-medium text-navy-900 break-words">{row.simplified_instruction}</div>
                {row.note && <div className="text-xs text-slate-600 mt-1 break-words">{row.note}</div>}
              </div>
            </div>
          ))}
        </div>

        {/* Desktop/Tablet Table View (>= md) */}
        <div className="hidden md:block overflow-x-auto border border-slate-200 rounded-xl">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 border-b border-slate-200">
              <tr>
                <th className="p-3.5 font-extrabold text-navy-900">Section</th>
                <th className="p-3.5 font-extrabold text-navy-900">Original Discharge Instruction</th>
                <th className="p-3.5 font-extrabold text-navy-900">Simplified Care Plan Output</th>
                <th className="p-3.5 font-extrabold text-navy-900">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {englishReport?.side_by_side.map((row, i) => (
                <tr key={i} className="align-top">
                  <td className="p-3.5 font-bold text-tealcare-700 whitespace-nowrap">{row.category}</td>
                  <td className="p-3.5 font-mono text-xs text-navy-800 bg-slate-50/60 break-words">{row.original_instruction}</td>
                  <td className="p-3.5 text-navy-900 break-words">
                    <div className="font-medium">{row.simplified_instruction}</div>
                    {row.note && <div className="text-xs text-slate-500 mt-1">{row.note}</div>}
                  </td>
                  <td className="p-3.5 whitespace-nowrap">{statusBadge(row.preservation_status)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Translation Fidelity Reports if any */}
      {translationReports.length > 0 && (
        <section className="rounded-2xl border border-skycare-200 bg-skycare-50 p-6 space-y-4">
          <h2 className="text-xl font-extrabold text-navy-900">Multilingual Translation Fidelity Reports</h2>
          <p className="text-sm text-navy-700">
            Translation confidence is checked separately from clinical accuracy. Medicine names, numerical dosages, and
            dates must remain preserved in every language.
          </p>
          <div className="grid md:grid-cols-2 gap-4">
            {translationReports.map((tr) => (
              <div key={tr.id} className="rounded-xl bg-white border border-skycare-200 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-extrabold text-navy-900 uppercase">Language: {tr.language_code}</span>
                  {statusBadge(tr.has_unresolved_ambiguities ? 'UNVERIFIED' : 'PASS')}
                </div>
                <p className="text-xs font-semibold text-tealcare-700">{tr.overall_status}</p>
                <div className="space-y-1.5 pt-1">
                  {tr.checks.map((c, idx) => (
                    <div key={idx} className="flex items-center justify-between text-xs border-t border-slate-100 pt-1.5">
                      <span className="text-navy-800">{c.criterion}</span>
                      <span className="font-extrabold text-emeraldcare-700">{c.status}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

