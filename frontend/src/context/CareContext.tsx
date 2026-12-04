import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import { CarePlanBundle, LanguageCode, LanguageOption, UserInfo } from '../types/carebridge';

export const LANGUAGES: LanguageOption[] = [
  { code: 'en', name: 'English', native: 'English', speech_lang: 'en-IN' },
  { code: 'hi', name: 'Hindi', native: 'हिन्दी', speech_lang: 'hi-IN' },
  { code: 'ta', name: 'Tamil', native: 'தமிழ்', speech_lang: 'ta-IN' },
  { code: 'te', name: 'Telugu', native: 'తెలుగు', speech_lang: 'te-IN' },
  { code: 'ml', name: 'Malayalam', native: 'മലയാളം', speech_lang: 'ml-IN' },
  { code: 'kn', name: 'Kannada', native: 'ಕನ್ನಡ', speech_lang: 'kn-IN' },
];

interface ToastMessage {
  id: string;
  type: 'success' | 'error' | 'info' | 'warning';
  text: string;
}

interface CareContextValue {
  activeBundle: CarePlanBundle | null;
  setActiveBundle: (bundle: CarePlanBundle | null) => void;
  refreshActiveBundle: () => Promise<void>;
  loadingPlan: boolean;
  language: LanguageCode;
  setLanguage: (lang: LanguageCode) => Promise<void>;
  translating: boolean;
  elderlyMode: boolean;
  setElderlyMode: (val: boolean) => void;
  highContrast: boolean;
  setHighContrast: (val: boolean) => void;
  user: UserInfo | null;
  setUser: (user: UserInfo | null, token?: string) => void;
  logout: () => void;
  loadDemo: (sampleId: string) => Promise<CarePlanBundle>;
  notify: (type: ToastMessage['type'], text: string) => void;
}

const CareContext = createContext<CareContextValue | undefined>(undefined);

