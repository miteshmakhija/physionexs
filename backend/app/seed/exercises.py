"""Physionexs master exercise list.

Only these exercises are configured for now: the master list from the Physionexs clinical team, by body region
(knee, shoulder, back, neck). Names, instructions and doses follow the team's exercise cards — the animations in
frontend/web/public/exercises/ (see the README there). Doctors prescribe them from the practice console; patients see
the animation and steps on their exercise screen.

`python -m app.cli sync-exercises` loads this list into the database (see app/seed/loader.py).

Where a card gives both a hold and a number of reps (e.g. "Hold 5 sec · 10 reps"), the exercise is dosed in reps and
the hold is in the steps: a prescription in the app is either reps or a timed hold, not both.
"""

from dataclasses import dataclass, field


@dataclass
class Draft:
    name: str
    body_region: str
    category: str
    position: str | None
    steps: list[str]
    cues: str
    common_mistakes: str
    precautions: str
    conditions: list[str] = field(default_factory=list)
    equipment: list[str] = field(default_factory=list)
    difficulty: int = 1
    dose_unit: str = "reps"
    default_sets: int = 1
    default_reps: int | None = 10
    default_hold_seconds: int | None = None
    default_rest_seconds: int = 30
    gif: str = ""  # file in frontend/web/public/exercises/, served at /exercises/<gif>


def hold(seconds: int, sets: int) -> dict:
    """A timed hold: `sets` holds of `seconds` each."""
    return {"dose_unit": "seconds", "default_reps": None, "default_hold_seconds": seconds, "default_sets": sets}


