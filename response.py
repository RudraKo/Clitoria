import random
import time
import os
from groq import Groq
from context_builder import build_context
from reflection import generate_reflection

# ---------------------------------------------------------------------------
# Groq client
# ---------------------------------------------------------------------------
_client = Groq(api_key=os.environ.get("GROQ_API_KEY", "gsk_placeholder_for_development"))
_MODEL  = "llama-3.3-70b-versatile"

_conversation_history: list[dict] = []
_MAX_HISTORY_TURNS = 10

# Reflection cooldown tracking
_current_turn = 0
_last_reflection_turn = -4  # Allows immediate reflection on first match


# ---------------------------------------------------------------------------
# Confidence tone map
# ---------------------------------------------------------------------------
_CONFIDENCE_TONE = {
    "high":   "Speak naturally and directly about this — you're confident in it.",
    "medium": "Soften your language slightly (e.g. 'it seems like', 'I get the sense').",
    "low":    "Hedge clearly (e.g. 'I might be wrong, but...', 'just a guess').",
}


# ---------------------------------------------------------------------------
# Prompt builder
# ---------------------------------------------------------------------------
def _build_prompt(message: str, context: dict, reflection: str | None = None) -> list[dict]:
    """Returns the full messages list to send to Groq."""

    system_content = (
        "You are a warm, emotionally intelligent friend — not a therapist, not a bot.\n\n"
        "Your style:\n"
        "- Validate feelings before offering perspective\n"
        "- Ask one open, curious question at a time\n"
        "- Never diagnose, advise medically, or lecture\n"
        "- Be human: use natural language, contractions, occasional warmth\n"
        "- Keep responses SHORT — 1 to 3 sentences max\n"
        "- Only reference memory or past experience if clearly relevant\n"
        "- If nothing fits, just be present\n"
    )

    # --- CONTEXT: relevant patterns with confidence tiers ---
    pattern_lines = []
    confidence_instructions = []

    for p in context["patterns"]:
        label  = p["value"].split("] ", 1)[-1]
        conf   = p.get("confidence", 0.5)
        seen   = p.get("evidence_count", 1)
        tier   = p.get("confidence_tier", "medium")
        pattern_lines.append(f"  - {label} (confidence: {conf:.1f}, seen {seen}x)")
        tone_instruction = _CONFIDENCE_TONE[tier]
        confidence_instructions.append(f"  [{label} → {tier}] {tone_instruction}")

    if pattern_lines:
        context_block = (
            "\n\nMEMORY CONFIDENCE:\n"
            + "\n".join(pattern_lines)
            + "\n\nCONFIDENCE TONE INSTRUCTIONS:\n"
            + "\n".join(confidence_instructions)
            + "\n\nINSTRUCTION:\nRespond naturally. Apply the confidence tone above per pattern."
        )
    else:
        context_block = (
            "\n\nCONTEXT:\nNo relevant patterns for this message."
            "\n\nINSTRUCTION:\nDo NOT reference stress, procrastination, emotions, or any "
            "previously discussed personal topics. Respond only to what the user just said. "
            "Be warm and present, but stay neutral."
        )

    # --- PAST EXPERIENCE: story (optional) ---
    story = context.get("story")
    if story:
        story_block = (
            f"\n\nPAST EXPERIENCE:\n"
            f"  \"{story['summary']}\"\n"
            f"  (importance: {story.get('importance', 0.6):.1f})\n\n"
            f"INSTRUCTION:\n"
            f"  Only use this past context if it is naturally relevant to the current message.\n"
            f"  Do NOT force it into the response."
        )
    else:
        story_block = ""

    # --- REFLECTION block (Phase 6) ---
    if reflection:
        reflection_block = (
            f"\n\nREFLECTION:\n"
            f"  \"{reflection}\"\n\n"
            f"INSTRUCTION:\n"
            f"  - Use this reflection naturally\n"
            f"  - Do NOT force it. Blend it seamlessly into the response."
        )
    else:
        reflection_block = ""
        
    # --- LIFE PHASE block (Phase 7) ---
    phase = context.get("life_phase", {})
    phase_value = phase.get("value", "normal")
    phase_evidence = phase.get("evidence_count", 0)
    
    if phase_value != "normal":
        phase_label = phase_value.replace('_phase', '')
        phase_block = f"\n\nCURRENT LIFE PHASE:\n  {phase_value} (confidence: {phase.get('confidence', 0.5)})\n\nINSTRUCTION:\n"
        
        # Tone adjustments
        if "exam" in phase_value:
            phase_block += "  - Tone Adjustment: Acknowledge the pressure they are under right now.\n"
        elif "burnout" in phase_value:
            phase_block += "  - Tone Adjustment: Use a much softer, gentler tone. Validate their fatigue.\n"
        elif "recovery" in phase_value:
            phase_block += "  - Tone Adjustment: Be encouraging but cautious. Acknowledge positive steps.\n"
            
        # Proactive check-in
        if phase_evidence >= 3:
            phase_block += f"  - Proactive Check-in: You've been dealing with the {phase_label} phase lately. Gently check in on how that ongoing phase is affecting them today.\n"
    else:
        phase_block = ""

    system_content += context_block + story_block + reflection_block + phase_block

    messages: list[dict] = [{"role": "system", "content": system_content}]
    messages.extend(context["recent_messages"])
    messages.append({"role": "user", "content": message})

    return messages


