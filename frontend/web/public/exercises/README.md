# Exercise animations

The Physionexs master exercise list, one animation per exercise. The list itself (names, steps, doses) is in
[backend/app/seed/exercises.py](../../../../backend/app/seed/exercises.py). The website serves these files at
`/exercises/<file>`; doctors see them when prescribing and patients on their exercise screen.

| Region | Exercise | File |
|---|---|---|
| Knee | Isometric Quadriceps (Quad Sets) | `knee-isometric-quadriceps.gif` |
| Knee | VMO Strengthening (Short-Arc Quads) | `knee-vmo-strengthening.gif` |
| Knee | Knee Range of Motion (Heel Slides) | `knee-range-of-motion.gif` |
| Knee | Straight Leg Raises (SLR) | `knee-straight-leg-raise.gif` |
| Knee | Mini Squats | `knee-mini-squats.gif` |
| Shoulder | Pendulum Exercises | `shoulder-pendulum.gif` |
| Shoulder | Wall Ladder (Finger Ladder) | `shoulder-wall-ladder.gif` |
| Shoulder | Isometric Shoulder Strengthening | `shoulder-isometrics.gif` |
| Shoulder | Capsular Stretch (Cross-Body) | `shoulder-capsular-stretches.gif` |
| Back | Flexion Exercises (Knees to Chest) | `back-flexion.gif` |
| Back | Extension Exercises (Prone Press-Up) | `back-extension.gif` |
| Back | Core Strengthening (Bird Dog) | `back-core-strengthening.gif` |
| Back | Abdominal Strengthening (Curl-Up) | `back-abdominal-strengthening.gif` |
| Neck | Isometric Neck Strengthening | `neck-isometrics.gif` |
| Neck | Shoulder Shrugs | `neck-shoulder-shrugs.gif` |
| Neck | Shoulder Retraction | `neck-shoulder-retraction.gif` |
| Neck | Neck Range of Motion | `neck-range-of-motion.gif` |

To replace an animation, keep the file name and redeploy the web app. To add or rename an exercise, edit the list,
add its file here, then run `python -m app.cli sync-exercises` from `backend/`.
