import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Globe,
  HeartPulse,
  Mic,
  Pill,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Users,
} from 'lucide-react';
import { useCare } from '../context/CareContext';

const INTERACTIVE_EXAMPLES = [
  {
    label: 'Diabetes Prescription',
    medical: 'Tab. Glimepiride 1 mg - 1 tab OD AC; Tab. Metformin 500 mg - 1 tab BD PC for 30 days.',
    simple:
      'Take Glimepiride 1 mg once every morning 15 minutes before breakfast. Take Metformin 500 mg twice a day (morning and night) after food for 30 days.',
    fidelity: 'Medicine names, 1 mg & 500 mg doses, OD/BD frequencies, AC/PC food rules, and 30-day duration preserved 100%.',
  },
  {
    label: 'Post-Surgery Care',
    medical: 'S/P Lap. Cholecystectomy. Tab. Cefuroxime 500 mg BD PC x 5d. Avoid lifting >3 kg x 4 wks.',
    simple:
      'After keyhole gallbladder surgery: Take Cefuroxime 500 mg tablet twice daily after food for 5 days. Do not lift anything heavier than 3 kg for 4 weeks.',
    fidelity: 'Procedure context explained in Class 8 English; 500 mg dose, BD frequency, 5-day duration, and 3 kg / 4 weeks limits preserved.',
  },
  {
    label: 'Cardiac Stent Discharge',
    medical: 'Tab. Ticagrelor 90 mg BD PC x 12 months. Seek urgent ER care if retrosternal chest pain.',
    simple:
      'Take Ticagrelor 90 mg tablet twice a day after food for 12 months (do not stop without asking your heart doctor). Go to emergency care right away if you feel chest pain or pressure.',
    fidelity: 'Drug name, 90 mg dose, 12-month duration, and RED emergency chest pain warning preserved verbatim.',
  },
];

