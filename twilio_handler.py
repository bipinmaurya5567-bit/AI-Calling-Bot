"""
twilio_handler.py
-----------------
Stage 3 + 4 + 5 — Inbound/outbound handler with:
  • Per-caller DB persistence (callers, achievements, calls)
  • Intent detection + achievement extraction
  • Multi-language support (English / Hindi)
  • Personalized Groq AI (history-aware system prompt)

Endpoints
   POST /incoming-call       → trial-account key-press Gather → /start-interview
   POST /start-interview     → actual inbound greeting + speech Gather
   POST /outbound-call       → trial-account key-press Gather → /start-outbound
   POST /start-outbound      → actual outbound greeting + speech Gather
   GET  /make-call           → trigger outbound call via HTTP
   POST /handle-speech       → process speech, reply, loop
   POST /call-status         → log status, save transcript on end
"""

import os
from urllib.parse import quote, unquote

from fastapi import FastAPI, Form, Query, Request
from fastapi.responses import JSONResponse, Response
from twilio.twiml.voice_response import Gather, VoiceResponse
from dotenv import load_dotenv

from groq_client import GroqCallingClient
import outbound      as ob
import database      as db
import intent_detector as id_mod

load_dotenv()

app = FastAPI(title="AI Achievement Calling Bot — Stage 5")

# ── Session store ─────────────────────────────────────────────────────────────
# { call_sid: {bot, phone, name, lang, start_time} }
_sessions: dict[str, dict] = {}

# ── Twilio voice settings ─────────────────────────────────────────────────────
VOICE_EN       = "Polly.Joanna"
VOICE_HI       = "Polly.Aditi"        # AWS Polly Hindi voice via Twilio
LANG_EN        = "en-US"
LANG_HI        = "hi-IN"
SPEECH_TIMEOUT = "3"
GATHER_TIMEOUT = "10"

EXIT_PHRASES   = {"goodbye", "bye", "exit", "quit", "stop",
                  "end call", "hang up", "alvida", "band karo"}

FALLBACK_EN    = "I didn't catch that. Could you please repeat?"
FALLBACK_HI    = "मैं समझ नहीं पाया। क्या आप दोबारा बोल सकते हैं?"
GOODBYE_EN     = ("It was wonderful hearing about your journey. "
                  "Keep achieving great things! Goodbye!")
GOODBYE_HI     = ("आपकी यात्रा के बारे में सुनकर बहुत अच्छा लगा। "
                  "हमेशा आगे बढ़ते रहें! अलविदा!")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _voice(lang: str)    -> str: return VOICE_HI    if lang == "hi" else VOICE_EN
def _lang_code(lang: str)-> str: return LANG_HI     if lang == "hi" else LANG_EN
def _fallback(lang: str) -> str: return FALLBACK_HI  if lang == "hi" else FALLBACK_EN
def _goodbye(lang: str)  -> str: return GOODBYE_HI  if lang == "hi" else GOODBYE_EN


def _url_encode_inline(text: str) -> str:
    return quote(text, safe="")


def _gather_twiml(say_text: str, action_url: str, lang: str = "en") -> str:
    response = VoiceResponse()
    gather   = Gather(
        input="speech",
        action=action_url,
        method="POST",
        speech_timeout=SPEECH_TIMEOUT,
        timeout=int(GATHER_TIMEOUT),
        language=_lang_code(lang),
    )
    gather.say(say_text, voice=_voice(lang), language=_lang_code(lang))
    response.append(gather)
    response.redirect(action_url, method="POST")
    return str(response)


def _create_session(call_sid: str, phone: str, name: str) -> dict:
    import time
    session = {
        "bot":        GroqCallingClient(phone=phone),
        "phone":      phone,
        "name":       name,
        "lang":       "en",
        "start_time": time.time(),
    }
    _sessions[call_sid] = session
    return session


def _caller_wants_exit(text: str) -> bool:
    lower = text.lower().strip().rstrip(".")
    return any(p in lower for p in EXIT_PHRASES)


