"""
intent_detector.py
------------------
Stage 5 — Groq-powered intent detection, achievement extraction,
           and language detection.

Functions
  detect_intent(text)       → IntentCategory string
  extract_achievement(text) → concise achievement summary string or None
  detect_language(text)     → "en" | "hi" | "other"
  route_response(intent, lang, bot, user_text) → ai reply string
"""

import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL   = "llama-3.3-70b-versatile"

# ── Intent categories ─────────────────────────────────────────────────────────
INTENTS = {
    "sharing_achievement",
    "asking_help",
    "expressing_doubt",
    "off_topic",
    "ending_call",
}


def detect_intent(text: str) -> str:
    """
    Classify *text* into one of the INTENTS categories.
    Returns the category name as a plain lowercase string.
    """
    prompt = f"""Classify the following caller message into EXACTLY one category.
Reply with only the category name — no punctuation, no explanation.

Categories:
  sharing_achievement  – caller is describing an accomplishment or proud moment
  asking_help          – caller needs advice, guidance, or support
  expressing_doubt     – caller doubts themselves or feels stuck
  off_topic            – message is unrelated to achievements or goals
  ending_call          – caller wants to stop / say goodbye

Caller message: "{text}"

Category:"""

    try:
        resp = _client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=10,
            temperature=0.0,
        )
        result = resp.choices[0].message.content.strip().lower()
        return result if result in INTENTS else "off_topic"
    except Exception:
        return "off_topic"


def extract_achievement(text: str) -> str | None:
    """
    If *text* contains an achievement, return a short (≤20 word) summary.
    Returns None if no achievement is found.
    """
    prompt = f"""Does the following message describe a personal achievement or proud moment?
If YES, summarise it in ≤20 words starting with an action verb (e.g. "Won ...", "Built ...", "Completed ...").
If NO, reply with exactly: NONE

Message: "{text}"

Summary:"""

    try:
        resp = _client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=40,
            temperature=0.0,
        )
        result = resp.choices[0].message.content.strip()
        return None if result.upper() == "NONE" or not result else result
    except Exception:
        return None


def detect_language(text: str) -> str:
    """
    Detect the language of *text*.
    Returns "hi" for Hindi, "en" for English, "other" otherwise.
    """
    prompt = f"""Detect the language of this text.
Reply with exactly one word: 'hi' for Hindi, 'en' for English, 'other' for anything else.

Text: "{text}"

Language:"""

    try:
        resp = _client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=5,
            temperature=0.0,
        )
        lang = resp.choices[0].message.content.strip().lower()
        return lang if lang in {"en", "hi"} else "other"
    except Exception:
        return "en"


def route_response(intent: str, lang: str,
                   bot, user_text: str) -> str:
    """
    Generate an AI reply tuned to the detected intent and language.

    Args:
        intent:    One of INTENTS
        lang:      "en" | "hi" | "other"
        bot:       GroqCallingClient instance
        user_text: Raw caller utterance

    Returns:
        AI reply string
    """
    # Prepend language instruction to the user message so the model knows
    lang_note = ""
    if lang == "hi":
        lang_note = "[IMPORTANT: Reply in Hindi only.] "
    elif lang == "en":
        lang_note = "[Reply in English.] "

    # Intent-specific nudge
    intent_nudge = {
        "sharing_achievement": "",   # default flow — just keep asking
        "asking_help":         "The caller is asking for help or advice. Offer encouragement and ask what they need.",
        "expressing_doubt":    "The caller doubts themselves. Be encouraging. Remind them that small steps count.",
        "off_topic":           "Gently redirect the caller back to talking about their achievements and goals.",
        "ending_call":         "",   # handled upstream — shouldn't reach here
    }.get(intent, "")

    augmented = f"{lang_note}{intent_nudge} {user_text}".strip()

    try:
        return bot.chat(augmented)
    except RuntimeError:
        if lang == "hi":
            return "मुझे थोड़ी तकनीकी समस्या हो रही है। क्या आप दोबारा बोल सकते हैं?"
        return "I'm having a little trouble. Could you please repeat that?"
