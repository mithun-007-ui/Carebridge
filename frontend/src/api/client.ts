import { CarePlanBundle, DemoSample, LanguageCode, TranslatedPlanBundle, UserInfo } from '../types/carebridge';

const API_BASE = import.meta.env.VITE_API_URL || '';

function getAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {};
  const token = localStorage.getItem('carebridge_token');
  if (token) headers.Authorization = `Bearer ${token}`;
  const cgCode = sessionStorage.getItem('carebridge_caregiver_code');
  if (cgCode) headers['X-Caregiver-Code'] = cgCode;
  return headers;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) msg = data.detail;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  async health() {
    const res = await fetch(`${API_BASE}/api/health`);
    return handleResponse<{ status: string; app: string; tagline: string; llm_configured: boolean }>(res);
  },

  async register(payload: { email: string; password: string; full_name: string; role: string; preferred_language: string }) {
    const res = await fetch(`${API_BASE}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<{ access_token: string; user: UserInfo }>(res);
  },

  async login(payload: { email: string; password: string }) {
    const res = await fetch(`${API_BASE}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse<{ access_token: string; user: UserInfo }>(res);
  },

  async getDemoSamples() {
    const res = await fetch(`${API_BASE}/api/demo/samples`);
    return handleResponse<{ samples: DemoSample[] }>(res);
  },

  async loadDemoSample(sampleId: string) {
    const res = await fetch(`${API_BASE}/api/demo/load/${sampleId}`, {
      method: 'POST',
      headers: { ...getAuthHeaders() },
    });
    return handleResponse<CarePlanBundle>(res);
  },

  async uploadDocument(file?: File | null, rawText?: string) {
    const formData = new FormData();
    if (file) formData.append('file', file);
    if (rawText) formData.append('raw_text', rawText);
    const res = await fetch(`${API_BASE}/api/documents/upload`, {
      method: 'POST',
      headers: { ...getAuthHeaders() },
      body: formData,
    });
    return handleResponse<CarePlanBundle>(res);
  },

  async processText(raw_text: string, is_demo = false) {
    const res = await fetch(`${API_BASE}/api/documents/process-text`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ raw_text, is_demo }),
    });
    return handleResponse<CarePlanBundle>(res);
  },

  async listCarePlans() {
    const res = await fetch(`${API_BASE}/api/care-plans`, {
      headers: { ...getAuthHeaders() },
    });
    return handleResponse<{
      care_plans: {
        id: string;
        title: string;
        patient_name: string;
        condition: string;
        discharge_date: string;
        status: string;
        is_demo: boolean;
      }[];
    }>(res);
  },

  async getCarePlan(planId: string) {
    const res = await fetch(`${API_BASE}/api/care-plans/${planId}`, {
      headers: { ...getAuthHeaders() },
    });
    return handleResponse<CarePlanBundle>(res);
  },

  async acknowledgeAmbiguities(planId: string, acknowledgedBy: string) {
    const res = await fetch(`${API_BASE}/api/care-plans/${planId}/acknowledge-ambiguities`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ acknowledged_by: acknowledgedBy }),
    });
    return handleResponse<CarePlanBundle>(res);
  },

  async translateCarePlan(planId: string, languageCode: LanguageCode) {
    const res = await fetch(`${API_BASE}/api/care-plans/${planId}/translate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ language_code: languageCode }),
    });
    return handleResponse<{
      care_plan_id: string;
      language_code: LanguageCode;
      translation: TranslatedPlanBundle['plan'];
      fidelity: TranslatedPlanBundle['fidelity'];
    }>(res);
  },

  async updateReminderStatus(reminderId: string, status: 'pending' | 'taken' | 'missed') {
    const res = await fetch(`${API_BASE}/api/reminders/${reminderId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ status }),
    });
    return handleResponse<{ id: string; status: string; taken_at: string | null; safety_note: string | null }>(res);
  },

  async confirmClockTime(medicationId: string, slot: string, clock_time: string) {
    const res = await fetch(`${API_BASE}/api/medications/${medicationId}/confirm-time`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ slot, clock_time }),
    });
    return handleResponse<{ medication_id: string; specific_clock_times: Record<string, string>; clock_time_source: string }>(res);
  },

  async askVoiceAssistant(care_plan_id: string, question: string, language_code: LanguageCode) {
    const res = await fetch(`${API_BASE}/api/voice/ask`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ care_plan_id, question, language_code }),
    });
    return handleResponse<{ answer: string; grounded_sources: string[]; language_code: LanguageCode }>(res);
  },

  async verifyFamilyAccess(care_plan_id: string, access_code: string) {
    const res = await fetch(`${API_BASE}/api/family/verify-access`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...getAuthHeaders() },
      body: JSON.stringify({ care_plan_id, access_code }),
    });
    return handleResponse<{ authorized: boolean; mode: string; bundle: CarePlanBundle }>(res);
  },

  getFridgeSheetPdfUrl(planId: string) {
    return `${API_BASE}/api/care-plans/${planId}/fridge-sheet.pdf`;
  },

  async downloadFridgeSheetPdf(planId: string, patientName: string) {
    const res = await fetch(`${API_BASE}/api/care-plans/${planId}/fridge-sheet.pdf`, {
      headers: { ...getAuthHeaders() },
    });
    if (!res.ok) {
      let msg = `Download failed (${res.status})`;
      try {
        const data = await res.json();
        if (data?.detail) msg = data.detail;
      } catch {
        // ignore
      }
      throw new Error(msg);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    const safeName = patientName.replace(/[^a-zA-Z0-9]+/g, '_') || 'patient';
    a.href = url;
    a.download = `CareBridge_Fridge_Sheet_${safeName}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
};

