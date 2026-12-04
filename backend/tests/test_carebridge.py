import io
import os
import sys
import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.pdfgen import canvas

# Ensure deterministic mode & isolated test DB
os.environ["DATABASE_URL"] = "sqlite:///./test_carebridge.db"
os.environ["LLM_PROVIDER"] = "deterministic"

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.database import Base, engine  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("test_carebridge.db"):
        os.remove("test_carebridge.db")


client = TestClient(app)


def test_health_and_languages():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    lang_res = client.get("/api/languages")
    assert lang_res.status_code == 200
    codes = {l["code"] for l in lang_res.json()["languages"]}
    assert codes == {"en", "ta", "te", "hi", "ml", "kn"}


@pytest.mark.parametrize("sample_id,expected_name", [
    ("demo-diabetes", "Rajeshwari Devi"),
    ("demo-postop", "Arvind Kumar"),
    ("demo-cardiac", "Venkat Rao"),
])
def test_all_three_synthetic_demos_and_timeline(sample_id, expected_name):
    res = client.post(f"/api/demo/load/{sample_id}")
    assert res.status_code == 200
    bundle = res.json()
    assert bundle["patient"]["full_name"] == expected_name
    assert bundle["care_plan"]["is_demo"] is True
    assert len(bundle["care_plan"]["daily_timeline"]) >= 3
    assert len(bundle["care_plan"]["daily_timeline"]) <= 7
    checks = bundle["verification_reports"][0]["checks"]
    assert len(checks) == 10
    assert not any(c["status"] == "FAIL" for c in checks)
    ack = client.post(f"/api/care-plans/{bundle['care_plan']['id']}/acknowledge-ambiguities", json={"acknowledged_by": "Tester"})
    assert ack.status_code == 200


