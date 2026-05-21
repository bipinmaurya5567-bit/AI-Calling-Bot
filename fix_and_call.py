# -*- coding: utf-8 -*-
"""
fix_and_call.py
---------------
All-in-one diagnostic + fix + test script.

Usage:
    python fix_and_call.py "+918983268909" "Bipin"
    python fix_and_call.py                          # prompts for number
"""

import os
import sys
import time
import socket
import requests
from pathlib import Path

# Always run from calling-bot/ root
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from twilio.rest import Client
from pyngrok import ngrok, conf

# ── Config ────────────────────────────────────────────────────────────────────
NGROK_TOKEN = "3DyaN3EavGx1RXmyNebDnBNE5eW_7MXHSkacjiGAReVNCUgDq"
PORT        = 8000

ACCOUNT_SID  = os.getenv("TWILIO_ACCOUNT_SID", "")
AUTH_TOKEN   = os.getenv("TWILIO_AUTH_TOKEN", "")
FROM_NUMBER  = os.getenv("TWILIO_PHONE_NUMBER", "")

DIVIDER = "=" * 60


def print_header(title):
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)


# ── STEP 1: Diagnostics ──────────────────────────────────────────────────────

def diagnose():
    print_header("STEP 1: DIAGNOSTICS")
    issues = []

    # 1a. Check Twilio credentials
    if not all([ACCOUNT_SID, AUTH_TOKEN, FROM_NUMBER]):
        print("  [FAIL] Twilio credentials missing in .env")
        issues.append("credentials")
    else:
        print(f"  [OK]   Twilio SID    : {ACCOUNT_SID[:8]}...")
        print(f"  [OK]   Phone Number  : {FROM_NUMBER}")

    # 1b. Check if uvicorn/FastAPI is running on PORT
    try:
        sock = socket.create_connection(("127.0.0.1", PORT), timeout=2)
        sock.close()
        print(f"  [OK]   Local server   : Running on port {PORT}")
    except (ConnectionRefusedError, socket.timeout, OSError):
        print(f"  [FAIL] Local server   : Nothing listening on port {PORT}")
        issues.append("server")

    # 1c. Check local health endpoint
    try:
        r = requests.get(f"http://127.0.0.1:{PORT}/", timeout=3)
        if r.status_code == 200:
            data = r.json()
            print(f"  [OK]   Health check   : {data.get('service', 'OK')}")
        else:
            print(f"  [WARN] Health check   : Status {r.status_code}")
    except Exception:
        print(f"  [WARN] Health check   : Could not reach localhost:{PORT}")

    # 1d. Check ngrok tunnel
    ngrok_url = get_ngrok_url()
    if ngrok_url:
        print(f"  [OK]   Ngrok tunnel   : {ngrok_url}")
    else:
        print(f"  [FAIL] Ngrok tunnel   : No active tunnel found")
        issues.append("ngrok")

    # 1e. Check current Twilio webhook setting
    try:
        client = Client(ACCOUNT_SID, AUTH_TOKEN)
        numbers = client.incoming_phone_numbers.list(phone_number=FROM_NUMBER)
        if numbers:
            current_url = numbers[0].voice_url or "(not set)"
            print(f"  [INFO] Current webhook: {current_url}")
            if "ngrok" not in current_url and "incoming-call" not in current_url:
                print(f"  [FAIL] Webhook is NOT pointing to your server!")
                issues.append("webhook")
        else:
            print(f"  [FAIL] No Twilio number found for {FROM_NUMBER}")
            issues.append("number")
    except Exception as e:
        print(f"  [FAIL] Twilio API error: {e}")
        issues.append("twilio_api")

    if issues:
        print(f"\n  Found {len(issues)} issue(s): {', '.join(issues)}")
    else:
        print(f"\n  All checks passed!")

    return ngrok_url, issues


# ── STEP 2: Update Twilio Webhook ────────────────────────────────────────────

def update_webhook(ngrok_url):
    print_header("STEP 2: UPDATE TWILIO WEBHOOK")

    webhook_url = f"{ngrok_url}/incoming-call"

    client = Client(ACCOUNT_SID, AUTH_TOKEN)
    numbers = client.incoming_phone_numbers.list(phone_number=FROM_NUMBER)

    if not numbers:
        print(f"  [FAIL] No number found for {FROM_NUMBER}")
        return None

    for number in numbers:
        updated = number.update(
            voice_url=webhook_url,
            voice_method="POST"
        )
        print(f"  [OK]   Updated: {number.phone_number}")
        print(f"         SID     : {updated.sid}")
        print(f"         URL     : {updated.voice_url}")
        print(f"         Method  : POST")

    return webhook_url


