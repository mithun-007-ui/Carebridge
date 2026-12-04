import json
from typing import Any, Dict, List
import httpx
from app.core.config import get_settings
from app.services.gemini_client import gemini_generate_json

settings = get_settings()

SUPPORTED_LANGUAGES = {
    "en": {"name": "English", "native": "English", "speech_lang": "en-IN"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "speech_lang": "ta-IN"},
    "te": {"name": "Telugu", "native": "తెలుగు", "speech_lang": "te-IN"},
    "hi": {"name": "Hindi", "native": "हिन्दी", "speech_lang": "hi-IN"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "speech_lang": "ml-IN"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "speech_lang": "kn-IN"},
}

PHRASE_DICT: Dict[str, Dict[str, str]] = {
    "hi": {
        "Morning": "सुबह",
        "Afternoon": "दोपहर",
        "Evening": "शाम",
        "Night": "रात",
        "After food": "खाना खाने के बाद",
        "Before food": "खाना खाने से पहले",
        "Before breakfast": "नाश्ते से पहले",
        "After lunch": "दोपहर के खाने के बाद",
        "Once a day": "दिन में एक बार",
        "Twice a day": "दिन में दो बार",
        "Three times a day": "दिन में तीन बार",
        "At bedtime": "सोने से पहले",
        "Only when needed": "केवल जरूरत पड़ने पर",
        "Needs confirmation from healthcare professional.": "डॉक्टर या नर्स से पुष्टि करना आवश्यक है।",
        "Seek immediate emergency medical care.": "तुरंत आपातकालीन अस्पताल सहायता लें।",
        "Contact your doctor or hospital clinic promptly.": "जल्द से जल्द अपने डॉक्टर या क्लिनिक से संपर्क करें।",
        "General follow-up care instruction.": "सामान्य फॉलो-अप निर्देश।",
        "summary_prefix": "सरल देखभाल योजना:",
        "med_prefix": "दवा निर्देश:",
        "visit_prefix": "अगली जांच:",
    },
    "ta": {
        "Morning": "காலை",
        "Afternoon": "மதியம்",
        "Evening": "மாலை",
        "Night": "இரவு",
        "After food": "சாப்பிட்ட பிறகு",
        "Before food": "சாப்பிடும் முன்",
        "Before breakfast": "காலை உணவுக்கு முன்",
        "After lunch": "மதிய உணவிற்கு பிறகு",
        "Once a day": "ஒரு நாளைக்கு ஒரு முறை",
        "Twice a day": "ஒரு நாளைக்கு இரண்டு முறை",
        "Three times a day": "ஒரு நாளைக்கு மூன்று முறை",
        "At bedtime": "தூங்கும் முன்",
        "Only when needed": "தேவைப்படும் போது மட்டும்",
        "Needs confirmation from healthcare professional.": "மருத்துவர் அல்லது செவிலியரிடம் உறுதிப்படுத்த வேண்டும்.",
        "Seek immediate emergency medical care.": "உடனடியாக அவசர மருத்துவ உதவி பெறவும்.",
        "Contact your doctor or hospital clinic promptly.": "உடனடியாக உங்கள் மருத்துவரை தொடர்பு கொள்ளவும்.",
        "General follow-up care instruction.": "பொதுவான பின்தொடர்தல் அறிவுரை.",
        "summary_prefix": "எளிய பராமரிப்பு திட்டம்:",
        "med_prefix": "மருந்து வழிமுறை:",
        "visit_prefix": "அடுத்த மருத்துவ சந்திப்பு:",
    },
    "te": {
        "Morning": "ఉదయం",
        "Afternoon": "మధ్యాహ్నం",
        "Evening": "సాయంత్రం",
        "Night": "రాత్రి",
        "After food": "భోజనం తర్వాత",
        "Before food": "భోజనానికి ముందు",
        "Before breakfast": "అల్పాహారానికి ముందు",
        "After lunch": "మధ్యాహ్న భోజనం తర్వాత",
        "Once a day": "రోజుకు ఒకసారి",
        "Twice a day": "రోజుకు రెండుసార్లు",
        "Three times a day": "రోజుకు మూడుసార్లు",
        "At bedtime": "నిద్రపోయే ముందు",
        "Only when needed": "అవసరమైనప్పుడు మాత్రమే",
        "Needs confirmation from healthcare professional.": "వైద్యుల నుండి నిర్ధారణ అవసరం.",
        "Seek immediate emergency medical care.": "వెంటనే అత్యవసర వైద్య సహాయం తీసుకోండి.",
        "Contact your doctor or hospital clinic promptly.": "వెంటనే మీ వైద్యుడిని సంప్రదించండి.",
        "General follow-up care instruction.": "సాధారణ తదుపరి సూచన.",
        "summary_prefix": "సులభమైన సంరక్షణ ప్రణాళిక:",
        "med_prefix": "మందుల సూచన:",
        "visit_prefix": "తదుపరి డాక్టర్ సందర్శన:",
    },
    "ml": {
        "Morning": "രാവിലെ",
        "Afternoon": "ഉച്ചയ്ക്ക്",
        "Evening": "വൈകുന്നേരം",
        "Night": "രാത്രി",
        "After food": "ഭക്ഷണത്തിന് ശേഷം",
        "Before food": "ഭക്ഷണത്തിന് മുമ്പ്",
        "Before breakfast": "പ്രഭാതഭക്ഷണത്തിന് മുമ്പ്",
        "After lunch": "ഉച്ചഭക്ഷണത്തിന് ശേഷം",
        "Once a day": "ദിവസത്തിൽ ഒരിക്കൽ",
        "Twice a day": "ദിവസത്തിൽ രണ്ടുതവണ",
        "Three times a day": "ദിവസത്തിൽ മൂന്നുതവണ",
        "At bedtime": "ഉറങ്ങുന്നതിന് മുമ്പ്",
        "Only when needed": "ആവശ്യമുള്ളപ്പോൾ മാത്രം",
        "Needs confirmation from healthcare professional.": "ഡോക്ടറുടെയോ നഴ്സിന്റെയോ സ്ഥിരീകരണം ആവശ്യമാണ്.",
        "Seek immediate emergency medical care.": "ഉടൻ അടിയന്തര വൈദ്യസഹായം തേടുക.",
        "Contact your doctor or hospital clinic promptly.": "ഉടൻ നിങ്ങളുടെ ഡോക്ടറുമായി ബന്ധപ്പെടുക.",
        "General follow-up care instruction.": "പൊതുവായ തുടർചികിത്സാ നിർദ്ദേശം.",
        "summary_prefix": "ലളിതമായ പരിചരണ പദ്ധതി:",
        "med_prefix": "മരുന്ന് നിർദ്ദേശം:",
        "visit_prefix": "അടുത്ത ഡോക്ടർ സന്ദർശനം:",
    },
    "kn": {
        "Morning": "ಬೆಳಿಗ್ಗೆ",
        "Afternoon": "ಮಧ್ಯಾಹ್ನ",
        "Evening": "ಸಂಜೆ",
        "Night": "ರಾತ್ರಿ",
        "After food": "ಊಟದ ನಂತರ",
        "Before food": "ಊಟದ ಮೊದಲು",
        "Before breakfast": "ತಿಂಡಿಯ ಮೊದಲು",
        "After lunch": "ಮಧ್ಯಾಹ್ನದ ಊಟದ ನಂತರ",
        "Once a day": "ದಿನಕ್ಕೆ ಒಂದು ಬಾರಿ",
        "Twice a day": "ದಿನಕ್ಕೆ ಎರಡು ಬಾರಿ",
        "Three times a day": "ದಿನಕ್ಕೆ ಮೂರು ಬಾರಿ",
        "At bedtime": "ಮಲಗುವ ಮುನ್ನ",
        "Only when needed": "ಅಗತ್ಯವಿದ್ದಾಗ ಮಾತ್ರ",
        "Needs confirmation from healthcare professional.": "ವೈದ್ಯರಿಂದ ದೃಢೀಕರಣ ಅಗತ್ಯವಿದೆ.",
        "Seek immediate emergency medical care.": "ತಕ್ಷಣ ತುರ್ತು ವೈದ್ಯಕೀಯ ಸಹಾಯ ಪಡೆಯಿರಿ.",
        "Contact your doctor or hospital clinic promptly.": "ತಕ್ಷಣ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
        "General follow-up care instruction.": "ಸಾಮಾನ್ಯ ಅನುಸರಣಾ ಸೂಚನೆ.",
        "summary_prefix": "ಸರಳ ಆರೈಕೆ ಯೋಜನೆ:",
        "med_prefix": "ಔಷಧಿ ಸೂಚನೆ:",
        "visit_prefix": "ಮುಂದಿನ ವೈದ್ಯರ ಭೇಟಿ:",
    },
}

