import React, { useEffect, useRef, useState } from 'react';
import {
  AlertOctagon,
  Calendar,
  CheckCircle2,
  Info,
  Mic,
  MicOff,
  Pause,
  Play,
  RotateCcw,
  Send,
  ShieldCheck,
  Square,
  Utensils,
  Volume2,
} from 'lucide-react';
import { api } from '../api/client';
import { EmptyPlanState } from '../components/EmptyPlanState';
import { LANGUAGES, useCare } from '../context/CareContext';
import { LanguageCode, Medication } from '../types/carebridge';

const QUICK_QUESTIONS = [
  'What medicines should I take today?',
  'When is my next appointment?',
  'What warning signs should I watch for?',
  'What does Hyperglycemia mean?',
  'What foods should I eat or avoid?',
];

interface QaHistoryEntry {
  question: string;
  answer: string;
  sources: string[];
  found: boolean;
}

function splitIntoSpeechChunks(text: string, maxLen = 180): string[] {
  const sentences = text
    .replace(/\s+/g, ' ')
    .trim()
    .split(/(?<=[.!?।])\s+/);

  const chunks: string[] = [];
  let current = '';
  for (const sentence of sentences) {
    if (!sentence) continue;
    const candidate = `${current} ${sentence}`.trim();
    if (candidate.length <= maxLen) {
      current = candidate;
    } else {
      if (current) chunks.push(current);
      current = sentence;
    }
  }
  if (current) chunks.push(current);
  return chunks.length > 0 ? chunks : [text];
}

function findBestVoice(voices: SpeechSynthesisVoice[], langCode: LanguageCode): SpeechSynthesisVoice | null {
  if (!voices.length) return null;
  const target = LANGUAGES.find((lang) => lang.code === langCode)?.speech_lang.toLowerCase() || 'en-in';
  const baseLang = target.split('-')[0];
  return (
    voices.find((voice) => voice.lang.toLowerCase() === target) ||
    voices.find((voice) => voice.lang.toLowerCase().startsWith(baseLang)) ||
    null
  );
}

interface QaPanelProps {
  listening: boolean;
  sttSupported: boolean;
  autoReadAnswers: boolean;
  question: string;
  asking: boolean;
  onToggleMic: () => void;
  onToggleAutoRead: (checked: boolean) => void;
  onQuestionChange: (value: string) => void;
  onSubmit: (questionText: string) => void;
}

const VoiceQaPanel: React.FC<QaPanelProps> = ({
  listening,
  sttSupported,
  autoReadAnswers,
  question,
  asking,
  onToggleMic,
  onToggleAutoRead,
  onQuestionChange,
  onSubmit,
}) => (
  <section
    aria-label="Voice questions and answers"
    className="lg:col-span-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-soft flex flex-col items-center text-center space-y-4"
  >
    <button
      type="button"
      onClick={onToggleMic}
      aria-pressed={listening}
      aria-label={listening ? 'Stop voice listening' : 'Tap microphone to ask a question'}
      className={`w-28 h-28 rounded-full flex items-center justify-center shadow-lg transition transform active:scale-95 ${
        listening ? 'bg-red-600 text-white animate-pulse' : 'bg-tealcare-600 text-white hover:bg-tealcare-700'
      }`}
    >
      {listening ? (
        <MicOff className="w-12 h-12" aria-hidden="true" />
      ) : (
        <Mic className="w-12 h-12" aria-hidden="true" />
      )}
    </button>

    <div>
      <h2 className="text-xl font-extrabold text-navy-900">
        {listening ? 'Listening... Speak Now' : 'Tap Microphone to Ask'}
      </h2>
      <p className="text-sm text-navy-700 mt-1">
        {sttSupported
          ? 'Ask about medicines, appointments, warning signs, food, or medical terms.'
          : 'Microphone speech input is not supported in this browser — type or tap a quick question below.'}
      </p>
    </div>

    <div className="w-full rounded-xl bg-skycare-50 border border-skycare-200 p-3 text-xs font-semibold text-navy-800 flex items-start gap-2 text-left">
      <ShieldCheck className="w-4 h-4 text-tealcare-700 shrink-0 mt-0.5" aria-hidden="true" />
      <span>
        Grounded Safety Rule: Answers come strictly from your verified care plan. Missing information will tell you to
        consult your healthcare professional.
      </span>
    </div>

    <label className="w-full flex items-center justify-between text-sm font-bold text-navy-900 px-1 cursor-pointer">
      <span>Read answers aloud automatically</span>
      <input
        type="checkbox"
        checked={autoReadAnswers}
        onChange={(e) => onToggleAutoRead(e.target.checked)}
        className="w-5 h-5 accent-tealcare-600"
      />
    </label>

    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(question);
      }}
      className="w-full flex gap-2 pt-1"
    >
      <label htmlFor="voice-question-input" className="sr-only">
        Type a question about your discharge summary
      </label>
      <input
        id="voice-question-input"
        type="text"
        value={question}
        onChange={(e) => onQuestionChange(e.target.value)}
        placeholder="Or type your question..."
        className="flex-1 min-h-[48px] px-4 py-3 rounded-xl border border-slate-300 text-base"
      />
      <button
        type="submit"
        disabled={asking}
        aria-label="Ask question"
        className="min-h-[48px] px-5 py-3 rounded-xl bg-navy-900 text-white font-bold"
      >
        <Send className="w-5 h-5" aria-hidden="true" />
      </button>
    </form>

    <div className="w-full text-left space-y-2 pt-2">
      <div className="text-xs font-extrabold uppercase text-slate-600">Tap a Quick Question</div>
      <div className="flex flex-wrap gap-2">
        {QUICK_QUESTIONS.map((promptText) => (
          <button
            key={promptText}
            type="button"
            onClick={() => onSubmit(promptText)}
            className="min-h-[44px] text-left text-sm font-bold px-3.5 py-2 rounded-xl bg-skycare-50 border border-skycare-200 text-navy-900 hover:bg-skycare-100"
          >
            {promptText}
          </button>
        ))}
      </div>
    </div>
  </section>
);