def _save_and_close(call_sid: str, session: dict) -> None:
    """Persist transcript + caller record; remove session from memory."""
    import time
    history  = session["bot"].get_history()
    duration = int(time.time() - session.get("start_time", time.time()))
    phone    = session.get("phone", "")
    name     = session.get("name", "Unknown")

    caller_id = db.save_caller(phone, name)
    db.save_call(caller_id, call_sid, history, duration)

    # Also write JSON transcript file (for backward compat)
    if history:
        ob.save_transcript(call_sid, phone, name, history)

    _sessions.pop(call_sid, None)


# ── Inbound ───────────────────────────────────────────────────────────────────

@app.post("/incoming-call")
async def incoming_call(request: Request):
    """
    Twilio trial accounts play a message and require the callee to
    press any key.  This endpoint returns a <Gather numDigits="1">
    so the key-press immediately redirects to /start-interview where
    the real bot conversation begins.
    """
    base_url = str(request.base_url).rstrip("/")
    response = VoiceResponse()
    gather   = Gather(
        num_digits=1,
        action=f"{base_url}/start-interview",
        method="POST",
    )
    gather.say(
        "Press any key to start the conversation.",
        voice=VOICE_EN, language=LANG_EN,
    )
    response.append(gather)
    # If no key pressed, redirect anyway after timeout
    response.redirect(f"{base_url}/start-interview", method="POST")
    return Response(content=str(response), media_type="application/xml")


@app.post("/start-interview")
async def start_interview(
    request: Request,
    CallSid: str = Form(...),
    From:    str = Form(default=""),
):
    """Actual bot greeting — runs after trial key-press."""
    phone   = From
    caller  = db.get_caller(phone)
    name    = caller["name"] if caller else "Caller"
    session = _create_session(CallSid, phone, name)

    opening = (
        "Hello! I am your achievement assistant. "
        "Tell me about your biggest achievement in life."
    )
    session["bot"].conversation_history.append(
        {"role": "assistant", "content": opening}
    )
    base_url = str(request.base_url).rstrip("/")
    return Response(
        content=_gather_twiml(opening, f"{base_url}/handle-speech"),
        media_type="application/xml",
    )


# ── Outbound answered ─────────────────────────────────────────────────────────

@app.post("/outbound-call")
async def outbound_call(
    request: Request,
    name: str = Query(default="Friend"),
):
    """
    Twilio trial accounts play a message and require the callee to
    press any key.  This endpoint returns a <Gather numDigits="1">
    so the key-press immediately redirects to /start-outbound.
    """
    display_name = unquote(name).strip() or "Friend"
    base_url     = str(request.base_url).rstrip("/")
    response     = VoiceResponse()
    gather       = Gather(
        num_digits=1,
        action=f"{base_url}/start-outbound?name={_url_encode_inline(display_name)}",
        method="POST",
    )
    gather.say(
        f"Hello {display_name}! Press any key to start.",
        voice=VOICE_EN, language=LANG_EN,
    )
    response.append(gather)
    response.redirect(
        f"{base_url}/start-outbound?name={_url_encode_inline(display_name)}",
        method="POST",
    )
    return Response(content=str(response), media_type="application/xml")


@app.post("/start-outbound")
async def start_outbound(
    request: Request,
    CallSid: str = Form(...),
    To:      str = Form(default=""),
    name:    str = Query(default="Friend"),
):
    """Actual bot greeting for outbound — runs after trial key-press."""
    display_name = unquote(name).strip() or "Friend"
    session      = _create_session(CallSid, phone=To, name=display_name)

    opening = (
        f"Hello {display_name}! I am your achievement assistant. "
        "I am calling to learn about your achievements. "
        "Can you share your biggest accomplishment with me?"
    )
    session["bot"].conversation_history.append(
        {"role": "assistant", "content": opening}
    )
    base_url = str(request.base_url).rstrip("/")
    return Response(
        content=_gather_twiml(opening, f"{base_url}/handle-speech"),
        media_type="application/xml",
    )


