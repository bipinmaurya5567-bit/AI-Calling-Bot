"""
intent_detector.py — Intent, achievement extraction, language detection.
"""

import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL   = "llama-3.3-70b-versatile"

INTENTS = {"sharing_achievement", "asking_help",
           "expressing_doubt", "off_topic", "ending_call"}


def detect_intent(text: str) -> str:
    prompt = f"""Classify the caller message into ONE category. Reply with only the category name.

Categories:
  sharing_achievement  – describing an accomplishment or proud moment
  asking_help          – needs advice, guidance, or support
  expressing_doubt     – doubts themselves or feels stuck
  off_topic            – unrelated to achievements or goals
  ending_call          – wants to stop / say goodbye

Message: "{text}"
Category:"""
    try:
        r = _client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}],
            max_tokens=10, temperature=0.0)
        result = r.choices[0].message.content.strip().lower()
        return result if result in INTENTS else "off_topic"
    except Exception:
        return "off_topic"


def extract_achievement(text: str) -> str | None:
    prompt = f"""Does this message describe a personal achievement?
If YES, summarise in ≤20 words starting with an action verb (Won/Built/Completed/etc.).
If NO, reply: NONE

Message: "{text}"
Summary:"""
    try:
        r = _client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}],
            max_tokens=40, temperature=0.0)
        result = r.choices[0].message.content.strip()
        return None if result.upper() == "NONE" or not result else result
    except Exception:
        return None


def detect_language(text: str) -> str:
    prompt = f"""Detect the language. Reply with ONE word: 'hi' for Hindi, 'en' for English, 'other' otherwise.
Text: "{text}"
Language:"""
    try:
        r = _client.chat.completions.create(
            model=MODEL, messages=[{"role": "user", "content": prompt}],
            max_tokens=5, temperature=0.0)
        lang = r.choices[0].message.content.strip().lower()
        return lang if lang in {"en", "hi"} else "other"
    except Exception:
        return "en"


def route_response(intent: str, lang: str, bot, user_text: str) -> str:
    lang_note = "[Reply in Hindi only.] " if lang == "hi" else ""
    nudge = {
        "asking_help":      "Caller needs advice. Be encouraging and supportive. ",
        "expressing_doubt": "Caller is doubting themselves. Uplift them warmly. ",
        "off_topic":        "Gently redirect them back to achievements. ",
    }.get(intent, "")
    augmented = f"{lang_note}{nudge}{user_text}".strip()
    try:
        return bot.chat(augmented)
    except RuntimeError:
        if lang == "hi":
            return "मुझे थोड़ी तकनीकी समस्या हो रही है। क्या आप दोबारा बोल सकते हैं?"
        return "I'm having a little trouble. Could you please repeat that?"
