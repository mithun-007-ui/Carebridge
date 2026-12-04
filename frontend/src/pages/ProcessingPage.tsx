import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, CheckCircle2, FileSearch, ShieldAlert, ShieldCheck } from 'lucide-react';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { useCare } from '../context/CareContext';

export const ProcessingPage: React.FC = () => {
  const { activeBundle } = useCare();

  if (!activeBundle) {
    return <EmptyPlanState title="No Processed Document Yet" />;
  }

  const { document, extracted_info, medications, warning_signs, appointments, verification_reports } = activeBundle;
  const latestReport = verification_reports[0];

  const steps = [
    {
      num: 'STEP 1',
      title: 'Document Text Extraction & OCR',
      detail: `Extracted from ${document.filename} using ${document.extraction_method}.`,
      done: true,
    },
    {
      num: 'STEP 2',
      title: 'Structured Clinical Extraction',
      detail: `Identified ${medications.length} medicine(s), ${warning_signs.length} warning sign(s), ${appointments.length} appointment(s), and allergies (${extracted_info.allergies.join(', ') || 'None listed'}).`,
      done: true,
    },
    {
      num: 'STEP 3',
      title: 'Plain English Simplification (Class 8)',
      detail: `Generated using ${extracted_info.ai_mode} without altering dosages or adding instructions.`,
      done: true,
    },
    {
      num: 'STEP 4',
      title: 'Recovery Plan & Schedule Generation',
      detail: 'Built Morning/Afternoon/Evening/Night slots and recovery timeline strictly from documented durations.',
      done: true,
    },
    {
      num: 'STEP 5',
      title: 'Medical Instruction Fidelity Check',
      detail: latestReport?.overall_status || 'Verification completed.',
      done: true,
    },
    {
      num: 'STEP 6',
      title: 'Side-by-Side Source Review Ready',
      detail:
        extracted_info.unresolved_ambiguities.length > 0
          ? `${extracted_info.unresolved_ambiguities.length} item(s) flagged as "Needs confirmation from healthcare professional."`
          : 'All extracted items matched source instructions.',
      done: true,
    },
  ];

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-navy-900 flex items-center gap-2.5">
            <FileSearch className="w-8 h-8 text-tealcare-600" />
            Document Processing Pipeline
          </h1>
          <p className="text-navy-700 mt-1">
            Review every automated extraction and safety step before opening your patient care plan.
          </p>
        </div>
        <Link
          to="/verification"
          className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-tealcare-600 text-white font-extrabold text-base hover:bg-tealcare-700 shadow-sm"
        >
          Open Medical Fidelity Report
          <ArrowRight className="w-5 h-5" />
        </Link>
      </div>

      {/* 6 Processing Steps */}
      <div className="grid md:grid-cols-2 gap-4">
        {steps.map((s) => (
          <div key={s.num} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft flex items-start gap-3.5">
            <CheckCircle2 className="w-6 h-6 text-emeraldcare-600 shrink-0 mt-0.5" />
            <div>
              <div className="text-xs font-extrabold uppercase tracking-wider text-tealcare-700">{s.num}</div>
              <h2 className="text-lg font-extrabold text-navy-900">{s.title}</h2>
              <p className="text-sm text-navy-700 mt-1">{s.detail}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Flagged Ambiguities */}
      {extracted_info.unresolved_ambiguities.length > 0 && (
        <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-6 space-y-3">
          <div className="flex items-center gap-2 font-extrabold text-amber-950 text-lg">
            <ShieldAlert className="w-6 h-6 text-amber-700" />
            Ambiguous or Missing Details Flagged (Never Assumed)
          </div>
          <div className="grid gap-3">
            {extracted_info.unresolved_ambiguities.map((amb, idx) => (
              <div key={idx} className="bg-white rounded-xl p-4 border border-amber-200">
                <div className="font-bold text-navy-900">{amb.item_name}</div>
                <div className="text-sm text-navy-700 mt-0.5">{amb.issue}</div>
                <div className="text-sm font-extrabold text-amber-800 mt-1">{amb.recommendation}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Side-by-side Original Raw Text & Simplified Summary */}
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:p-5 space-y-2 min-w-0">
          <h3 className="font-extrabold text-navy-900 text-base">Original Discharge Summary Text</h3>
          <pre className="whitespace-pre-wrap break-words text-xs font-mono text-navy-800 bg-white border border-slate-200 rounded-xl p-4 max-h-96 overflow-y-auto">
            {document.raw_text}
          </pre>
        </div>
        <div className="rounded-2xl border border-tealcare-600/30 bg-tealcare-50/40 p-4 sm:p-5 space-y-3 min-w-0">
          <h3 className="font-extrabold text-navy-900 text-base flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-tealcare-700 shrink-0" aria-hidden="true" />
            Simplified Patient Summary (Class 8 English)
          </h3>
          <p className="text-base text-navy-900 bg-white rounded-xl p-4 border border-tealcare-200 break-words">
            {activeBundle.care_plan.summary_simple_english}
          </p>
          <div className="flex flex-col sm:flex-row flex-wrap gap-3 pt-2">
            <Link
              to="/verification"
              className="w-full sm:w-auto text-center px-5 py-3 min-h-[46px] rounded-xl bg-navy-900 text-white font-bold text-sm hover:bg-navy-800"
            >
              Inspect 10-Point Fidelity Check
            </Link>
            <Link
              to="/dashboard"
              className="w-full sm:w-auto text-center px-5 py-3 min-h-[46px] rounded-xl bg-white border border-slate-300 text-navy-900 font-bold text-sm hover:bg-slate-50"
            >
              Go to Patient Dashboard
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

