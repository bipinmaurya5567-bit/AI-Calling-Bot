"""
groq_client.py
--------------
Groq API client for the AI Calling Bot.
Stage 5: Personalized system prompt with caller history from DB.

Provides:
  GroqCallingClient          — main AI conversation class
  load_caller_context(phone) — build history-aware system prompt
"""

import os
import time
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# ── Constants ─────────────────────────────────────────────────────────────────
MODEL_NAME   = "llama-3.3-70b-versatile"
MAX_RETRIES  = 3
RETRY_DELAY  = 2
MAX_TOKENS   = 150
TEMPERATURE  = 0.7

# ── Base system prompt ────────────────────────────────────────────────────────
BASE_SYSTEM_PROMPT = (
    "You are a friendly AI achievement coach making a phone call. "
    "Ask about achievements, proud moments, challenges, and goals. "
    "If this is a returning caller, reference their past achievements "
    "to make the conversation personal. "
    "Ask one question at a time. Keep each response under 2 sentences."
)


# ── Context builder ───────────────────────────────────────────────────────────

def load_caller_context(phone: str) -> str:
    """
    Build a personalised system prompt for *phone*.
    If the caller has prior history in the DB, injects it as context.
    Returns the full system prompt string.
    """
    try:
        import database as db_module
        caller = db_module.get_caller(phone)
        if not caller:
            return BASE_SYSTEM_PROMPT

        past_achievements = db_module.get_achievements(caller["id"])
        total_calls       = caller.get("total_calls", 0)
        name              = caller.get("name", "the caller")

        if not past_achievements:
            context = (
                f"The caller's name is {name}. "
                f"This is their call #{total_calls} with you. "
                "They haven't shared achievements yet — encourage them warmly."
            )
        else:
            ach_list = "\n".join(f"  • {a}" for a in past_achievements[:5])
            context = (
                f"The caller's name is {name}. "
                f"This is their call #{total_calls} with you. "
                f"Their previously recorded achievements:\n{ach_list}\n"
                "Reference these warmly to make the conversation personal "
                "and ask about their latest progress or new goals."
            )

        return f"{BASE_SYSTEM_PROMPT}\n\nCALLER CONTEXT:\n{context}"

    except Exception:
        # Gracefully fall back to base prompt if DB is unavailable
        return BASE_SYSTEM_PROMPT


# ── Main client class ─────────────────────────────────────────────────────────

class GroqCallingClient:
    """
    Wraps the Groq SDK with:
    - Persistent conversation history
    - Personalised system prompt (loaded from DB when phone is given)
    - Automatic retry on transient errors
    - Short, phone-friendly responses
    """

    def __init__(self, phone: str = ""):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY not found. Please set it in the .env file."
            )
        self.client = Groq(api_key=api_key)
        self.phone  = phone

        system_prompt = (
            load_caller_context(phone) if phone else BASE_SYSTEM_PROMPT
        )
        self.conversation_history: list[dict] = [
            {"role": "system", "content": system_prompt}
        ]

    # ── Public API ────────────────────────────────────────────────────────────

    def chat(self, user_message: str) -> str:
        """
        Send a user message, receive an AI reply.
        Maintains full conversation history.
        """
        self.conversation_history.append(
            {"role": "user", "content": user_message}
        )
        reply = self._call_with_retry()
        self.conversation_history.append(
            {"role": "assistant", "content": reply}
        )
        return reply

    def get_history(self) -> list[dict]:
        """Return conversation turns (excludes system prompt)."""
        return [m for m in self.conversation_history if m["role"] != "system"]

    def reset(self, phone: str = "") -> None:
        """Clear history and optionally reload context for a new phone."""
        target = phone or self.phone
        system_prompt = (
            load_caller_context(target) if target else BASE_SYSTEM_PROMPT
        )
        self.conversation_history = [
            {"role": "system", "content": system_prompt}
        ]

    # ── Retry logic ───────────────────────────────────────────────────────────

    def _call_with_retry(self) -> str:
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self.client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=self.conversation_history,
                    max_tokens=MAX_TOKENS,
                    temperature=TEMPERATURE,
                )
                return response.choices[0].message.content.strip()
            except Exception as exc:
                last_error = exc
                wait = RETRY_DELAY * attempt
                print(
                    f"[GroqClient] Attempt {attempt}/{MAX_RETRIES} failed: "
                    f"{exc}. Retrying in {wait}s …"
                )
                time.sleep(wait)
        raise RuntimeError(
            f"Groq API unavailable after {MAX_RETRIES} attempts. "
            f"Last error: {last_error}"
        )
