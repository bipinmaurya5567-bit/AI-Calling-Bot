"""
outbound.py
-----------
Stage 4 — Outbound call engine.

Provides:
  make_call(phone_number, user_name, base_url)
    → Instructs Twilio to dial the number
    → Returns call SID and initial status

  get_call_status(call_sid)
    → Fetches live status from Twilio

  log_call(...)
    → Appends a record to calls/call_log.json
"""

import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

# ── Twilio client ─────────────────────────────────────────────────────────────
def _get_client() -> Client:
    sid   = os.getenv("TWILIO_ACCOUNT_SID", "")
    token = os.getenv("TWILIO_AUTH_TOKEN", "")
    if not sid or not token or sid.startswith("your_"):
        raise EnvironmentError(
            "TWILIO_ACCOUNT_SID / TWILIO_AUTH_TOKEN not set in .env"
        )
    return Client(sid, token)


# ── Paths ─────────────────────────────────────────────────────────────────────
CALLS_DIR    = Path("calls")
LOG_FILE     = CALLS_DIR / "call_log.json"
TRANSCRIPTS  = CALLS_DIR / "transcripts"

CALL_STATUSES = ["initiated", "queued", "ringing",
                 "in-progress", "completed",
                 "busy", "failed", "no-answer", "canceled"]


# ── Public API ────────────────────────────────────────────────────────────────

def make_call(phone_number: str, user_name: str, base_url: str) -> dict:
    """
    Trigger Twilio to call *phone_number*.
    When the callee picks up, Twilio hits /outbound-call?name=<user_name>.

    Returns a dict with call_sid, status, phone, name, timestamp.
    """
    _ensure_dirs()
    client        = _get_client()
    from_number   = os.getenv("TWILIO_PHONE_NUMBER", "")
    outbound_url  = (
        f"{base_url.rstrip('/')}/outbound-call"
        f"?name={_url_encode(user_name)}"
    )
    status_url    = f"{base_url.rstrip('/')}/call-status"

    call = client.calls.create(
        to=phone_number,
        from_=from_number,
        url=outbound_url,          # Twilio fetches TwiML here when answered
        status_callback=status_url,
        status_callback_method="POST",
        status_callback_event=["initiated", "ringing",
                               "answered", "completed"],
    )

    record = {
        "call_sid":   call.sid,
        "phone":      phone_number,
        "name":       user_name,
        "status":     call.status,
        "timestamp":  datetime.now().isoformat(),
        "base_url":   base_url,
    }
    log_call(record)
    print(f"📞 Call initiated → {phone_number} ({user_name}) | SID: {call.sid}")
    return record


def get_call_status(call_sid: str) -> str:
    """Fetch live call status string from Twilio."""
    try:
        client = _get_client()
        call   = client.calls(call_sid).fetch()
        return call.status
    except Exception as exc:
        return f"error: {exc}"


def log_call(record: dict) -> None:
    """
    Append *record* to calls/call_log.json.
    Creates the file if it does not exist.
    """
    _ensure_dirs()
    existing: list[dict] = []
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = []

    existing.append(record)
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)


def save_transcript(call_sid: str, phone: str,
                    name: str, history: list[dict]) -> None:
    """
    Save per-call achievement transcript to
    calls/transcripts/<call_sid>.json
    """
    _ensure_dirs()
    path = TRANSCRIPTS / f"{call_sid}.json"
    payload = {
        "call_sid":  call_sid,
        "phone":     phone,
        "name":      name,
        "timestamp": datetime.now().isoformat(),
        "turns":     history,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    print(f"📄 Transcript → {path.resolve()}")


# ── Internal ──────────────────────────────────────────────────────────────────

def _ensure_dirs() -> None:
    CALLS_DIR.mkdir(parents=True, exist_ok=True)
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)


def _url_encode(text: str) -> str:
    from urllib.parse import quote
    return quote(text, safe="")
