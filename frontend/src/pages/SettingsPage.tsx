import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, Globe, Settings as SettingsIcon, Type, FolderOpen } from 'lucide-react';
import { api } from '../api/client';
import { LANGUAGES, useCare } from '../context/CareContext';
import { LanguageCode } from '../types/carebridge';

export const SettingsPage: React.FC = () => {
  const navigate = useNavigate();
  const {
    language,
    setLanguage,
    elderlyMode,
    setElderlyMode,
    highContrast,
    setHighContrast,
    setActiveBundle,
    notify,
  } = useCare();
  const [savedPlans, setSavedPlans] = useState<
    Array<{ id: string; title: string; patient_name: string; condition: string; discharge_date: string; is_demo: boolean }>
  >([]);

  useEffect(() => {
    api
      .listCarePlans()
      .then((res) => setSavedPlans(res.care_plans))
      .catch(() => {});
  }, []);

  const switchPlan = async (planId: string) => {
    try {
      const b = await api.getCarePlan(planId);
      setActiveBundle(b);
      notify('success', `Switched to ${b.patient.full_name}`);
      navigate('/dashboard');
    } catch (err: any) {
      notify('error', err?.message || 'Could not load care plan.');
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold text-navy-900 flex items-center gap-2.5">
          <SettingsIcon className="w-8 h-8 text-tealcare-600" />
          Language & Accessibility Settings
        </h1>
        <p className="text-navy-700 mt-1">
          Customize text size, contrast, and your preferred regional language for easier reading.
        </p>
      </div>

      {/* Preferred Language */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-4">
        <h2 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
          <Globe className="w-5 h-5 text-tealcare-600" /> Preferred Care Plan Language
        </h2>
        <div className="grid sm:grid-cols-3 gap-3">
          {LANGUAGES.map((l) => (
            <button
              key={l.code}
              type="button"
              onClick={() => setLanguage(l.code as LanguageCode)}
              className={`p-4 rounded-2xl border text-left transition ${
                language === l.code
                  ? 'bg-tealcare-600 text-white border-tealcare-600'
                  : 'bg-skycare-50/50 text-navy-900 border-slate-200 hover:border-tealcare-600'
              }`}
            >
              <div className="text-lg font-extrabold">{l.native}</div>
              <div className={`text-sm ${language === l.code ? 'text-tealcare-100' : 'text-navy-700'}`}>{l.name}</div>
            </button>
          ))}
        </div>
      </section>

      {/* Elderly Accessibility Controls */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-4">
        <h2 className="text-xl font-extrabold text-navy-900">Elderly & Visual Accessibility</h2>
        <div className="grid sm:grid-cols-2 gap-4">
          <button
            type="button"
            aria-pressed={elderlyMode}
            onClick={() => setElderlyMode(!elderlyMode)}
            className={`p-5 rounded-2xl border text-left flex items-start gap-3 transition ${
              elderlyMode ? 'border-tealcare-600 bg-tealcare-50' : 'border-slate-200 bg-white'
            }`}
          >
            <Type className="w-6 h-6 text-tealcare-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-extrabold text-navy-900">Large Readable Text Mode</div>
              <p className="text-sm text-navy-700 mt-1">Increases all font sizes across buttons, cards, and labels.</p>
              <div className="mt-2 text-xs font-extrabold text-tealcare-700">
                Status: {elderlyMode ? 'ENABLED' : 'OFF'}
              </div>
            </div>
          </button>

          <button
            type="button"
            aria-pressed={highContrast}
            onClick={() => setHighContrast(!highContrast)}
            className={`p-5 rounded-2xl border text-left flex items-start gap-3 transition ${
              highContrast ? 'border-navy-900 bg-slate-100' : 'border-slate-200 bg-white'
            }`}
          >
            <Eye className="w-6 h-6 text-navy-900 shrink-0 mt-0.5" aria-hidden="true" />
            <div>
              <div className="font-extrabold text-navy-900">High-Contrast Labels</div>
              <p className="text-sm text-navy-700 mt-1">Boosts visual contrast for clearer reading on any screen.</p>
              <div className="mt-2 text-xs font-extrabold text-navy-900">
                Status: {highContrast ? 'ENABLED' : 'OFF'}
              </div>
            </div>
          </button>
        </div>
      </section>

      {/* Saved / Recent Care Plans */}
      {savedPlans.length > 0 && (
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft space-y-3">
          <h2 className="text-xl font-extrabold text-navy-900 flex items-center gap-2">
            <FolderOpen className="w-5 h-5 text-tealcare-600" /> Recent Care Plans
          </h2>
          <div className="space-y-2">
            {savedPlans.map((p) => (
              <div
                key={p.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
              >
                <div>
                  <div className="font-extrabold text-navy-900">
                    {p.patient_name}{' '}
                    {p.is_demo && (
                      <span className="ml-2 px-2 py-0.5 rounded bg-amber-100 text-amber-900 text-[11px]">DEMO</span>
                    )}
                  </div>
                  <div className="text-xs text-navy-700">
                    {p.condition} • Discharged {p.discharge_date}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => switchPlan(p.id)}
                  className="px-4 py-2 rounded-xl bg-tealcare-600 text-white font-bold text-xs hover:bg-tealcare-700"
                >
                  Open Plan
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

