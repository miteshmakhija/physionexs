"""The master exercise list: exactly the exercises the clinical team configured, each well formed with its animation."""

from pathlib import Path

from app.models.exercise import DoseUnit, ExerciseCategory, ExercisePosition
from app.seed.exercises import EXERCISES
from app.seed.loader import master_slug

PUBLIC = Path(__file__).resolve().parents[2] / "frontend" / "web" / "public" / "exercises"
MASTER = {
    "knee": ["Isometric Quadriceps (Quad Sets)", "VMO Strengthening (Short-Arc Quads)", "Knee Range of Motion (Heel Slides)",
             "Straight Leg Raises (SLR)", "Mini Squats"],
    "shoulder": ["Pendulum Exercises", "Wall Ladder (Finger Ladder)", "Isometric Shoulder Strengthening", "Capsular Stretch (Cross-Body)"],
    "back": ["Flexion Exercises (Knees to Chest)", "Extension Exercises (Prone Press-Up)", "Core Strengthening (Bird Dog)",
             "Abdominal Strengthening (Curl-Up)"],
    "neck": ["Isometric Neck Strengthening", "Shoulder Shrugs", "Shoulder Retraction", "Neck Range of Motion"],
}


def test_only_the_master_list_is_configured():
    by_region: dict[str, list[str]] = {}
    for e in EXERCISES:
        by_region.setdefault(e.body_region, []).append(e.name)
    assert by_region == MASTER


def test_every_exercise_is_well_formed_and_has_its_animation():
    slugs = [master_slug(e.gif) for e in EXERCISES]
    assert len(set(slugs)) == len(slugs) == 17
    for e in EXERCISES:
        assert ExerciseCategory(e.category) and (e.position is None or ExercisePosition(e.position))
        assert (PUBLIC / e.gif).read_bytes()[:6] == b"GIF89a", e.gif
        assert len(e.steps) >= 3 and e.cues and e.common_mistakes and e.precautions
        if DoseUnit(e.dose_unit) == DoseUnit.SECONDS:
            assert e.default_hold_seconds and e.default_reps is None
        else:
            assert e.default_reps and e.default_hold_seconds is None
