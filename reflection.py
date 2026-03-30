import random
from context_builder import _relevance_score, _extract_label

# ---------------------------------------------------------------------------
# reflection.py
# Generates reflective insights for recurring patterns.
# ---------------------------------------------------------------------------

_REFLECTION_TEMPLATES = [
    "It seems like this comes up quite often — do you notice that too?",
    "I might be off, but it feels like this pattern repeats when things get busy.",
    "This seems to be a recurring theme for you. How does it usually play out?",
    "We've touched on this before. What do you think is driving it this time?",
]

def generate_reflection(memory: dict, message: str) -> str | None:
    """
    Returns a reflection string if a relevant pattern has evidence_count >= 3
    OR the message explicitly signals repetition ("again", "always").
    """
    message_lower = message.lower()

    # 1. Explicit repetition signal
    repeats_signaled = any(keyword in message_lower for keyword in ["again", "always"])

    # 2. Check if any *relevant* active pattern has evidence >= 3
    high_evidence_relevant = False
    active_patterns = [p for p in memory.get("patterns", []) if p.get("status") == "active"]

    for p in active_patterns:
        label = _extract_label(p.get("value", ""))
        score = _relevance_score(label, message_lower)
        if score > 0 and p.get("evidence_count", 1) >= 3:
            high_evidence_relevant = True
            break

    if repeats_signaled or high_evidence_relevant:
        return random.choice(_REFLECTION_TEMPLATES)

    return None
