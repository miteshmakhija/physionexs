"""The fixed list of physiotherapy specialities physios pick from, and patients search and browse by."""

import re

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


# Words patients search with, and the specialities that treat them. Matched on the start of each word ("knees", "backache").
_PROBLEMS: dict[str, tuple[str, ...]] = {
    "Orthopaedic": ("knee", "hip", "shoulder", "ankle", "elbow", "joint", "arthritis", "fracture", "frozen", "bone", "ortho", "tendon", "heel", "foot"),
    "Spine & posture": ("back", "neck", "spine", "spinal", "posture", "sciatica", "slip disc", "slipped", "herniat", "lumbar", "cervical", "spondyl"),
    "Neurological": ("stroke", "paralysis", "parkinson", "nerve", "neuro", "brain", "spinal cord", "multiple sclerosis", "palsy"),
    "Sports": ("sport", "ligament", "acl", "sprain", "strain", "muscle", "tear", "runner", "running", "athlete", "gym", "cricket"),
    "Post-operative rehab": ("surgery", "operation", "post-op", "postop", "replacement", "tkr", "tka", "thr", "rehab"),
    "Cardio-respiratory": ("breath", "lung", "heart", "cardiac", "chest", "copd", "asthma", "covid", "respiratory"),
    "Paediatric": ("child", "children", "kid", "baby", "infant", "paediatric", "pediatric", "cerebral"),
    "Geriatric": ("elderly", "old age", "senior", "fall", "balance problem", "geriatric"),
    "Women's health": ("pregnan", "postnatal", "postpartum", "pelvic", "women", "incontinence", "prenatal"),
    "Hand therapy": ("hand", "wrist", "finger", "thumb", "carpal", "trigger"),
    "Vestibular": ("vertigo", "dizz", "balance", "giddi", "vestibular"),
    "Pain management": ("pain", "ache", "chronic", "fibromyalgia", "headache", "migraine"),
}


def specialities_for(text: str) -> list[str]:
    """Specialities that treat what a patient typed, e.g. "knee pain" → Orthopaedic, Pain management."""
    words = re.findall(r"[a-z][a-z'-]*", text.lower())
    joined = " ".join(words)
    found = []
    for speciality, keys in _PROBLEMS.items():
        if speciality.lower() in joined or any((" " in k and k in joined) or any(w.startswith(k) for w in words) for k in keys):
            found.append(speciality)
    return found


def check_specializations(new: list[str], current: list[str] | None) -> list[str]:
    """Only listed specialities, plus free-text ones the profile already had (kept until removed), de-duplicated in order."""
    allowed = set(SPECIALITIES) | set(current or [])
    unknown = [s for s in new if s not in allowed]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Choose specialities from the list (not: {', '.join(unknown)})")
    return list(dict.fromkeys(new))