interface MedicineAudioListProps {
  medications: Medication[];
  activeMedId: string | null;
  isSpeaking: boolean;
  onSpeakMedicine: (text: string, label: string, medId: string) => void;
}

const MedicineAudioList: React.FC<MedicineAudioListProps> = ({
  medications,
  activeMedId,
  isSpeaking,
  onSpeakMedicine,
}) => (
  <section
    aria-label="Individual medicine voice instructions"
    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft space-y-3"
  >
    <h3 className="text-xl font-extrabold text-navy-900">Listen to Individual Medicines</h3>
    <p className="text-sm text-navy-700">
      Tap <strong>Listen</strong> next to any medicine to hear exact dose, schedule, and food rules.
    </p>
    <div className="space-y-3">
      {medications.map((med) => {
        const isActive = activeMedId === med.id && isSpeaking;
        return (
          <div
            key={med.id}
            className={`flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border p-4 transition ${
              isActive ? 'border-tealcare-600 bg-tealcare-50/70 shadow-sm' : 'border-slate-200 bg-slate-50'
            }`}
          >
            <div className="space-y-1">
              <div className="font-extrabold text-navy-900 text-base">
                {med.name} <span className="text-tealcare-700">({med.dosage})</span>
              </div>
              <div className="text-sm text-navy-800">{med.simple_explanation}</div>
            </div>
            <button
              type="button"
              onClick={() => onSpeakMedicine(med.simple_explanation, med.name, med.id)}
              aria-label={`Listen to instructions for ${med.name}`}
              className="min-h-[48px] inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-tealcare-600 text-white text-sm font-extrabold shrink-0 hover:bg-tealcare-700"
            >
              <Volume2 className="w-4 h-4" aria-hidden="true" />
              {isActive ? 'Playing...' : 'Listen'}
            </button>
          </div>
        );
      })}
    </div>
  </section>
);

