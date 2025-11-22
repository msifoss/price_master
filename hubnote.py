#!/usr/bin/env python3
"""
HubSpot Note + Property Updater

Creates two notes on a company and updates custom properties
(price_increase_letter, current_price, website, domain,
monthly_billing_volume, days_with_us) from CSV.
No task creation.
"""

import os
import re
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
import requests
from dotenv import load_dotenv

load_dotenv()


def _env_token() -> str:
    token = os.getenv("HUBSPOT_PRIVATE_APP_TOKEN") or os.getenv("HUBSPOT_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("Missing HubSpot token in .env")
    return token


def _now_ms() -> int:
    return int(time.time() * 1000)


def _read(path: Path) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _find_latest(folder: Path, pattern: str) -> Optional[Path]:
    files = sorted(folder.glob(pattern))
    return files[-1] if files else None


def _format_html(raw: str) -> str:
    lines = []
    for ln in raw.strip().splitlines():
        if set(ln.strip()) == {"="}:
            lines.append("<hr>")
        else:
            lines.append(ln)
    return "\n".join(lines).replace("\n\n", "<br><br>")


def _clean_domain(url: str) -> str:
    """Return only the bare domain name from a URL-like string."""
    if not url:
        return ""
    url = re.sub(r"^https?://", "", url.strip(), flags=re.IGNORECASE)  # strip protocol
    url = re.split(r"[/?#]", url, 1)[0]                               # strip path/query
    url = re.sub(r"[^a-zA-Z0-9.-]+$", "", url)                        # strip trailing chars
    return url.lower()


class HubSpot:
    def __init__(self, token: str):
        self.base = "https://api.hubapi.com"
        self.h = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

    def _post(self, path: str, payload: dict) -> dict:
        r = requests.post(f"{self.base}{path}", headers=self.h, json=payload, timeout=30)
        print(f"Response {r.status_code}: {r.text[:400]}")
        r.raise_for_status()
        return r.json()

    def create_note(self, company_id: str, body: str, label: str) -> str:
        if len(body) > 65536:
            body = body[:65000]
        payload = {
            "properties": {
                "hs_note_body": _format_html(body),
                "hs_timestamp": _now_ms()
            },
            "associations": [
                {
                    "to": {"id": company_id},
                    "types": [
                        {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 190}
                    ]
                }
            ]
        }
        print("\n----- HubSpot API CALL (Create Note) -----")
        print(json.dumps(payload, indent=2)[:300] + "...")
        res = self._post("/crm/v3/objects/notes", payload)
        return res["id"]

    def update_company_properties(self, company_id: str, props: Dict[str, Any]):
        payload = {"properties": props}
        print("\n----- HubSpot API CALL (Update Company) -----")
        print(json.dumps(payload, indent=2))
        r = requests.patch(
            f"{self.base}/crm/v3/objects/companies/{company_id}",
            headers=self.h,
            json=payload,
            timeout=30
        )
        print(f"Response {r.status_code}: {r.text}")
        r.raise_for_status()


def _create_all(client_row: Dict[str, Any], company_id: str, folder: Path) -> Path:
    hs = HubSpot(_env_token())
    today = datetime.now().strftime("%Y%m%d")

    # Locate note files
    pk = folder / f"{client_row['client_id']}-{today}-knowledge-private.txt"
    if not pk.exists():
        pk = _find_latest(folder, f"{client_row['client_id']}-*-knowledge-private.txt")
    letter = folder / f"{client_row['client_id']}-{today}-letter.txt"
    if not letter.exists():
        letter = _find_latest(folder, f"{client_row['client_id']}-*-letter.txt")
    if not pk or not letter:
        raise FileNotFoundError("Required files missing.")

    # Create notes
    pk_txt = _read(pk)
    letter_txt = _read(letter)
    for label, txt in [("Private Knowledge", pk_txt), ("Letter", letter_txt)]:
        print(f"Creating HubSpot note: {label}")
        hs.create_note(company_id, txt, label)
        time.sleep(1)

    # Clean and update company properties
    raw_website = client_row.get("website", "")
    clean_domain = _clean_domain(raw_website)
    props_to_update = {
        "price_increase_letter": "No",
        "current_price": client_row.get("current_price", ""),
        "website": clean_domain,
        "domain": clean_domain,
        "monthly_billing_volume": client_row.get("monthly_billing_volume", ""),
        "days_with_us": client_row.get("with_us", "")
    }
    hs.update_company_properties(company_id, props_to_update)

    # Log
    log = folder / "hubspot_notes.json"
    log.write_text(
        json.dumps(
            {
                "client_id": client_row["client_id"],
                "company_id": company_id,
                "timestamp": datetime.utcnow().isoformat()
            },
            indent=2
        )
    )
    print(f"✅ HubSpot updates complete for {client_row['client_id']}")
    return log


def run(client_row: Dict[str, Any], client_folder: Path) -> Optional[Path]:
    client_id = (client_row.get("client_id") or "").strip()
    company_id = (
        (os.getenv("TEST_MODE")
         or client_row.get("hubspot_recordid")
         or client_row.get("hubspot_record_id")
         or client_row.get("recordId")
         or "").strip()
    )
    if not client_id or not company_id.isdigit():
        print("❌ Missing client_id or valid company id")
        return None
    try:
        return _create_all(client_row, company_id, client_folder)
    except Exception as e:
        fail = client_folder / "hubspot_notes_failed.json"
        fail.write_text(json.dumps({"client_id": client_id, "error": str(e)}, indent=2))
        print(f"❌ HubSpot operation failed: {e}")
        return None


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Usage: python hubnote.py <client_id> <company_id>")
    row = {
        "client_id": sys.argv[1],
        "current_price": "",
        "website": "",
        "monthly_billing_volume": "",
        "with_us": ""
    }
    _create_all(row, sys.argv[2], Path("client_data") / sys.argv[1])
