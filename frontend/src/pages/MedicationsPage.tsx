import React, { useState } from 'react';
import { Bell, CheckCircle2, Clock, Pill, ShieldAlert, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { useCare } from '../context/CareContext';

const SLOTS: Array<{ key: 'morning' | 'afternoon' | 'evening' | 'night' | 'as_needed'; label: string }> = [
  { key: 'morning', label: 'Morning' },
  { key: 'afternoon', label: 'Afternoon' },
  { key: 'evening', label: 'Evening' },
  { key: 'night', label: 'Night' },
  { key: 'as_needed', label: 'Only When Needed (SOS)' },
];

export const MedicationsPage: React.FC = () => {
  const { activeBundle, refreshActiveBundle, notify } = useCare();
  const [selectedDay, setSelectedDay] = useState(1);
  const [timeInputs, setTimeInputs] = useState<Record<string, string>>({});

  if (!activeBundle) {
    return <EmptyPlanState title="No Medicine Schedule Loaded" />;
  }

  const { medications, reminders } = activeBundle;
  const medMap = Object.fromEntries(medications.map((m) => [m.id, m]));
  const availableDays = Array.from(new Set(reminders.map((r) => r.day_number))).sort((a, b) => a - b);
  const dayReminders = reminders.filter((r) => r.day_number === selectedDay);

  const handleStatus = async (remId: string, status: 'pending' | 'taken' | 'missed') => {
    try {
      const res = await api.updateReminderStatus(remId, status);
      await refreshActiveBundle();
      if (res.safety_note) {
        notify('warning', res.safety_note);
      } else {
        notify('success', `Medicine marked as ${status}.`);
      }
    } catch (err: any) {
      notify('error', err?.message || 'Failed to update status.');
    }
  };

  const handleConfirmClockTime = async (medId: string, slot: string) => {
    const key = `${medId}-${slot}`;
    const val = timeInputs[key];
    if (!val) return;
    try {
      await api.confirmClockTime(medId, slot, val);
      await refreshActiveBundle();
      notify('success', `Confirmed preferred reminder time ${val} for ${slot}.`);
    } catch (err: any) {
      notify('error', err?.message || 'Could not save time.');
    }
  };

  const requestNotifications = async () => {
    if (!('Notification' in window)) {
      notify('info', 'Browser notifications are not supported on this device.');
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm === 'granted') {
      new Notification('CAREBRIDGE AI Reminder Active', {
        body: 'You will receive gentle medicine reminders on this device.',
      });
      notify('success', 'Medicine reminder notifications enabled.');
    } else {
      notify('warning', 'Notification permission was not granted.');
    }
  };

  const hasMissed = dayReminders.some((r) => r.status === 'missed');

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-3xl font-extrabold text-navy-900 flex items-center gap-2.5">
            <Pill className="w-8 h-8 text-tealcare-600" />
            Smart Medicine Scheduler
          </h1>
          <p className="text-navy-700 mt-1">
            Generated strictly from your discharge summary. Clock times are only shown when listed in the summary or
            confirmed by you.
          </p>
        </div>
        <button
          type="button"
          onClick={requestNotifications}
          className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-navy-900 text-white font-bold text-sm hover:bg-navy-800"
        >
          <Bell className="w-4 h-4" />
          Enable Reminder Alerts
        </button>
      </div>

      {/* Missed Dose Safety Banner */}
      {hasMissed && (
        <div className="rounded-2xl border-2 border-red-400 bg-red-50 p-4 flex items-start gap-3 text-red-900">
          <ShieldAlert className="w-6 h-6 text-red-600 shrink-0 mt-0.5" />
          <div className="text-sm font-bold">
            Missed dose logged. Never double up, take an extra pill, or change your prescribed schedule without an
            explicit instruction from your healthcare professional.
          </div>
        </div>
      )}

      {/* Day Tabs */}
      <div className="flex items-center gap-2 overflow-x-auto pb-1">
        {(availableDays.length > 0 ? availableDays : [1]).map((day) => (
          <button
            key={day}
            type="button"
            onClick={() => setSelectedDay(day)}
            className={`px-4 py-2.5 rounded-xl text-sm font-extrabold whitespace-nowrap border transition ${
              selectedDay === day
                ? 'bg-tealcare-600 text-white border-tealcare-600'
                : 'bg-white text-navy-800 border-slate-200 hover:bg-skycare-50'
            }`}
          >
            Day {day}
          </button>
        ))}
      </div>

      {/* Slots Grid */}
      <div className="grid md:grid-cols-2 gap-5">
        {SLOTS.map(({ key, label }) => {
          const items = dayReminders.filter((r) => r.slot === key);
          if (key === 'as_needed' && items.length === 0) return null;
          return (
            <div key={key} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h2 className="text-xl font-extrabold text-navy-900">{label}</h2>
                <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-skycare-50 text-tealcare-700">
                  {items.length} dose(s)
                </span>
              </div>

              {items.length === 0 ? (
                <p className="text-sm text-slate-500">No medicines scheduled for {label.toLowerCase()}.</p>
              ) : (
                <div className="space-y-3">
                  {items.map((rem) => {
                    const med = medMap[rem.medication_id];
                    if (!med) return null;
                    const inputKey = `${med.id}-${rem.slot}`;
                    return (
                      <div
                        key={rem.id}
                        className={`rounded-xl p-4 border space-y-3 ${
                          rem.status === 'taken'
                            ? 'bg-emeraldcare-50/70 border-emeraldcare-600/40'
                            : rem.status === 'missed'
                            ? 'bg-red-50/70 border-red-400'
                            : 'bg-slate-50 border-slate-200'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <div className="font-extrabold text-navy-900 text-base">{med.name}</div>
                            <div className="text-sm font-bold text-tealcare-700">
                              {med.dosage} • {med.frequency}
                            </div>
                            <div className="text-xs font-semibold text-navy-700 mt-0.5">
                              {med.food_instruction} • Duration: {med.duration} (Day {selectedDay}
                              {med.duration_days ? ` of ${med.duration_days}` : ''})
                            </div>
                          </div>
                          <span
                            className={`px-2.5 py-1 rounded-full text-xs font-extrabold uppercase ${
                              rem.status === 'taken'
                                ? 'bg-emeraldcare-600 text-white'
                                : rem.status === 'missed'
                                ? 'bg-red-600 text-white'
                                : 'bg-white border border-slate-300 text-navy-700'
                            }`}
                          >
                            {rem.status}
                          </span>
                        </div>

                        {/* Clock time display or patient confirmation */}
                        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 bg-white rounded-lg p-2.5 border border-slate-200 text-xs">
                          <div className="flex items-center gap-1.5 font-semibold text-navy-800">
                            <Clock className="w-3.5 h-3.5 text-tealcare-600 shrink-0" aria-hidden="true" />
                            {rem.confirmed_clock_time ? (
                              <span>
                                Time: <strong>{rem.confirmed_clock_time}</strong> ({med.clock_time_source.replace('_', ' ')})
                              </span>
                            ) : (
                              <span>No exact clock time in discharge summary</span>
                            )}
                          </div>
                          {!rem.confirmed_clock_time && rem.slot !== 'as_needed' && (
                            <div className="flex flex-wrap items-center gap-1.5 w-full sm:w-auto">
                              <input
                                type="time"
                                aria-label={`Confirm reminder time for ${med.name}`}
                                value={timeInputs[inputKey] || ''}
                                onChange={(e) => setTimeInputs((prev) => ({ ...prev, [inputKey]: e.target.value }))}
                                className="flex-1 sm:flex-none min-h-[40px] border border-slate-300 rounded-lg px-2 py-1 text-xs"
                              />
                              <button
                                type="button"
                                onClick={() => handleConfirmClockTime(med.id, rem.slot)}
                                className="min-h-[40px] px-3 py-1 rounded-lg bg-tealcare-600 text-white font-bold"
                              >
                                Set My Time
                              </button>
                            </div>
                          )}
                        </div>

                        {/* Action Buttons */}
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          <button
                            type="button"
                            onClick={() => handleStatus(rem.id, rem.status === 'taken' ? 'pending' : 'taken')}
                            className={`py-2.5 rounded-xl text-sm font-extrabold inline-flex items-center justify-center gap-1.5 ${
                              rem.status === 'taken'
                                ? 'bg-emeraldcare-600 text-white'
                                : 'bg-white border border-emeraldcare-600 text-emeraldcare-700 hover:bg-emeraldcare-50'
                            }`}
                          >
                            <CheckCircle2 className="w-4 h-4" />
                            {rem.status === 'taken' ? 'Taken' : 'Mark Taken'}
                          </button>
                          <button
                            type="button"
                            onClick={() => handleStatus(rem.id, rem.status === 'missed' ? 'pending' : 'missed')}
                            className={`py-2.5 rounded-xl text-sm font-extrabold inline-flex items-center justify-center gap-1.5 ${
                              rem.status === 'missed'
                                ? 'bg-red-600 text-white'
                                : 'bg-white border border-red-300 text-red-700 hover:bg-red-50'
                            }`}
                          >
                            <XCircle className="w-4 h-4" />
                            {rem.status === 'missed' ? 'Missed' : 'Mark Missed'}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
};

