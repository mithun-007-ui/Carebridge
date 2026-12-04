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
    normalized_question = question.strip().lower()
    if not normalized_question:
        return _not_available(language_code)

    translations = care_plan_data.get("translations") or {}
    translated_plan = (translations.get(language_code) or {}).get("plan") if language_code != "en" else None

    medications: List[Dict[str, Any]] = (translated_plan or {}).get("medications") or care_plan_data.get("medications", [])
    appointments: List[Dict[str, Any]] = (translated_plan or {}).get("appointments") or care_plan_data.get("appointments", [])
    warnings: List[Dict[str, Any]] = (translated_plan or {}).get("warning_signs") or care_plan_data.get("warning_signs", [])
    diet_rules: List[str] = (translated_plan or {}).get("dietary_instructions") or care_plan_data.get("dietary_instructions", [])
    activity_rules: List[str] = (translated_plan or {}).get("activity_restrictions") or care_plan_data.get("activity_restrictions", [])
    diagnosis: str = care_plan_data.get("diagnosis", "")
    allergies: List[str] = care_plan_data.get("allergies", [])

    if any(k in normalized_question for k in ["stop taking", "skip", "double dose", "change dose", "can i stop", "diagnose"]):
        return {
            "answer": (
                "Do not change, skip, or double any prescribed medicine on your own. "
                "Please contact your healthcare professional before making any change."
            ),
            "grounded_sources": ["CAREBRIDGE Medical Safety Rule — Verified Care Plan"],
            "language_code": language_code,
            "found_in_source": False,
        }

    if any(k in normalized_question for k in ["what does", "meaning of", "mean", "explain term", "explain"]):
        for term, explanation in MEDICAL_TERM_EXPLANATIONS.items():
            if term in normalized_question:
                return {
                    "answer": f"'{term.title()}' means: {explanation} (Always check with your healthcare professional if you have questions about your condition.)",
                    "grounded_sources": [f"Diagnosis: {diagnosis}"],
                    "language_code": language_code,
                    "found_in_source": True,
                }
        return _not_available(language_code)

    if any(k in normalized_question for k in ["medicine", "medication", "tablet", "pill", "injection", "take today", "dose", "dosage", "दवा", "மருந்து", "మందు", "മരുന്ന്", "ಔಷಧಿ"]):
        if not medications:
            return _not_available(language_code)
        lines = []
        for med in medications:
            if language_code != "en" and translated_plan and med.get("simple_explanation"):
                lines.append(med["simple_explanation"])
            else:
                lines.append(
                    f"{med['name']} ({med['dosage']}) — {med['frequency']}, {med['food_instruction']}, duration: {med['duration']}."
                )
        prefix = "Based on your verified care plan, here are your prescribed medicines: " if language_code == "en" else ""
        return {
            "answer": prefix + " ".join(lines),
            "grounded_sources": [med.get("original_line", med["name"]) for med in medications],
            "language_code": language_code,
            "found_in_source": True,
        }

    if any(k in normalized_question for k in ["appointment", "follow-up", "follow up", "doctor visit", "next visit", "when should i visit", "अस्पताल", "மருத்துவ", "డాక్టర్"]):
        if not appointments:
            return _not_available(language_code)
        parts = []
        for appt in appointments:
            time_suffix = f" at {appt['appointment_time']}" if appt.get("appointment_time") else ""
            location_suffix = f" ({appt['location']})" if appt.get("location") else ""
            parts.append(f"{appt['department_or_doctor']} on {appt['appointment_date']}{time_suffix}{location_suffix}.")
        return {
            "answer": "Your next documented follow-up appointment is: " + " ".join(parts),
            "grounded_sources": [appt.get("original_line", appt["department_or_doctor"]) for appt in appointments],
            "language_code": language_code,
            "found_in_source": True,
        }

    if any(k in normalized_question for k in ["warning", "emergency", "danger", "red flag", "watch for", "hospital", "चेतावनी", "அவசர"]):
        if not warnings:
            return _not_available(language_code)
        parts = [f"[{w['severity']}] {w['title']}: {w['simple_instruction']} {w['action_required']}" for w in warnings]
        return {
            "answer": "Watch closely for these documented warning signs: " + " ".join(parts),
            "grounded_sources": [w.get("original_line", w["title"]) for w in warnings],
            "language_code": language_code,
            "found_in_source": True,
        }

    if any(k in normalized_question for k in ["eat", "food", "diet", "drink", "sugar", "salt", "खाना", "உணவு"]):
        if not diet_rules:
            return _not_available(language_code)
        return {
            "answer": "Your documented food instructions are: " + " ".join(diet_rules),
            "grounded_sources": diet_rules,
            "language_code": language_code,
            "found_in_source": True,
        }

    if any(k in normalized_question for k in ["activity", "walk", "exercise", "lift", "drive", "bath", "rest", "work"]):
        if not activity_rules:
            return _not_available(language_code)
        return {
            "answer": "Your documented activity instructions are: " + " ".join(activity_rules),
            "grounded_sources": activity_rules,
            "language_code": language_code,
            "found_in_source": True,
        }

    if "allerg" in normalized_question:
        if not allergies:
            return _not_available(language_code)
        return {
            "answer": "Documented allergies in your discharge summary: " + ", ".join(allergies),
            "grounded_sources": allergies,
            "language_code": language_code,
            "found_in_source": True,
        }

    for med in medications:
        tokens = [t.lower() for t in re.findall(r"[A-Za-z]{4,}", med["name"])]
        if any(t in normalized_question for t in tokens if t not in {"tablet", "capsule", "syrup", "injection"}):
            return {
                "answer": f"From your discharge summary: {med['simple_explanation']}",
                "grounded_sources": [med.get("original_line", med["name"])],
                "language_code": language_code,
                "found_in_source": True,
            }

    return _not_available(language_code)