def test_fidelity_engine_multilingual_voice_family_and_pdf():
    # Load Diabetes demo
    res = client.post("/api/demo/load/demo-diabetes")
    assert res.status_code == 200
    bundle = res.json()
    plan_id = bundle["care_plan"]["id"]

    # Methylcobalamin has missing duration -> flagged for confirmation, never invented
    methyl = next(m for m in bundle["medications"] if "Methylcobalamin" in m["name"])
    assert methyl["needs_confirmation"] is True
    assert "Needs confirmation from healthcare professional" in methyl["duration"]

    # Fidelity Engine has 10 checks and gates publishing until ambiguities are reviewed
    report = bundle["verification_reports"][0]
    assert len(report["checks"]) == 10
    assert report["has_unresolved_ambiguities"] is True
    assert bundle["care_plan"]["status"] == "needs_review"

    # Acknowledge ambiguities & publish
    pub = client.post(f"/api/care-plans/{plan_id}/acknowledge-ambiguities", json={"acknowledged_by": "Tester"})
    assert pub.status_code == 200
    assert pub.json()["care_plan"]["status"] == "published"

    # Translate to all 5 Indian languages and verify translation fidelity
    for lang in ["ta", "te", "hi", "ml", "kn"]:
        tr = client.post(f"/api/care-plans/{plan_id}/translate", json={"language_code": lang})
        assert tr.status_code == 200
        tr_data = tr.json()
        assert tr_data["language_code"] == lang
        assert all(c["status"] == "PASS" for c in tr_data["fidelity"]["checks"])

    # Medicine reminder update & clock time confirmation
    rem = bundle["reminders"][0]
    r_upd = client.patch(f"/api/reminders/{rem['id']}", json={"status": "missed"})
    assert r_upd.status_code == 200
    assert "Never double up" in r_upd.json()["safety_note"]

    med_no_time = next(m for m in bundle["medications"] if "Metformin" in m["name"])
    assert med_no_time["clock_time_source"] == "not_specified"
    c_time = client.patch(
        f"/api/medications/{med_no_time['id']}/confirm-time",
        json={"slot": "morning", "clock_time": "08:00"},
    )
    assert c_time.status_code == 200
    assert c_time.json()["clock_time_source"] == "patient_confirmed"

    # Voice Assistant Q&A: grounded question & out-of-scope fallback
    q_ok = client.post("/api/voice/ask", json={"care_plan_id": plan_id, "question": "What medicines should I take today?"})
    assert q_ok.status_code == 200
    assert "Metformin" in q_ok.json()["answer"]

    q_miss = client.post("/api/voice/ask", json={"care_plan_id": plan_id, "question": "Can I take ibuprofen with herbal tea?"})
    assert q_miss.status_code == 200
    assert "not available in your discharge summary" in q_miss.json()["answer"]

    # Family Care Mode (demo access)
    fam = client.post("/api/family/verify-access", json={"care_plan_id": plan_id, "access_code": "CARE-2026"})
    assert fam.status_code == 200
    assert fam.json()["authorized"] is True

    # Fridge Sheet PDF download
    pdf_res = client.get(f"/api/care-plans/{plan_id}/fridge-sheet.pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content.startswith(b"%PDF-")


def test_pdf_docx_txt_and_image_uploads_plus_auth():
    # Register & login
    reg = client.post(
        "/api/auth/register",
        json={"email": "patient@example.com", "password": "Password123", "full_name": "Test Patient", "role": "patient"},
    )
    assert reg.status_code == 200
    token = reg.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "patient@example.com"

    # 1. DOCX upload
    doc = Document()
    doc.add_paragraph("Patient Name: Meena Kumari")
    doc.add_paragraph("Discharge Date: 2026-12-03")
    doc.add_paragraph("Primary Diagnosis: Acute Gastritis")
    doc.add_paragraph("Discharge Medications:")
    doc.add_paragraph("1. Cap. Omeprazole 20 mg - 1 cap OD AC for 14 days.")
    doc.add_paragraph("Warning Signs:")
    doc.add_paragraph("- [RED - IMMEDIATE] Vomiting blood or black stools: Seek emergency care immediately.")
    doc.add_paragraph("Follow-up Appointment:")
    doc.add_paragraph("- Gastroenterology OPD on 2026-12-17 at 10:00 AM.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    up_docx = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("discharge.docx", buf.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_docx.status_code == 200
    data = up_docx.json()
    assert data["patient"]["full_name"] == "Meena Kumari"
    assert data["document"]["extraction_method"] == "python_docx_parser"
    assert len(data["medications"]) == 1
    assert data["medications"][0]["dosage"] == "20 mg"

    # Family Care Mode rejects invalid access code on private patient plan
    bad_fam = client.post(
        "/api/family/verify-access",
        json={"care_plan_id": data["care_plan"]["id"], "access_code": "WRONG-0000"},
    )
    assert bad_fam.status_code == 403

    # 2. PDF upload (in-memory generated PDF)
    pdf_buf = io.BytesIO()
    c = canvas.Canvas(pdf_buf)
    c.drawString(72, 760, "Patient Name: Suresh Babu")
    c.drawString(72, 740, "Discharge Date: 2026-12-03")
    c.drawString(72, 720, "Primary Diagnosis: Community Acquired Pneumonia")
    c.drawString(72, 700, "Discharge Medications:")
    c.drawString(72, 680, "1. Tab. Azithromycin 500 mg - 1 tab OD PC for 5 days.")
    c.drawString(72, 660, "Warning Signs:")
    c.drawString(72, 640, "- [RED - IMMEDIATE] Breathing trouble or bluish lips: Go to emergency department.")
    c.save()
    pdf_buf.seek(0)

    up_pdf = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("discharge.pdf", pdf_buf.read(), "application/pdf")},
    )
    assert up_pdf.status_code == 200
    pdf_data = up_pdf.json()
    assert pdf_data["patient"]["full_name"] == "Suresh Babu"
    assert pdf_data["document"]["extraction_method"] == "pypdf_text_extraction"
    assert pdf_data["medications"][0]["dosage"] == "500 mg"

    # 3. Raw text upload with intentionally missing medicine dosage & duration -> never invented
    up_txt = client.post(
        "/api/documents/process-text",
        json={"raw_text": "Patient Name: Anonymous\nDischarge Medications:\n1. Tab. MysteryMed - take sometimes"},
    )
    assert up_txt.status_code == 200
    txt_data = up_txt.json()
    assert txt_data["medications"][0]["needs_confirmation"] is True
    assert "Needs confirmation from healthcare professional" in txt_data["medications"][0]["dosage"]

    # 4. Image uploads (PNG, JPG, JPEG) and Scanned PDF without OCR engine refuse to guess text (422)
    for fname, fmt, mime in [("scan.png", "PNG", "image/png"), ("scan.jpg", "JPEG", "image/jpeg"), ("scan.jpeg", "JPEG", "image/jpeg")]:
        img_buf = io.BytesIO()
        Image.new("RGB", (100, 100), color="white").save(img_buf, format=fmt)
        img_buf.seek(0)
        up_img = client.post("/api/documents/upload", files={"file": (fname, img_buf.read(), mime)})
        assert up_img.status_code == 422
        detail_low = up_img.json()["detail"].lower()
        assert "never guess" in detail_low or "ocr confidence is low" in detail_low

    # Scanned PDF (blank page with no embedded text layer) -> 422
    blank_pdf = io.BytesIO()
    canvas.Canvas(blank_pdf).save()
    blank_pdf.seek(0)
    up_scan_pdf = client.post("/api/documents/upload", files={"file": ("scanned.pdf", blank_pdf.read(), "application/pdf")})
    assert up_scan_pdf.status_code == 422
    assert "scanned" in up_scan_pdf.json()["detail"].lower()