COMMON_INSTRUCTION_REPLACEMENTS = [
    ("Take after food.", "After food"),
    ("Take before food.", "Before food"),
    ("Take before breakfast", "Before breakfast"),
    ("Take after lunch.", "After lunch"),
    ("twice a day", "Twice a day"),
    ("three times a day", "Three times a day"),
    ("once a day", "Once a day"),
    ("at bedtime", "At bedtime"),
    ("only when needed", "Only when needed"),
    ("Needs confirmation from healthcare professional.", "Needs confirmation from healthcare professional."),
]


def _translate_sentence_offline(text: str, lang: str) -> str:
    if lang == "en" or lang not in PHRASE_DICT:
        return text
    vocab = PHRASE_DICT[lang]
    result = text
    for eng, key in COMMON_INSTRUCTION_REPLACEMENTS:
        if eng.lower() in result.lower() and key in vocab:
            # Append regional equivalent cleanly while keeping exact numbers/medicine names intact
            if vocab[key] not in result:
                result = result.replace(eng, f"{vocab[key]} ({eng})")
                if result == text:
                    result = f"{result} — {vocab[key]}"
    return result


def _offline_translate_plan(english_plan: Dict[str, Any], language_code: str) -> Dict[str, Any]:
    if language_code == "en" or language_code not in PHRASE_DICT:
        return english_plan

    vocab = PHRASE_DICT[language_code]
    translated_meds: List[Dict[str, Any]] = []
    for m in english_plan.get("medications", []):
        slot_labels = ", ".join(vocab.get(s.capitalize(), s.capitalize()) for s in m.get("slots", []))
        food_tr = _translate_sentence_offline(m.get("food_instruction", ""), language_code)
        conf_note = (
            f" | {vocab['Needs confirmation from healthcare professional.']}"
            if m.get("needs_confirmation")
            else ""
        )
        translated_meds.append(
            {
                **m,
                "food_instruction": food_tr,
                "simple_explanation": (
                    f"{vocab['med_prefix']} {m['name']} ({m['dosage']}) — "
                    f"{m['frequency']} [{slot_labels or m['frequency']}], "
                    f"{m['duration']}. {food_tr}{conf_note}"
                ),
            }
        )

    translated_warnings = []
    for w in english_plan.get("warning_signs", []):
        action_tr = vocab.get(w["action_required"], w["action_required"])
        translated_warnings.append(
            {
                **w,
                "simple_instruction": f"{w['simple_instruction']} ({action_tr})",
                "action_required": action_tr,
            }
        )

    translated_appts = []
    for a in english_plan.get("appointments", []):
        translated_appts.append(
            {
                **a,
                "purpose": f"{vocab['visit_prefix']} {a.get('purpose') or a['department_or_doctor']} ({a['appointment_date']})",
            }
        )

    return {
        "language_code": language_code,
        "language_name": SUPPORTED_LANGUAGES[language_code]["name"],
        "summary": f"{vocab['summary_prefix']} {english_plan.get('summary_simple_english', '')}",
        "medications": translated_meds,
        "dietary_instructions": english_plan.get("dietary_instructions", []),
        "activity_restrictions": english_plan.get("activity_restrictions", []),
        "warning_signs": translated_warnings,
        "appointments": translated_appts,
        "translation_mode": "offline_clinical_glossary",
    }