export const CareProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [activeBundle, setActiveBundleState] = useState<CarePlanBundle | null>(null);
  const [loadingPlan, setLoadingPlan] = useState(false);
  const [translating, setTranslating] = useState(false);
  const [language, setLanguageState] = useState<LanguageCode>(
    () => (localStorage.getItem('carebridge_lang') as LanguageCode) || 'en'
  );
  const [elderlyMode, setElderlyModeState] = useState<boolean>(
    () => localStorage.getItem('carebridge_elderly') === 'true'
  );
  const [highContrast, setHighContrastState] = useState<boolean>(
    () => localStorage.getItem('carebridge_contrast') === 'true'
  );
  const [user, setUserState] = useState<UserInfo | null>(() => {
    const raw = localStorage.getItem('carebridge_user');
    return raw ? JSON.parse(raw) : null;
  });
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  const notify = useCallback((type: ToastMessage['type'], text: string) => {
    const id = Math.random().toString(36).slice(2);
    setToasts((prev) => [...prev, { id, type, text }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const setActiveBundle = useCallback((bundle: CarePlanBundle | null) => {
    setActiveBundleState(bundle);
    if (bundle) {
      localStorage.setItem('carebridge_active_plan_id', bundle.care_plan.id);
    } else {
      localStorage.removeItem('carebridge_active_plan_id');
    }
  }, []);

  const refreshActiveBundle = useCallback(async () => {
    if (!activeBundle?.care_plan.id) return;
    const updated = await api.getCarePlan(activeBundle.care_plan.id);
    setActiveBundleState(updated);
  }, [activeBundle?.care_plan.id]);

  // Restore last active care plan on mount
  useEffect(() => {
    const savedId = localStorage.getItem('carebridge_active_plan_id');
    if (savedId && !activeBundle) {
      setLoadingPlan(true);
      api
        .getCarePlan(savedId)
        .then((b) => setActiveBundleState(b))
        .catch(() => localStorage.removeItem('carebridge_active_plan_id'))
        .finally(() => setLoadingPlan(false));
    }
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('elderly-mode', elderlyMode);
    localStorage.setItem('carebridge_elderly', String(elderlyMode));
  }, [elderlyMode]);

  useEffect(() => {
    document.documentElement.classList.toggle('high-contrast-mode', highContrast);
    localStorage.setItem('carebridge_contrast', String(highContrast));
  }, [highContrast]);

  // Automatically translate newly loaded/uploaded care plans if user already selected a non-English language
  useEffect(() => {
    if (!activeBundle || language === 'en') return;
    if (activeBundle.care_plan.translations?.[language]) return;
    let cancelled = false;
    setTranslating(true);
    api
      .translateCarePlan(activeBundle.care_plan.id, language)
      .then((res) => {
        if (cancelled) return;
        setActiveBundleState((prev) => {
          if (!prev || prev.care_plan.id !== activeBundle.care_plan.id) return prev;
          return {
            ...prev,
            care_plan: {
              ...prev.care_plan,
              translations: {
                ...prev.care_plan.translations,
                [language]: { plan: res.translation, fidelity: res.fidelity },
              },
            },
          };
        });
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setTranslating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeBundle?.care_plan.id, language]);

  const setLanguage = useCallback(
    async (lang: LanguageCode) => {
      setLanguageState(lang);
      localStorage.setItem('carebridge_lang', lang);
      if (activeBundle && lang !== 'en' && !activeBundle.care_plan.translations?.[lang]) {
        setTranslating(true);
        try {
          const res = await api.translateCarePlan(activeBundle.care_plan.id, lang);
          setActiveBundleState((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              care_plan: {
                ...prev.care_plan,
                translations: {
                  ...prev.care_plan.translations,
                  [lang]: { plan: res.translation, fidelity: res.fidelity },
                },
              },
            };
          });
          notify('success', `Translated & verified in ${LANGUAGES.find((l) => l.code === lang)?.name}`);
        } catch (err: any) {
          notify('error', err?.message || 'Translation failed');
        } finally {
          setTranslating(false);
        }
      }
    },
    [activeBundle, notify]
  );

  const setUser = useCallback((u: UserInfo | null, token?: string) => {
    setUserState(u);
    if (u && token) {
      localStorage.setItem('carebridge_user', JSON.stringify(u));
      localStorage.setItem('carebridge_token', token);
    } else if (!u) {
      localStorage.removeItem('carebridge_user');
      localStorage.removeItem('carebridge_token');
    }
  }, []);

  const logout = useCallback(() => {
    setUser(null);
    notify('info', 'Signed out cleanly.');
  }, [setUser, notify]);

  const loadDemo = useCallback(
    async (sampleId: string) => {
      setLoadingPlan(true);
      try {
        const bundle = await api.loadDemoSample(sampleId);
        setActiveBundle(bundle);
        notify('success', `Loaded synthetic demo: ${bundle.patient.full_name}`);
        return bundle;
      } finally {
        setLoadingPlan(false);
      }
    },
    [setActiveBundle, notify]
  );

  return (
    <CareContext.Provider
      value={{
        activeBundle,
        setActiveBundle,
        refreshActiveBundle,
        loadingPlan,
        language,
        setLanguage,
        translating,
        elderlyMode,
        setElderlyMode: setElderlyModeState,
        highContrast,
        setHighContrast: setHighContrastState,
        user,
        setUser,
        logout,
        loadDemo,
        notify,
      }}
    >
      {children}
      {/* Toast Notifications */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm no-print">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`px-4 py-3 rounded-xl shadow-lg border text-sm font-semibold transition-all ${
              t.type === 'success'
                ? 'bg-emeraldcare-50 border-emeraldcare-600 text-emeraldcare-700'
                : t.type === 'error'
                ? 'bg-red-50 border-red-600 text-red-800'
                : t.type === 'warning'
                ? 'bg-amber-50 border-amber-600 text-amber-900'
                : 'bg-skycare-50 border-tealcare-600 text-navy-900'
            }`}
          >
            {t.text}
          </div>
        ))}
      </div>
    </CareContext.Provider>
  );
};

export function useCare() {
  const ctx = useContext(CareContext);
  if (!ctx) throw new Error('useCare must be used inside CareProvider');
  return ctx;
}

