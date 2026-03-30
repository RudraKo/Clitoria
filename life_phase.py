# ---------------------------------------------------------------------------
# life_phase.py
# Detects broad life phases based on simple keyword matching.
# ---------------------------------------------------------------------------

_PHASE_KEYWORDS = {
    "exam_phase":     ["exam", "test", "assignment", "deadline", "midterm", "finals", "studying"],
    "burnout_phase":  ["tired", "exhausted", "drained", "burnout", "burnt out", "no energy"],
    "recovery_phase": ["better", "improving", "okay now", "recovering", "feeling good", "doing alright"],
}

def detect_life_phase(message: str) -> str | None:
    """
    Returns the life phase matching the keywords in the message,
    or None if no keywords match.
    """
    msg_lower = message.lower()
    for phase, keywords in _PHASE_KEYWORDS.items():
        if any(kw in msg_lower for kw in keywords):
            return phase
    return None
