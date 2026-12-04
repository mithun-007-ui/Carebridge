import base64
import csv
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from typing import Tuple
import httpx
from docx import Document
from PIL import Image
from pypdf import PdfReader
from app.core.config import get_settings
from app.services.gemini_client import GeminiServiceError, gemini_generate_json

settings = get_settings()


ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp"}


def validate_upload_security(file_bytes: bytes, filename: str, content_type: str = "", max_bytes: int = 10 * 1024 * 1024) -> None:
    """Validate file size, extension, and magic-byte signature before saving or parsing."""
    if not file_bytes:
        raise ValueError("Uploaded file is empty.")
    if len(file_bytes) > max_bytes:
        raise ValueError(f"Uploaded file exceeds the maximum allowed size ({max_bytes // (1024 * 1024)} MB).")

    ext = os.path.splitext(filename.lower())[1]
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file format '{ext or content_type}'. Allowed formats: PDF, DOCX, TXT, PNG, JPG, JPEG, WEBP.")

    if ext == ".pdf" and not file_bytes.lstrip().startswith(b"%PDF-"):
        raise ValueError("Invalid PDF file signature.")
    if ext == ".docx" and not file_bytes.startswith(b"PK\x03\x04"):
        raise ValueError("Invalid DOCX archive signature.")
    if ext == ".png" and not file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid PNG image signature.")
    if ext in {".jpg", ".jpeg"} and not file_bytes.startswith(b"\xff\xd8\xff"):
        raise ValueError("Invalid JPEG image signature.")
    if ext == ".webp" and not (file_bytes[:4] == b"RIFF" and file_bytes[8:12] == b"WEBP"):
        raise ValueError("Invalid WEBP image signature.")
    if ext in {".txt", ".md"} and b"\x00" in file_bytes:
        raise ValueError("Binary NUL bytes are not allowed in text files.")


def assess_ocr_confidence(text: str) -> Tuple[bool, str]:
    """
    Evaluate extracted OCR text coherence so garbled or faint scans are rejected
    rather than generating an unreliable care plan.
    Returns (is_acceptable, reason).
    """
    cleaned = text.strip()
    if len(cleaned) < 30:
        return False, "OCR extracted too little readable text. Please upload a clearer, higher-resolution document."

    non_ws = [c for c in cleaned if not c.isspace()]
    if not non_ws:
        return False, "No readable text found in document."

    alnum_ratio = sum(1 for c in non_ws if c.isalnum()) / len(non_ws)
    if alnum_ratio < 0.48:
        return False, "OCR confidence is low due to excessive symbols or noise. Please upload a clearer image or PDF."

    words = re.findall(r"[A-Za-z0-9]{2,}", cleaned)
    if len(words) < 5:
        return False, "OCR confidence is too low to reliably identify medical words. Please upload a clearer document."

    return True, "ok"


async def _ocr_with_vision_llm(file_bytes: bytes, mime_type: str) -> Tuple[str, str, str]:
    """
    Use Gemini or OpenAI Vision if configured to transcribe an image or scanned PDF.
    Returns (transcribed_text, ocr_confidence, error_detail).
    """
    b64 = base64.b64encode(file_bytes).decode("utf-8")
    prompt = (
        "Transcribe ALL text from this hospital discharge summary document verbatim. "
        "Preserve medicine names, dosages, frequencies, durations, dates, warnings, and numbers exactly as printed. "
        "Do not summarize, alter, or invent any text. "
        "Return strict JSON with keys: transcription (string), ocr_confidence ('high'|'medium'|'low'), legibility_issue (string or null). "
        "Set ocr_confidence to 'low' if text is blurry, cut off, or illegible."
    )

    last_error = ""
    if settings.GEMINI_API_KEY and settings.LLM_PROVIDER.lower() != "deterministic":
        try:
            parsed = await gemini_generate_json(
                parts=[
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64}},
                ],
                temperature=0.0,
            )
            conf = str(parsed.get("ocr_confidence", "medium")).lower()
            text = str(parsed.get("transcription", "")).strip()
            if conf == "low":
                issue = parsed.get("legibility_issue") or "Document scan is blurry or illegible."
                raise ValueError(
                    f"OCR confidence is low ({issue}). Please upload a clearer document instead of generating an unreliable care plan."
                )
            if text:
                return text, conf, ""
        except GeminiServiceError as exc:
            last_error = str(exc)

    if settings.OPENAI_API_KEY and mime_type.startswith("image/"):
        headers = {
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": "gpt-4o-mini",
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                    ],
                }
            ],
            "temperature": 0.0,
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            if resp.status_code == 200:
                raw = resp.json()["choices"][0]["message"]["content"].strip()
                parsed = json.loads(raw)
                conf = str(parsed.get("ocr_confidence", "medium")).lower()
                text = str(parsed.get("transcription", "")).strip()
                if conf == "low":
                    issue = parsed.get("legibility_issue") or "Document image is blurry or illegible."
                    raise ValueError(
                        f"OCR confidence is low ({issue}). Please upload a clearer document instead of generating an unreliable care plan."
                    )
                return text, conf, ""

    return "", "none", last_error