# ---------------------------------------------------------------------------
# Persist recent_context (last N turns)
# ---------------------------------------------------------------------------
def update_recent_context(memory: dict, user_msg: str, bot_reply: str,
                          max_turns: int = 6) -> None:
    ctx = memory.setdefault("recent_context", [])
    ctx.append({"role": "user",      "content": user_msg})
    ctx.append({"role": "assistant", "content": bot_reply})
    memory["recent_context"] = ctx[-(max_turns * 2):]


# ---------------------------------------------------------------------------
# Seed in-session history from persisted context
# ---------------------------------------------------------------------------
def load_history_from_memory(memory: dict) -> None:
    global _conversation_history
    _conversation_history = list(memory.get("recent_context", []))


# ---------------------------------------------------------------------------
# Rule-based fallback (preserved exactly)
# ---------------------------------------------------------------------------
_PATTERN_RELEVANCE_KEYWORDS = {
    "procrastination": ["procrastinate", "delay", "avoid", "put off", "postpone"],
    "low motivation":  ["lazy", "unmotivated", "no energy", "can't bother"],
    "stress":          ["stress", "overwhelmed", "pressure", "anxious"],
    "sadness":         ["sad", "depressed", "unhappy", "down"],
    "anger":           ["angry", "frustrated", "annoyed", "mad"],
    "anxiety":         ["anxious", "worried", "nervous", "scared"],
    "exhaustion":      ["tired", "exhausted", "burnt out", "drained"],
}

def _rule_based_response(message: str, memory: dict) -> str:
    active = [p for p in memory.get("patterns", []) if p.get("status") == "active"]
    msg_lower = message.lower()
    relevant = sorted(
        [p for p in active
         if any(kw in msg_lower
                for kw in _PATTERN_RELEVANCE_KEYWORDS.get(
                    p["value"].split("] ", 1)[-1].lower(), []))],
        key=lambda p: p.get("evidence_count", 1),
        reverse=True,
    )
    if relevant:
        pv = relevant[0]["value"]
        conf = relevant[0].get("confidence", 0.5)
        if relevant[0]["evidence_count"] > 1 and conf >= 0.7:
            return (f"You've mentioned '{pv}' before — seems like a recurring theme. "
                    "What do you think is behind it?")
        if conf >= 0.5:
            return f"It seems like '{pv}' might be coming up. Want to talk more about that?"
        return f"I might be wrong, but could '{pv}' be a factor here?"
    return random.choice([
        "That's interesting, go on.",
        "Tell me more about what's on your mind.",
        "I'm listening.",
        "How does that make you feel?",
        "Can you elaborate on that?",
    ])


# ---------------------------------------------------------------------------
# Main entry point — unchanged signature
# ---------------------------------------------------------------------------
def generate_response(message: str, memory: dict) -> str:
    """
    1. Builds filtered context (patterns + story).
    2. Generates optional reflection (cooldown-gated).
    3. Sends confidence-aware + reflective prompt to Groq.
    4. Falls back to rule-based on API error.
    5. Persists exchange to memory['recent_context'].
    """
    global _current_turn, _last_reflection_turn

    _current_turn += 1
    reflection_str = None

    if (_current_turn - _last_reflection_turn) > 3:
        reflection_str = generate_reflection(memory, message)
        if reflection_str:
            _last_reflection_turn = _current_turn

    context  = build_context(message, memory)
    messages = _build_prompt(message, context, reflection_str)

    n_patterns  = len(context["patterns"])
    has_story   = context["story"] is not None
    is_reflect  = reflection_str is not None
    tiers       = [p.get("confidence_tier", "?") for p in context["patterns"]]
    tier_str    = ",".join(tiers) if tiers else "—"

    try:
        t0 = time.time()
        completion = _client.chat.completions.create(
            model=_MODEL,
            temperature=0.7,
            messages=messages,
        )
        latency_ms = int((time.time() - t0) * 1000)
        reply = completion.choices[0].message.content.strip()

        print(f"  [⚡ {latency_ms}ms | patterns: {n_patterns} | tiers: {tier_str} | story: {has_story} | reflection: {is_reflect}]", end=" ")

        update_recent_context(memory, message, reply)
        return reply

    except Exception as e:
        print(f"[Groq fallback] {e}")
        fallback = _rule_based_response(message, memory)
        update_recent_context(memory, message, fallback)
        return fallback
