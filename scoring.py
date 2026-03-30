def score_message(message: str) -> float:
    """
    Scores the message based on simple heuristics.
    0.4 emotion, 0.3 disclosure, 0.3 persistence
    """
    message_lower = message.lower()
    
    # Simple heuristics defined by keywords
    emotion_keywords = ["stress", "tired", "sad", "happy", "angry", "anxious", "frustrated"]
    disclosure_phrases = ["i feel", "i am", "i'm", "my", "i have",
                          "i always", "i keep", "i tend to", "i can't", "i struggle",
                          # self-referential behavior keywords (implicit disclosure)
                          "procrastinate", "procrastinating", "delay", "avoid", "struggling"]
    persistence_keywords = ["always", "again", "never", "constantly", "keep"]
    
    has_emotion = any(keyword in message_lower for keyword in emotion_keywords)
    has_disclosure = any(phrase in message_lower for phrase in disclosure_phrases)
    has_persistence = any(keyword in message_lower for keyword in persistence_keywords)
    
    score = 0.0
    if has_emotion:
        score += 0.4
    if has_disclosure:
        score += 0.3
    if has_persistence:
        score += 0.3
        
    return score

def should_extract(score: float) -> bool:
    """
    Returns True if the score meets the threshold for extraction.
    """
    return score >= 0.5