export const VoicePage: React.FC = () => {
  const { activeBundle, language, setLanguage, notify } = useCare();
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [voicesLoaded, setVoicesLoaded] = useState(false);
  const [lastSpokenText, setLastSpokenText] = useState('');
  const [activeLabel, setActiveLabel] = useState('');
  const [activeMedId, setActiveMedId] = useState<string | null>(null);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [isPaused, setIsPaused] = useState(false);
  const [speechRate, setSpeechRate] = useState(0.9);
  const [autoReadAnswers, setAutoReadAnswers] = useState(true);
  const [question, setQuestion] = useState('');
  const [listening, setListening] = useState(false);
  const [qaHistory, setQaHistory] = useState<QaHistoryEntry[]>([]);
  const [asking, setAsking] = useState(false);

  const recognitionRef = useRef<any>(null);
  const chunksRef = useRef<string[]>([]);
  const chunkIndexRef = useRef(0);
  const cancelledRef = useRef(false);

  const ttsSupported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const sttSupported =
    typeof window !== 'undefined' &&
    Boolean((window as any).SpeechRecognition || (window as any).webkitSpeechRecognition);

  useEffect(() => {
    if (!ttsSupported) return;
    const loadVoices = () => {
      setVoices(window.speechSynthesis.getVoices());
      setVoicesLoaded(true);
    };
    loadVoices();
    window.speechSynthesis.addEventListener?.('voiceschanged', loadVoices);
    return () => {
      window.speechSynthesis.removeEventListener?.('voiceschanged', loadVoices);
      cancelledRef.current = true;
      window.speechSynthesis.cancel();
    };
  }, [ttsSupported]);

  if (!activeBundle) {
    return <EmptyPlanState title="Voice Care Assistant Needs a Care Plan" />;
  }

  const { care_plan, medications, warning_signs, extracted_info, appointments } = activeBundle;
  const translated = language !== 'en' ? care_plan.translations?.[language]?.plan : null;
  const activeMeds = translated ? translated.medications : medications;
  const activeWarnings = translated ? translated.warning_signs : warning_signs;
  const activeSummary = translated ? translated.summary : care_plan.summary_simple_english;
  const activeDiet = translated ? translated.dietary_instructions : extracted_info.dietary_instructions;
  const activeActivity = translated ? translated.activity_restrictions : extracted_info.activity_restrictions;
  const activeAppts = translated ? translated.appointments : appointments;

  const currentLangMeta = LANGUAGES.find((lang) => lang.code === language) || LANGUAGES[0];
  const matchedVoice = findBestVoice(voices, language);
  const englishFallbackVoice = findBestVoice(voices, 'en');
  const voiceUnavailableForLang = ttsSupported && voicesLoaded && language !== 'en' && !matchedVoice;

  const speakNextChunk = (speechLang: string, selectedVoice: SpeechSynthesisVoice | null, rate: number) => {
    if (cancelledRef.current || chunkIndexRef.current >= chunksRef.current.length) {
      setIsSpeaking(false);
      setIsPaused(false);
      setActiveMedId(null);
      return;
    }

    const utterance = new SpeechSynthesisUtterance(chunksRef.current[chunkIndexRef.current]);
    utterance.lang = selectedVoice?.lang || speechLang;
    if (selectedVoice) utterance.voice = selectedVoice;
    utterance.rate = rate;
    utterance.onend = () => {
      if (!cancelledRef.current) {
        chunkIndexRef.current += 1;
        speakNextChunk(speechLang, selectedVoice, rate);
      }
    };
    utterance.onerror = () => {
      setIsSpeaking(false);
      setIsPaused(false);
      setActiveMedId(null);
    };
    window.speechSynthesis.speak(utterance);
  };

  const speak = (text: string, label = 'Care Plan Audio', medId: string | null = null, forceEnglish = false) => {
    if (!ttsSupported) {
      notify('error', 'Text-to-speech is not supported in this browser.');
      return;
    }
    const clean = text.trim();
    if (!clean) return;

    cancelledRef.current = true;
    window.speechSynthesis.cancel();

    const targetLang: LanguageCode = forceEnglish ? 'en' : language;
    const targetVoice = forceEnglish ? englishFallbackVoice : matchedVoice;
    const targetLangTag = LANGUAGES.find((lang) => lang.code === targetLang)?.speech_lang || 'en-IN';

    if (!forceEnglish && voiceUnavailableForLang) {
      notify(
        'info',
        `No native ${currentLangMeta.name} browser voice is installed; attempting fallback playback. You can also use "Speak English Fallback".`
      );
    }

    // Allow speechSynthesis.cancel() to flush before queueing new chunks
    setTimeout(() => {
      cancelledRef.current = false;
      chunksRef.current = splitIntoSpeechChunks(clean);
      chunkIndexRef.current = 0;
      setLastSpokenText(clean);
      setActiveLabel(label);
      setActiveMedId(medId);
      setIsSpeaking(true);
      setIsPaused(false);
      speakNextChunk(targetLangTag, targetVoice, speechRate);
    }, 60);
  };

  const handlePause = () => {
    if (!ttsSupported || !isSpeaking || isPaused) return;
    window.speechSynthesis.pause();
    setIsPaused(true);
  };

  const handleResume = () => {
    if (!ttsSupported || !isSpeaking || !isPaused) return;
    window.speechSynthesis.resume();
    setIsPaused(false);
  };

  const handleStop = () => {
    if (!ttsSupported) return;
    cancelledRef.current = true;
    window.speechSynthesis.cancel();
    setIsSpeaking(false);
    setIsPaused(false);
    setActiveMedId(null);
  };

  const handleRepeat = () => {
    if (!lastSpokenText) return;
    speak(lastSpokenText, activeLabel || 'Repeated Instruction', activeMedId);
  };

  const buildFullPlanText = (useEnglish = false) => {
    const summaryText = useEnglish ? care_plan.summary_simple_english : activeSummary;
    const medsList = useEnglish ? medications : activeMeds;
    const warnsList = useEnglish ? warning_signs : activeWarnings;
    const medsSpeech = medsList.map((med) => med.simple_explanation).join(' ');
    const warningsSpeech = warnsList
      .map((warning) => `${warning.severity} alert: ${warning.title}. ${warning.simple_instruction}`)
      .join(' ');
    return `${summaryText} Medicines: ${medsSpeech} Warning signs: ${warningsSpeech}`;
  };

  const readWarnings = () => {
    const text = activeWarnings
      .map((warning) => `${warning.severity} warning: ${warning.title}. ${warning.simple_instruction}. ${warning.action_required}`)
      .join(' ');
    speak(text || 'No warning signs listed.', 'Emergency Warning Signs');
  };

  const readDietAndActivity = () => {
    speak(
      `Food instructions: ${activeDiet.join(' ')}. Activity instructions: ${activeActivity.join(' ')}.`,
      'Food & Activity Instructions'
    );
  };

  const readAppointments = () => {
    const text = activeAppts
      .map(
        (appt) =>
          `${appt.department_or_doctor} on ${appt.appointment_date}${appt.appointment_time ? ` at ${appt.appointment_time}` : ''}.`
      )
      .join(' ');
    speak(text || 'No follow-up appointment date documented.', 'Upcoming Follow-Up Visits');
  };

  const submitQuestion = async (questionText: string) => {
    const clean = questionText.trim();
    if (!clean) return;
    setAsking(true);
    try {
      const response = await api.askVoiceAssistant(care_plan.id, clean, language);
      const found = !response.answer.toLowerCase().includes('not available in your discharge summary');
      setQaHistory((prev) => [{ question: clean, answer: response.answer, sources: response.grounded_sources, found }, ...prev]);
      setQuestion('');
      if (autoReadAnswers && ttsSupported) {
        speak(response.answer, 'Voice Assistant Answer');
      }
    } catch (err: any) {
      notify('error', err?.message || 'Could not answer question.');
    } finally {
      setAsking(false);
    }
  };

  const toggleMicrophone = () => {
    const SpeechRec = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRec) {
      notify(
        'info',
        'Voice microphone input is not supported in this browser. Please type your question or tap a quick question button.'
      );
      return;
    }
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRec();
    recognition.lang = currentLangMeta.speech_lang;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event: any) => {
      const transcript = event.results[0][0].transcript;
      setQuestion(transcript);
      setListening(false);
      submitQuestion(transcript);
    };
    recognition.onerror = () => {
      setListening(false);
      notify('warning', 'Could not hear clearly. Please try again or type your question.');
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
  };

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <section className="rounded-3xl bg-skycare-50 border border-skycare-200 p-4 sm:p-8 shadow-soft space-y-5">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-navy-900 flex items-center gap-2.5">
              <Volume2 className="w-7 h-7 sm:w-8 sm:h-8 text-tealcare-600 shrink-0" aria-hidden="true" />
              <span>Voice Care Assistant</span>
            </h1>
            <p className="text-navy-700 mt-1 text-sm sm:text-base">
              Listen to your verified care plan aloud or ask questions by voice. Answers use only your discharge summary.
            </p>
          </div>
          <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-2.5 shrink-0">
            <div className="w-full sm:w-auto">
              <label htmlFor="voice-lang-select" className="sr-only">
                Select Voice Language
              </label>
              <select
                id="voice-lang-select"
                aria-label="Select voice assistant language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as LanguageCode)}
                className="w-full sm:w-auto min-h-[48px] px-3.5 py-2.5 rounded-xl border-2 border-skycare-200 bg-white font-bold text-sm sm:text-base text-navy-900"
              >
                {LANGUAGES.map((langOption) => (
                  <option key={langOption.code} value={langOption.code}>
                    {langOption.native} ({langOption.name})
                  </option>
                ))}
              </select>
            </div>
            <div className="w-full sm:w-auto">
              <label htmlFor="voice-speed-select" className="sr-only">
                Select Speech Speed
              </label>
              <select
                id="voice-speed-select"
                aria-label="Select speech speed"
                value={speechRate}
                onChange={(e) => setSpeechRate(Number(e.target.value))}
                className="w-full sm:w-auto min-h-[48px] px-3.5 py-2.5 rounded-xl border-2 border-skycare-200 bg-white font-bold text-sm sm:text-base text-navy-900"
              >
                <option value={0.75}>Slow Speed (0.75x Elderly)</option>
                <option value={0.9}>Gentle Speed (0.9x)</option>
                <option value={1.0}>Normal Speed (1.0x)</option>
              </select>
            </div>
          </div>
        </div>

        <div
          role="status"
          aria-live="polite"
          className={`rounded-2xl p-4 border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
            !ttsSupported || voiceUnavailableForLang
              ? 'bg-amber-50 border-amber-400 text-amber-950'
              : 'bg-white border-emeraldcare-600/30 text-navy-900'
          }`}
        >
          <div className="flex items-start gap-2.5 text-sm font-semibold">
            <Info className="w-5 h-5 shrink-0 mt-0.5 text-tealcare-700" aria-hidden="true" />
            <div>
              {!ttsSupported ? (
                <span>
                  Text-to-speech is unavailable in this browser. All verified care instructions remain readable below.
                </span>
              ) : voiceUnavailableForLang ? (
                <span>
                  No native <strong>{currentLangMeta.name}</strong> ({currentLangMeta.speech_lang}) speech voice is
                  installed on this device/browser. Your translated {currentLangMeta.name} text stays preserved below,
                  and you can play the English spoken fallback anytime.
                </span>
              ) : (
                <span>
                  Browser voice ready for <strong>{currentLangMeta.name}</strong>
                  {matchedVoice ? ` (${matchedVoice.name})` : ''}.
                </span>
              )}
            </div>
          </div>

          {voiceUnavailableForLang && (
            <button
              type="button"
              onClick={() => speak(buildFullPlanText(true), 'English Spoken Fallback', null, true)}
              className="min-h-[44px] px-4 py-2 rounded-xl bg-amber-600 text-white font-extrabold text-sm hover:bg-amber-700 shrink-0"
            >
              Speak English Fallback
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:flex xl:flex-wrap gap-3">
          <button
            type="button"
            onClick={() => speak(buildFullPlanText(false), `Complete Care Plan (${currentLangMeta.name})`)}
            aria-label="Play complete care plan aloud"
            className="min-h-[54px] inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-2xl bg-tealcare-600 text-white font-extrabold text-sm sm:text-base hover:bg-tealcare-700 shadow-sm"
          >
            <Play className="w-5 h-5 shrink-0" aria-hidden="true" />
            Play Complete Care Plan
          </button>
          <button
            type="button"
            onClick={readWarnings}
            aria-label="Play emergency warning signs aloud"
            className="min-h-[54px] inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-2xl bg-red-600 text-white font-extrabold text-sm sm:text-base hover:bg-red-700 shadow-sm"
          >
            <AlertOctagon className="w-5 h-5 shrink-0" aria-hidden="true" />
            Play Emergency Warnings
          </button>
          <button
            type="button"
            onClick={readDietAndActivity}
            aria-label="Play food and activity instructions aloud"
            className="min-h-[54px] inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-2xl bg-white border-2 border-tealcare-600 text-tealcare-700 font-extrabold text-sm sm:text-base hover:bg-tealcare-50"
          >
            <Utensils className="w-5 h-5 shrink-0" aria-hidden="true" />
            Food & Activity
          </button>
          <button
            type="button"
            onClick={readAppointments}
            aria-label="Play upcoming follow-up appointment aloud"
            className="min-h-[54px] inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-2xl bg-white border-2 border-slate-300 text-navy-900 font-extrabold text-sm sm:text-base hover:bg-slate-50"
          >
            <Calendar className="w-5 h-5 shrink-0" aria-hidden="true" />
            Next Appointment
          </button>
        </div>

        <div
          role="region"
          aria-label="Audio playback controls"
          className="rounded-2xl bg-white border border-slate-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
        >
          <div className="text-sm font-bold text-navy-900 break-words" aria-live="polite">
            {isSpeaking
              ? isPaused
                ? `Paused: ${activeLabel}`
                : `Speaking: ${activeLabel}`
              : lastSpokenText
              ? `Ready to repeat: ${activeLabel}`
              : 'Select any button above or a medicine below to listen'}
          </div>
          <div className="grid grid-cols-2 sm:flex sm:flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handlePause}
              disabled={!isSpeaking || isPaused}
              aria-label="Pause speech"
              className="min-h-[46px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-navy-900 text-white font-bold text-sm disabled:opacity-40"
            >
              <Pause className="w-4 h-4" aria-hidden="true" />
              Pause
            </button>
            <button
              type="button"
              onClick={handleResume}
              disabled={!isSpeaking || !isPaused}
              aria-label="Resume speech"
              className="min-h-[46px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-emeraldcare-600 text-white font-bold text-sm disabled:opacity-40"
            >
              <Play className="w-4 h-4" aria-hidden="true" />
              Resume
            </button>
            <button
              type="button"
              onClick={handleStop}
              disabled={!isSpeaking}
              aria-label="Stop speech"
              className="min-h-[46px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-red-600 text-white font-bold text-sm disabled:opacity-40"
            >
              <Square className="w-4 h-4" aria-hidden="true" />
              Stop
            </button>
            <button
              type="button"
              onClick={handleRepeat}
              disabled={!lastSpokenText}
              aria-label="Repeat last spoken instructions"
              className="min-h-[46px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white border-2 border-tealcare-600 text-tealcare-700 font-bold text-sm disabled:opacity-40"
            >
              <RotateCcw className="w-4 h-4" aria-hidden="true" />
              Repeat
            </button>
          </div>
        </div>
      </section>

      <div className="grid lg:grid-cols-12 gap-6">
        <VoiceQaPanel
          listening={listening}
          sttSupported={sttSupported}
          autoReadAnswers={autoReadAnswers}
          question={question}
          asking={asking}
          onToggleMic={toggleMicrophone}
          onToggleAutoRead={setAutoReadAnswers}
          onQuestionChange={setQuestion}
          onSubmit={submitQuestion}
        />

        <div className="lg:col-span-7 space-y-4">
          {qaHistory.length > 0 && (
            <section
              aria-label="Assistant answers"
              aria-live="polite"
              className="rounded-2xl border border-tealcare-600/30 bg-tealcare-50/40 p-5 space-y-3"
            >
              <h3 className="text-lg font-extrabold text-navy-900">Verified Care Plan Answers</h3>
              {qaHistory.map((item, idx) => (
                <div
                  key={idx}
                  className={`bg-white rounded-xl p-4 border space-y-2 ${
                    item.found ? 'border-slate-200' : 'border-amber-400 bg-amber-50/30'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-extrabold text-tealcare-700">You asked: {item.question}</span>
                    <button
                      type="button"
                      onClick={() => speak(item.answer, 'Answer Playback')}
                      aria-label={`Read answer aloud for ${item.question}`}
                      className="min-h-[36px] inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-tealcare-600 text-white text-xs font-bold"
                    >
                      <Volume2 className="w-3.5 h-3.5" aria-hidden="true" /> Listen
                    </button>
                  </div>
                  <p className="text-base font-semibold text-navy-900">{item.answer}</p>
                  {item.sources.length > 0 && (
                    <div className="text-xs text-slate-600 font-mono bg-slate-50 rounded-lg p-2 flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emeraldcare-600 shrink-0" aria-hidden="true" />
                      <span>Grounded source: {item.sources[0]}</span>
                    </div>
                  )}
                </div>
              ))}
            </section>
          )}

          <MedicineAudioList
            medications={activeMeds}
            activeMedId={activeMedId}
            isSpeaking={isSpeaking}
            onSpeakMedicine={(text, label, medId) => speak(text, label, medId)}
          />
        </div>
      </div>
    </div>
  );
};
