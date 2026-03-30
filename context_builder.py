# ---------------------------------------------------------------------------
# context_builder.py
# Selects relevant memory for the current message.
# No embeddings — pure keyword matching.
# ---------------------------------------------------------------------------
from story import get_relevant_story

# Pattern label → keywords that signal relevance in a user message
PATTERN_KEYWORDS: dict[str, list[str]] = {
    "procrastination": ["procrastinate", "delay", "avoid", "put off", "postpone", "procrastinating"],
    "low motivation":  ["lazy", "unmotivated", "no energy", "can't bother", "motivation"],
    "stress":          ["stress", "overwhelmed", "pressure", "stressed", "stressing"],
    "sadness":         ["sad", "depressed", "unhappy", "down", "blue", "crying"],
    "anger":           ["angry", "frustrated", "annoyed", "mad", "rage", "furious"],
    "anxiety":         ["anxious", "worried", "nervous", "scared", "anxiety", "panic"],
    "exhaustion":      ["tired", "exhausted", "burnt out", "drained", "fatigue", "sleep"],
}

_MAX_PATTERNS    = 2   # top-N relevant patterns to inject
_RECENT_MESSAGES = 3   # last N user+assistant exchanges = N*2 entries

# Confidence thresholds
CONFIDENCE_HIGH   = 0.75
CONFIDENCE_MEDIUM = 0.6   # >= medium and < high
# Below medium → low


def _extract_label(pattern_value: str) -> str:
    """'[Patterns] procrastination' → 'procrastination'"""
    return pattern_value.split("] ", 1)[-1].lower().strip()


def _relevance_score(label: str, message_lower: str) -> int:
    """Returns how many keywords from this pattern appear in the message."""
    keywords = PATTERN_KEYWORDS.get(label, [label])
    return sum(1 for kw in keywords if kw in message_lower)


def confidence_tier(confidence: float) -> str:
    """Returns 'high', 'medium', or 'low' string tier for a confidence value."""
    if confidence >= CONFIDENCE_HIGH:
        return "high"
    if confidence >= CONFIDENCE_MEDIUM:
        return "medium"
    return "low"


def build_context(message: str, memory: dict) -> dict:
    """
    Build a filtered context dict from memory for the current message.

    Returns:
    {
        "patterns":        [...],         # top-2 relevant ACTIVE patterns (with confidence tier)
        "story":           {...} or None, # highest-importance relevant story
        "recent_messages": [...]          # last 3 user+assistant pairs
    }

    Each pattern entry includes:
        value, confidence, evidence_count, confidence_tier
    """
    message_lower = message.lower()
    active_patterns = [
        p for p in memory.get("patterns", [])
        if p.get("status") == "active"
    ]

    # Score each pattern for relevance
    scored = []
    for p in active_patterns:
        label = _extract_label(p["value"])
        score = _relevance_score(label, message_lower)
        if score > 0:
            scored.append((score, p))

    scored.sort(key=lambda x: (x[0], x[1].get("evidence_count", 1)), reverse=True)

    # Annotate with confidence_tier
    relevant_patterns = []
    for _, p in scored[:_MAX_PATTERNS]:
        enriched = dict(p)
        enriched["confidence_tier"] = confidence_tier(p.get("confidence", 0.5))
        relevant_patterns.append(enriched)

    # Retrieve the single most relevant story (or None)
    relevant_story = get_relevant_story(message, memory)

    # Pull last N turns from recent_context
    recent_ctx = memory.get("recent_context", [])
    recent_messages = recent_ctx[-(_RECENT_MESSAGES * 2):]

    return {
        "patterns":        relevant_patterns,
        "story":           relevant_story,
        "life_phase":      memory.get("life_phase", {"value": "normal", "confidence": 0.5, "evidence_count": 0}),
        "recent_messages": recent_messages,
    }