EXERCISES: list[Draft] = [
    # ── Knee ────────────────────────────────────────────────────────────────
    Draft("Isometric Quadriceps (Quad Sets)", "knee", "strength", "supine",
          ["Lie on your back with a rolled towel under the knee.",
           "Tighten the thigh muscle and press the back of the knee down into the towel, pulling the toes up.",
           "Hold for 5–10 seconds, then relax fully.",
           "Repeat 10 times."],
          "Feel the kneecap glide upward as the thigh tightens; keep breathing.",
          "Holding the breath; lifting the heel instead of pressing the knee down.",
          "Stop if pain at the front of the knee increases sharply.",
          ["Knee osteoarthritis", "Post-surgical knee", "ACL reconstruction", "Patellofemoral pain"], ["Towel"],
          default_reps=10, default_rest_seconds=10, gif="knee-isometric-quadriceps.gif"),
    Draft("VMO Strengthening (Short-Arc Quads)", "knee", "strength", "supine",
          ["Lie on your back with a rolled towel or bolster under the knee, toes turned slightly out.",
           "Straighten the knee fully by lifting the heel, keeping the back of the knee on the roll.",
           "Squeeze the inner thigh and hold for 5 seconds.",
           "Lower slowly. Repeat 10 times."],
          "Feel the muscle on the inner side just above the kneecap (VMO) firm up at full straightening.",
          "Lifting the thigh off the roll; turning the whole leg out from the hip; moving fast.",
          "Keep within a pain-free range.",
          ["Patellofemoral pain", "Knee osteoarthritis", "Post-surgical knee"], ["Towel roll or bolster"],
          default_reps=10, default_rest_seconds=10, gif="knee-vmo-strengthening.gif"),
    Draft("Knee Range of Motion (Heel Slides)", "knee", "mobility", "supine",
          ["Lie on your back with both legs straight.",
           "Slowly slide the heel toward the buttock, bending the knee as far as is comfortable.",
           "Slide it back until the knee is straight.",
           "Do 10–15 slides, 2 sets."],
          "Move slowly and smoothly; a gentle stretch at the end of the range is fine.",
          "Forcing through sharp pain; lifting the hip or twisting the leg.",
          "Follow any range-of-motion limits given after surgery.",
          ["Post-surgical knee", "Knee replacement", "Knee stiffness", "Knee osteoarthritis"],
          default_sets=2, default_reps=10, gif="knee-range-of-motion.gif"),
    Draft("Straight Leg Raises (SLR)", "knee", "strength", "supine",
          ["Lie on your back and bend the other knee, foot flat.",
           "Tighten the thigh of the straight leg and keep the knee locked straight.",
           "Lift the leg to the height of the bent knee and hold for 3–5 seconds.",
           "Lower slowly. Repeat 10 times."],
          "Keep the knee fully straight throughout the lift.",
          "Letting the knee bend (quad lag); arching the lower back; dropping the leg quickly.",
          "If you can't keep the knee straight, do Isometric Quadriceps first.",
          ["Post-surgical knee", "Knee osteoarthritis", "ACL reconstruction"],
          default_reps=10, gif="knee-straight-leg-raise.gif"),
    Draft("Mini Squats", "knee", "strength", "standing",
          ["Hold a chair for support, feet hip-width apart.",
           "Bend the knees slightly (30–45°), keeping the back straight and the knees over the toes.",
           "Stand back up.",
           "Do 10 squats, 2–3 sets."],
          "Chest up; knees track over the second toe; weight through the heels.",
          "Knees drifting inward; heels lifting; going deeper than 45°.",
          "Use support for balance and stay pain-free.",
          ["Knee osteoarthritis", "Patellofemoral pain", "Post-surgical knee"], ["Chair for support"], 2,
          default_sets=2, default_reps=10, gif="knee-mini-squats.gif"),

    # ── Shoulder ────────────────────────────────────────────────────────────
    Draft("Pendulum Exercises", "shoulder", "mobility", "standing",
          ["Lean on a table with the good hand and let the sore arm hang loosely.",
           "Gently swing the arm forward and back, then side to side, then in small circles.",
           "Do each direction for 30–60 seconds."],
          "Let the arm hang loose and move by the sway of your body, not by lifting it.",
          "Actively lifting or swinging the arm with the shoulder muscles; rounding the back.",
          "Keep the circles small. Stop if pain or tingling spreads down the arm.",
          ["Frozen shoulder", "Post-surgical shoulder", "Rotator cuff injury", "Shoulder pain"], ["Table"],
          **hold(30, sets=3), default_rest_seconds=15, gif="shoulder-pendulum.gif"),
    Draft("Wall Ladder (Finger Ladder)", "shoulder", "mobility", "standing",
          ["Stand facing the wall (or a finger ladder).",
           "Walk your fingers up the ladder one step at a time, as high as is comfortable.",
           "Hold briefly at the top, then walk slowly back down.",
           "Do 10 climbs, 2 sets."],
          "Step a little closer to the wall as your range improves; keep the shoulder relaxed.",
          "Shrugging the shoulder up to the ear; arching the back to reach higher.",
          "Move into a stretch, not into sharp pain.",
          ["Frozen shoulder", "Post-surgical shoulder", "Shoulder stiffness"], ["Wall or finger ladder"],
          default_sets=2, default_reps=10, gif="shoulder-wall-ladder.gif"),
    Draft("Isometric Shoulder Strengthening", "shoulder", "strength", "standing",
          ["Stand beside a wall with the elbow bent to 90° and a folded towel against the wall.",
           "Press your fist into the towel without moving the arm, and hold for 5–10 seconds.",
           "Repeat pushing sideways, inwards and backwards.",
           "Do 10 in each direction."],
          "Push at about half your effort; the arm stays still while the muscles work.",
          "Pushing so hard that it hurts; shrugging; holding the breath.",
          "Should be pain-free. Do only the directions your physio shows you.",
          ["Rotator cuff injury", "Shoulder pain", "Post-surgical shoulder", "Shoulder impingement"], ["Wall", "Towel"],
          default_reps=10, default_rest_seconds=10, gif="shoulder-isometrics.gif"),
    Draft("Capsular Stretch (Cross-Body)", "shoulder", "stretch", "standing",
          ["Bring the arm across your chest at shoulder height.",
           "With the other hand, gently pull at the elbow until you feel a stretch at the back of the shoulder.",
           "Hold for 20–30 seconds, then relax.",
           "Repeat 3–5 times."],
          "Breathe slowly and let the shoulder relax into the stretch.",
          "Bouncing; forcing into pain; shrugging the shoulder or twisting the trunk.",
          "Stretch to a gentle pull, never sharp pain.",
          ["Frozen shoulder", "Shoulder stiffness", "Shoulder impingement"], [], 2,
          **hold(20, sets=3), default_rest_seconds=15, gif="shoulder-capsular-stretches.gif"),

    # ── Back ────────────────────────────────────────────────────────────────
    Draft("Flexion Exercises (Knees to Chest)", "back", "mobility", "supine",
          ["Lie on your back with the knees bent.",
           "Bring both knees toward the chest and hug them gently.",
           "Hold for 10–20 seconds, then return slowly to the start.",
           "Repeat 10 times."],
          "Let the lower back round gently; keep the head on the floor.",
          "Pulling hard on the knees; lifting the head and straining the neck.",
          "Stop if bending forward makes leg pain or numbness worse, and tell your physio.",
          ["Lumbar spinal stenosis", "Low back pain", "Facet joint pain"], ["Mat"],
          default_reps=10, default_rest_seconds=10, gif="back-flexion.gif"),
    Draft("Extension Exercises (Prone Press-Up)", "back", "mobility", "prone",
          ["Lie face down with the hands under the shoulders.",
           "Straighten the arms to lift the upper body, keeping the hips on the floor and the back relaxed.",
           "Hold for 2–5 seconds, then lower slowly.",
           "Repeat 10 times."],
          "Let the lower back sag and relax; keep the buttocks soft.",
          "Lifting the hips off the floor; tensing the back muscles; shrugging.",
          "Stop if leg pain spreads further down the leg. Pain moving toward the back is usually okay.",
          ["Disc bulge", "Low back pain", "Sciatica"], ["Mat"],
          default_reps=10, gif="back-extension.gif"),
    Draft("Core Strengthening (Bird Dog)", "back", "strength", "quadruped",
          ["Start on hands and knees with the back flat and the tummy tight.",
           "Stretch out one arm and the opposite leg.",
           "Hold for 5 seconds, return, then switch sides.",
           "Do 10 on each side."],
          "Keep the back flat, as if balancing a cup on it; move slowly.",
          "Arching the back or twisting the hips; lifting the leg too high; holding the breath.",
          "Start with just the arm or just the leg if this is too hard. Stop if it brings on back or leg pain.",
          ["Low back pain", "Lumbar instability", "Core weakness"], ["Mat"], 2,
          default_reps=10, gif="back-core-strengthening.gif"),
    Draft("Abdominal Strengthening (Curl-Up)", "back", "strength", "supine",
          ["Lie on your back with the knees bent.",
           "Tighten the stomach and curl the head and shoulders off the floor, reaching toward the knees.",
           "Hold for 3 seconds, then lower slowly.",
           "Repeat 10 times."],
          "Lift from the chest, not the neck; look toward the ceiling.",
          "Pulling on the neck; sitting all the way up; holding the breath.",
          "Avoid during acute back pain or if it brings on leg pain.",
          ["Low back pain", "Core weakness", "Post-natal"], ["Mat"], 2,
          default_reps=10, gif="back-abdominal-strengthening.gif"),

    # ── Neck ────────────────────────────────────────────────────────────────
    Draft("Isometric Neck Strengthening", "neck", "strength", "sitting",
          ["Sit or stand tall with the head level.",
           "Palm on the forehead: push the head forward into the hand without letting it move. Hold for 5 seconds.",
           "Repeat with the hand behind the head and at each side.",
           "Do 10 in each direction."],
          "Push gently (about a third of your effort); the head stays still.",
          "Pushing hard; letting the head move; shrugging the shoulders.",
          "Stop if it causes headache, dizziness or pain into the arm.",
          ["Neck pain", "Cervical spondylosis", "Postural neck pain"],
          default_reps=10, default_rest_seconds=10, gif="neck-isometrics.gif"),
    Draft("Shoulder Shrugs", "neck", "strength", "standing",
          ["Stand or sit tall with the arms relaxed.",
           "Lift both shoulders up toward the ears.",
           "Hold for 3 seconds, then lower them slowly.",
           "Repeat 10 times."],
          "Lift straight up, then let the shoulders drop all the way down.",
          "Rolling the shoulders forward; tilting the head; moving fast.",
          "Keep it pain-free.",
          ["Neck pain", "Postural neck pain", "Upper trapezius tension"],
          default_reps=10, gif="neck-shoulder-shrugs.gif"),
    Draft("Shoulder Retraction", "neck", "strength", "standing",
          ["Sit or stand tall.",
           "Draw the shoulders back and squeeze the shoulder blades together, without shrugging.",
           "Hold for 5 seconds, then relax.",
           "Repeat 10 times."],
          "Keep the chin level and the neck long.",
          "Shrugging the shoulders up; arching the lower back; poking the chin forward.",
          "Should be comfortable; stop if it causes pain.",
          ["Postural neck pain", "Neck pain", "Rounded shoulders"],
          default_reps=10, default_rest_seconds=10, gif="neck-shoulder-retraction.gif"),
    Draft("Neck Range of Motion", "neck", "mobility", "sitting",
          ["Sit or stand tall with the shoulders relaxed.",
           "Tilt each ear toward the shoulder.",
           "Turn to look over each shoulder.",
           "Look down, then up.",
           "Move slowly within a comfortable range: 5 times in each direction."],
          "Move slowly and smoothly; return to the centre after each movement.",
          "Moving quickly or in big circles; lifting the shoulder to meet the ear.",
          "Stop if you feel dizzy, see blurred vision, or pain or tingling goes into the arm.",
          ["Neck pain", "Neck stiffness", "Cervical spondylosis"],
          default_reps=5, gif="neck-range-of-motion.gif"),
]
