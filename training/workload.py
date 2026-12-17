"""Workload presets, limits and the duration formula for training sessions.

The same formula is mirrored in static/js/training.js for the live preview.
The server always recomputes, so the browser can never bypass the limits.
"""

MAX_DRILLS = 20          # most drills in one session
MAX_MINUTES = 120        # sessions longer than this cannot be saved
LONG_SESSION_MINUTES = 75  # gentle warning above this

SCALE_MIN, SCALE_MAX = 50, 150    # percent of each drill's suggested time
REST_MIN, REST_MAX = 15, 300      # seconds of rest between drills

LIGHT, STANDARD, CHALLENGING, CUSTOM = "light", "standard", "challenging", "custom"

WORKLOAD_CHOICES = [
    (LIGHT, "Light"),
    (STANDARD, "Standard"),
    (CHALLENGING, "Challenging"),
    (CUSTOM, "Custom"),
]

PRESETS = {
    LIGHT: {
        "label": "Light",
        "scale": 75,
        "rest": 90,
        "summary": "Shorter drills, longer breaks.",
        "guidance": "A good choice for recovery days or when you're short on energy. "
                    "You can train most days, but still keep at least one full rest day each week.",
    },
    STANDARD: {
        "label": "Standard",
        "scale": 100,
        "rest": 60,
        "summary": "Each drill at its suggested time.",
        "guidance": "A balanced session. Aim for at least one full rest day each week "
                    "and avoid stacking several long sessions back to back.",
    },
    CHALLENGING: {
        "label": "Challenging",
        "scale": 125,
        "rest": 45,
        "summary": "Longer drills, shorter breaks.",
        "guidance": "Demanding on your body. Allow 24 to 48 hours before another challenging session, "
                    "drink water between drills, and stop if you feel pain, dizziness or unusual fatigue.",
    },
}

CUSTOM_GUIDANCE = (
    "You're in control. Keep your rest sensible: longer sessions and shorter breaks mean more "
    "recovery time afterwards. Stop if anything hurts."
)

GENERAL_SAFETY = "Warm up for 5 to 10 minutes first, keep water nearby, and stop if you feel pain."


def estimate_minutes(drill_minutes, scale, rest_seconds):
    """Whole minutes for a session: scaled drill time plus rest between drills."""
    drill_minutes = list(drill_minutes)
    if not drill_minutes:
        return 0
    work = sum(drill_minutes) * scale / 100
    rest = rest_seconds * (len(drill_minutes) - 1) / 60
    return int(work + rest + 0.5)  # round half up, same as Math.round in JS


def warnings_for(minutes, drill_count):
    notes = []
    if minutes > MAX_MINUTES:
        notes.append(f"Sessions over {MAX_MINUTES} minutes can't be saved. Remove a drill or choose a lighter workload.")
    elif minutes > LONG_SESSION_MINUTES:
        notes.append("This is a long session. Consider splitting it in two and leaving time to recover.")
    if drill_count >= MAX_DRILLS:
        notes.append(f"You've reached the limit of {MAX_DRILLS} drills in one session.")
    return notes


def public_presets():
    """Preset data handed to the browser."""
    data = {key: dict(value) for key, value in PRESETS.items()}
    data[CUSTOM] = {"label": "Custom", "summary": "Set your own drill time and rest.", "guidance": CUSTOM_GUIDANCE}
    return data