def test_adversarial_fidelity_all_10_cases():
    from app.services.ai_extractor import deterministic_extract
    from app.services.document_parser import assess_ocr_confidence
    from app.services.fidelity_engine import run_medical_fidelity_check, verify_translation_fidelity

    base_source = """Patient Name: Test Case
Discharge Date: 2026-12-01
Primary Diagnosis: Hypertension
Discharge Medications:
1. Tab. Amlodipine 5 mg - 1 tab OD PC for 30 days.
2. Tab. Metformin 500 mg - 1 tab BD PC for 30 days.
Dietary Instructions:
- Low salt diet (<5g/day).
- Avoid sugary drinks.
Warning Signs:
- [RED - IMMEDIATE] Severe chest pain: Go to emergency room.
Follow-up Appointment:
- Medicine OPD on 2026-12-15 at 10:00 AM.
"""
    valid = deterministic_extract(base_source)
    ok_rep = run_medical_fidelity_check(base_source, valid)
    assert ok_rep["has_unresolved_ambiguities"] is False

    # 1. Missing medicine
    c1 = deterministic_extract(base_source)
    c1["medications"] = c1["medications"][:1]
    r1 = run_medical_fidelity_check(base_source, c1)
    assert r1["checks"][0]["status"] == "FAIL"
    assert r1["has_unresolved_ambiguities"] is True

    # 2. Changed medicine dosage (5 mg -> 50 mg)
    c2 = deterministic_extract(base_source)
    c2["medications"][0]["dosage"] = "50 mg"
    r2 = run_medical_fidelity_check(base_source, c2)
    assert r2["checks"][2]["status"] == "FAIL"

    # 3. Changed frequency (OD -> BD)
    c3 = deterministic_extract(base_source)
    c3["medications"][0]["frequency"] = "BD (twice a day)"
    r3 = run_medical_fidelity_check(base_source, c3)
    assert r3["checks"][3]["status"] == "FAIL"

    # 4. Missing duration
    missing_dur_src = base_source.replace("for 30 days.", "(duration not specified).")
    c4 = deterministic_extract(missing_dur_src)
    r4 = run_medical_fidelity_check(missing_dur_src, c4)
    assert r4["checks"][4]["status"] == "UNVERIFIED"
    assert r4["has_unresolved_ambiguities"] is True

    # 5. Altered follow-up date (2026-12-15 -> 2026-12-20)
    c5 = deterministic_extract(base_source)
    c5["appointments"][0]["appointment_date"] = "2026-12-20"
    r5 = run_medical_fidelity_check(base_source, c5)
    assert r5["checks"][7]["status"] == "FAIL"

    # 6. Missing warning signs
    c6 = deterministic_extract(base_source)
    c6["warning_signs"] = []
    r6 = run_medical_fidelity_check(base_source, c6)
    assert r6["checks"][6]["status"] == "FAIL"

    # 7. Invented medicine
    c7 = deterministic_extract(base_source)
    c7["medications"].append({
        "name": "Tab. InventedDrug 100 mg",
        "dosage": "100 mg",
        "frequency": "OD",
        "duration": "10 days",
        "food_instruction": "After food",
        "simple_explanation": "Take InventedDrug.",
        "original_line": "Tab. InventedDrug 100 mg - 1 tab OD",
        "needs_confirmation": False,
    })
    r7 = run_medical_fidelity_check(base_source, c7)
    assert r7["checks"][8]["status"] == "FAIL"

    # 8. Incorrect translated dosage (500 mg -> 50 mg)
    tr_bad = {
        "medications": [
            {"name": "Tab. Amlodipine 5 mg", "dosage": "5 mg", "simple_explanation": "Take 5 mg"},
            {"name": "Tab. Metformin 500 mg", "dosage": "50 mg", "simple_explanation": "Take 50 mg"},
        ],
        "warning_signs": valid["warning_signs"],
        "appointments": valid["appointments"],
    }
    r8 = verify_translation_fidelity(valid, tr_bad, "hi")
    assert r8["checks"][1]["status"] == "FAIL"
    assert r8["has_unresolved_ambiguities"] is True

    # 9. Missing dietary instructions
    c9 = deterministic_extract(base_source)
    c9["dietary_instructions"] = []
    r9 = run_medical_fidelity_check(base_source, c9)
    assert r9["checks"][9]["status"] == "FAIL"

    # 10. Ambiguous medical abbreviation ('10 u q.d. as directed')
    ambig_src = "Patient Name: Test\nPrimary Diagnosis: Diabetes\nDischarge Medications:\n1. Inj. Insulin 10 u - q.d. as directed\n"
    c10 = deterministic_extract(ambig_src)
    assert c10["medications"][0]["needs_confirmation"] is True
    r10 = run_medical_fidelity_check(ambig_src, c10)
    assert r10["has_unresolved_ambiguities"] is True

    # OCR low confidence rejection (both short text & symbol noise)
    ok_short, reason_short = assess_ocr_confidence("abc 123")
    assert ok_short is False
    assert "clearer" in reason_short.lower()
    ok_low, reason_low = assess_ocr_confidence("@@@ ### $$$ %%% ^^^ &&& *** 12 !! ~~ ?? //")
    assert ok_low is False
    assert "low" in reason_low.lower()


