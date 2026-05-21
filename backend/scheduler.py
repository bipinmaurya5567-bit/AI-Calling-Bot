"""
scheduler.py — APScheduler contact auto-dialer (backend package).
Run standalone: python -m backend.scheduler --base-url https://xxxx.ngrok.io
"""

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from dotenv import load_dotenv

from . import outbound as ob

load_dotenv()

CONTACTS_FILE = Path("contacts.csv")
SCHEDULE_LOG  = Path("calls") / "schedule_log.json"


def load_contacts() -> list[dict]:
    if not CONTACTS_FILE.exists():
        print(f"❌ {CONTACTS_FILE} not found.")
        sys.exit(1)
    contacts = []
    with open(CONTACTS_FILE, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            name  = row.get("name","").strip()
            phone = row.get("phone_number","").strip()
            ctime = row.get("call_time","").strip()
            if name and phone and ctime:
                contacts.append({"name": name, "phone": phone, "call_time": ctime})
    return contacts


def _log(contact: dict, status: str, note: str = "") -> None:
    Path("calls").mkdir(parents=True, exist_ok=True)
    existing: list[dict] = []
    if SCHEDULE_LOG.exists():
        try:
            existing = json.loads(SCHEDULE_LOG.read_text())
        except Exception:
            pass
    existing.append({**contact, "status": status, "note": note,
                     "logged_at": datetime.now().isoformat()})
    SCHEDULE_LOG.write_text(json.dumps(existing, indent=2, ensure_ascii=False))


def _dial(contact: dict, base_url: str) -> None:
    print(f"⏰ Calling {contact['name']} ({contact['phone']})")
    try:
        r = ob.make_call(contact["phone"], contact["name"], base_url)
        _log(contact, "initiated", f"SID: {r['call_sid']}")
    except Exception as exc:
        print(f"❌ Failed: {exc}")
        _log(contact, "failed", str(exc))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="")
    args = parser.parse_args()
    base_url = args.base_url.strip() or input("ngrok URL: ").strip()
    if not base_url:
        print("❌ base_url required.")
        sys.exit(1)

    contacts = load_contacts()
    if not contacts:
        print("❌ No valid contacts in contacts.csv")
        sys.exit(1)

    scheduler = BlockingScheduler(timezone="Asia/Kolkata")
    for c in contacts:
        h, m = c["call_time"].split(":")
        scheduler.add_job(_dial, CronTrigger(hour=int(h), minute=int(m)),
                          args=[c, base_url],
                          id=f"call_{c['name']}_{c['call_time']}",
                          replace_existing=True)
        print(f"✅ Scheduled: {c['name']} → {c['call_time']}")

    print("\n📅 Scheduler running. Ctrl+C to stop.\n")
    try:
        scheduler.start()
    except KeyboardInterrupt:
        scheduler.shutdown(wait=False)


if __name__ == "__main__":
    main()
