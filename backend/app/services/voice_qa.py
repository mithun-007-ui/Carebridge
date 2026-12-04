import re
from typing import Any, Dict, List
from app.services.ai_extractor import MEDICAL_TERM_EXPLANATIONS

NOT_AVAILABLE_MSG = (
    "This information is not available in your discharge summary. "
    "Please contact your healthcare professional."
)

LOCALIZED_NOT_AVAILABLE = {
    "en": NOT_AVAILABLE_MSG,
    "hi": f"यह जानकारी आपके डिस्चार्ज सारांश में उपलब्ध नहीं है। कृपया अपने डॉक्टर या स्वास्थ्य विशेषज्ञ से संपर्क करें। ({NOT_AVAILABLE_MSG})",
    "ta": f"இந்த தகவல் உங்கள் மருத்துவ விடுவிப்பு சுருக்கத்தில் இல்லை. தயவுசெய்து உங்கள் மருத்துவர் அல்லது செவிலியரை தொடர்பு கொள்ளவும். ({NOT_AVAILABLE_MSG})",
    "te": f"ఈ సమాచారం మీ డిశ్చార్జ్ సారాంశంలో అందుబాటులో లేదు. దయచేసి మీ వైద్యుడిని సంప్రదించండి. ({NOT_AVAILABLE_MSG})",
    "ml": f"ഈ വിവരം നിങ്ങളുടെ ഡിസ്ചാർജ് സംഗ്രഹത്തിൽ ലഭ്യമല്ല. ദയവായി നിങ്ങളുടെ ഡോക്ടറെ സമീപിക്കുക. ({NOT_AVAILABLE_MSG})",
    "kn": f"ಈ ಮಾಹಿತಿಯು ನಿಮ್ಮ ಡಿಸ್ಚಾರ್ಜ್ ಸಾರಾಂಶದಲ್ಲಿ ಲಭ್ಯವಿಲ್ಲ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ. ({NOT_AVAILABLE_MSG})",
}


def _not_available(language_code: str) -> Dict[str, Any]:
    return {
        "answer": LOCALIZED_NOT_AVAILABLE.get(language_code, NOT_AVAILABLE_MSG),
        "grounded_sources": [],
        "language_code": language_code,
        "found_in_source": False,
    }


