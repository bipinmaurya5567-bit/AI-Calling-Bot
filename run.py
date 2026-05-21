"""
run.py — One-command launcher for AI Calling Bot
Run from ANY directory:  python run.py

What it does:
  1. Changes working directory to this file's location (calling-bot/)
  2. Loads .env
  3. Starts ngrok tunnel
  4. Prints the public webhook URL
  5. Starts uvicorn server (blocking)
"""

import os
import sys
import time
import threading
from pathlib import Path

# ── Step 1: Lock working directory to calling-bot/ (where this file lives) ────
ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))   # so `import backend` always works

# ── Step 2: Load .env ─────────────────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

# ── Config ────────────────────────────────────────────────────────────────────
PORT         = 8000
NGROK_TOKEN  = "3DyaN3EavGx1RXmyNebDnBNE5eW_7MXHSkacjiGAReVNCUgDq"
APP_MODULE   = "backend.main:app"


# ── Step 3: Start ngrok ───────────────────────────────────────────────────────
def start_ngrok(port: int) -> str:
    try:
        from pyngrok import ngrok, conf
        conf.get_default().auth_token = NGROK_TOKEN
        # Kill any existing tunnels so we don't hit the 1-tunnel free limit
        ngrok.kill()
        time.sleep(1)
        tunnel = ngrok.connect(port, "http")
        url = tunnel.public_url
        if url.startswith("http://"):
            url = url.replace("http://", "https://", 1)
        return url
    except Exception as exc:
        print(f"⚠️  ngrok error: {exc}")
        print("   Bot will still run locally on http://localhost:{PORT}")
        return f"http://localhost:{PORT}"


# ── Step 4: Print setup instructions ─────────────────────────────────────────
def print_banner(public_url: str):
    print("\n" + "═" * 62)
    print("  🤖  AI Achievement Calling Bot — LIVE")
    print("═" * 62)
    print(f"\n  📡  Public URL  :  {public_url}")
    print(f"\n  📋  TWILIO WEBHOOK (paste in Twilio dashboard):")
    print(f"      {public_url}/incoming-call")
    print(f"\n  🧪  Test TwiML  :  {public_url}/test-twiml")
    print(f"  📊  Dashboard   :  http://localhost:{PORT}")
    print(f"\n  ⚡  To make a call right now, run in another terminal:")
    print(f'      python make_call.py "+91XXXXXXXXXX" "YourName"')
    print("\n" + "═" * 62)
    print("  Server starting… Press Ctrl+C to stop.\n")


# ── Step 5: Start uvicorn ─────────────────────────────────────────────────────
def run_server():
    import uvicorn
    uvicorn.run(
        APP_MODULE,
        host="0.0.0.0",
        port=PORT,
        reload=True,
        reload_dirs=[str(ROOT / "backend")],
        log_level="info",
    )


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🔧 Starting AI Calling Bot…")
    print(f"   Root directory : {ROOT}")
    print(f"   App module     : {APP_MODULE}")

    # Validate GROQ key
    if not os.getenv("GROQ_API_KEY"):
        print("❌ GROQ_API_KEY not found in .env — please set it.")
        sys.exit(1)

    print("\n📡 Launching ngrok tunnel…")
    public_url = start_ngrok(PORT)

    print_banner(public_url)
    run_server()