def _ocr_with_tesseract_cli(image_bytes: bytes) -> Tuple[str, float]:
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        return "", 0.0
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        img.save(tmp_path, format="PNG")
    try:
        tsv_proc = subprocess.run(
            [tesseract_bin, tmp_path, "stdout", "tsv"],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if tsv_proc.returncode == 0 and tsv_proc.stdout.strip():
            reader = csv.DictReader(io.StringIO(tsv_proc.stdout), delimiter="\t")
            words = []
            confs = []
            for row in reader:
                txt = (row.get("text") or "").strip()
                try:
                    conf = float(row.get("conf") or -1)
                except ValueError:
                    conf = -1
                if txt and conf >= 0:
                    words.append(txt)
                    confs.append(conf)
            mean_conf = (sum(confs) / len(confs)) if confs else 0.0
            return " ".join(words).strip(), mean_conf
    except Exception:
        return "", 0.0
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
    return "", 0.0


async def extract_text_from_upload(file_bytes: bytes, filename: str, content_type: str = "") -> Tuple[str, str]:
    """
    Extract raw text from PDF (text-based or scanned), DOCX, TXT, or JPG/JPEG/PNG/WEBP image files.
    Rejects low-confidence OCR rather than generating an unreliable care plan.
    Returns (extracted_text, extraction_method).
    """
    ext = os.path.splitext(filename.lower())[1]

    if ext in {".txt", ".md", ".csv"} or content_type.startswith("text/"):
        try:
            text = file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = file_bytes.decode("latin-1", errors="replace")
        cleaned = text.strip()
        if len(cleaned) < 15:
            raise ValueError("The uploaded text file is too short to contain a discharge summary.")
        return cleaned, "plain_text_parser"

    if ext == ".pdf" or content_type == "application/pdf":
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text.strip())
        combined = "\n\n".join(pages).strip()
        if combined:
            ok, reason = assess_ocr_confidence(combined)
            if not ok:
                raise ValueError(reason)
            return combined, "pypdf_text_extraction"

        # Scanned PDF fallback -> Gemini Vision OCR on PDF bytes
        vision_text, _, vision_err = await _ocr_with_vision_llm(file_bytes, "application/pdf")
        if vision_text:
            ok, reason = assess_ocr_confidence(vision_text)
            if not ok:
                raise ValueError(reason)
            return vision_text, "scanned_pdf_ocr_vision"

        if vision_err:
            raise ValueError(
                f"Scanned PDF Vision OCR failed ({vision_err}). Please retry or upload a clearer text-based PDF/DOCX/TXT."
            )
        raise ValueError(
            "This PDF appears to be a scanned image without an embedded text layer, and Vision OCR is not configured. "
            "Please upload a clearer text-based PDF, DOCX, TXT file, or configure GEMINI_API_KEY for scanned PDF OCR."
        )

    if ext == ".docx" or "wordprocessingml" in content_type:
        doc = Document(io.BytesIO(file_bytes))
        chunks = []
        for para in doc.paragraphs:
            if para.text.strip():
                chunks.append(para.text.strip())
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    chunks.append(row_text)
        combined = "\n".join(chunks).strip()
        if combined:
            return combined, "python_docx_parser"
        raise ValueError("The uploaded DOCX document did not contain readable text.")

    if ext in {".png", ".jpg", ".jpeg", ".webp"} or content_type.startswith("image/"):
        img = Image.open(io.BytesIO(file_bytes))
        img.verify()
        mime_type = content_type or ("image/jpeg" if ext in {".jpg", ".jpeg"} else f"image/{ext.lstrip('.')}")

        vision_text, _, vision_err = await _ocr_with_vision_llm(file_bytes, mime_type)
        if vision_text:
            ok, reason = assess_ocr_confidence(vision_text)
            if not ok:
                raise ValueError(reason)
            return vision_text, "ocr_vision_llm"

        tesseract_text, mean_conf = _ocr_with_tesseract_cli(file_bytes)
        if tesseract_text:
            if mean_conf < 55.0:
                raise ValueError(
                    f"OCR confidence is low ({mean_conf:.0f}%). Please upload a clearer, well-lit photo instead of generating an unreliable care plan."
                )
            ok, reason = assess_ocr_confidence(tesseract_text)
            if not ok:
                raise ValueError(reason)
            return tesseract_text, "tesseract_ocr"

        if vision_err:
            raise ValueError(
                f"Vision OCR could not complete ({vision_err}). To protect medical accuracy, CAREBRIDGE AI will never guess unreadable image text."
            )
        raise ValueError(
            "Image uploaded successfully, but local OCR (Tesseract) and Vision LLM API keys are not configured in this offline environment. "
            "To protect medical accuracy, CAREBRIDGE AI will never guess unreadable image text. "
            "Please upload a clearer text-based PDF/DOCX/TXT, paste the text, or configure GEMINI_API_KEY / OPENAI_API_KEY."
        )

    raise ValueError(f"Unsupported file format '{ext or content_type}'. Please upload PDF, DOCX, TXT, PNG, JPG, or JPEG.")
