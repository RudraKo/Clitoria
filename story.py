import uuid

# ---------------------------------------------------------------------------
# story.py
# Simple template-based story creation and retrieval. No LLM, no embeddings.
# ---------------------------------------------------------------------------

# Emotion label → keywords used for story retrieval matching
EMOTION_KEYWORDS: dict[str, list[str]] = {
    "stress":      ["stress", "overwhelmed", "pressure", "stressed"],
    "sadness":     ["sad", "depressed", "unhappy", "down", "crying"],
    "anger":       ["angry", "frustrated", "annoyed", "mad"],
    "anxiety":     ["anxious", "worried", "nervous", "scared", "panic"],
    "exhaustion":  ["tired", "exhausted", "burnt out", "drained"],
    "low motivation": ["lazy", "unmotivated", "no energy", "motivation"],
}

# Pattern label → keywords for retrieval
PATTERN_KEYWORDS: dict[str, list[str]] = {
    "procrastination": ["procrastinate", "delay", "avoid", "put off", "postpone"],
    "low motivation":  ["lazy", "unmotivated", "no energy"],
    "stress":          ["stress", "overwhelmed", "pressure"],
    "sadness":         ["sad", "depressed", "unhappy"],
    "anger":           ["angry", "frustrated", "annoyed"],
    "anxiety":         ["anxious", "worried", "nervous"],
    "exhaustion":      ["tired", "exhausted", "burnt out"],
}

_MAX_STORIES = 20


def _make_summary(extracted: dict) -> str:
    """Build a one-line human-readable summary from extracted data."""
    emotions = extracted.get("emotions", [])
    patterns = extracted.get("patterns", [])
    problems = extracted.get("problems", [])

    parts = []
    if emotions:
        parts.append(f"felt {', '.join(emotions)}")
    if patterns:
        parts.append(f"showed signs of {', '.join(patterns)}")
    if problems:
        parts.append(f"struggled with {', '.join(problems)}")

    if parts:
        return "User " + " and ".join(parts) + "."
    return ""


def create_story(message: str, extracted: dict) -> dict | None:
    """
    Creates a story entry only if an emotion OR pattern was detected.
    Returns None if neither was found (no story worth storing).
    """
    emotions = extracted.get("emotions", [])
    patterns = extracted.get("patterns", [])

    # Guard: only create if there is something meaningful
    if not emotions and not patterns:
        return None

    summary = _make_summary(extracted)
    if not summary:
        return None

    return {
        "id":        str(uuid.uuid4())[:8],       # short unique id
        "summary":   summary,
        "emotion":   emotions[0] if emotions else (patterns[0] if patterns else ""),
        "importance": 0.6,
    }


def get_relevant_story(message: str, memory: dict) -> dict | None:
    """
    Returns the single most important story whose emotion or pattern keywords
    appear in the current message.

    Also triggers on recurrence phrases ("again", "still", "keeps happening")
    by returning the highest-importance story as implicit context.
    Returns None if no match.
    """
    stories = memory.get("stories", [])
    if not stories:
        return None

    message_lower = message.lower()

    # --- Recurrence shortcut -------------------------------------------------
    # Vague phrases like "this is happening again" signal the user is revisiting
    # something. Surface the top story as context without requiring keyword match.
    RECURRENCE_PHRASES = ["again", "still", "back again", "keeps happening",
                          "it's back", "same thing", "as usual", "like always"]
    if any(phrase in message_lower for phrase in RECURRENCE_PHRASES):
        return max(stories, key=lambda s: s.get("importance", 0.0))

    # --- Keyword-based match -------------------------------------------------
    candidates = []

    for story in stories:
        emotion = story.get("emotion", "").lower()
        matched = False

        emo_keywords = EMOTION_KEYWORDS.get(emotion, [emotion] if emotion else [])
        if any(kw in message_lower for kw in emo_keywords):
            matched = True

        if not matched:
            pat_keywords = PATTERN_KEYWORDS.get(emotion, [])
            if any(kw in message_lower for kw in pat_keywords):
                matched = True

        if matched:
            candidates.append(story)

    if not candidates:
        return None

    return max(candidates, key=lambda s: s.get("importance", 0.0))
