#!/usr/bin/env python3
"""
HubSpot CRM Email Timeline Tracker
----------------------------------
Fetches the last 5 CRM email engagements for each company
and shows full timeline: Sent + Opens + Clicks + Replies.
"""

import csv
import os
import sys
import time
from datetime import datetime
from typing import Dict, List, Optional

import requests
from dotenv import load_dotenv

# --------------------------------------------------------------------
# Setup
# --------------------------------------------------------------------

load_dotenv()

HUBSPOT_ACCESS_TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN")
BASE_URL = "https://api.hubapi.com"
RATE_LIMIT_DELAY = 0.2

if not HUBSPOT_ACCESS_TOKEN:
    print("❌ HUBSPOT_ACCESS_TOKEN not found in .env")
    sys.exit(1)

HEADERS = {"Authorization": f"Bearer {HUBSPOT_ACCESS_TOKEN}"}

# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------

def handle_response(resp: requests.Response, what: str) -> Optional[Dict]:
    if resp.status_code == 200:
        return resp.json()
    if resp.status_code == 404:
        return None
    print(f"❌ Error {resp.status_code} while {what}: {resp.text[:200]}")
    return None


def get_company_name(company_id: str) -> str:
    url = f"{BASE_URL}/crm/v3/objects/companies/{company_id}"
    params = {"properties": "name,domain"}
    try:
        resp = requests.get(url, headers=HEADERS, params=params, timeout=10)
        data = handle_response(resp, f"company {company_id}")
        if data:
            props = data.get("properties", {})
            name = props.get("name") or f"Company {company_id}"
            domain = props.get("domain")
            return f"{name} ({domain})" if domain else name
    except requests.RequestException as e:
        print(f"⚠️ Network error company {company_id}: {e}")
    return f"Company {company_id}"


def get_company_emails(company_id: str, limit: int = 5) -> List[Dict]:
    """Get recent email engagements for a company."""
    url = f"{BASE_URL}/crm/v3/objects/companies/{company_id}/associations/emails"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    data = handle_response(resp, f"associations {company_id}")
    if not data:
        return []
    assoc_ids = [a["id"] for a in data.get("results", [])]
    emails = []
    for eid in assoc_ids:
        time.sleep(RATE_LIMIT_DELAY)
        details = get_email_engagement(eid)
        if details:
            emails.append(details)
    emails.sort(key=lambda e: e["sent_ts"], reverse=True)
    return emails[:limit]


def get_email_engagement(email_id: str) -> Optional[Dict]:
    """Fetch engagement + tracking events via Email Events API."""
    url = f"{BASE_URL}/engagements/v1/engagements/{email_id}"
    resp = requests.get(url, headers=HEADERS, timeout=10)
    data = handle_response(resp, f"engagement {email_id}")
    if not data:
        return None

    engagement = data.get("engagement", {})
    metadata = data.get("metadata", {})
    subject = metadata.get("subject", "No Subject")
    sent_ts = engagement.get("createdAt")
    message_id = metadata.get("messageId")

    # Always include "SENT"
    events = [{"type": "SENT", "timestamp": sent_ts}]

    # Fetch events from Email Events API if messageId is present
    if message_id:
        ev_url = f"{BASE_URL}/email/public/v1/events"
        params = {"messageId": message_id, "limit": 100}
        ev_resp = requests.get(ev_url, headers=HEADERS, params=params, timeout=10)
        ev_data = handle_response(ev_resp, f"email events {message_id}")
        if ev_data and "events" in ev_data:
            for ev in ev_data["events"]:
                ev_type = ev.get("type", "UNKNOWN").upper()
                ts = ev.get("created")
                events.append({"type": ev_type, "timestamp": ts})

    return {"subject": subject, "sent_ts": sent_ts, "events": events}


def format_ts(ts: int) -> str:
    try:
        return datetime.fromtimestamp(ts / 1000).strftime("%Y-%m-%d %H:%M")
    except Exception:
        return str(ts)

# --------------------------------------------------------------------
# CSV Processing
# --------------------------------------------------------------------

def process_csv(csv_file: str):
    if not os.path.exists(csv_file):
        print(f"❌ File not found: {csv_file}")
        sys.exit(1)

    print(f"\n📋 Processing: {csv_file}")
    print("=" * 80)

    with open(csv_file, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames and "hubspot_recordid" not in reader.fieldnames:
            print("❌ CSV must contain hubspot_recordid column")
            sys.exit(1)

        for row in reader:
            company_id = row.get("hubspot_recordid", "").strip()
            if not company_id:
                continue

            company_name = get_company_name(company_id)
            emails = get_company_emails(company_id, limit=5)

            print(f"\n🏢 {company_name}")
            if not emails:
                print("   📭 No email activity")
                continue

            for idx, email in enumerate(emails, 1):
                subj = email["subject"]
                if len(subj) > 60:
                    subj = subj[:57] + "..."
                print(f"  {idx}. 📧 {subj}")

                for ev in sorted(email["events"], key=lambda e: e["timestamp"]):
                    ts = format_ts(ev["timestamp"])
                    status = ev["type"]
                    emoji = {
                        "SENT": "✉️",
                        "OPEN": "👁️",
                        "CLICK": "🔗",
                        "REPLY": "💬"
                    }.get(status, "❓")
                    print(f"      {emoji} {status} at {ts}")

# --------------------------------------------------------------------
# Main
# --------------------------------------------------------------------

def main():
    if len(sys.argv) < 2:
        print("Usage: python emailstatus.py <csv_file>")
        sys.exit(1)
    process_csv(sys.argv[1])


if __name__ == "__main__":
    main()
