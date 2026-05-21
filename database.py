"""
database.py
-----------
Stage 5 — SQLite persistence layer.

Tables
  callers       → one row per unique phone number
  achievements  → extracted achievement sentences per caller
  calls         → one row per completed call with transcript
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, date
from pathlib import Path

DB_PATH = Path("calls") / "bot.db"


# ── Connection helper ─────────────────────────────────────────────────────────

@contextmanager
def _conn():
    Path("calls").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


# ── Schema ────────────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create tables if they don't exist. Safe to call every startup."""
    with _conn() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS callers (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT    NOT NULL DEFAULT 'Unknown',
            phone           TEXT    NOT NULL UNIQUE,
            first_call_date TEXT    NOT NULL,
            total_calls     INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS achievements (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            caller_id    INTEGER NOT NULL REFERENCES callers(id),
            achievement_text TEXT NOT NULL,
            detected_at  TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS calls (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            caller_id   INTEGER NOT NULL REFERENCES callers(id),
            call_sid    TEXT    NOT NULL UNIQUE,
            duration    INTEGER NOT NULL DEFAULT 0,
            transcript  TEXT    NOT NULL DEFAULT '[]',
            date        TEXT    NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_callers_phone
            ON callers(phone);
        CREATE INDEX IF NOT EXISTS idx_achievements_caller
            ON achievements(caller_id);
        CREATE INDEX IF NOT EXISTS idx_calls_date
            ON calls(date);
        """)


# ── Callers ───────────────────────────────────────────────────────────────────

def save_caller(phone: str, name: str = "Unknown") -> int:
    """
    Insert a new caller or update name + increment call count.
    Returns the caller's id.
    """
    with _conn() as con:
        today = date.today().isoformat()
        con.execute("""
            INSERT INTO callers (phone, name, first_call_date, total_calls)
            VALUES (?, ?, ?, 1)
            ON CONFLICT(phone) DO UPDATE SET
                name        = excluded.name,
                total_calls = callers.total_calls + 1
        """, (phone, name, today))
        row = con.execute(
            "SELECT id FROM callers WHERE phone = ?", (phone,)
        ).fetchone()
        return row["id"]


def get_caller(phone: str) -> dict | None:
    """Return caller dict or None if not found."""
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM callers WHERE phone = ?", (phone,)
        ).fetchone()
        return dict(row) if row else None


def get_all_callers() -> list[dict]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM callers ORDER BY total_calls DESC"
        ).fetchall()
        return [dict(r) for r in rows]


# ── Achievements ──────────────────────────────────────────────────────────────

def save_achievement(caller_id: int, achievement_text: str) -> int:
    """Store an extracted achievement sentence. Returns row id."""
    with _conn() as con:
        cur = con.execute("""
            INSERT INTO achievements (caller_id, achievement_text, detected_at)
            VALUES (?, ?, ?)
        """, (caller_id, achievement_text, datetime.now().isoformat()))
        return cur.lastrowid


def get_achievements(caller_id: int) -> list[str]:
    """Return list of achievement texts for a caller."""
    with _conn() as con:
        rows = con.execute("""
            SELECT achievement_text FROM achievements
            WHERE caller_id = ?
            ORDER BY detected_at DESC
            LIMIT 10
        """, (caller_id,)).fetchall()
        return [r["achievement_text"] for r in rows]


def get_all_achievements() -> list[dict]:
    with _conn() as con:
        rows = con.execute("""
            SELECT a.*, c.name, c.phone
            FROM achievements a
            JOIN callers c ON c.id = a.caller_id
            ORDER BY a.detected_at DESC
        """).fetchall()
        return [dict(r) for r in rows]


# ── Calls ─────────────────────────────────────────────────────────────────────

def save_call(caller_id: int, call_sid: str,
              transcript: list[dict], duration: int = 0) -> int:
    """Persist a completed call. Returns row id."""
    with _conn() as con:
        cur = con.execute("""
            INSERT INTO calls (caller_id, call_sid, duration, transcript, date)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(call_sid) DO UPDATE SET
                duration   = excluded.duration,
                transcript = excluded.transcript
        """, (
            caller_id,
            call_sid,
            duration,
            json.dumps(transcript, ensure_ascii=False),
            date.today().isoformat(),
        ))
        return cur.lastrowid


def get_history(phone: str) -> list[dict]:
    """
    Return all past call transcripts for a phone number,
    newest first (max 5 calls).
    """
    with _conn() as con:
        rows = con.execute("""
            SELECT ca.transcript, ca.date
            FROM calls ca
            JOIN callers cl ON cl.id = ca.caller_id
            WHERE cl.phone = ?
            ORDER BY ca.date DESC
            LIMIT 5
        """, (phone,)).fetchall()
        result = []
        for r in rows:
            result.append({
                "date":    r["date"],
                "turns":   json.loads(r["transcript"]),
            })
        return result


def get_calls_today() -> list[dict]:
    with _conn() as con:
        rows = con.execute("""
            SELECT ca.*, cl.name, cl.phone
            FROM calls ca
            JOIN callers cl ON cl.id = ca.caller_id
            WHERE ca.date = ?
        """, (date.today().isoformat(),)).fetchall()
        return [dict(r) for r in rows]


def get_all_calls() -> list[dict]:
    with _conn() as con:
        rows = con.execute("""
            SELECT ca.*, cl.name, cl.phone
            FROM calls ca
            JOIN callers cl ON cl.id = ca.caller_id
            ORDER BY ca.date DESC
        """).fetchall()
        return [dict(r) for r in rows]


# ── Init on import ────────────────────────────────────────────────────────────
init_db()
