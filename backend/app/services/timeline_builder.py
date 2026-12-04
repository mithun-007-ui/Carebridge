from datetime import datetime, timedelta
from typing import Any, Dict, List


def build_recovery_timeline(
    discharge_date_str: str,
    medications: List[Dict[str, Any]],
    dietary_instructions: List[str],
    activity_restrictions: List[str],
    appointments: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Build up to a 7-day recovery timeline strictly from documented medication durations,
    restrictions, and follow-up dates.
    NEVER invents recovery milestones or predicts clinical recovery speed.
    """
    durations = [m["duration_days"] for m in medications if m.get("duration_days")]
    max_days = max(durations) if durations else 3
    total_days = min(max(max_days, 3), 7)

    base_date = None
    try:
        base_date = datetime.strptime(discharge_date_str, "%Y-%m-%d").date()
    except Exception:
        base_date = None

    timeline: List[Dict[str, Any]] = []
    for day in range(1, total_days + 1):
        date_label = (base_date + timedelta(days=day - 1)).isoformat() if base_date else f"Day {day}"
        active_meds = []
        for med in medications:
            duration_days = med.get("duration_days")
            if duration_days is None or day <= duration_days:
                active_meds.append(
                    {
                        "name": med["name"],
                        "dosage": med["dosage"],
                        "frequency": med["frequency"],
                        "food_instruction": med["food_instruction"],
                        "needs_confirmation": med.get("needs_confirmation", False),
                    }
                )

        day_appointments = [
            appt for appt in appointments
            if base_date and appt.get("appointment_date") == date_label
        ]

        day_notes = []
        if day == 1:
            day_notes.append("Review all discharge medicines and warning signs carefully with family/caregiver.")
        else:
            day_notes.append("Continue only the ongoing medicines and restrictions listed in your discharge summary.")

        timeline.append(
            {
                "day_number": day,
                "date_label": date_label,
                "active_medications": active_meds,
                "dietary_instructions": dietary_instructions,
                "activity_restrictions": activity_restrictions,
                "appointments": day_appointments,
                "documented_notes": day_notes,
            }
        )

    return timeline

