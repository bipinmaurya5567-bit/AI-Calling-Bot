"""
analytics.py
------------
Stage 5 — Daily summary and analytics report.

Functions
  total_calls_today()          → int
  average_call_duration()      → float (seconds)
  top_achievement_keywords()   → list of (keyword, count)
  print_daily_report()         → prints formatted summary to terminal

Usage:
    python analytics.py
"""

import re
from collections import Counter
from datetime import date

import database as db

# ── Common stop-words to exclude from keyword counts ─────────────────────────
_STOPWORDS = {
    "i", "my", "me", "the", "a", "an", "and", "to", "of", "in",
    "is", "it", "was", "that", "have", "had", "for", "with", "this",
    "on", "at", "by", "we", "our", "you", "your", "about", "just",
    "so", "but", "got", "get", "did", "do", "can", "very", "when",
    "then", "also", "its", "are", "be", "been", "has", "how", "what",
    "who", "which", "will", "from", "not", "no", "yes", "there",
    "main", "biggest", "one", "some", "like",
}


# ── Core metrics ──────────────────────────────────────────────────────────────

def total_calls_today() -> int:
    """Number of completed calls recorded today."""
    return len(db.get_calls_today())


def total_calls_alltime() -> int:
    """Total calls in the database."""
    return len(db.get_all_calls())


def total_callers() -> int:
    """Unique callers in the database."""
    return len(db.get_all_callers())


def average_call_duration() -> float:
    """
    Average call duration in seconds across ALL calls.
    Returns 0.0 if no calls recorded.
    """
    all_calls = db.get_all_calls()
    if not all_calls:
        return 0.0
    total = sum(c.get("duration", 0) for c in all_calls)
    return round(total / len(all_calls), 1)


def average_call_duration_today() -> float:
    """Average call duration for today's calls."""
    calls = db.get_calls_today()
    if not calls:
        return 0.0
    total = sum(c.get("duration", 0) for c in calls)
    return round(total / len(calls), 1)


def top_achievement_keywords(top_n: int = 10) -> list[tuple[str, int]]:
    """
    Extract the most frequent meaningful words from all achievements.
    Returns list of (word, count) tuples, sorted by count descending.
    """
    achievements = db.get_all_achievements()
    words: list[str] = []

    for a in achievements:
        raw = a.get("achievement_text", "")
        tokens = re.findall(r"[a-zA-Z]{3,}", raw.lower())
        words.extend(w for w in tokens if w not in _STOPWORDS)

    counter = Counter(words)
    return counter.most_common(top_n)


def callers_with_most_calls(top_n: int = 5) -> list[dict]:
    """Top N callers by total_calls count."""
    callers = db.get_all_callers()
    return sorted(callers, key=lambda c: c["total_calls"], reverse=True)[:top_n]


def achievements_today() -> int:
    """Number of achievements extracted and saved today."""
    all_ach = db.get_all_achievements()
    today = date.today().isoformat()
    return sum(1 for a in all_ach if a.get("detected_at", "").startswith(today))


# ── Report ────────────────────────────────────────────────────────────────────

def print_daily_report() -> None:
    """Print a formatted daily analytics summary to the terminal."""
    today_str = date.today().strftime("%A, %d %B %Y")
    sep = "═" * 55

    print(f"\n{sep}")
    print(f"  📊  AI Calling Bot — Daily Analytics Report")
    print(f"  📅  {today_str}")
    print(sep)

    # ── Today ─────────────────────────────────────────────────────────────────
    calls_today  = total_calls_today()
    ach_today    = achievements_today()
    avg_today    = average_call_duration_today()

    print(f"\n  TODAY")
    print(f"  {'─'*45}")
    print(f"  📞 Calls completed     : {calls_today}")
    print(f"  🏆 Achievements found  : {ach_today}")
    print(f"  ⏱  Avg call duration   : {_fmt_dur(avg_today)}")

    # ── All time ──────────────────────────────────────────────────────────────
    total_c  = total_calls_alltime()
    total_p  = total_callers()
    avg_all  = average_call_duration()

    print(f"\n  ALL TIME")
    print(f"  {'─'*45}")
    print(f"  📞 Total calls         : {total_c}")
    print(f"  👤 Unique callers      : {total_p}")
    print(f"  ⏱  Avg call duration   : {_fmt_dur(avg_all)}")

    # ── Top keywords ──────────────────────────────────────────────────────────
    keywords = top_achievement_keywords(10)
    print(f"\n  🔑 TOP ACHIEVEMENT KEYWORDS")
    print(f"  {'─'*45}")
    if keywords:
        for i, (word, count) in enumerate(keywords, 1):
            bar = "█" * min(count * 3, 30)
            print(f"  {i:2}. {word:<18} {bar} ({count})")
    else:
        print("  No achievements extracted yet.")

    # ── Top callers ────────────────────────────────────────────────────────────
    top_callers = callers_with_most_calls(5)
    print(f"\n  🌟 MOST ACTIVE CALLERS")
    print(f"  {'─'*45}")
    if top_callers:
        for c in top_callers:
            print(f"  {c['name']:<20} {c['phone']:<18} "
                  f"{c['total_calls']} call(s)")
    else:
        print("  No callers yet.")

    print(f"\n{sep}\n")


# ── Utility ───────────────────────────────────────────────────────────────────

def _fmt_dur(seconds: float) -> str:
    """Format seconds as  Xm Ys  string."""
    s = int(seconds)
    if s < 60:
        return f"{s}s"
    return f"{s // 60}m {s % 60}s"


# ── CLI entry point ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print_daily_report()
