# utils/filters.py

import logging

# Common filler/generic phras es to ignore
GENERIC_PHRASES = {
    "my name is", "hello", "hi", "okay", "ok", "thanks", "thank you", "can you hear me",
    "one second", "wait", "okay wait", "hold on", "sorry", "are you there","good","very good",
    "i'm back", "let me talk", "test", "testing", "haan", "bye", "yup"
}

HALLUCINATED_PHRASES = {
    "", "test", "this is a test", "this is test", "hello world", "my name is test","There is a medical need.",
    "I'm not sure","Very good","Very good, very good","Please help me","Hello?","How can I help you?","I need assistance",
    "There is a medical need."
}

ACCIDENTAL_INTERRUPTION_PHRASES = [
    "stop", "quit", "bye", "wait", "no", "wrong", "incorrect", "hold", "pause", "break",
    "cease", "halt", "silence", "enough", "excuse", "hold on", "hang on", "cut it",
    "that's enough", "shush", "listen", "excuse me", "hold up", "not now", "stop there", "stop speaking"
]

def is_generic_input(text: str) -> bool:
    """
    Returns True if the input is a common generic phrase (e.g. greetings or confirmations).
    """
    lowered = text.lower().strip()
    for phrase in GENERIC_PHRASES:
        if phrase in lowered:
            logging.info(f"🛑 Matched generic phrase: '{phrase}' in input → Skipping.")
            return True
    return False

def is_too_short(text: str, min_words: int = 3) -> bool:
    """
    Returns True if the input is too short to be useful.
    """
    words = text.strip().split()
    if len(words) < min_words and not any(char.isdigit() for char in text):
        logging.info(f"🧹 Skipping too short input: '{text}'")
        return True
    return False

def is_hallucinated_transcript(text: str) -> bool:
    """
    Returns True if the input matches common hallucinated/filler STT outputs.
    """
    lowered = text.lower().strip()
    if lowered in HALLUCINATED_PHRASES:
        logging.info(f"🤖 Detected hallucinated transcript: '{lowered}' → Skipping.")
        return True
    return False

def is_accidental_interruption(text: str) -> bool:
    normalized = text.lower().strip()
    return any(phrase in normalized for phrase in ACCIDENTAL_INTERRUPTION_PHRASES)