def test_gemini_client_security_timeout_and_rate_limit(monkeypatch):
    import asyncio
    import httpx
    from app.core.config import get_settings
    from app.services.gemini_client import GeminiServiceError, _sanitize_message, gemini_generate_json

    fake_secret = "FAKE_TEST_SECRET_KEY_12345"
    assert fake_secret not in _sanitize_message(f"Failure with {fake_secret} leaked", fake_secret)

    # Ensure offline fallback test doesn't leak key in config
    settings = get_settings()
    monkeypatch.setattr(settings, "GEMINI_API_KEY", fake_secret)
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3-flash-preview")

    captured_urls = []
    captured_headers = []
    calls = {"n": 0}

    class MockResp:
        def __init__(self, status_code, payload=None, headers=None):
            self.status_code = status_code
            self._payload = payload or {}
            self.headers = headers or {}

        def json(self):
            return self._payload

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            calls["n"] += 1
            captured_urls.append(url)
            captured_headers.append(headers or {})
            if calls["n"] == 1:
                return MockResp(429, headers={"Retry-After": "0"})
            return MockResp(200, {"candidates": [{"content": {"parts": [{"text": '{"status":"ok"}'}]}}]})

    monkeypatch.setattr(httpx, "AsyncClient", MockClient)
    out = asyncio.run(gemini_generate_json([{"text": "hi"}], max_retries=2))
    assert out["status"] == "ok"
    assert calls["n"] == 2
    assert all(fake_secret not in u for u in captured_urls)
    assert captured_headers[0]["x-goog-api-key"] == fake_secret

    class TimeoutClient(MockClient):
        async def post(self, url, headers=None, json=None):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "AsyncClient", TimeoutClient)
    with pytest.raises(GeminiServiceError) as exc_info:
        asyncio.run(gemini_generate_json([{"text": "hi"}], max_retries=0))
    assert "timed out" in str(exc_info.value).lower()
    assert fake_secret not in str(exc_info.value)


