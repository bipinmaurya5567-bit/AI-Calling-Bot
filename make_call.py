"""
make_call.py — Trigger a single outbound call from terminal.

Usage:
    python make_call.py "+918983268909" "Bipin"
    python make_call.py "+918983268909"          # name defaults to "Friend"
"""

import os
import sys
import time
from pathlib import Path

# Always run from calling-bot/ root
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from pyngrok import ngrok, conf
from twilio.rest import Client

NGROK_TOKEN = "3DyaN3EavGx1RXmyNebDnBNE5eW_7MXHSkacjiGAReVNCUgDq"
PORT        = 8000


def get_ngrok_url() -> str:
    """Re-use the already-running ngrok tunnel (started by run.py)."""
    conf.get_default().auth_token = NGROK_TOKEN
    tunnels = ngrok.get_tunnels()
    if tunnels:
        url = tunnels[0].public_url
        if url.startswith("http://"):
            url = url.replace("http://", "https://", 1)
        return url
    # Fallback: open a fresh tunnel
    tunnel = ngrok.connect(PORT, "http")
    url = tunnel.public_url
    return url.replace("http://", "https://", 1) if url.startswith("http://") else url


def main():
    to_number = sys.argv[1] if len(sys.argv) > 1 else input("Phone (E.164): ").strip()
    name      = sys.argv[2] if len(sys.argv) > 2 else "Friend"

    account_sid = os.getenv("TWILIO_ACCOUNT_SID", "")
    auth_token  = os.getenv("TWILIO_AUTH_TOKEN", "")
    from_number = os.getenv("TWILIO_PHONE_NUMBER", "")

    if not all([account_sid, auth_token, from_number]):
        print("❌ Twilio credentials missing in .env")
        sys.exit(1)

    print(f"\n📡 Getting ngrok URL…")
    public_url = get_ngrok_url()

    from urllib.parse import quote
    encoded_name = quote(name, safe="")
    webhook    = f"{public_url}/outbound-call?name={encoded_name}"
    status_cb  = f"{public_url}/call-status"

    print(f"   Webhook : {webhook}")
    print(f"\n📞 Calling {to_number} as '{name}'…")
    print(f"   ℹ️  Trial account: callee must press any key, then bot starts automatically.")

    client = Client(account_sid, auth_token)
    call   = client.calls.create(
        to=to_number,
        from_=from_number,
        url=webhook,
        status_callback=status_cb,
        status_callback_method="POST",
        status_callback_event=["initiated", "ringing", "answered", "completed"],
    )
    print(f"✅ Call initiated! SID: {call.sid}")
    print(f"   Status  : {call.status}")
    print(f"\n   Watch your uvicorn terminal for webhook activity.")


if __name__ == "__main__":
    main()
