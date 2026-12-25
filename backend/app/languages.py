"""Languages Genie can reply in: one for each city in the dataset, plus English mixes."""

# code -> what we ask the model to write in
LANGUAGES = {
    "en": "English",
    "hinglish": "Hinglish (Hindi mixed with English, in Latin letters)",
    "tanglish": "Tanglish (Tamil mixed with English, in Latin letters)",
    "kanglish": "Kanglish (Kannada mixed with English, in Latin letters)",
    "tenglish": "Tenglish (Telugu mixed with English, in Latin letters)",
    "minglish": "Minglish (Marathi mixed with English, in Latin letters)",
    "hi": "Hindi, in Devanagari script",   # Delhi
    "kn": "Kannada, in Kannada script",    # Bengaluru
    "mr": "Marathi, in Devanagari script",  # Mumbai and Pune
    "ta": "Tamil, in Tamil script",        # Chennai
    "te": "Telugu, in Telugu script",      # Hyderabad
}

_KEEP = ("Keep restaurant names, dish names, prices, order numbers and the English words "
         "'yes' and 'no' exactly as they are.")


def reply_note(code: str) -> str:
    """A line for the system prompt."""
    return f"Reply in {LANGUAGES[code]}. {_KEEP}"


def translate_messages(code: str, text: str) -> list[dict]:
    """Ask the model to translate a message the code wrote."""
    return [
        {"role": "system", "content": (
            f"Translate the user's text into {LANGUAGES[code]}. {_KEEP} "
            "Keep every line and number. Output only the translation.")},
        {"role": "user", "content": text},
    ]