def _normalize_translated_plan(
    parsed: Dict[str, Any], english_plan: Dict[str, Any], language_code: str, mode: str
) -> Dict[str, Any]:
    lang_name = SUPPORTED_LANGUAGES[language_code]["name"]
    eng_meds = english_plan.get("medications", [])
    tr_meds = parsed.get("medications") or []
    merged_meds = []
    for idx, em in enumerate(eng_meds):
        tm = tr_meds[idx] if idx < len(tr_meds) and isinstance(tr_meds[idx], dict) else {}
        merged_meds.append(
            {
                **em,
                "dosage": tm.get("dosage") or em["dosage"],
                "food_instruction": tm.get("food_instruction") or em["food_instruction"],
                "simple_explanation": tm.get("simple_explanation") or em["simple_explanation"],
            }
        )

    eng_warns = english_plan.get("warning_signs", [])
    tr_warns = parsed.get("warning_signs") or []
    merged_warns = []
    for idx, ew in enumerate(eng_warns):
        tw = tr_warns[idx] if idx < len(tr_warns) and isinstance(tr_warns[idx], dict) else {}
        merged_warns.append(
            {
                **ew,
                "title": tw.get("title") or ew["title"],
                "simple_instruction": tw.get("simple_instruction") or ew["simple_instruction"],
                "action_required": tw.get("action_required") or ew["action_required"],
            }
        )

    eng_appts = english_plan.get("appointments", [])
    tr_appts = parsed.get("appointments") or []
    merged_appts = []
    for idx, ea in enumerate(eng_appts):
        ta = tr_appts[idx] if idx < len(tr_appts) and isinstance(tr_appts[idx], dict) else {}
        merged_appts.append(
            {
                **ea,
                "purpose": ta.get("purpose") or ea.get("purpose"),
            }
        )

    return {
        "language_code": language_code,
        "language_name": lang_name,
        "summary": parsed.get("summary") or english_plan.get("summary_simple_english", ""),
        "medications": merged_meds,
        "dietary_instructions": parsed.get("dietary_instructions") or english_plan.get("dietary_instructions", []),
        "activity_restrictions": parsed.get("activity_restrictions") or english_plan.get("activity_restrictions", []),
        "warning_signs": merged_warns,
        "appointments": merged_appts,
        "translation_mode": mode,
    }