def test_phase4_fidelity_stress_cases():
    from app.services.ai_extractor import deterministic_extract
    from app.services.fidelity_engine import run_medical_fidelity_check, verify_translation_fidelity

    src = """Patient Name: Stress Test
Discharge Date: 2026-12-03
Primary Diagnosis: Diabetes and Thyroid Care
Discharge Medications:
1. Tab. Glimepiride 0.5 mg - 1 tab OD AC for 30 days.
2. Tab. Methylcobalamin 1500 mcg - 1 tab OD PC for 30 days.
3. Tab. Metformin 500 mg - 1 tab BD PC for 30 days.
Dietary Instructions:
- Balanced diabetic diet.
Warning Signs:
- [RED - IMMEDIATE] Blood sugar below 70 mg/dL: Seek emergency help.
Follow-up Appointment:
- Endocrine Clinic on 2026-12-20 at 10:00 AM.
"""
    valid = deterministic_extract(src)
    assert run_medical_fidelity_check(src, valid)["has_unresolved_ambiguities"] is False

    # Similar medicine name swap (Glimepiride -> Glipizide)
    sim = deterministic_extract(src)
    sim["medications"][0]["name"] = "Tab. Glipizide 0.5 mg"
    rep_sim = run_medical_fidelity_check(src, sim)
    assert rep_sim["checks"][0]["status"] == "FAIL"
    assert rep_sim["checks"][1]["status"] == "FAIL"

    # Decimal dosage difference (0.5 mg -> 5 mg) in English & translation
    dec = deterministic_extract(src)
    dec["medications"][0]["dosage"] = "5 mg"
    assert run_medical_fidelity_check(src, dec)["checks"][2]["status"] == "FAIL"

    tr_dec_bad = {
        "medications": [
            {"name": "Tab. Glimepiride", "dosage": "5 mg", "duration": "30 days", "food_instruction": "Before food", "simple_explanation": "Take 5 mg"},
            {"name": "Tab. Methylcobalamin", "dosage": "1500 mcg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 1500 mcg"},
            {"name": "Tab. Metformin", "dosage": "500 mg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 500 mg"},
        ],
        "warning_signs": valid["warning_signs"],
        "appointments": valid["appointments"],
    }
    assert verify_translation_fidelity(valid, tr_dec_bad, "hi")["checks"][1]["status"] == "FAIL"

    # mg vs mcg mismatch (1500 mcg -> 1500 mg) in English & translation
    unit_bad = deterministic_extract(src)
    unit_bad["medications"][1]["dosage"] = "1500 mg"
    assert run_medical_fidelity_check(src, unit_bad)["checks"][2]["status"] == "FAIL"

    tr_unit_bad = {
        "medications": [
            {"name": "Tab. Glimepiride", "dosage": "0.5 mg", "duration": "30 days", "food_instruction": "Before food", "simple_explanation": "Take 0.5 mg"},
            {"name": "Tab. Methylcobalamin", "dosage": "1500 mg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 1500 mg"},
            {"name": "Tab. Metformin", "dosage": "500 mg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 500 mg"},
        ],
        "warning_signs": valid["warning_signs"],
        "appointments": valid["appointments"],
    }
    assert verify_translation_fidelity(valid, tr_unit_bad, "ta")["checks"][1]["status"] == "FAIL"

    # Before food inverted to After food + RED downgraded to BLUE in translation
    tr_term_bad = {
        "medications": [
            {"name": "Tab. Glimepiride", "dosage": "0.5 mg", "duration": "30 days", "food_instruction": "खाना खाने के बाद (After food)", "simple_explanation": "Take 0.5 mg"},
            {"name": "Tab. Methylcobalamin", "dosage": "1500 mcg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 1500 mcg"},
            {"name": "Tab. Metformin", "dosage": "500 mg", "duration": "30 days", "food_instruction": "After food", "simple_explanation": "Take 500 mg"},
        ],
        "warning_signs": [{"severity": "BLUE", "title": "Low sugar", "simple_instruction": "Relax", "action_required": "Wait"}],
        "appointments": valid["appointments"],
    }
    rep_term = verify_translation_fidelity(valid, tr_term_bad, "hi")
    assert rep_term["checks"][4]["status"] == "FAIL"  # RED urgency downgraded
    assert rep_term["checks"][5]["status"] == "FAIL"  # food timing polarity inverted

    # Conflicting durations in single line
    conflict_src = "Patient Name: X\nPrimary Diagnosis: Pain\nDischarge Medications:\n1. Tab. Paracetamol 500 mg - 1 tab BD for 5 days (or 7 days).\n"
    c_ext = deterministic_extract(conflict_src)
    assert c_ext["medications"][0]["needs_confirmation"] is True
    assert "Conflicting durations" in (c_ext["medications"][0]["confirmation_reason"] or "")


