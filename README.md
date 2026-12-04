# CAREBRIDGE AI

**Tagline:** *"From Medical Instructions to Everyday Understanding."*

CAREBRIDGE AI is an AI-powered patient-friendly hospital discharge and recovery assistant built for elderly patients, patients with low literacy, regional Indian language speakers, and family caregivers. It converts complicated hospital discharge summaries into simple, structured, multilingual recovery plans while enforcing strict source fidelity without changing, removing, or inventing medical instructions.

---

## Project Overview

Patients often leave hospitals with discharge papers packed with clinical abbreviations (`OD`, `BD`, `TDS`, `AC`, `PC`, `HS`, `SOS`), dense medication schedules, and buried emergency warnings. CAREBRIDGE AI solves this through:

1. **AI Discharge Summary Processor** — Parses PDF, DOCX, TXT, and image uploads (with Vision LLM / Tesseract OCR when configured) into structured medical records.
2. **AI Medical Fidelity Engine (Core Innovation)** — Runs 10 automated checks comparing the original discharge summary against the generated care plan, flags missing/ambiguous items as *"Needs confirmation from healthcare professional."*, and gates publishing until reviewed.
3. **Multilingual Care Plans** — Translates into English, Tamil, Telugu, Hindi, Malayalam, and Kannada while preserving medicine names, numerical dosages, dates, and warning signs, plus translation fidelity verification.
4. **Smart Medicine Scheduler** — Organizes Morning, Afternoon, Evening, Night, and SOS doses without inventing clock times unless documented or confirmed by the patient.
5. **Voice Care Assistant** — Browser Speech Synthesis (text-to-speech) + Speech Recognition + source-grounded Q&A.
6. **Visual Recovery Timeline & Emergency Warning System** — Day-by-day view grounded strictly in documented durations, plus RED / ORANGE / BLUE warning categorization.
7. **Family Care Mode & Printable Fridge Sheet PDF** — Caregiver-authorized view and one-page high-contrast PDF download.

---

## Architecture

```
Carebridge/
├── backend/
│   ├── app/
│   │   ├── api/routes.py               # FastAPI REST endpoints
│   │   ├── core/                       # Config, SQLAlchemy DB, PBKDF2 + JWT auth
│   │   ├── data/demo_summaries.py      # 3 synthetic hospital discharge demos
│   │   ├── models/db_models.py         # 11 relational tables
│   │   ├── schemas/carebridge.py       # Pydantic request/response schemas
│   │   ├── services/
│   │   │   ├── document_parser.py      # PDF, DOCX, TXT, Image OCR extraction
│   │   │   ├── ai_extractor.py         # Gemini/OpenAI JSON + offline deterministic parser
│   │   │   ├── fidelity_engine.py      # 10-point Medical Fidelity + Translation checks
│   │   │   ├── translator.py           # EN/TA/TE/HI/ML/KN care plan translation
│   │   │   ├── timeline_builder.py     # Source-grounded 1-7 day recovery timeline
│   │   │   ├── voice_qa.py             # Source-grounded Q&A assistant
│   │   │   ├── fridge_sheet_pdf.py     # ReportLab one-page PDF generator
│   │   │   └── care_plan_pipeline.py   # End-to-end orchestration & persistence
│   │   └── main.py
│   └── tests/test_carebridge.py        # Pytest suite
├── database/
│   └── schema.sql                      # PostgreSQL / Supabase DDL + RLS policies
└── frontend/
    └── src/
        ├── api/client.ts               # Typed REST API client
        ├── context/CareContext.tsx      # Care plan, language, accessibility & auth state
        ├── components/                 # Layout, WarningBanner, FridgeSheetModal
        └── pages/                      # All 12 routes (/, /login, /dashboard, etc.)
```

---

## Technology Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide React, Framer Motion, Recharts, React Router
- **Backend:** Python 3.12, FastAPI, SQLAlchemy, Pydantic, ReportLab (PDF generation), pypdf, python-docx, Pillow
- **Database:** SQLite (zero-config local/demo default) & PostgreSQL / Supabase (`database/schema.sql` with RLS)
- **Voice:** Web Speech API (`speechSynthesis` & `SpeechRecognition`) + FastAPI source-grounded Q&A

---

## Installation Instructions

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.venv\Scripts\uvicorn main:app --reload --port 8000
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Environment Variables

Configure `backend/.env` (never place API keys in frontend files):

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | SQLite or PostgreSQL/Supabase connection string | `sqlite:///./carebridge.db` |
| `JWT_SECRET` | Secret key for JWT authentication | dev secret |
| `GEMINI_API_KEY` | Optional Google Gemini API key for LLM extraction/translation/OCR | empty (uses offline engine) |
| `OPENAI_API_KEY` | Optional OpenAI API key | empty |
| `LLM_PROVIDER` | `auto`, `gemini`, `openai`, or `deterministic` | `auto` |

---

## API Documentation

Interactive Swagger docs are available at `http://127.0.0.1:8000/docs` when the backend is running.

- `GET /api/health` — Backend health & LLM configuration status
- `POST /api/auth/register` & `POST /api/auth/login` — User registration and JWT login
- `GET /api/demo/samples` — List the 3 synthetic demo discharge summaries
- `POST /api/demo/load/{sample_id}` — Process & load `demo-diabetes`, `demo-postop`, or `demo-cardiac`
- `POST /api/documents/upload` — Upload PDF, DOCX, TXT, or Image (or pasted text)
- `GET /api/care-plans/{plan_id}` — Retrieve full CarePlan bundle
- `POST /api/care-plans/{plan_id}/acknowledge-ambiguities` — Review flagged items & publish plan
- `POST /api/care-plans/{plan_id}/translate` — Translate into `en`, `ta`, `te`, `hi`, `ml`, `kn` with fidelity report
- `PATCH /api/reminders/{reminder_id}` — Mark dose as `taken`, `missed`, or `pending`
- `PATCH /api/medications/{medication_id}/confirm-time` — Save patient-confirmed clock time
- `POST /api/voice/ask` — Source-grounded Voice Assistant Q&A
- `POST /api/family/verify-access` — Caregiver access verification
- `GET /api/care-plans/{plan_id}/fridge-sheet.pdf` — Download one-page printable PDF Fridge Sheet

---

## Demo Instructions (Zero External Credentials Needed)

1. Open `http://localhost:5173`.
2. Click **"Explore Demo"** on the Landing Page (or visit `/upload` and choose **Diabetes Management**, **Post-Operative Recovery**, or **Cardiac Post-Stent Recovery**).
3. Inspect the **Medical Fidelity Engine** (`/verification`) to see all 10 preservation checks, side-by-side comparison, and flagged ambiguities (`Needs confirmation from healthcare professional.`).
4. Switch languages in the top bar or `/care-plan` (Tamil, Telugu, Hindi, Malayalam, Kannada) and inspect translation fidelity.
5. Open **Medicines** (`/medications`), **Recovery Timeline** (`/recovery`), **Voice Help** (`/voice`), **Family Mode** (`/family`), and download the **Fridge Sheet PDF**.