# ── STEP 3: Test /incoming-call endpoint ─────────────────────────────────────

def test_endpoint(ngrok_url):
    print_header("STEP 3: TEST /incoming-call ENDPOINT")

    test_url = f"{ngrok_url}/incoming-call"
    print(f"  Testing: POST {test_url}")

    try:
        # Send form data that mimics what Twilio sends
        r = requests.post(test_url, data={
            "CallSid": "TEST_DIAGNOSTIC_CALL",
            "From": "+910000000000",
        }, timeout=10)

        print(f"  Status : {r.status_code}")

        if r.status_code == 200:
            body = r.text[:500]
            if "<Response>" in body and "<Say>" in body:
                print(f"  [OK]   Valid TwiML response received!")
                # Extract the greeting text
                import re
                say_match = re.search(r"<Say[^>]*>(.*?)</Say>", body)
                if say_match:
                    print(f"  [OK]   Bot says: \"{say_match.group(1)}\"")
                return True
            else:
                print(f"  [WARN] Response is not TwiML:")
                print(f"         {body[:200]}")
                return False
        else:
            print(f"  [FAIL] HTTP {r.status_code}")
            print(f"         {r.text[:200]}")
            return False

    except requests.exceptions.ConnectionError:
        print(f"  [FAIL] Connection refused - is ngrok + uvicorn running?")
        return False
    except Exception as e:
        print(f"  [FAIL] Error: {e}")
        return False


# ── STEP 4: Make the call ────────────────────────────────────────────────────

def make_call(to_number, name, ngrok_url):
    print_header("STEP 4: MAKE THE CALL")

    webhook_url  = f"{ngrok_url}/incoming-call"
    status_cb    = f"{ngrok_url}/call-status"

    print(f"  To       : {to_number}")
    print(f"  Name     : {name}")
    print(f"  From     : {FROM_NUMBER}")
    print(f"  Webhook  : {webhook_url}")

    client = Client(ACCOUNT_SID, AUTH_TOKEN)
    call = client.calls.create(
        to=to_number,
        from_=FROM_NUMBER,
        url=webhook_url,
        status_callback=status_cb,
        status_callback_method="POST",
        status_callback_event=["initiated", "ringing", "answered", "completed"],
    )

    print(f"\n  [OK]   Call initiated!")
    print(f"         Call SID : {call.sid}")
    print(f"         Status   : {call.status}")
    print(f"\n  Pick up your phone! The bot should greet you.")
    print(f"  Watch your uvicorn terminal for webhook activity.")


# ── Ngrok helper ─────────────────────────────────────────────────────────────

def get_ngrok_url():
    """Re-use running ngrok tunnel or start a new one."""
    conf.get_default().auth_token = NGROK_TOKEN
    try:
        tunnels = ngrok.get_tunnels()
        if tunnels:
            url = tunnels[0].public_url
            if url.startswith("http://"):
                url = url.replace("http://", "https://", 1)
            return url
    except Exception:
        pass

    # Fallback: open a fresh tunnel
    try:
        tunnel = ngrok.connect(PORT, "http")
        url = tunnel.public_url
        return url.replace("http://", "https://", 1) if url.startswith("http://") else url
    except Exception as e:
        print(f"  [FAIL] Could not start ngrok: {e}")
        return None


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("\n" + "=" * 60)
    print("   AI CALLING BOT — FIX & CALL")
    print("=" * 60)

    to_number = sys.argv[1] if len(sys.argv) > 1 else input("  Phone (E.164): ").strip()
    name      = sys.argv[2] if len(sys.argv) > 2 else "Friend"

    # STEP 1: Diagnose
    ngrok_url, issues = diagnose()

    if not ngrok_url:
        print("\n  [FATAL] No ngrok URL available. Start your server first:")
        print("          python run.py")
        sys.exit(1)

    if "server" in issues:
        print("\n  [FATAL] FastAPI server is not running on port 8000.")
        print("          Start it first: python run.py")
        sys.exit(1)

    # STEP 2: Update webhook
    webhook_url = update_webhook(ngrok_url)
    if not webhook_url:
        print("\n  [FATAL] Could not update webhook.")
        sys.exit(1)

    # STEP 3: Test endpoint
    endpoint_ok = test_endpoint(ngrok_url)
    if not endpoint_ok:
        print("\n  [WARN] Endpoint test failed, but attempting call anyway...")

    # STEP 4: Make the call
    make_call(to_number, name, ngrok_url)

    print(f"\n{DIVIDER}")
    print("  ALL DONE!")
    print(DIVIDER)


if __name__ == "__main__":
    main()
