import { CarePlanBundle, DemoSample, LanguageCode, TranslatedPlanBundle, UserInfo } from '../types/carebridge';

const API_BASE = import.meta.env.VITE_API_URL || '';

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const token = localStorage.getItem('carebridge_token');
  if (token) headers.Authorization = `Bearer ${token}`;
  const caregiverCode = sessionStorage.getItem('carebridge_caregiver_code');
  if (caregiverCode) headers['X-Caregiver-Code'] = caregiverCode;
  return headers;
}

async function parseErrorMessage(response: Response, fallback: string): Promise<string> {
  try {
    const data = await response.json();
    if (data?.detail) return data.detail;
  } catch {
    // Response body is not JSON; keep the status-based fallback message.
  }
  return fallback;
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const message = await parseErrorMessage(response, `Request failed (${response.status})`);
    throw new Error(message);
  }
  return response.json();
}

async function requestJson<T>(path: string, init: RequestInit = {}, includeAuth = true): Promise<T> {
  const headers: Record<string, string> = {
    ...(includeAuth ? getAuthHeaders() : {}),
    ...((init.headers as Record<string, string>) || {}),
  };
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  return handleResponse<T>(response);
}

export const api = {
  health() {
    return requestJson<{ status: string; app: string; tagline: string; llm_configured: boolean }>(
      '/api/health',
      {},
      false
    );
  },

  register(payload: { email: string; password: string; full_name: string; role: string; preferred_language: string }) {
    return requestJson<{ access_token: string; user: UserInfo }>(
      '/api/auth/register',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      false
    );
  },

  login(payload: { email: string; password: string }) {
    return requestJson<{ access_token: string; user: UserInfo }>(
      '/api/auth/login',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
      false
    );
  },

  getDemoSamples() {
    return requestJson<{ samples: DemoSample[] }>('/api/demo/samples', {}, false);
  },

  loadDemoSample(sampleId: string) {
    return requestJson<CarePlanBundle>(`/api/demo/load/${sampleId}`, { method: 'POST' });
  },

  uploadDocument(file?: File | null, rawText?: string) {
    const formData = new FormData();
    if (file) formData.append('file', file);
    if (rawText) formData.append('raw_text', rawText);
    return requestJson<CarePlanBundle>('/api/documents/upload', { method: 'POST', body: formData });
  },

  processText(raw_text: string, is_demo = false) {
    return requestJson<CarePlanBundle>('/api/documents/process-text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text, is_demo }),
    });
  },

  listCarePlans() {
    return requestJson<{
      care_plans: {
        id: string;
        title: string;
        patient_name: string;
        condition: string;
        discharge_date: string;
        status: string;
        is_demo: boolean;
      }[];
    }>('/api/care-plans');
  },

  getCarePlan(planId: string) {
    return requestJson<CarePlanBundle>(`/api/care-plans/${planId}`);
  },

  acknowledgeAmbiguities(planId: string, acknowledgedBy: string) {
    return requestJson<CarePlanBundle>(`/api/care-plans/${planId}/acknowledge-ambiguities`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ acknowledged_by: acknowledgedBy }),
    });
  },

  translateCarePlan(planId: string, languageCode: LanguageCode) {
    return requestJson<{
      care_plan_id: string;
      language_code: LanguageCode;
      translation: TranslatedPlanBundle['plan'];
      fidelity: TranslatedPlanBundle['fidelity'];
    }>(`/api/care-plans/${planId}/translate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ language_code: languageCode }),
    });
  },

  updateReminderStatus(reminderId: string, status: 'pending' | 'taken' | 'missed') {
    return requestJson<{ id: string; status: string; taken_at: string | null; safety_note: string | null }>(
      `/api/reminders/${reminderId}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ status }),
      }
    );
  },

  confirmClockTime(medicationId: string, slot: string, clock_time: string) {
    return requestJson<{ medication_id: string; specific_clock_times: Record<string, string>; clock_time_source: string }>(
      `/api/medications/${medicationId}/confirm-time`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ slot, clock_time }),
      }
    );
  },

  askVoiceAssistant(care_plan_id: string, question: string, language_code: LanguageCode) {
    return requestJson<{ answer: string; grounded_sources: string[]; language_code: LanguageCode }>('/api/voice/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ care_plan_id, question, language_code }),
    });
  },

  verifyFamilyAccess(care_plan_id: string, access_code: string) {
    return requestJson<{ authorized: boolean; mode: string; bundle: CarePlanBundle }>('/api/family/verify-access', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ care_plan_id, access_code }),
    });
  },

  getFridgeSheetPdfUrl(planId: string) {
    return `${API_BASE}/api/care-plans/${planId}/fridge-sheet.pdf`;
  },

  async downloadFridgeSheetPdf(planId: string, patientName: string) {
    const response = await fetch(`${API_BASE}/api/care-plans/${planId}/fridge-sheet.pdf`, {
      headers: { ...getAuthHeaders() },
    });
    if (!response.ok) {
      const message = await parseErrorMessage(response, `Download failed (${response.status})`);
      throw new Error(message);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    const safeName = patientName.replace(/[^a-zA-Z0-9]+/g, '_') || 'patient';
    link.href = url;
    link.download = `CareBridge_Fridge_Sheet_${safeName}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },
};
