from dataclasses import asdict

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.exercise import Exercise, ExerciseMedia, ExerciseSource, ExerciseStatus, ExerciseVisibility, MediaKind
from app.seed.exercises import EXERCISES

RETIRED_NOTE = "Not in the Physionexs master exercise list. Kept in programs that already use it; not offered for new ones."


def master_slug(gif: str) -> str:
    """Each master exercise is keyed by its animation's name (e.g. knee-straight-leg-raise), so renames update it."""
    return gif.removesuffix(".gif")


def gif_url(gif: str) -> str:
    # Absolute, so the mobile app can load it too. The files ship with the website (frontend/web/public/exercises/).
    return f"{get_settings().web_url.rstrip('/')}/exercises/{gif}"


def sync_master_exercises(db: Session) -> dict[str, int]:
    """Make the platform library exactly the master list: add or update its 17 exercises (published, with their
    animation), and take every other platform exercise out of the library.

    Retired exercises aren't deleted: programs that already include them keep them, logs and all. Clinics' own
    exercises are left alone. Safe to run again: it only changes what differs.
    """
    counts = {"added": 0, "updated": 0, "retired": 0}
    master = {master_slug(d.gif): d for d in EXERCISES}
    for slug, draft in master.items():
        fields = {k: v for k, v in asdict(draft).items() if k != "gif"}
        e = db.scalar(select(Exercise).where(Exercise.slug == slug))
        if e is None:
            e = Exercise(slug=slug, source=ExerciseSource.PLATFORM, visibility=ExerciseVisibility.PUBLIC, **fields)
            db.add(e)
            counts["added"] += 1
        else:
            for k, v in fields.items():
                setattr(e, k, v)
            counts["updated"] += 1
        e.status, e.review_note = ExerciseStatus.PUBLISHED, None
        db.flush()
        db.execute(delete(ExerciseMedia).where(ExerciseMedia.exercise_id == e.id))
        db.add(ExerciseMedia(exercise_id=e.id, kind=MediaKind.IMAGE, provider="static", url=gif_url(draft.gif), position=0))

    others = db.scalars(select(Exercise).where(
        Exercise.source == ExerciseSource.PLATFORM, Exercise.slug.not_in(master), Exercise.status != ExerciseStatus.IN_REVIEW))
    for e in others:
        e.status, e.review_note = ExerciseStatus.IN_REVIEW, RETIRED_NOTE
        counts["retired"] += 1
    for e in db.scalars(select(Exercise).where(
            Exercise.source == ExerciseSource.PLATFORM, Exercise.slug.not_in(master), Exercise.review_note.is_distinct_from(RETIRED_NOTE))):
        e.review_note = RETIRED_NOTE  # older drafts: say why they're not offered
    db.commit()
    return counts