async def translate_care_plan(english_plan: Dict[str, Any], language_code: str) -> Dict[str, Any]:
    if language_code not in SUPPORTED_LANGUAGES:
        raise ValueError(f"Unsupported language code: {language_code}")
    if language_code == "en":
        return {
            "language_code": "en",
            "language_name": "English",
            "summary": english_plan.get("summary_simple_english", ""),
            "medications": english_plan.get("medications", []),
            "dietary_instructions": english_plan.get("dietary_instructions", []),
            "activity_restrictions": english_plan.get("activity_restrictions", []),
            "warning_signs": english_plan.get("warning_signs", []),
            "appointments": english_plan.get("appointments", []),
            "translation_mode": "source_english",
        }

    lang_name = SUPPORTED_LANGUAGES[language_code]["name"]
    provider = settings.LLM_PROVIDER.lower()
    if provider != "deterministic" and (settings.GEMINI_API_KEY or settings.OPENAI_API_KEY):
        prompt = (
            f"Translate this verified patient care plan into simple, everyday {lang_name} ({language_code}) "
            "suitable for elderly patients. STRICT RULES:\n"
            "1. Keep ALL medicine names in English/Latin exactly as written.\n"
            "2. Keep ALL numerical dosages (e.g., 500 mg, 10 units), durations (e.g., 30 days), and dates (YYYY-MM-DD) exact.\n"
            "3. Preserve every warning sign and never soften RED emergency warnings.\n"
            "4. Do NOT add or remove any medical instructions.\n"
            "Return JSON with keys: summary, medications (array keeping name, dosage, frequency, duration, slots, needs_confirmation, and translated food_instruction & simple_explanation), "
            "dietary_instructions, activity_restrictions, warning_signs (keeping severity and original_line, translating title, simple_instruction, action_required), appointments.\n\n"
            f"INPUT JSON:\n{json.dumps(english_plan)}"
        )
        try:
            if settings.GEMINI_API_KEY and provider in {"auto", "gemini"}:
                parsed = await gemini_generate_json(
                    parts=[{"text": prompt}],
                    temperature=0.0,
                )
                used_model = parsed.pop("_gemini_model_used", settings.GEMINI_MODEL)
                return _normalize_translated_plan(
                    parsed, english_plan, language_code, f"gemini_translation ({used_model})"
                )

            if settings.OPENAI_API_KEY and provider in {"auto", "openai"}:
                headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}", "Content-Type": "application/json"}
                payload = {
                    "model": "gpt-4o-mini",
                    "response_format": {"type": "json_object"},
                    "temperature": 0.0,
                    "messages": [{"role": "user", "content": prompt}],
                }
                async with httpx.AsyncClient(timeout=40.0) as client:
                    resp = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
                    if resp.status_code == 200:
                        parsed = json.loads(resp.json()["choices"][0]["message"]["content"])
                        return _normalize_translated_plan(parsed, english_plan, language_code, "openai_translation")
        except Exception:
            pass

    return _offline_translate_plan(english_plan, language_code)

