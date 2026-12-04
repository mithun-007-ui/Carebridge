import asyncio
import io
import os
import sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.config import get_settings
from app.data.demo_summaries import DEMO_DISCHARGE_SUMMARIES
from app.services.ai_extractor import deterministic_extract, extract_structured_care_data
from app.services.document_parser import extract_text_from_upload
from app.services.fidelity_engine import run_medical_fidelity_check, verify_translation_fidelity
from app.services.gemini_client import verify_gemini_connection
from app.services.translator import translate_care_plan


def _render_discharge_image(lines, fmt="PNG", noisy=False):
    img = Image.new("RGB", (900, 500), color="white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    if noisy:
        # Unreadable faint dots / noise image to test low-confidence rejection
        for x in range(10, 890, 25):
            draw.line((x, 20, x + 5, 480), fill=(210, 210, 210), width=1)
    else:
        y = 30
        for ln in lines:
            draw.text((30, y), ln, fill=(10, 10, 10), font=font)
            y += 28
    buf = io.BytesIO()
    if fmt == "PDF":
        img.save(buf, format="PDF")
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


async def main():
    settings = get_settings()
    print("=== TASK 1: GEMINI CONNECTION ===")
    conn = await verify_gemini_connection()
    print("Connection:", conn)
    if not conn["connected"]:
        print("Aborting live tests because Gemini is not connected.")
        return

    print("\n=== TASKS 2, 3, 6, 7: LIVE EXTRACTION VS OFFLINE VS SOURCE (ALL 3 DEMOS) ===")
    diabetes_gemini_plan = None
    for s in DEMO_DISCHARGE_SUMMARIES:
        raw = s["raw_text"]
        offline = deterministic_extract(raw)
        gemini_res = await extract_structured_care_data(raw)
        rep_off = run_medical_fidelity_check(raw, offline)
        rep_gem = run_medical_fidelity_check(raw, gemini_res)

        if s["id"] == "demo-diabetes":
            diabetes_gemini_plan = gemini_res
        await asyncio.sleep(2.5)

        failed_gem = [c for c in rep_gem["checks"] if c["status"] == "FAIL"]
        unv_gem = [c for c in rep_gem["checks"] if c["status"] == "UNVERIFIED"]
        print(f"\n[{s['id']}] ai_mode={gemini_res.get('ai_mode')}")
        print(f"  Offline meds={len(offline['medications'])}, warnings={len(offline['warning_signs'])}, appts={len(offline['appointments'])}, fidelity={rep_off['overall_status']}")
        print(f"  Gemini  meds={len(gemini_res['medications'])}, warnings={len(gemini_res['warning_signs'])}, appts={len(gemini_res['appointments'])}, fidelity={rep_gem['overall_status']}")
        print(f"  Gemini FAIL checks: {[(c['criterion'], c['details']) for c in failed_gem]}")
        print(f"  Gemini UNVERIFIED checks: {[(c['criterion'], c['details']) for c in unv_gem]}")
        print(f"  Gemini simple summary sample: {gemini_res.get('summary_simple_english', '')[:180]}")

    print("\n=== TASK 4: LIVE MULTILINGUAL TRANSLATION + FIDELITY (TA, TE, HI, ML, KN) ===")
    if diabetes_gemini_plan:
        for lang in ["ta", "te", "hi", "ml", "kn"]:
            tr = await translate_care_plan(diabetes_gemini_plan, lang)
            tr_rep = verify_translation_fidelity(diabetes_gemini_plan, tr, lang)
            print(f"  [{lang}] mode={tr.get('translation_mode')} | status={tr_rep['overall_status']} | discrepancies={tr_rep['discrepancies']}")
            await asyncio.sleep(2.5)

    print("\n=== TASK 5: LIVE GEMINI VISION OCR (PNG, JPG, JPEG, SCANNED PDF, LOW-CONFIDENCE) ===")
    ocr_lines = [
        "DISCHARGE SUMMARY (SYNTHETIC OCR TEST)",
        "Patient Name: Kamala Devi",
        "Discharge Date: 2026-12-03",
        "Primary Diagnosis: Mild Dehydration",
        "Discharge Medications:",
        "1. Tab. Paracetamol 500 mg - 1 tab BD PC for 3 days.",
        "Warning Signs:",
        "- [RED - IMMEDIATE] Persistent vomiting: Go to emergency.",
        "Follow-up Appointment:",
        "- General Medicine OPD on 2026-12-10 at 10:00 AM.",
    ]
    for fname, fmt, mime in [
        ("summary.png", "PNG", "image/png"),
        ("summary.jpg", "JPEG", "image/jpeg"),
        ("summary.jpeg", "JPEG", "image/jpeg"),
        ("scanned_summary.pdf", "PDF", "application/pdf"),
    ]:
        data = _render_discharge_image(ocr_lines, fmt=fmt)
        try:
            text, method = await extract_text_from_upload(data, fname, mime)
            has_med = "paracetamol" in text.lower() and "500" in text
            print(f"  [{fname}] method={method} | chars={len(text)} | med_preserved={has_med}")
        except Exception as exc:
            print(f"  [{fname}] ERROR: {exc}")
        await asyncio.sleep(2.5)

    # Low-confidence unreadable scan test
    noisy_png = _render_discharge_image([], fmt="PNG", noisy=True)
    try:
        text, method = await extract_text_from_upload(noisy_png, "blurry_scan.png", "image/png")
        print(f"  [blurry_scan.png] UNEXPECTED PASS: {method} ({len(text)} chars)")
    except ValueError as exc:
        print(f"  [blurry_scan.png] REJECTED AS EXPECTED: {exc}")


if __name__ == "__main__":
    asyncio.run(main())

