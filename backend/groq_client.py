"""
backend/groq_client.py
----------------------
AI client with structured 10-question achievement interview.
Tracks question count, builds context-aware follow-ups,
and signals when the interview is complete.
"""

import os
import time
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

MODEL_NAME  = "llama-3.3-70b-versatile"
MAX_RETRIES = 3
RETRY_DELAY = 2
MAX_TOKENS  = 120   # keep responses short and phone-friendly
TEMPERATURE = 0.7
MAX_QUESTIONS = 10

# ── Fixed question seeds (used as guidance, not read verbatim) ────────────────
QUESTION_SEEDS = [
    "What is your biggest achievement in life so far?",
    "How long did it take you to achieve that?",
    "What was the biggest challenge you faced along the way?",
    "Who inspired or supported you the most during this journey?",
    "What skill did you develop because of this achievement?",
    "How did this achievement change your life?",
    "What are you most proud of about yourself?",
    "What is one failure that taught you something valuable?",
    "What achievement are you currently working towards?",
    "What advice would you give to someone who wants to achieve what you did?",
]

# ── System prompt ─────────────────────────────────────────────────────────────
BASE_SYSTEM_PROMPT = """You are a warm, encouraging AI achievement coach on a phone call.
Your mission: conduct a structured 10-question interview about the caller's achievements.

RULES:
- Ask EXACTLY ONE question per turn — never combine two questions
- Keep every response under 2 sentences
- Base each follow-up question naturally on what the caller just said
- Be warm, celebratory, and curious
- Never repeat a question already asked
- Do NOT add numbering like "Question 3:" to your response
- Do NOT say "That's great!" every time — vary your encouragement

You will receive the current question number and the seed question as context.
Rephrase the seed question naturally based on the conversation so far."""


def load_caller_context(phone: str) -> str:
    """Optionally enrich system prompt with past caller data from DB."""
    try:
        from . import database as db
        caller = db.get_caller(phone)
        if not caller:
            return BASE_SYSTEM_PROMPT
        past = db.get_achievements(caller["id"])
        name = caller.get("name", "the caller")
        calls = caller.get("total_calls", 0)
        if past:
            ach_list = "\n".join(f"  • {a}" for a in past[:3])
            extra = (f"\nCALLER CONTEXT: Name={name}, Call #{calls}.\n"
                     f"Past achievements:\n{ach_list}\n"
                     "Reference these warmly if relevant.")
            return BASE_SYSTEM_PROMPT + extra
    except Exception:
        pass
    return BASE_SYSTEM_PROMPT


class GroqCallingClient:
    """
    Manages a 10-question achievement interview conversation.

    Key attributes
      question_count  — how many questions have been asked (0–10)
      interview_done  — True after Q10 answer is received
    """

    def __init__(self, phone: str = ""):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError("GROQ_API_KEY not set in .env")
        self.client = Groq(api_key=api_key)
        self.phone  = phone

        system = load_caller_context(phone) if phone else BASE_SYSTEM_PROMPT
        self.conversation_history: list[dict] = [
            {"role": "system", "content": system}
        ]
        self.question_count  = 0    # questions asked so far
        self.interview_done  = False # True after Q10 answered

    # ── Public API ────────────────────────────────────────────────────────────

    def get_next_question(self) -> str:
        """
        Ask the next question in the interview sequence.
        Increments question_count. Returns the AI-generated question string.
        Should be called BEFORE the caller speaks (to pose the question).
        """
        if self.question_count >= MAX_QUESTIONS:
            self.interview_done = True
            return ""

        self.question_count += 1
        seed = QUESTION_SEEDS[self.question_count - 1]

        # Inject a hidden instruction so the model knows which question to ask
        instruction = (
            f"[INSTRUCTION: This is question {self.question_count} of {MAX_QUESTIONS}. "
            f"Ask this question naturally, adapted to the conversation: '{seed}'. "
            f"One sentence max. Do NOT number the question.]"
        )
        self.conversation_history.append(
            {"role": "user", "content": instruction}
        )
        question_text = self._call_with_retry()
        self.conversation_history.append(
            {"role": "assistant", "content": question_text}
        )
        return question_text

    def process_answer(self, caller_answer: str) -> str:
        """
        Record the caller's answer. If all 10 questions are answered,
        marks interview_done = True and returns empty string
        (caller of this method should then play the closing message).
        Otherwise returns empty string (next question comes from get_next_question).
        """
        self.conversation_history.append(
            {"role": "user", "content": caller_answer}
        )
        if self.question_count >= MAX_QUESTIONS:
            self.interview_done = True
        return ""

    def get_history(self) -> list[dict]:
        """Return full conversation excluding system prompt and instructions."""
        return [
            m for m in self.conversation_history
            if m["role"] != "system"
            and not m["content"].startswith("[INSTRUCTION:")
        ]

    def reset(self, phone: str = "") -> None:
        target = phone or self.phone
        system = load_caller_context(target) if target else BASE_SYSTEM_PROMPT
        self.conversation_history = [{"role": "system", "content": system}]
        self.question_count = 0
        self.interview_done = False

    # ── Retry logic ───────────────────────────────────────────────────────────

    def _call_with_retry(self) -> str:
        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                resp = self.client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=self.conversation_history,
                    max_tokens=MAX_TOKENS,
                    temperature=TEMPERATURE,
                )
                return resp.choices[0].message.content.strip()
            except Exception as exc:
                last_error = exc
                time.sleep(RETRY_DELAY * attempt)
        raise RuntimeError(
            f"Groq unavailable after {MAX_RETRIES} attempts: {last_error}"
        )
