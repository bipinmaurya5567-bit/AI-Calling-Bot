"""
main.py — Production FastAPI app (backend package).
Serves API endpoints + static frontend + Twilio webhooks.
"""

import logging
import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

from .auth            import require_api_key
from .               import analytics      as an
from .               import database       as db
from .               import outbound       as ob
from .twilio_handler  import router as twilio_router, get_active_calls

load_dotenv()

# ── Logging ───────────────────────────────────────────────────────────────────
Path("logs").mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("calling-bot")

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AI Achievement Calling Bot",
    description="Production-ready AI calling bot powered by Groq + Twilio",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Mount Twilio webhooks (no auth — Twilio posts here) ───────────────────────
app.include_router(twilio_router)

# ── Mount frontend static files ───────────────────────────────────────────────
FRONTEND = Path("frontend")
if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")

# ── Frontend dashboard ────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def dashboard():
    index = FRONTEND / "index.html"
    if index.exists():
        return FileResponse(str(index))
    return JSONResponse({"status": "running", "ui": "frontend/index.html not found"})

# ── Health ────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok", "active_calls": get_active_calls()}

# ── API: calls list ───────────────────────────────────────────────────────────
@app.get("/api/calls", dependencies=[Depends(require_api_key)])
async def api_calls():
    try:
        calls = db.get_all_calls()
        # Strip raw transcript blob from list view
        for c in calls:
            c.pop("transcript", None)
        return {"calls": calls, "total": len(calls)}
    except Exception as exc:
        logger.error(f"/api/calls error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

# ── API: transcript by call id ────────────────────────────────────────────────
@app.get("/api/calls/{call_id}/transcript",
         dependencies=[Depends(require_api_key)])
async def api_transcript(call_id: int):
    try:
        call = db.get_call_by_id(call_id)
        if not call:
            raise HTTPException(status_code=404, detail="Call not found")
        return call
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(f"/api/calls/{call_id}/transcript error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

# ── API: analytics ────────────────────────────────────────────────────────────
@app.get("/api/analytics", dependencies=[Depends(require_api_key)])
async def api_analytics():
    try:
        return an.get_summary()
    except Exception as exc:
        logger.error(f"/api/analytics error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

# ── API: trigger outbound call ────────────────────────────────────────────────
@app.get("/api/make-call", dependencies=[Depends(require_api_key)])
async def api_make_call(
    request: Request,
    number: str = Query(..., description="E.164 phone number"),
    name:   str = Query(default="Friend"),
):
    base_url = str(request.base_url).rstrip("/")
    try:
        result = ob.make_call(number, name, base_url)
        logger.info(f"Outbound call to {number} ({name}): {result['call_sid']}")
        return {"status": "ok", "call": result}
    except EnvironmentError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        logger.error(f"/api/make-call error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

# ── API: achievements list ────────────────────────────────────────────────────
@app.get("/api/achievements", dependencies=[Depends(require_api_key)])
async def api_achievements():
    try:
        return {"achievements": db.get_all_achievements()}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

# ── Request logging middleware ────────────────────────────────────────────────
@app.middleware("http")
async def log_requests(request: Request, call_next):
    logger.info(f"→ {request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"← {response.status_code} {request.url.path}")
    return response
