"""sync-exercises: the library becomes the master list (published, with animations); other platform exercises leave
the library but stay in programs that already use them.

Opt-in (PNX_INTEGRATION=1); everything runs in one transaction that is rolled back.
"""

import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(os.getenv("PNX_INTEGRATION") != "1", reason="set PNX_INTEGRATION=1 to run")


@pytest.fixture
def db():
    from sqlalchemy.orm import Session

    from app.db.session import engine

    conn = engine.connect()
    outer = conn.begin()
    s = Session(bind=conn, join_transaction_mode="create_savepoint", autoflush=False, expire_on_commit=False)
    try:
        yield s
    finally:
        s.close()
        outer.rollback()
        conn.close()


def test_sync_publishes_the_master_list_with_animations(db):
    from sqlalchemy import select

    from app.models.exercise import Exercise, ExerciseCategory, ExerciseMedia, ExerciseSource, ExerciseStatus
    from app.seed.loader import RETIRED_NOTE, sync_master_exercises

    old = Exercise(slug=f"pnx-old-{uuid.uuid4().hex[:8]}", name="PNX TEST Old exercise", body_region="ankle", category=ExerciseCategory.MOBILITY,
                   steps=["x"], source=ExerciseSource.PLATFORM, status=ExerciseStatus.PUBLISHED)
    db.add(old)
    db.flush()
    sync_master_exercises(db)
    published = db.scalars(select(Exercise).where(Exercise.source == ExerciseSource.PLATFORM, Exercise.status == ExerciseStatus.PUBLISHED)).all()
    assert len(published) == 17 and {e.body_region for e in published} == {"knee", "shoulder", "back", "neck"}
    slr = next(e for e in published if e.slug == "knee-straight-leg-raise")
    media = db.scalars(select(ExerciseMedia).where(ExerciseMedia.exercise_id == slr.id)).all()
    assert [m.url.endswith("/exercises/knee-straight-leg-raise.gif") for m in media] == [True]
    db.refresh(old)
    assert old.status == ExerciseStatus.IN_REVIEW and old.review_note == RETIRED_NOTE

    again = sync_master_exercises(db)  # safe to run twice
    assert again["added"] == 0 and again["updated"] == 17 and again["retired"] == 0
    assert len(db.scalars(select(ExerciseMedia).where(ExerciseMedia.exercise_id == slr.id)).all()) == 1
