"""
main.py
-------
Entry point for the AI Calling Bot (Stage 1 — Terminal Mode).

Features:
  - Terminal chat loop powered by Groq API
  - Saves full conversation transcript to calls/transcript.json
  - Opens with a fixed achievement-focused greeting
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from groq_client import GroqCallingClient

# ── Config ────────────────────────────────────────────────────────────────────
TRANSCRIPT_DIR  = Path("calls")
TRANSCRIPT_FILE = TRANSCRIPT_DIR / "transcript.json"
OPENING_LINE    = (
    "Hi! I am your achievement assistant. "
    "Can you tell me about your biggest achievement so far?"
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def ensure_dirs():
    """Create the calls/ directory if it doesn't exist."""
    TRANSCRIPT_DIR.mkdir(parents=True, exist_ok=True)


def save_transcript(history: list[dict], session_start: str):
    """
    Persist the conversation history to calls/transcript.json.
    Appends a new session entry; previous sessions are kept.
    """
    # Load existing data if file already exists
    existing: list[dict] = []
    if TRANSCRIPT_FILE.exists():
        try:
            with open(TRANSCRIPT_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = []

    # Build session record
    session = {
        "session_start": session_start,
        "session_end": datetime.now().isoformat(),
        "turns": history,
    }
    existing.append(session)

    with open(TRANSCRIPT_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    print(f"\n📄 Transcript saved → {TRANSCRIPT_FILE.resolve()}")


def print_banner():
    """Print a simple startup banner."""
    print("=" * 60)
    print("  🤖  AI Achievement Calling Bot  |  Stage 1 — Terminal")
    print("=" * 60)
    print("  Type your reply and press Enter.")
    print("  Type 'quit' or 'exit' to end the call.\n")


def bot_says(text: str):
    """Pretty-print the bot's turn."""
    print(f"\n🤖 Bot : {text}\n")


def user_prompt() -> str:
    """Read a non-empty line from the user."""
    while True:
        line = input("👤 You : ").strip()
        if line:
            return line


# ── Main Loop ─────────────────────────────────────────────────────────────────

def main():
    ensure_dirs()
    print_banner()

    # Initialise Groq client
    try:
        bot = GroqCallingClient()
    except EnvironmentError as exc:
        print(f"❌ Configuration error: {exc}")
        sys.exit(1)

    session_start = datetime.now().isoformat()

    # ── Opening greeting (injected without going to the API) ──────────────────
    # We add it directly to the bot's history so the model knows what was said.
    bot.conversation_history.append(
        {"role": "assistant", "content": OPENING_LINE}
    )
    bot_says(OPENING_LINE)

    # ── Chat loop ─────────────────────────────────────────────────────────────
    try:
        while True:
            user_input = user_prompt()

            if user_input.lower() in {"quit", "exit", "bye", "q"}:
                print("\n✅ Call ended. Thank you for sharing your achievements!")
                break

            try:
                reply = bot.chat(user_input)
                bot_says(reply)
            except RuntimeError as exc:
                print(f"\n⚠️  Error reaching Groq API: {exc}")
                print("    Please check your internet connection and API key.")
                break

    except KeyboardInterrupt:
        print("\n\n⚠️  Session interrupted by user (Ctrl+C).")

    # ── Save transcript ───────────────────────────────────────────────────────
    history = bot.get_history()
    if history:
        save_transcript(history, session_start)
    else:
        print("\n(No conversation recorded.)")


if __name__ == "__main__":
    main()
