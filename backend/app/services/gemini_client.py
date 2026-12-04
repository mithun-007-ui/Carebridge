import asyncio
import json
from typing import Any, Dict, List, Optional
import httpx
from app.core.config import get_settings


class GeminiServiceError(Exception):
    """Sanitized Gemini API error that never exposes credentials."""


def _sanitize_message(msg: str, api_key: str) -> str:
    if api_key and api_key in msg:
        return msg.replace(api_key, "[REDACTED]")
    return msg


async def gemini_generate_json(
    parts: List[Dict[str, Any]],
    temperature: float = 0.0,
    max_retries: int = 4,
) -> Dict[str, Any]:
    """
    Call Gemini generateContent with strict JSON response mode, header-based auth
    (x-goog-api-key so keys never appear in URLs/logs), timeout handling,
    model fallback on 404/503, and HTTP 429 rate-limit backoff.
    """
    settings = get_settings()
    api_key = settings.GEMINI_API_KEY.strip()
    if not api_key:
        raise GeminiServiceError("GEMINI_API_KEY is not configured in backend/.env.")

    primary = settings.GEMINI_MODEL or "gemini-3-flash-preview"
    candidate_models = [primary]
    for m in ("gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"):
        if m not in candidate_models:
            candidate_models.append(m)

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": temperature,
        },
    }

    last_error: Optional[str] = None
    model_idx = 0
    for attempt in range(max_retries + 1):
        current_model = candidate_models[min(model_idx, len(candidate_models) - 1)]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{current_model}:generateContent"
        try:
            async with httpx.AsyncClient(timeout=settings.GEMINI_TIMEOUT_SECONDS) as client:
                resp = await client.post(url, headers=headers, json=payload)

            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    raise GeminiServiceError("Gemini returned an empty response with no candidates.")
                raw_text = "".join(
                    p.get("text", "") for p in candidates[0].get("content", {}).get("parts", [])
                ).strip()
                if not raw_text:
                    raise GeminiServiceError("Gemini candidate contained no JSON text.")
                parsed = json.loads(raw_text)
                if isinstance(parsed, dict):
                    parsed["_gemini_model_used"] = current_model
                return parsed

            if resp.status_code in {404, 503} and model_idx + 1 < len(candidate_models):
                last_error = f"Model {current_model} unavailable (HTTP {resp.status_code}); rotated to fallback."
                model_idx += 1
                continue

            if resp.status_code == 429 and attempt < max_retries:
                retry_after = resp.headers.get("Retry-After")
                delay = min(float(retry_after), 15.0) if retry_after and retry_after.isdigit() else float(2 ** (attempt + 1))
                await asyncio.sleep(delay)
                last_error = f"Gemini rate limit reached (HTTP 429) on {current_model}."
                if model_idx + 1 < len(candidate_models):
                    model_idx += 1
                continue

            if resp.status_code in {401, 403}:
                raise GeminiServiceError(f"Gemini API authentication failed (HTTP {resp.status_code}).")

            raise GeminiServiceError(f"Gemini API request failed with HTTP {resp.status_code} on {current_model}.")

        except httpx.TimeoutException:
            if attempt < max_retries:
                await asyncio.sleep(1.0)
                last_error = f"Gemini API request timed out on {current_model}."
                continue
            raise GeminiServiceError("Gemini API request timed out.")
        except httpx.RequestError as exc:
            raise GeminiServiceError(_sanitize_message(f"Network error contacting Gemini API: {exc.__class__.__name__}", api_key))
        except json.JSONDecodeError:
            raise GeminiServiceError("Gemini returned malformed JSON output.")

    raise GeminiServiceError(last_error or "Gemini API request failed after retries.")


async def verify_gemini_connection() -> Dict[str, Any]:
    """Safely verify whether Gemini authentication and JSON generation succeed without exposing the key."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY.strip():
        return {
            "configured": False,
            "connected": False,
            "model": settings.GEMINI_MODEL,
            "mode": "offline_deterministic_fallback",
            "message": "GEMINI_API_KEY is not set in backend/.env.",
        }
    try:
        data = await gemini_generate_json(
            parts=[{"text": 'Return JSON: {"status":"ok","service":"carebridge"}'}],
            temperature=0.0,
            max_retries=3,
        )
        used_model = data.get("_gemini_model_used") or settings.GEMINI_MODEL
        return {
            "configured": True,
            "connected": data.get("status") == "ok",
            "model": used_model,
            "mode": "gemini_live",
            "message": f"Gemini API authentication and JSON generation succeeded using {used_model}.",
        }
    except GeminiServiceError as exc:
        return {
            "configured": True,
            "connected": False,
            "model": settings.GEMINI_MODEL,
            "mode": "offline_deterministic_fallback",
            "message": str(exc),
        }
