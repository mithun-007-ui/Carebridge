import React from 'react';
import { AlertOctagon, AlertTriangle, Info, Phone } from 'lucide-react';
import { WarningSign } from '../types/carebridge';

interface Props {
  warnings: WarningSign[];
  hospitalName?: string | null;
  hospitalContact?: string | null;
}

interface SeverityGroupConfig {
  severity: 'RED' | 'ORANGE' | 'BLUE';
  badgeLabel: string;
  heading: string;
  containerClass: string;
  headingClass: string;
  badgeClass: string;
  cardBorderClass: string;
  actionClass: string;
  showAction: boolean;
  icon: React.ReactNode;
}

const SEVERITY_GROUPS: SeverityGroupConfig[] = [
  {
    severity: 'RED',
    badgeLabel: 'RED — IMMEDIATE CARE',
    heading: 'Go to Emergency / Seek Immediate Medical Attention',
    containerClass: 'rounded-2xl border-2 border-red-500 bg-red-50 p-5 space-y-3',
    headingClass: 'flex items-center gap-2 text-red-900 font-extrabold text-base',
    badgeClass: 'px-2.5 py-1 rounded-lg bg-red-600 text-white text-xs tracking-wide',
    cardBorderClass: 'border-red-200',
    actionClass: 'text-red-700',
    showAction: true,
    icon: null,
  },
  {
    severity: 'ORANGE',
    badgeLabel: 'ORANGE — PROMPT CONTACT',
    heading: 'Contact Your Healthcare Professional Promptly',
    containerClass: 'rounded-2xl border-2 border-amber-400 bg-amber-50 p-5 space-y-3',
    headingClass: 'flex items-center gap-2 text-amber-950 font-extrabold text-base',
    badgeClass: 'px-2.5 py-1 rounded-lg bg-amber-600 text-white text-xs tracking-wide',
    cardBorderClass: 'border-amber-200',
    actionClass: 'text-amber-800',
    showAction: true,
    icon: <AlertTriangle className="w-5 h-5 text-amber-600" />,
  },
  {
    severity: 'BLUE',
    badgeLabel: 'BLUE — FOLLOW-UP',
    heading: 'General Follow-Up Instructions',
    containerClass: 'rounded-2xl border border-skycare-200 bg-skycare-50 p-5 space-y-3',
    headingClass: 'flex items-center gap-2 text-navy-900 font-extrabold text-base',
    badgeClass: 'px-2.5 py-1 rounded-lg bg-tealcare-600 text-white text-xs tracking-wide',
    cardBorderClass: 'border-skycare-200',
    actionClass: '',
    showAction: false,
    icon: <Info className="w-5 h-5 text-tealcare-700" />,
  },
];

export const WarningBanner: React.FC<Props> = ({ warnings, hospitalName, hospitalContact }) => {
  return (
    <div className="space-y-4">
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

      {SEVERITY_GROUPS.map((group) => {
        const items = warnings.filter((warning) => warning.severity === group.severity);
        if (items.length === 0) return null;

        return (
          <div key={group.severity} className={group.containerClass}>
            <div className={group.headingClass}>
              {group.icon}
              <span className={group.badgeClass}>{group.badgeLabel}</span>
              {group.heading}
            </div>
            <div className="grid gap-3">
              {items.map((warning) => (
                <div key={warning.id} className={`bg-white rounded-xl p-4 border ${group.cardBorderClass}`}>
                  <div className="font-bold text-navy-900 text-base">{warning.title}</div>
                  <p className="text-navy-800 mt-1">{warning.simple_instruction}</p>
                  {group.showAction && (
                    <div className={`mt-2 text-sm font-bold ${group.actionClass}`}>Action: {warning.action_required}</div>
                  )}
                </div>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
};
