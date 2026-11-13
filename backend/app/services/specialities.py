"""The fixed list of physiotherapy specialities physios pick from, and patients search and browse by."""

from fastapi import HTTPException, status

SPECIALITIES = [
    "Orthopaedic",
    "Neurological",
    "Cardio-respiratory",
    "Sports",
    "Spine & posture",
    "Post-operative rehab",
    "Paediatric",
    "Geriatric",
    "Women's health",
    "Hand therapy",
    "Vestibular",
    "Pain management",
]


def check_specializations(new: list[str], current: list[str] | None) -> list[str]:
    """Only listed specialities, plus free-text ones the profile already had (kept until removed), de-duplicated in order."""
    allowed = set(SPECIALITIES) | set(current or [])
    unknown = [s for s in new if s not in allowed]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Choose specialities from the list (not: {', '.join(unknown)})")
    return list(dict.fromkeys(new))