# ── Trigger outbound via HTTP ─────────────────────────────────────────────────

@app.get("/make-call")
async def trigger_call(
    request: Request,
    number: str = Query(...),
    name:   str = Query(default="Friend"),
):
    base_url = str(request.base_url).rstrip("/")
    try:
        result = ob.make_call(number, name, base_url)
        return JSONResponse({"status": "ok", "call": result})
    except Exception as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=500)


# ── Speech handler ────────────────────────────────────────────────────────────

@app.post("/handle-speech")
async def handle_speech(
    request: Request,
    CallSid:      str = Form(...),
    SpeechResult: str = Form(default=""),
    From:         str = Form(default=""),
    To:           str = Form(default=""),
):
    base_url   = str(request.base_url).rstrip("/")
    handle_url = f"{base_url}/handle-speech"
    user_text  = SpeechResult.strip()

    session = _sessions.get(CallSid)
    if not session:
        session = _create_session(CallSid, phone=From or To, name="Caller")

    lang = session.get("lang", "en")

    # ── Silence ───────────────────────────────────────────────────────────────
    if not user_text:
        return Response(
            content=_gather_twiml(_fallback(lang), handle_url, lang),
            media_type="application/xml",
        )

    # ── Detect language on first real input ───────────────────────────────────
    detected = id_mod.detect_language(user_text)
    if detected in {"en", "hi"}:
        session["lang"] = detected
        lang = detected

    # ── Intent detection ──────────────────────────────────────────────────────
    intent = id_mod.detect_intent(user_text)

    # ── Exit ──────────────────────────────────────────────────────────────────
    if intent == "ending_call" or _caller_wants_exit(user_text):
        _save_and_close(CallSid, session)
        resp = VoiceResponse()
        resp.say(_goodbye(lang), voice=_voice(lang), language=_lang_code(lang))
        resp.hangup()
        return Response(content=str(resp), media_type="application/xml")

    # ── Extract + save achievement if shared ──────────────────────────────────
    if intent == "sharing_achievement":
        summary = id_mod.extract_achievement(user_text)
        if summary:
            try:
                caller_id = db.save_caller(
                    session["phone"], session["name"]
                )
                db.save_achievement(caller_id, summary)
            except Exception:
                pass   # DB error must not break the call

    # ── Get AI reply ──────────────────────────────────────────────────────────
    ai_reply = id_mod.route_response(intent, lang,
                                     session["bot"], user_text)

    return Response(
        content=_gather_twiml(ai_reply, handle_url, lang),
        media_type="application/xml",
    )


# ── Status callback ───────────────────────────────────────────────────────────

@app.post("/call-status")
async def call_status(
    CallSid:    str = Form(...),
    CallStatus: str = Form(default=""),
    To:         str = Form(default=""),
    From:       str = Form(default=""),
):
    from datetime import datetime
    ob.log_call({
        "call_sid":  CallSid,
        "phone":     To or From,
        "status":    CallStatus,
        "timestamp": datetime.now().isoformat(),
    })
    if CallStatus in {"completed", "failed", "busy",
                      "no-answer", "canceled"}:
        session = _sessions.get(CallSid)
        if session:
            _save_and_close(CallSid, session)
    return Response(content="OK", media_type="text/plain")


# ── Analytics endpoint ────────────────────────────────────────────────────────

@app.get("/analytics")
async def analytics_report():
    import analytics as an
    return {
        "calls_today":          an.total_calls_today(),
        "calls_alltime":        an.total_calls_alltime(),
        "unique_callers":       an.total_callers(),
        "avg_duration_seconds": an.average_call_duration(),
        "top_keywords":         an.top_achievement_keywords(10),
    }


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/")
async def health():
    return {
        "status":       "running",
        "service":      "AI Achievement Calling Bot — Stage 5",
        "active_calls": len(_sessions),
    }