def test_phase4_security_ownership_and_upload_validation():
    # Register Owner and Other User (even with role='caregiver')
    r_owner = client.post(
        "/api/auth/register",
        json={"email": "owner@example.com", "password": "StrongPass!1", "full_name": "Owner Patient", "role": "patient"},
    )
    assert r_owner.status_code == 200
    owner_tok = r_owner.json()["access_token"]

    r_other = client.post(
        "/api/auth/register",
        json={"email": "othercg@example.com", "password": "StrongPass!2", "full_name": "Other Caregiver", "role": "caregiver"},
    )
    assert r_other.status_code == 200
    other_tok = r_other.json()["access_token"]

    # Invalid file extension (.exe) -> 415
    bad_ext = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {owner_tok}"},
        files={"file": ("malware.exe", b"MZ1234", "application/octet-stream")},
    )
    assert bad_ext.status_code == 415

    # Spoofed PDF signature -> 415
    spoof_pdf = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {owner_tok}"},
        files={"file": ("fake.pdf", b"NOT_A_REAL_PDF", "application/pdf")},
    )
    assert spoof_pdf.status_code == 415

    # Upload private TXT summary as owner
    up = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {owner_tok}"},
        files={"file": ("private.txt", b"Patient Name: Owner Patient\nPrimary Diagnosis: Asthma\nDischarge Medications:\n1. Tab. Montelukast 10 mg - 1 tab OD HS for 30 days.\n", "text/plain")},
    )
    assert up.status_code == 200
    plan_id = up.json()["care_plan"]["id"]

    # Unauthenticated GET / PDF download blocked (401)
    assert client.get(f"/api/care-plans/{plan_id}").status_code == 401
    assert client.get(f"/api/care-plans/{plan_id}/fridge-sheet.pdf").status_code == 401

    # Unrelated user (even with role='caregiver') blocked (403)
    assert client.get(f"/api/care-plans/{plan_id}", headers={"Authorization": f"Bearer {other_tok}"}).status_code == 403
    assert client.get(f"/api/care-plans/{plan_id}/fridge-sheet.pdf", headers={"Authorization": f"Bearer {other_tok}"}).status_code == 403
    assert client.post(
        "/api/family/verify-access",
        headers={"Authorization": f"Bearer {other_tok}"},
        json={"care_plan_id": plan_id, "access_code": "INVALID"},
    ).status_code == 403

    # Owner succeeds (200) and can delete plan + stored file cleanly
    assert client.get(f"/api/care-plans/{plan_id}", headers={"Authorization": f"Bearer {owner_tok}"}).status_code == 200
    assert client.get(f"/api/care-plans/{plan_id}/fridge-sheet.pdf", headers={"Authorization": f"Bearer {owner_tok}"}).status_code == 200
    del_res = client.delete(f"/api/care-plans/{plan_id}", headers={"Authorization": f"Bearer {owner_tok}"})
    assert del_res.status_code == 200
    assert client.get(f"/api/care-plans/{plan_id}", headers={"Authorization": f"Bearer {owner_tok}"}).status_code == 404


def test_phase5_multilingual_voice_qa_and_safety():
    res = client.post("/api/demo/load/demo-diabetes")
    assert res.status_code == 200
    plan_id = res.json()["care_plan"]["id"]

    # Translate into all 5 Indian languages, then test Voice Q&A in each language
    for lang in ["en", "ta", "te", "hi", "ml", "kn"]:
        if lang != "en":
            tr = client.post(f"/api/care-plans/{plan_id}/translate", json={"language_code": lang})
            assert tr.status_code == 200

        q_med = client.post(
            "/api/voice/ask",
            json={"care_plan_id": plan_id, "question": "What medicines should I take today?", "language_code": lang},
        )
        assert q_med.status_code == 200
        assert "Metformin" in q_med.json()["answer"]

        q_missing = client.post(
            "/api/voice/ask",
            json={"care_plan_id": plan_id, "question": "What is my blood group?", "language_code": lang},
        )
        assert q_missing.status_code == 200
        assert "not available in your discharge summary" in q_missing.json()["answer"].lower()

    # Safety refusal for altering/stopping medication
    q_stop = client.post(
        "/api/voice/ask",
        json={"care_plan_id": plan_id, "question": "Can I stop taking Metformin today?", "language_code": "en"},
    )
    assert q_stop.status_code == 200
    assert "do not change, skip, or double" in q_stop.json()["answer"].lower()


