"""
outbound.py — Outbound call engine (backend package).
"""

import json
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

CALLS_DIR   = Path("calls")
LOG_FILE    = CALLS_DIR / "call_log.json"
TRANSCRIPTS = CALLS_DIR / "transcripts"


def _get_client() -> Client:
    sid   = os.getenv("TWILIO_ACCOUNT_SID", "")
    token = os.getenv("TWILIO_AUTH_TOKEN", "")
    if not sid or sid.startswith("your_"):
        raise EnvironmentError("Twilio credentials not configured in .env")
    return Client(sid, token)


def make_call(phone_number: str, user_name: str, base_url: str) -> dict:
    _ensure_dirs()
    client = _get_client()
    from_number  = os.getenv("TWILIO_PHONE_NUMBER", "")
    outbound_url = f"{base_url.rstrip('/')}/outbound-call?name={quote(user_name)}"
    status_url   = f"{base_url.rstrip('/')}/call-status"

    call = client.calls.create(
        to=phone_number, from_=from_number,
        url=outbound_url, status_callback=status_url,
        status_callback_method="POST",
        status_callback_event=["initiated","ringing","answered","completed"],
    )
    record = {
        "call_sid":  call.sid,
        "phone":     phone_number,
        "name":      user_name,
        "status":    call.status,
        "timestamp": datetime.now().isoformat(),
    }
    log_call(record)
    return record


def get_call_status(call_sid: str) -> str:
    try:
        return _get_client().calls(call_sid).fetch().status
    except Exception as exc:
        return f"error: {exc}"


def log_call(record: dict) -> None:
    _ensure_dirs()
    existing: list[dict] = []
    if LOG_FILE.exists():
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            pass
    existing.append(record)
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)


def save_transcript(call_sid: str, phone: str,
                    name: str, history: list[dict]) -> None:
    _ensure_dirs()
    path = TRANSCRIPTS / f"{call_sid}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump({
            "call_sid":  call_sid,
            "phone":     phone,
            "name":      name,
            "timestamp": datetime.now().isoformat(),
            "turns":     history,
        }, f, indent=2, ensure_ascii=False)


def _ensure_dirs() -> None:
    CALLS_DIR.mkdir(parents=True, exist_ok=True)
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
