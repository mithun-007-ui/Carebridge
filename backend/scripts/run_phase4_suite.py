import asyncio
import io
import os
import sys
import time
import httpx
from docx import Document
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.pdfgen import canvas

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.data.phase4_synthetic_docs import PHASE4_SYNTHETIC_DOCS
from app.services.ai_extractor import deterministic_extract, extract_structured_care_data
from app.services.document_parser import extract_text_from_upload
from app.services.fidelity_engine import run_medical_fidelity_check


def _build_pdf_pages(page_lists):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for lines in page_lists:
        y = 780
        for ln in lines:
            c.drawString(50, y, ln)
            y -= 22
        c.showPage()
    c.save()
    return buf.getvalue()


def _build_docx_table(header_lines, table_rows, footer_lines):
    doc = Document()
    for h in header_lines:
        doc.add_paragraph(h)
    table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
    for r_idx, row in enumerate(table_rows):
        for c_idx, val in enumerate(row):
            table.cell(r_idx, c_idx).text = val
    for f in footer_lines:
        doc.add_paragraph(f)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _render_ocr_image(lines, variant="clear"):
    img = Image.new("RGB", (960, 480), color="white")
    draw = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    y = 28
    for ln in lines:
        draw.text((28, y), ln, fill=(15, 15, 15), font=font)
        y += 30

    if variant == "handwritten_style":
        # Slight slant transform to simulate handwritten note slant
        img = img.transform(img.size, Image.AFFINE, (1, 0.08, -15, 0, 1, 0), fillcolor="white")
    elif variant == "rotated":
        img = img.rotate(12, expand=True, fillcolor="white")
    elif variant == "skewed":
        img = img.transform(img.size, Image.AFFINE, (1, 0.14, -25, 0.04, 1, -10), fillcolor="white")
    elif variant == "shadowed":
        overlay = Image.new("RGB", img.size, color="white")
        odraw = ImageDraw.Draw(overlay)
        for x in range(img.size[0]):
            shade = int(255 - (x / img.size[0]) * 110)
            odraw.line((x, 0, x, img.size[1]), fill=(shade, shade, shade))
        img = Image.blend(img, overlay, alpha=0.35)
    elif variant == "low_res":
        img = img.resize((160, 80)).resize((640, 320))
        img = img.filter(ImageFilter.GaussianBlur(radius=2.5))
    elif variant == "blurry":
        img = img.filter(ImageFilter.GaussianBlur(radius=4.5))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _render_multipage_scanned_pdf(page_lists):
    pil_pages = []
    for lines in page_lists:
        img = Image.new("RGB", (900, 460), color="white")
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default()
        y = 30
        for ln in lines:
            draw.text((30, y), ln, fill=(10, 10, 10), font=font)
            y += 28
        pil_pages.append(img)
    buf = io.BytesIO()
    pil_pages[0].save(buf, format="PDF", save_all=True, append_images=pil_pages[1:])
    return buf.getvalue()


