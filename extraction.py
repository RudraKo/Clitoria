def extract_memory(message: str) -> dict:
    """
    Extracts structured memory items from a message based on simple keyword rules.
    """
    message_lower = message.lower()
    
    extracted = {
        "problems": [],
        "emotions": [],
        "patterns": [],
        "events": []
    }
    
    # --- Pattern mapping rules ---
    pattern_map = {
        "procrastination": ["procrastinate", "delay", "avoid"],
        "low motivation":  ["lazy", "unmotivated", "no energy"],
    }
    for pattern_label, keywords in pattern_map.items():
        if any(kw in message_lower for kw in keywords):
            extracted["patterns"].append(pattern_label)

    # --- Emotion mapping rules ---
    emotion_map = {
        "stress":      ["stress", "overwhelmed"],
        "sadness":     ["sad", "depressed", "unhappy"],
        "anger":       ["angry", "frustrated", "annoyed"],
        "anxiety":     ["anxious", "worried", "nervous"],
        "exhaustion":  ["tired", "exhausted", "burnt out"],
    }
    for emotion_label, keywords in emotion_map.items():
        if any(kw in message_lower for kw in keywords):
            extracted["emotions"].append(emotion_label)

    # --- Problem detection ---
    problem_phrases = ["struggling with", "problem is", "can't seem to", "stuck on"]
    for phrase in problem_phrases:
        if phrase in message_lower:
            extracted["problems"].append(phrase)

    # --- Event detection ---
    if any(kw in message_lower for kw in ["happened", "yesterday", "today", "last week"]):
        extracted["events"].append("recent event mentioned")
        
    return extracted
