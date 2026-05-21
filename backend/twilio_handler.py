"""
backend/twilio_handler.py — BULLETPROOF VERSION
-------------------------------------------------
Fixes applied:
  1. /incoming-call accepts BOTH GET and POST (Twilio uses POST, browsers use GET)
  2. Simplest possible TwiML — no DB calls that could fail at startup
  3. All redirects use relative paths (/start-interview) so ngrok URL doesn't matter
  4. voice="alice" works on ALL Twilio accounts
  5. Every endpoint wrapped in try/except → always returns valid TwiML
"""

import time
from urllib.parse import unquote

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import Response
from twilio.twiml.voice_response import Gather, VoiceResponse
from dotenv import load_dotenv

from .groq_client import GroqCallingClient, QUESTION_SEEDS, MAX_QUESTIONS
from .            import database as db
from .            import outbound as ob

load_dotenv()

router = APIRouter()

# ── Session store ─────────────────────────────────────────────────────────────
_sessions: dict[str, dict] = {}

# ── Voice — "alice" works on ALL Twilio accounts free & paid ─────────────────
VOICE    = "alice"
LANG     = "en-US"

# ── Exact scripts ─────────────────────────────────────────────────────────────
OPENING = (
    "Hello! I am Calling Bot AI. "
    "I am here to learn about your amazing achievements. "
    "Lets begin!"
)
CLOSING = (
    "Thank you so much for sharing your amazing journey with me. "
    "You are truly inspiring! "
    "Keep achieving great things. Goodbye!"
)
FALLBACK = "I didn't quite catch that. Could you please repeat?"
ERROR    = "Sorry, something went wrong. Please call again."


# ── TwiML helpers ─────────────────────────────────────────────────────────────

def _say_redirect(text: str, path: str) -> str:
    """Speak text then redirect to relative path."""
    r = VoiceResponse()
    r.say(text, voice=VOICE, language=LANG)
    r.redirect(path, method="POST")
    return str(r)


def _gather(text: str, action_path: str) -> str:
    """Speak text inside a Gather that POSTs to action_path."""
    r = VoiceResponse()
    g = Gather(
        input="speech",
        action=action_path,
        method="POST",
        speech_timeout="auto",
        timeout=5,
        language=LANG,
    )
    g.say(text, voice=VOICE, language=LANG)
    r.append(g)
    # If no speech → loop back
    r.redirect(action_path, method="POST")
    return str(r)


def _hangup(text: str) -> str:
    r = VoiceResponse()
    r.say(text, voice=VOICE, language=LANG)
    r.hangup()
    return str(r)


def _error() -> str:
    r = VoiceResponse()
    r.say(ERROR, voice=VOICE, language=LANG)
    r.hangup()
    return str(r)


def _xml(twiml: str) -> Response:
    return Response(content=twiml, media_type="application/xml")


# ── Session helpers ───────────────────────────────────────────────────────────

def _new_session(sid: str, phone: str, name: str) -> dict:
    s = {"bot": GroqCallingClient(phone=phone),
         "phone": phone, "name": name, "start": time.time()}
    _sessions[sid] = s
    return s


def _close(sid: str, session: dict) -> None:
    history  = session["bot"].get_history()
    duration = int(time.time() - session.get("start", time.time()))
    try:
        cid = db.save_caller(session.get("phone",""), session.get("name","Unknown"))
        db.save_call(cid, sid, history, duration)
        if history:
            ob.save_transcript(sid, session.get("phone",""),
                               session.get("name","Unknown"), history)
    except Exception:
        pass
    _sessions.pop(sid, None)


def get_active_calls() -> int:
    return len(_sessions)


# ── STEP 1: Inbound entry — GET + POST (handles both Twilio POST and browser GET)
@router.api_route("/incoming-call", methods=["GET", "POST"])
async def incoming_call(
    request: Request,
    CallSid: str = Form(default=""),
    From:    str = Form(default=""),
):
    """
    Entry point. Twilio calls this when callee picks up.
    Returns: speak opening → redirect to /start-interview
    """
    try:
        # For GET requests (browser test), CallSid won't be in form
        sid  = CallSid or request.query_params.get("CallSid", "test-sid")
        phone = From or request.query_params.get("From", "")

        if sid and sid != "test-sid":
            try:
                caller = db.get_caller(phone)
                name   = caller["name"] if caller else "Caller"
            except Exception:
                name = "Caller"
            s = _new_session(sid, phone, name)
            s["bot"].conversation_history.append(
                {"role": "assistant", "content": OPENING}
            )

        twiml = _say_redirect(OPENING, f"/start-interview?sid={sid}")
    except Exception as exc:
        print(f"[incoming-call] ERROR: {exc}")
        twiml = _error()

    return _xml(twiml)