async def main():
    print("=== TASK 1: 10 REAL-WORLD SYNTHETIC DOCUMENTS (GEMINI + FIDELITY) ===")
    for doc in PHASE4_SYNTHETIC_DOCS:
        kind = doc["kind"]
        raw_text = ""
        method = "text"
        try:
            if kind == "text":
                raw_text = doc["raw_text"]
                method = "direct_text"
            elif kind == "multipage_pdf":
                pdf_bytes = _build_pdf_pages([doc["page1"], doc["page2"]])
                raw_text, method = await extract_text_from_upload(pdf_bytes, f"{doc['id']}.pdf", "application/pdf")
            elif kind == "docx_table":
                docx_bytes = _build_docx_table(doc["header_lines"], doc["table_rows"], doc["footer_lines"])
                raw_text, method = await extract_text_from_upload(
                    docx_bytes,
                    f"{doc['id']}.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            elif kind == "handwritten_png":
                png_bytes = _render_ocr_image(doc["lines"], variant="handwritten_style")
                raw_text, method = await extract_text_from_upload(png_bytes, f"{doc['id']}.png", "image/png")
            elif kind == "low_quality_png":
                png_bytes = _render_ocr_image(doc["lines"], variant="blurry")
                raw_text, method = await extract_text_from_upload(png_bytes, f"{doc['id']}.png", "image/png")
                print(f"  [{doc['id']}] UNEXPECTED PASS on blurry image ({len(raw_text)} chars)")
                continue

            ext_gem = await extract_structured_care_data(raw_text)
            ext_off = deterministic_extract(raw_text)
            rep_gem = run_medical_fidelity_check(raw_text, ext_gem)
            fails = [c["criterion"] for c in rep_gem["checks"] if c["status"] == "FAIL"]
            unv = [c["criterion"] for c in rep_gem["checks"] if c["status"] == "UNVERIFIED"]
            print(
                f"  [{doc['id']}] method={method} | ai_mode={ext_gem.get('ai_mode')} | "
                f"gem_meds={len(ext_gem['medications'])} off_meds={len(ext_off['medications'])} | "
                f"appts={len(ext_gem['appointments'])} | FAIL={fails} | UNVERIFIED={unv}"
            )
        except ValueError as exc:
            print(f"  [{doc['id']}] REJECTED_OR_ERROR: {exc}")
        await asyncio.sleep(2.0)

    print("\n=== TASK 2: OCR ROBUSTNESS VARIANTS ===")
    ocr_sample_lines = [
        "DISCHARGE SUMMARY (OCR ROBUSTNESS)",
        "Patient Name: Meera Krishnan",
        "Discharge Date: 2026-12-03",
        "Primary Diagnosis: Community Acquired Pneumonia",
        "Discharge Medications:",
        "1. Tab. Azithromycin 500 mg - 1 tab OD PC for 5 days.",
        "Warning Signs:",
        "- [RED - IMMEDIATE] Difficulty breathing: Go to emergency.",
        "Follow-up Appointment:",
        "- Chest Clinic on 2026-12-10 at 10:00 AM.",
    ]
    for variant in ["clear", "rotated", "skewed", "shadowed", "low_res", "blurry"]:
        img_bytes = _render_ocr_image(ocr_sample_lines, variant=variant)
        try:
            text, method = await extract_text_from_upload(img_bytes, f"test_{variant}.png", "image/png")
            med_ok = "azithromycin" in text.lower() and "500" in text
            print(f"  [variant={variant}] ACCEPTED method={method} | chars={len(text)} | med_preserved={med_ok}")
        except ValueError as exc:
            print(f"  [variant={variant}] REJECTED: {exc}")
        await asyncio.sleep(2.0)

    scanned_pdf = _render_multipage_scanned_pdf([ocr_sample_lines[:5], ocr_sample_lines[5:]])
    try:
        text, method = await extract_text_from_upload(scanned_pdf, "multipage_scanned.pdf", "application/pdf")
        print(f"  [variant=multipage_scanned_pdf] ACCEPTED method={method} | chars={len(text)} | med_preserved={'azithromycin' in text.lower()}")
    except ValueError as exc:
        print(f"  [variant=multipage_scanned_pdf] REJECTED: {exc}")

    print("\n=== TASK 6: CONCURRENCY & LARGE DOCUMENT CHECK ===")
    t0 = time.time()
    async with httpx.AsyncClient(timeout=20.0) as client:
        resps = await asyncio.gather(
            client.post("http://localhost:5174/api/demo/load/demo-diabetes"),
            client.post("http://localhost:5174/api/demo/load/demo-postop"),
            client.post("http://localhost:5174/api/demo/load/demo-cardiac"),
        )
    print(
        f"  3 simultaneous demo/load requests: statuses={[r.status_code for r in resps]} in {round(time.time()-t0, 2)}s"
    )


if __name__ == "__main__":
    asyncio.run(main())