def test_fridge_sheet_pdf_regression_conflicts_sos_and_appointments():
    from pypdf import PdfReader
    from app.services.fidelity_engine import run_medical_fidelity_check

    raw_doc = """Patient Name: Sita Ramakrishnan
Discharge Date: 2026-12-04
Primary Diagnosis: Acute Bronchitis
Discharge Medications:
1. Tab. Amoxicillin 500 mg - 1 tab TDS PC for 5 days.
2. Tab. Paracetamol 500 mg - 1 tab SOS for fever.
3. Tab. Cetirizine 10 mg - 1 tab OD HS for 5 days.
Additional Note: Continue Amoxicillin for 7 days if cough persists.
Warning Signs:
- [RED - IMMEDIATE] Severe difficulty breathing or bluish lips: Go to emergency department immediately.
Follow-up Appointment:
- General Medicine OPD on 2026-12-15.
"""
    up = client.post("/api/documents/process-text", json={"raw_text": raw_doc})
    assert up.status_code == 200
    bundle = up.json()
    plan_id = bundle["care_plan"]["id"]

    meds = {m["name"]: m for m in bundle["medications"]}
    amox = next(v for k, v in meds.items() if "Amoxicillin" in k)
    para = next(v for k, v in meds.items() if "Paracetamol" in k)
    cet = next(v for k, v in meds.items() if "Cetirizine" in k)

    # 1. Conflicting duration flagged properly on Amoxicillin
    assert amox["needs_confirmation"] is True
    assert "Needs confirmation" in amox["duration"]
    assert "5 days and 7 days" in (amox["confirmation_reason"] or "")

    # 2. Fidelity Engine fails if an LLM silently selects 5 days instead of flagging conflict
    bad_llm = {
        "medications": [
            {**amox, "duration": "5 days", "needs_confirmation": False, "confirmation_reason": None},
            para,
            cet,
        ],
        "warning_signs": bundle["warning_signs"],
        "appointments": bundle["appointments"],
        "dietary_instructions": [],
        "activity_restrictions": [],
        "unresolved_ambiguities": [],
    }
    bad_rep = run_medical_fidelity_check(raw_doc, bad_llm)
    assert bad_rep["checks"][4]["status"] == "FAIL"

    # 3. Paracetamol SOS preserves SOS and flags missing max daily dose & repeat interval
    assert "SOS" in para["frequency"]
    assert para["needs_confirmation"] is True
    assert "maximum daily dose and repeat interval" in (para["confirmation_reason"] or "").lower()

    # 4. Cetirizine is cleanly verified
    assert cet["needs_confirmation"] is False
    assert cet["duration"] == "5 days"

    # 5. Download Fridge Sheet PDF and inspect rendered text
    pdf_res = client.get(f"/api/care-plans/{plan_id}/fridge-sheet.pdf")
    assert pdf_res.status_code == 200
    pdf_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf_res.content)).pages)
    norm_pdf = " ".join(pdf_text.split())

    assert "NOT A VERIFIED FINAL CARE SHEET" in norm_pdf
    assert "Duration requires healthcare professional confirmation." in norm_pdf
    assert "5 days and 7 days" in norm_pdf
    assert "Do not assume either duration is correct." in norm_pdf
    assert "SOS" in norm_pdf
    assert "Maximum daily dose and repeat interval require healthcare professional confirmation." in norm_pdf
    assert "VERIFIED" in norm_pdf  # Cetirizine row verified
    assert "[RED]" in norm_pdf
    assert "Severe difficulty breathing" in norm_pdf
    assert "Time not specified in source" in norm_pdf
    # Ensure appointment confirmation phrase is NOT duplicated
    assert norm_pdf.count("Needs confirmation from healthcare professional") <= 1





