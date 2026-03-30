import json
import os
from story import create_story, _MAX_STORIES
from life_phase import detect_life_phase

MEMORY_FILE = "memory.json"

# ---------------------------------------------------------------------------
# Correction detection
# ---------------------------------------------------------------------------
_CORRECTION_PHRASES = [
    "not true", "not really", "that's wrong", "that's not right",
    "not accurate", "wrong", "no that", "no, that", "nope", "incorrect",
]

def detect_correction(message: str) -> bool:
    """
    Returns True if the message looks like the user correcting the bot.
    Simple phrase matching — no ML.
    """
    msg = message.lower()
    # "no" standalone only — avoid "I know", "normal", "notice" etc.
    words = msg.split()
    if "no" in words:
        return True
    return any(phrase in msg for phrase in _CORRECTION_PHRASES)


# ---------------------------------------------------------------------------
# Load / Save
# ---------------------------------------------------------------------------
def load_memory() -> dict:
    if not os.path.exists(MEMORY_FILE):
        return {
            "identity": {},
            "traits": [],
            "patterns": [],
            "stories": [],
            "recent_context": [],
            "life_phase": {"value": "normal", "confidence": 0.5, "evidence_count": 0}
        }
    with open(MEMORY_FILE, 'r') as f:
        mem = json.load(f)
        if "life_phase" not in mem:
            mem["life_phase"] = {"value": "normal", "confidence": 0.5, "evidence_count": 0}
        return mem

def save_memory(memory: dict) -> None:
    with open(MEMORY_FILE, 'w') as f:
        json.dump(memory, f, indent=2)


# ---------------------------------------------------------------------------
# Update memory
# ---------------------------------------------------------------------------
def update_memory(memory: dict, extracted: dict, message: str = "") -> None:
    """
    Updates patterns with:
    - deduplication + confidence boost on repeat
    - confidence penalty + possible deactivation on correction
    Also creates and appends a story if warranted.
    Updates life phase if detected.
    """
    if "patterns" not in memory:
        memory["patterns"] = []
    if "stories" not in memory:
        memory["stories"] = []
    if "life_phase" not in memory:
        memory["life_phase"] = {"value": "normal", "confidence": 0.5, "evidence_count": 0}

    # --- Life Phase Update (Phase 7) ---
    new_phase = detect_life_phase(message)
    if new_phase:
        curr_phase = memory["life_phase"]["value"]
        if curr_phase == new_phase:
            memory["life_phase"]["evidence_count"] = memory["life_phase"].get("evidence_count", 0) + 1
            memory["life_phase"]["confidence"] = min(1.0, memory["life_phase"].get("confidence", 0.5) + 0.1)
        else:
            if curr_phase == "normal":
                memory["life_phase"] = {"value": new_phase, "confidence": 0.5, "evidence_count": 1}
            else:
                memory["life_phase"]["confidence"] = round(memory["life_phase"].get("confidence", 0.5) - 0.2, 2)
                if memory["life_phase"]["confidence"] < 0.3:
                    memory["life_phase"] = {"value": new_phase, "confidence": 0.5, "evidence_count": 1}

    is_correction = detect_correction(message)

    # --- Correction branch: penalise all active patterns ---
    if is_correction:
        for p in memory["patterns"]:
            if p.get("status") == "active":
                p["confidence"] = round(max(0.0, p.get("confidence", 0.5) - 0.3), 2)
                if p["confidence"] < 0.3:
                    p["status"] = "inactive"
        # Skip adding new patterns when the user is correcting
        return

    # --- Normal branch: add / reinforce patterns ---
    for category, items in extracted.items():
        for item in items:
            value = f"[{category.capitalize()}] {item}"

            existing = next(
                (p for p in memory["patterns"] if p.get("value") == value),
                None
            )
            if existing:
                existing["evidence_count"] = existing.get("evidence_count", 1) + 1
                existing["confidence"] = round(
                    min(1.0, existing.get("confidence", 0.5) + 0.1), 2
                )
            else:
                memory["patterns"].append({
                    "value": value,
                    "confidence": 0.5,
                    "evidence_count": 1,
                    "source_type": "inferred",
                    "status": "active"
                })

    # --- Story creation ---
    story = create_story("", extracted)
    if story:
        memory["stories"].append(story)
        if len(memory["stories"]) > _MAX_STORIES:
            memory["stories"].sort(key=lambda s: s.get("importance", 0.0), reverse=True)
            memory["stories"] = memory["stories"][:_MAX_STORIES]
