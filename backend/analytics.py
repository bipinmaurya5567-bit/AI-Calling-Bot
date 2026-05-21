"""
analytics.py — Metrics and daily report (backend package).
"""

import re
from collections import Counter
from datetime import date
from . import database as db

_STOPWORDS = {
    "i","my","me","the","a","an","and","to","of","in","is","it","was",
    "that","have","had","for","with","this","on","at","by","we","our",
    "you","your","about","just","so","but","got","get","did","do","can",
    "very","when","then","also","its","are","be","been","has","how",
    "what","who","will","from","not","no","yes","there","main","one",
}


def total_calls_today() -> int:
    return len(db.get_calls_today())

def total_calls_alltime() -> int:
    return len(db.get_all_calls())

def total_callers() -> int:
    return len(db.get_all_callers())

def total_achievements() -> int:
    return len(db.get_all_achievements())

def average_call_duration() -> float:
    calls = db.get_all_calls()
    if not calls:
        return 0.0
    return round(sum(c.get("duration", 0) for c in calls) / len(calls), 1)

def average_call_duration_today() -> float:
    calls = db.get_calls_today()
    if not calls:
        return 0.0
    return round(sum(c.get("duration", 0) for c in calls) / len(calls), 1)

def top_achievement_keywords(top_n: int = 10) -> list[tuple[str, int]]:
    words: list[str] = []
    for a in db.get_all_achievements():
        tokens = re.findall(r"[a-zA-Z]{3,}", a.get("achievement_text", "").lower())
        words.extend(w for w in tokens if w not in _STOPWORDS)
    return Counter(words).most_common(top_n)

def get_summary() -> dict:
    return {
        "calls_today":          total_calls_today(),
        "calls_alltime":        total_calls_alltime(),
        "unique_callers":       total_callers(),
        "total_achievements":   total_achievements(),
        "avg_duration_seconds": average_call_duration(),
        "top_keywords":         top_achievement_keywords(10),
    }

def print_daily_report() -> None:
    s = get_summary()
    sep = "═" * 55
    print(f"\n{sep}")
    print(f"  📊  AI Calling Bot — Analytics Report")
    print(f"  📅  {date.today().strftime('%A, %d %B %Y')}")
    print(sep)
    print(f"  📞 Calls today       : {s['calls_today']}")
    print(f"  📞 Total calls       : {s['calls_alltime']}")
    print(f"  👤 Unique callers    : {s['unique_callers']}")
    print(f"  🏆 Achievements      : {s['total_achievements']}")
    print(f"  ⏱  Avg duration      : {s['avg_duration_seconds']}s")
    print(f"\n  🔑 TOP KEYWORDS")
    for w, c in s["top_keywords"]:
        print(f"     {'█'*min(c*3,30)} {w} ({c})")
    print(f"\n{sep}\n")


if __name__ == "__main__":
    print_daily_report()
