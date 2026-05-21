"""
voice_bot.py
------------
Stage 2 — Full Voice Assistant Loop.

Flow:
  1. Bot speaks the opening greeting
  2. Loop: listen() → Groq AI → speak()
  3. Stop on "goodbye" / "exit" or sustained silence
  4. Save full transcript to calls/voice_transcript.json
"""

import json
import sys
from datetime import datetime
from pathlib import Path

from groq_client import GroqCallingClient
from voice import listen, speak

# ── Config ────────────────────────────────────────────────────────────────────
TRANSCRIPT_DIR  = Path("calls")
TRANSCRIPT_FILE = TRANSCRIPT_DIR / "voice_transcript.json"

OPENING_LINE = (
    "Hello! I am your achievement assistant. "
    "Tell me about your biggest achievement."
)

# Fallback follow-up prompts (used when user gives very short / silent replies)
FOLLOW_UPS = [
    "What challenges did you face along the way?",
    "How did that achievement change you as a person?",
    "What are you working towards next?",
    "Who helped you the most during that journey?",
    "What advice would you give to someone chasing a similar goal?",
]

EXIT_PHRASES = {"goodbye", "goodbye.", "exit", "exit.", "quit", "stop", "bye"}
MAX_SILENCE  = 3   # consecutive silent turns before auto-exit

# ── Helpers ───────────────────────────────────────────────────────────────────

def ensure_dirs() -> None:
    TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)


def save_transcript(history: list[dict], session_start: str) -> None:
    """Append this session to calls/voice_transcript.json."""
    existing: list[dict] = []
    if TRANSCRIPT_FILE.exists():
        try:
            with open(TRANSCRIPT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = []

    session = {
        "session_start": session_start,
        "session_end":   datetime.now().isoformat(),
        "mode":          "voice",
        "turns":         history,
    }
    existing.append(session)

    with open(TRANSCRIPT_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    print(f"\n📄 Voice transcript saved → {TRANSCRIPT_FILE.resolve()}")


def print_banner() -> None:
    print("=" * 60)
    print("  🎙️  AI Achievement Voice Bot  |  Stage 2 — Voice Mode")
    print("=" * 60)
    print("  Say 'goodbye' or 'exit' to end the session.\n")


def user_said_exit(text: str) -> bool:
    return any(phrase in text.lower() for phrase in EXIT_PHRASES)


# ── Main Loop ─────────────────────────────────────────────────────────────────

def main() -> None:
    ensure_dirs()
    print_banner()

    # Initialise AI client
    try:
        bot = GroqCallingClient()
    except EnvironmentError as exc:
        print(f"❌ Config error: {exc}")
        sys.exit(1)

    session_start  = datetime.now().isoformat()
    silence_count  = 0
    followup_index = 0

    # ── Opening greeting ──────────────────────────────────────────────────────
    # Inject into history so the model knows what was said, then speak it.
    bot.conversation_history.append(
        {"role": "assistant", "content": OPENING_LINE}
    )
    speak(OPENING_LINE)

    # ── Voice loop ────────────────────────────────────────────────────────────
    try:
        while True:
            user_text = listen(timeout=5, phrase_limit=15)

            # ── Handle silence / recognition failure ──────────────────────────
            if not user_text:
                silence_count += 1
                if silence_count >= MAX_SILENCE:
                    speak(
                        "I haven't heard you for a while. "
                        "Ending the session now. Goodbye!"
                    )
                    break

                # Use a follow-up prompt to nudge the user
                if followup_index < len(FOLLOW_UPS):
                    nudge = FOLLOW_UPS[followup_index]
                    followup_index += 1
                    bot.conversation_history.append(
                        {"role": "assistant", "content": nudge}
                    )
                    speak(nudge)
                else:
                    speak("Feel free to share anything on your mind.")
                continue

            # Reset silence counter on successful input
            silence_count = 0

            # ── Check for exit intent ─────────────────────────────────────────
            if user_said_exit(user_text):
                speak(
                    "It was wonderful hearing about your achievements. "
                    "Keep up the great work! Goodbye!"
                )
                # Record the farewell in history
                bot.conversation_history.append(
                    {"role": "user", "content": user_text}
                )
                bot.conversation_history.append(
                    {"role": "assistant", "content":
                     "It was wonderful hearing about your achievements. "
                     "Keep up the great work! Goodbye!"}
                )
                break

            # ── Get AI response ───────────────────────────────────────────────
            try:
                reply = bot.chat(user_text)
                speak(reply)
            except RuntimeError as exc:
                print(f"\n⚠️  Groq API error: {exc}")
                speak("I'm having trouble connecting right now. Please try again.")
                break

    except KeyboardInterrupt:
        print("\n\n⚠️  Session interrupted (Ctrl+C).")
        speak("Goodbye! Thanks for chatting.")

    # ── Save transcript ───────────────────────────────────────────────────────
    history = bot.get_history()
    if history:
        save_transcript(history, session_start)
    else:
        print("\n(No conversation recorded.)")


if __name__ == "__main__":
    main()
