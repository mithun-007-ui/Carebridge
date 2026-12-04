import React from 'react';
import { Calendar, CheckCircle2, Info, Pill } from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { useCare } from '../context/CareContext';

export const RecoveryPage: React.FC = () => {
  const { activeBundle } = useCare();

  if (!activeBundle) {
    return <EmptyPlanState title="No Recovery Timeline Loaded" />;
  }

  const timeline = activeBundle.care_plan.daily_timeline || [];
  const chartData = timeline.map((d) => ({
    name: `Day ${d.day_number}`,
    Medicines: d.active_medications.length,
    Appointments: d.appointments.length,
  }));

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <h1 className="text-3xl font-extrabold text-navy-900 flex items-center gap-2.5">
          <Calendar className="w-8 h-8 text-tealcare-600" />
          Visual Recovery Timeline
        </h1>
        <p className="text-navy-700">
          Day-by-day view built strictly from the medicine durations, restrictions, and follow-up dates documented in
          your discharge summary.
        </p>
      </div>

      <div className="rounded-2xl border border-skycare-200 bg-skycare-50 p-4 flex items-start gap-3 text-sm text-navy-800">
        <Info className="w-5 h-5 text-tealcare-700 shrink-0 mt-0.5" />
        <span>
          <strong>Clinical Honesty Note:</strong> CAREBRIDGE AI never predicts when you will feel fully recovered or
          invents recovery milestones not written in your discharge summary.
        </span>
      </div>

      {/* Recharts Visual Active Medicine Load */}
      {chartData.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft">
          <h2 className="text-lg font-extrabold text-navy-900 mb-4">Documented Daily Medicine Count</h2>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" stroke="#334155" fontSize={12} />
                <YAxis allowDecimals={false} stroke="#334155" fontSize={12} />
                <Tooltip />
                <Bar dataKey="Medicines" fill="#0D9488" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Day Cards */}
      <div className="space-y-4">
        {timeline.map((day) => (
          <div key={day.day_number} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-3">
                <span className="px-3.5 py-1.5 rounded-xl bg-tealcare-600 text-white font-extrabold text-sm">
                  DAY {day.day_number}
                </span>
                <span className="font-bold text-navy-900">{day.date_label}</span>
              </div>
              {day.appointments.length > 0 && (
                <span className="px-3 py-1 rounded-full bg-emeraldcare-50 text-emeraldcare-700 font-extrabold text-xs">
                  Follow-Up Visit Scheduled
                </span>
              )}
            </div>

            <div className="grid md:grid-cols-3 gap-4">
              <div>
                <h3 className="text-sm font-extrabold text-navy-900 flex items-center gap-1.5 mb-2">
                  <Pill className="w-4 h-4 text-tealcare-600" /> Active Medicines ({day.active_medications.length})
                </h3>
                <ul className="space-y-1.5 text-sm text-navy-800">
                  {day.active_medications.map((m, idx) => (
                    <li key={idx} className="bg-slate-50 rounded-lg p-2 border border-slate-100">
                      <strong>{m.name}</strong> ({m.dosage}) — {m.frequency}
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h3 className="text-sm font-extrabold text-navy-900 mb-2">Documented Restrictions & Diet</h3>
                <ul className="space-y-1.5 text-sm text-navy-700 list-disc pl-4">
                  {day.dietary_instructions.slice(0, 2).map((d, idx) => (
                    <li key={`d-${idx}`}>{d}</li>
                  ))}
                  {day.activity_restrictions.slice(0, 2).map((a, idx) => (
                    <li key={`a-${idx}`}>{a}</li>
                  ))}
                </ul>
              </div>

              <div>
                <h3 className="text-sm font-extrabold text-navy-900 mb-2">Day Notes & Visits</h3>
                <ul className="space-y-1.5 text-sm text-navy-700">
                  {day.documented_notes.map((n, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <CheckCircle2 className="w-4 h-4 text-emeraldcare-600 shrink-0 mt-0.5" />
                      <span>{n}</span>
                    </li>
                  ))}
                  {day.appointments.map((a, idx) => (
                    <li key={`ap-${idx}`} className="mt-2 p-2.5 rounded-xl bg-skycare-50 border border-skycare-200 font-bold text-navy-900">
                      Visit: {a.department_or_doctor} ({a.appointment_time || 'Time not specified'})
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