# ── STEP 2: Outbound answered ─────────────────────────────────────────────────
@router.api_route("/outbound-call", methods=["GET", "POST"])
async def outbound_answered(
    request: Request,
    CallSid: str = Form(default=""),
    To:      str = Form(default=""),
    name:    str = Query(default="Friend"),
):
    try:
        sid     = CallSid or request.query_params.get("CallSid", "test-sid")
        display = unquote(name).strip() or "Friend"
        s       = _new_session(sid, To, display)
        s["bot"].conversation_history.append(
            {"role": "assistant", "content": OPENING}
        )
        twiml = _say_redirect(OPENING, f"/start-interview?sid={sid}")
    except Exception as exc:
        print(f"[outbound-call] ERROR: {exc}")
        twiml = _error()

    return _xml(twiml)


# ── STEP 3: Ask Q1 ────────────────────────────────────────────────────────────
@router.api_route("/start-interview", methods=["GET", "POST"])
async def start_interview(
    request: Request,
    sid:     str = Query(default=""),
    CallSid: str = Form(default=""),
):
    call_sid = sid or CallSid
    try:
        session = _sessions.get(call_sid)
        if not session:
            # Recover: create a minimal session
            session = _new_session(call_sid, "", "Caller")

        q1    = session["bot"].get_next_question()
        twiml = _gather(q1, f"/handle-answer?sid={call_sid}")
    except Exception as exc:
        print(f"[start-interview] ERROR: {exc}")
        twiml = _error()

    return _xml(twiml)


# ── STEP 4: Q2-Q10 loop ───────────────────────────────────────────────────────
@router.api_route("/handle-answer", methods=["GET", "POST"])
async def handle_answer(
    request: Request,
    sid:          str = Query(default=""),
    CallSid:      str = Form(default=""),
    SpeechResult: str = Form(default=""),
    From:         str = Form(default=""),
    To:           str = Form(default=""),
):
    call_sid = sid or CallSid
    try:
        answer  = SpeechResult.strip()
        session = _sessions.get(call_sid) or _new_session(call_sid, From or To, "Caller")
        bot     = session["bot"]

        # Silence → re-ask current question
        if not answer:
            idx   = max(bot.question_count - 1, 0)
            retry = QUESTION_SEEDS[idx] if QUESTION_SEEDS else FALLBACK
            return _xml(_gather(f"{FALLBACK} {retry}", f"/handle-answer?sid={call_sid}"))

        # Record answer
        bot.process_answer(answer)

        if bot.interview_done:
            _close(call_sid, session)
            return _xml(_hangup(CLOSING))

        next_q = bot.get_next_question()

        if bot.interview_done:
            _close(call_sid, session)
            return _xml(_hangup(CLOSING))

        twiml = _gather(next_q, f"/handle-answer?sid={call_sid}")
    except Exception as exc:
        print(f"[handle-answer] ERROR: {exc}")
        twiml = _error()

    return _xml(twiml)


# ── STEP 5: Status callback ───────────────────────────────────────────────────
@router.api_route("/call-status", methods=["GET", "POST"])
async def call_status(
    CallSid:    str = Form(default=""),
    CallStatus: str = Form(default=""),
    To:         str = Form(default=""),
    From:       str = Form(default=""),
):
    from datetime import datetime
    try:
        ob.log_call({"call_sid": CallSid, "phone": To or From,
                     "status": CallStatus, "timestamp": datetime.now().isoformat()})
        if CallStatus in {"completed","failed","busy","no-answer","canceled"}:
            s = _sessions.get(CallSid)
            if s:
                _close(CallSid, s)
    except Exception:
        pass
    return Response("OK", media_type="text/plain")


# ── Debug: open in browser to verify server returns XML ──────────────────────
@router.get("/test-twiml")
async def test_twiml():
    r = VoiceResponse()
    r.say("TwiML is working correctly. Your bot is ready.", voice=VOICE)
    r.hangup()
    return _xml(str(r))
