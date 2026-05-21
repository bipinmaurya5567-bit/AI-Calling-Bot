"""
scheduler.py
------------
Stage 4 — Automated contact calling scheduler.

Reads contacts.csv and uses APScheduler to dial each contact
at their designated local time every day.

Usage:
    python scheduler.py --base-url https://xxxx.ngrok.io
    python scheduler.py          # prompts for base URL
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

import outbound

load_dotenv()

CONTACTS_FILE = Path("contacts.csv")
SCHEDULE_LOG  = Path("calls") / "schedule_log.json"


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_contacts() -> list[dict]:
    """
    Parse contacts.csv → list of {name, phone_number, call_time}.
    call_time format: HH:MM  (24-hour local time)
    """
    if not CONTACTS_FILE.exists():
        print(f"❌ {CONTACTS_FILE} not found.")
        sys.exit(1)

    contacts = []
    with open(CONTACTS_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name   = row.get("name", "").strip()
            phone  = row.get("phone_number", "").strip()
            ctime  = row.get("call_time", "").strip()
            if name and phone and ctime:
                contacts.append({
                    "name":        name,
                    "phone":       phone,
                    "call_time":   ctime,
                })
    return contacts


def log_scheduled_call(contact: dict, status: str, note: str = "") -> None:
    """Append a scheduler event to calls/schedule_log.json."""
    Path("calls").mkdir(parents=True, exist_ok=True)
    existing: list[dict] = []
    if SCHEDULE_LOG.exists():
        try:
            with open(SCHEDULE_LOG, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except json.JSONDecodeError:
            existing = []

    existing.append({
        "name":       contact["name"],
        "phone":      contact["phone"],
        "call_time":  contact["call_time"],
        "status":     status,
        "note":       note,
        "logged_at":  datetime.now().isoformat(),
    })
    with open(SCHEDULE_LOG, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)


def make_scheduled_call(contact: dict, base_url: str) -> None:
    """Job function executed by APScheduler at the scheduled time."""
    name  = contact["name"]
    phone = contact["phone"]
    print(f"\n⏰ [{datetime.now().strftime('%H:%M:%S')}] "
          f"Scheduled call → {name} ({phone})")
    try:
        result = outbound.make_call(phone, name, base_url)
        log_scheduled_call(contact, status="initiated",
                           note=f"SID: {result['call_sid']}")
    except Exception as exc:
        print(f"❌ Failed to call {name}: {exc}")
        log_scheduled_call(contact, status="failed", note=str(exc))


def print_schedule(contacts: list[dict]) -> None:
    print("\n📅 Scheduled Calls")
    print("─" * 45)
    for c in contacts:
        print(f"  {c['call_time']}  →  {c['name']:15s}  {c['phone']}")
    print("─" * 45)
    print("  Scheduler is running. Press Ctrl+C to stop.\n")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Calling Bot — Scheduler (Stage 4)"
    )
    parser.add_argument(
        "--base-url",
        default="",
        help="Public ngrok URL, e.g. https://xxxx.ngrok.io",
    )
    args = parser.parse_args()

    base_url = args.base_url.strip()
    if not base_url:
        base_url = input("Enter ngrok base URL (e.g. https://xxxx.ngrok.io): ").strip()
    if not base_url:
        print("❌ base_url is required.")
        sys.exit(1)

    contacts = load_contacts()
    if not contacts:
        print("❌ No valid contacts found in contacts.csv")
        sys.exit(1)

    scheduler = BlockingScheduler(timezone="Asia/Kolkata")

    for contact in contacts:
        hour, minute = contact["call_time"].split(":")
        scheduler.add_job(
            func=make_scheduled_call,
            trigger=CronTrigger(hour=int(hour), minute=int(minute)),
            args=[contact, base_url],
            id=f"call_{contact['name']}_{contact['call_time']}",
            name=f"Call {contact['name']} at {contact['call_time']}",
            replace_existing=True,
        )
        print(f"✅ Scheduled: {contact['name']} → {contact['call_time']}")

    print_schedule(contacts)

    try:
        scheduler.start()
    except KeyboardInterrupt:
        print("\n⚠️  Scheduler stopped by user.")
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    main()