def answer_patient_question(question: str, care_plan_data: Dict[str, Any], language_code: str = "en") -> Dict[str, Any]:
    """
    Source-grounded Voice Care Assistant Q&A.
    Answers strictly using the uploaded discharge summary & verified care plan
    (and verified translated plan when language_code != 'en').
    Never diagnoses, prescribes, or guesses missing info.
    """
    q = question.strip().lower()
    if not q:
        return _not_available(language_code)

    translations = care_plan_data.get("translations") or {}
    translated_plan = (translations.get(language_code) or {}).get("plan") if language_code != "en" else None

    meds: List[Dict[str, Any]] = (translated_plan or {}).get("medications") or care_plan_data.get("medications", [])
    appts: List[Dict[str, Any]] = (translated_plan or {}).get("appointments") or care_plan_data.get("appointments", [])
    warnings: List[Dict[str, Any]] = (translated_plan or {}).get("warning_signs") or care_plan_data.get("warning_signs", [])
    diet: List[str] = (translated_plan or {}).get("dietary_instructions") or care_plan_data.get("dietary_instructions", [])
    activity: List[str] = (translated_plan or {}).get("activity_restrictions") or care_plan_data.get("activity_restrictions", [])
    diagnosis: str = care_plan_data.get("diagnosis", "")
    allergies: List[str] = care_plan_data.get("allergies", [])

    # Never diagnose or advise changing prescribed medicines
    if any(k in q for k in ["stop taking", "skip", "double dose", "change dose", "can i stop", "diagnose"]):
        return {
            "answer": (
                "Do not change, skip, or double any prescribed medicine on your own. "
                "Please contact your healthcare professional before making any change."
            ),
            "grounded_sources": ["CAREBRIDGE Medical Safety Rule — Verified Care Plan"],
            "language_code": language_code,
            "found_in_source": False,
        }

    # 1. Medical term lookup
    if any(k in q for k in ["what does", "meaning of", "mean", "explain term", "explain"]):
        for term, explanation in MEDICAL_TERM_EXPLANATIONS.items():
            if term in q:
                return {
                    "answer": f"'{term.title()}' means: {explanation} (Always check with your healthcare professional if you have questions about your condition.)",
                    "grounded_sources": [f"Diagnosis: {diagnosis}"],
                    "language_code": language_code,
                    "found_in_source": True,
                }
        return _not_available(language_code)

    # 2. Medicines today / dosage / schedule
    if any(k in q for k in ["medicine", "medication", "tablet", "pill", "injection", "take today", "dose", "dosage", "दवा", "மருந்து", "మందు", "മരുന്ന്", "ಔಷಧಿ"]):
        if not meds:
            return _not_available(language_code)
        lines = []
        for m in meds:
            if language_code != "en" and translated_plan and m.get("simple_explanation"):
                lines.append(m["simple_explanation"])
            else:
                lines.append(
                    f"{m['name']} ({m['dosage']}) — {m['frequency']}, {m['food_instruction']}, duration: {m['duration']}."
                )
        prefix = "Based on your verified care plan, here are your prescribed medicines: " if language_code == "en" else ""
        return {
            "answer": prefix + " ".join(lines),
            "grounded_sources": [m.get("original_line", m["name"]) for m in meds],
            "language_code": language_code,
            "found_in_source": True,
        }

    # 3. Appointment / follow-up
    if any(k in q for k in ["appointment", "follow-up", "follow up", "doctor visit", "next visit", "when should i visit", "अस्पताल", "மருத்துவ", "డాక్టర్"]):
        if not appts:
            return _not_available(language_code)
        parts = []
        for a in appts:
            t_str = f" at {a['appointment_time']}" if a.get("appointment_time") else ""
            loc_str = f" ({a['location']})" if a.get("location") else ""
            parts.append(f"{a['department_or_doctor']} on {a['appointment_date']}{t_str}{loc_str}.")
        return {
            "answer": "Your next documented follow-up appointment is: " + " ".join(parts),
            "grounded_sources": [a.get("original_line", a["department_or_doctor"]) for a in appts],
            "language_code": language_code,
            "found_in_source": True,
        }

    # 4. Warning signs / emergency
    if any(k in q for k in ["warning", "emergency", "danger", "red flag", "watch for", "hospital", "चेतावनी", "அவசர"]):
        if not warnings:
            return _not_available(language_code)
        parts = [f"[{w['severity']}] {w['title']}: {w['simple_instruction']} {w['action_required']}" for w in warnings]
        return {
            "answer": "Watch closely for these documented warning signs: " + " ".join(parts),
            "grounded_sources": [w.get("original_line", w["title"]) for w in warnings],
            "language_code": language_code,
            "found_in_source": True,
        }

    # 5. Diet / food
    if any(k in q for k in ["eat", "food", "diet", "drink", "sugar", "salt", "खाना", "உணவு"]):
        if not diet:
            return _not_available(language_code)
        return {
            "answer": "Your documented food instructions are: " + " ".join(diet),
            "grounded_sources": diet,
            "language_code": language_code,
            "found_in_source": True,
        }

    # 6. Activity / exercise / lifting / bath / driving
    if any(k in q for k in ["activity", "walk", "exercise", "lift", "drive", "bath", "rest", "work"]):
        if not activity:
            return _not_available(language_code)
        return {
            "answer": "Your documented activity instructions are: " + " ".join(activity),
            "grounded_sources": activity,
            "language_code": language_code,
            "found_in_source": True,
        }

    # 7. Allergies
    if "allerg" in q:
        if not allergies:
            return _not_available(language_code)
        return {
            "answer": "Documented allergies in your discharge summary: " + ", ".join(allergies),
            "grounded_sources": allergies,
            "language_code": language_code,
            "found_in_source": True,
        }

    # 8. Direct keyword search across specific medicine names
    for m in meds:
        tokens = [t.lower() for t in re.findall(r"[A-Za-z]{4,}", m["name"])]
        if any(t in q for t in tokens if t not in {"tablet", "capsule", "syrup", "injection"}):
            return {
                "answer": f"From your discharge summary: {m['simple_explanation']}",
                "grounded_sources": [m.get("original_line", m["name"])],
                "language_code": language_code,
                "found_in_source": True,
            }

    return _not_available(language_code)
