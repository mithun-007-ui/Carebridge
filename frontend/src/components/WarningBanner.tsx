import React from 'react';
import { AlertOctagon, AlertTriangle, Info, Phone } from 'lucide-react';
import { WarningSign } from '../types/carebridge';

interface Props {
  warnings: WarningSign[];
  hospitalName?: string | null;
  hospitalContact?: string | null;
}

export const WarningBanner: React.FC<Props> = ({ warnings, hospitalName, hospitalContact }) => {
  const red = warnings.filter((w) => w.severity === 'RED');
  const orange = warnings.filter((w) => w.severity === 'ORANGE');
  const blue = warnings.filter((w) => w.severity === 'BLUE');

  return (
    <div className="space-y-4">
      {/* Emergency Information Card */}
      <div className="rounded-2xl border-2 border-red-300 bg-red-50/80 p-5 shadow-soft">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-xl bg-red-600 text-white shrink-0">
              <AlertOctagon className="w-6 h-6" />
            </div>
            <div>
              <h3 className="text-lg font-extrabold text-red-900">Emergency & Warning Guide</h3>
              <p className="text-sm text-red-800 font-medium">
                Warning levels come directly from your discharge summary and are never downgraded.
              </p>
            </div>
          </div>
          <div className="bg-white border border-red-200 rounded-xl px-4 py-2.5 text-sm">
            <div className="flex items-center gap-1.5 font-bold text-navy-900">
              <Phone className="w-4 h-4 text-red-600" />
              Hospital Contact
            </div>
            <div className="text-navy-700 font-semibold mt-0.5">
              {hospitalContact
                ? `${hospitalName ? hospitalName + ': ' : ''}${hospitalContact}`
                : 'Not provided in discharge summary — use your local emergency number.'}
            </div>
          </div>
        </div>
      </div>

      {/* RED Category */}
      {red.length > 0 && (
        <div className="rounded-2xl border-2 border-red-500 bg-red-50 p-5 space-y-3">
          <div className="flex items-center gap-2 text-red-900 font-extrabold text-base">
            <span className="px-2.5 py-1 rounded-lg bg-red-600 text-white text-xs tracking-wide">RED — IMMEDIATE CARE</span>
            Go to Emergency / Seek Immediate Medical Attention
          </div>
          <div className="grid gap-3">
            {red.map((w) => (
              <div key={w.id} className="bg-white rounded-xl p-4 border border-red-200">
                <div className="font-bold text-navy-900 text-base">{w.title}</div>
                <p className="text-navy-800 mt-1">{w.simple_instruction}</p>
                <div className="mt-2 text-sm font-bold text-red-700">Action: {w.action_required}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* ORANGE Category */}
      {orange.length > 0 && (
        <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-5 space-y-3">
          <div className="flex items-center gap-2 text-amber-950 font-extrabold text-base">
            <AlertTriangle className="w-5 h-5 text-amber-600" />
            <span className="px-2.5 py-1 rounded-lg bg-amber-600 text-white text-xs tracking-wide">ORANGE — PROMPT CONTACT</span>
            Contact Your Healthcare Professional Promptly
          </div>
          <div className="grid gap-3">
            {orange.map((w) => (
              <div key={w.id} className="bg-white rounded-xl p-4 border border-amber-200">
                <div className="font-bold text-navy-900 text-base">{w.title}</div>
                <p className="text-navy-800 mt-1">{w.simple_instruction}</p>
                <div className="mt-2 text-sm font-bold text-amber-800">Action: {w.action_required}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* BLUE Category */}
      {blue.length > 0 && (
        <div className="rounded-2xl border border-skycare-200 bg-skycare-50 p-5 space-y-3">
          <div className="flex items-center gap-2 text-navy-900 font-extrabold text-base">
            <Info className="w-5 h-5 text-tealcare-700" />
            <span className="px-2.5 py-1 rounded-lg bg-tealcare-600 text-white text-xs tracking-wide">BLUE — FOLLOW-UP</span>
            General Follow-Up Instructions
          </div>
          <div className="grid gap-3">
            {blue.map((w) => (
              <div key={w.id} className="bg-white rounded-xl p-4 border border-skycare-200">
                <div className="font-bold text-navy-900 text-base">{w.title}</div>
                <p className="text-navy-800 mt-1">{w.simple_instruction}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