export const LandingPage: React.FC = () => {
  const navigate = useNavigate();
  const { loadDemo, loadingPlan } = useCare();
  const [selectedExample, setSelectedExample] = useState(0);

  const handleExploreDemo = async (sampleId: string) => {
    await loadDemo(sampleId);
    navigate('/dashboard');
  };

  return (
    <div className="space-y-16 pb-10">
      {/* Hero Section */}
      <section className="rounded-3xl bg-skycare-50 border border-skycare-200 p-5 sm:p-10 lg:p-12 shadow-soft">
        <div className="grid lg:grid-cols-12 gap-6 sm:gap-8 items-center">
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35 }}
            className="lg:col-span-7 space-y-4 sm:space-y-5 min-w-0"
          >
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white border border-tealcare-600/30 text-tealcare-700 text-xs sm:text-sm font-bold">
              <ShieldCheck className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>Source-Grounded Healthcare Recovery Assistant</span>
            </div>
            <h1 className="text-3xl sm:text-5xl font-extrabold text-navy-900 tracking-tight leading-tight break-words">
              CAREBRIDGE AI
            </h1>
            <p className="text-lg sm:text-2xl font-bold text-tealcare-700">
              “From Medical Instructions to Everyday Understanding.”
            </p>
            <p className="text-base sm:text-lg text-navy-700 leading-relaxed max-w-2xl">
              Hospital discharge papers are filled with abbreviations like <code className="font-bold">BD PC</code> or{' '}
              <code className="font-bold">OD AC</code>. CAREBRIDGE AI turns complex discharge summaries into clear
              Class 8 English, regional Indian languages, daily medicine schedules, and voice help — without changing,
              removing, or inventing a single medical instruction.
            </p>

            <div className="flex flex-col sm:flex-row flex-wrap gap-3 pt-2">
              <Link
                to="/upload"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 sm:px-7 py-3.5 sm:py-4 min-h-[52px] rounded-2xl bg-tealcare-600 text-white font-extrabold text-base sm:text-lg hover:bg-tealcare-700 shadow-card transition"
              >
                Create My Care Plan
                <ArrowRight className="w-5 h-5" aria-hidden="true" />
              </Link>
              <button
                type="button"
                disabled={loadingPlan}
                onClick={() => handleExploreDemo('demo-diabetes')}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 sm:px-7 py-3.5 sm:py-4 min-h-[52px] rounded-2xl bg-white border-2 border-tealcare-600 text-tealcare-700 font-extrabold text-base sm:text-lg hover:bg-tealcare-50 transition"
              >
                <Sparkles className="w-5 h-5" aria-hidden="true" />
                {loadingPlan ? 'Loading Demo...' : 'Explore Demo'}
              </button>
            </div>
          </motion.div>

          {/* Interactive Transformation Card */}
          <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-4 sm:p-6 shadow-card space-y-4 min-w-0">
            <div className="flex items-center justify-between">
              <span className="text-xs font-extrabold uppercase tracking-wider text-tealcare-700">
                Interactive Demo Preview
              </span>
              <span className="px-2.5 py-1 rounded-full bg-emeraldcare-50 text-emeraldcare-700 text-xs font-bold">
                Fidelity Verified
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {INTERACTIVE_EXAMPLES.map((ex, idx) => (
                <button
                  key={ex.label}
                  type="button"
                  onClick={() => setSelectedExample(idx)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition ${
                    selectedExample === idx
                      ? 'bg-navy-900 text-white border-navy-900'
                      : 'bg-slate-50 text-navy-700 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {ex.label}
                </button>
              ))}
            </div>

            <div className="rounded-xl bg-slate-50 border border-slate-200 p-4">
              <div className="text-xs font-bold uppercase text-slate-500 mb-1">Original Discharge Text</div>
              <p className="text-sm font-semibold text-navy-900 font-mono">
                {INTERACTIVE_EXAMPLES[selectedExample].medical}
              </p>
            </div>

            <div className="rounded-xl bg-emeraldcare-50 border border-emeraldcare-600/30 p-4">
              <div className="text-xs font-bold uppercase text-emeraldcare-700 mb-1">
                Simple Patient Instruction (Class 8 English)
              </div>
              <p className="text-base font-semibold text-navy-900">
                {INTERACTIVE_EXAMPLES[selectedExample].simple}
              </p>
            </div>

            <div className="flex items-start gap-2 text-xs font-semibold text-tealcare-700 bg-tealcare-50 rounded-xl p-3">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{INTERACTIVE_EXAMPLES[selectedExample].fidelity}</span>
            </div>
          </div>
        </div>
      </section>

      {/* Problem Explanation */}
      <section className="grid md:grid-cols-3 gap-6">
        <div className="rounded-2xl border border-slate-200 p-6 shadow-soft bg-white">
          <div className="w-11 h-11 rounded-xl bg-red-50 text-red-600 flex items-center justify-center mb-4">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-extrabold text-navy-900 mb-2">Why Discharge Summaries Fail Patients</h2>
          <p className="text-navy-700 text-base">
            Elderly patients and families go home with dense medical jargon, Latin dosage codes, and hidden warning
            signs — leading to missed pills, wrong timing, and preventable hospital readmissions.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 p-6 shadow-soft bg-white">
          <div className="w-11 h-11 rounded-xl bg-tealcare-50 text-tealcare-700 flex items-center justify-center mb-4">
            <FileCheck2 className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-extrabold text-navy-900 mb-2">Our Solution: Zero-Hallucination Care Plans</h2>
          <p className="text-navy-700 text-base">
            Every extracted medicine, dose, food rule, and warning sign is verified line-by-line against your source
            summary. Missing durations or unclear doses are flagged for doctor confirmation — never guessed.
          </p>
        </div>
        <div className="rounded-2xl border border-slate-200 p-6 shadow-soft bg-white">
          <div className="w-11 h-11 rounded-xl bg-emeraldcare-50 text-emeraldcare-700 flex items-center justify-center mb-4">
            <HeartPulse className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-extrabold text-navy-900 mb-2">Built for Elderly & Family Care</h2>
          <p className="text-navy-700 text-base">
            Large readable text, one-tap voice reading, 6 Indian languages, family caregiver access, and a printable
            one-page Fridge Sheet PDF.
          </p>
        </div>
      </section>

      {/* How It Works */}
      <section className="space-y-6">
        <div className="text-center max-w-2xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-navy-900">How CAREBRIDGE AI Works</h2>
          <p className="text-navy-700 mt-2">Four safety-checked steps from hospital paper to daily recovery companion.</p>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            {
              step: '1',
              title: 'Upload Summary',
              desc: 'Drop a PDF, photo, DOCX, or text discharge summary — or pick a synthetic hospital demo.',
            },
            {
              step: '2',
              title: 'Extract & Simplify',
              desc: 'AI structures medicines, warnings, diet, activity, and follow-ups in Class 8 English.',
            },
            {
              step: '3',
              title: 'Fidelity Engine Check',
              desc: '10 automated checks compare original vs. simplified text and flag any ambiguity.',
            },
            {
              step: '4',
              title: 'Daily Care & Fridge Sheet',
              desc: 'Use your medicine tracker, voice assistant, Indian language plan, and printable PDF.',
            },
          ].map((item) => (
            <div key={item.step} className="rounded-2xl border border-slate-200 bg-white p-6 shadow-soft">
              <div className="w-10 h-10 rounded-full bg-tealcare-600 text-white font-extrabold flex items-center justify-center mb-4">
                {item.step}
              </div>
              <h3 className="text-lg font-extrabold text-navy-900">{item.title}</h3>
              <p className="text-sm text-navy-700 mt-2">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Feature Showcase + Medical Accuracy + Multilingual */}
      <section className="grid lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border-2 border-tealcare-600/30 bg-tealcare-50/50 p-7 space-y-4">
          <div className="flex items-center gap-2.5 text-tealcare-700 font-extrabold text-lg">
            <ShieldCheck className="w-6 h-6" />
            Medical Accuracy & Fidelity Engine
          </div>
          <p className="text-navy-800">
            Unlike generic AI chatbots, CAREBRIDGE AI treats source fidelity as its core safety layer. Side-by-side
            verification ensures:
          </p>
          <ul className="space-y-2 text-sm font-semibold text-navy-800">
            <li>• Medicine names, dosages, frequencies, and durations stay 100% unchanged</li>
            <li>• Unclear or missing instructions are marked “Needs confirmation from healthcare professional”</li>
            <li>• Emergency RED warnings are never softened or removed</li>
            <li>• Clear disclaimer: AI verification supports understanding and is not a clinical guarantee</li>
          </ul>
        </div>

        <div className="rounded-2xl border-2 border-skycare-200 bg-skycare-50 p-7 space-y-4">
          <div className="flex items-center gap-2.5 text-navy-900 font-extrabold text-lg">
            <Globe className="w-6 h-6 text-tealcare-700" />
            Multilingual Indian Language Care + Voice
          </div>
          <p className="text-navy-800">
            Patients and caregivers can switch languages anytime while preserving exact medicine names, numbers, and
            dates:
          </p>
          <div className="flex flex-wrap gap-2">
            {['English', 'தமிழ் (Tamil)', 'తెలుగు (Telugu)', 'हिन्दी (Hindi)', 'മലയാളം (Malayalam)', 'ಕನ್ನಡ (Kannada)'].map(
              (lang) => (
                <span key={lang} className="px-3.5 py-2 rounded-xl bg-white border border-skycare-200 text-sm font-bold text-navy-900">
                  {lang}
                </span>
              )
            )}
          </div>
          <div className="flex flex-wrap gap-4 pt-2 text-sm font-bold text-tealcare-700">
            <span className="inline-flex items-center gap-1.5">
              <Pill className="w-4 h-4" /> Smart Medicine Scheduler
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Mic className="w-4 h-4" /> Voice Care Assistant
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Users className="w-4 h-4" /> Family Care Mode
            </span>
          </div>
        </div>
      </section>

      {/* Demo Quick Launcher */}
      <section className="rounded-2xl border border-slate-200 bg-white p-7 shadow-soft">
        <h2 className="text-2xl font-extrabold text-navy-900 mb-2">Try Synthetic Hospital Demos Immediately</h2>
        <p className="text-navy-700 mb-5">
          All demo records below use simulated synthetic patient data and work offline without external API keys.
        </p>
        <div className="grid md:grid-cols-3 gap-4">
          {[
            {
              id: 'demo-diabetes',
              title: 'Diabetes Management',
              desc: 'Rajeshwari Devi (64F) — Oral tablets, bedtime insulin, foot care & ambiguity detection.',
            },
            {
              id: 'demo-postop',
              title: 'Post-Operative Recovery',
              desc: 'Arvind Kumar (52M) — Laparoscopic cholecystectomy wound care, diet & suture removal.',
            },
            {
              id: 'demo-cardiac',
              title: 'Cardiac Post-Stent Recovery',
              desc: 'Venkat Rao (68M) — Dual antiplatelet therapy, salt limits & urgent chest pain red flags.',
            },
          ].map((d) => (
            <button
              key={d.id}
              type="button"
              disabled={loadingPlan}
              onClick={() => handleExploreDemo(d.id)}
              className="text-left rounded-2xl border border-slate-200 hover:border-tealcare-600 hover:bg-tealcare-50/40 p-5 transition group"
            >
              <div className="text-xs font-extrabold uppercase text-tealcare-700">Simulated Demo</div>
              <div className="text-lg font-extrabold text-navy-900 mt-1 group-hover:text-tealcare-700">{d.title}</div>
              <p className="text-sm text-navy-700 mt-1.5">{d.desc}</p>
              <div className="mt-3 inline-flex items-center gap-1.5 text-sm font-bold text-tealcare-700">
                Open Care Plan <ArrowRight className="w-4 h-4" />
              </div>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
};

