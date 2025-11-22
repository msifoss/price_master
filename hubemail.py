#!/usr/bin/env python3
"""
HubSpot Note + Task Creator

Creates two notes on a company, updates custom property
'price_increase_letter' to 'No', and creates a follow-up
task assigned to cfossenier@membersolutions.com.
"""

import os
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
                        {
                            "associationCategory": "HUBSPOT_DEFINED",
                            "associationTypeId": 190
                        }
                    ]
                }
            ]
        }
        print("\n----- HubSpot API CALL (Create Note) -----")
        print(json.dumps(payload, indent=2)[:300] + "...")
        res = self._post("/crm/v3/objects/notes", payload)
        return res["id"]

    def update_company_property(self, company_id: str, prop: str, value: str):
        payload = {"properties": {prop: value}}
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

    def get_owner_id_by_email(self, email: str) -> Optional[str]:
        r = requests.get(
            f"{self.base}/crm/v3/owners?email={email}",
            headers=self.h,
            timeout=30
        )
        if r.status_code == 200:
            data = r.json().get("results", [])
            return data[0]["id"] if data else None
        return None

    def create_task_and_associate(self, company_id: str, title: str, owner_email: str) -> str:
        owner_id = self.get_owner_id_by_email(owner_email)
        props = {
            "hs_task_subject": title,
            "hs_timestamp": _now_ms(),
            "hs_task_status": "NOT_STARTED"
        }
        if owner_id:
            props["hubspot_owner_id"] = owner_id

        print("\n----- HubSpot API CALL (Create Task) -----")
        task_res = self._post("/crm/v3/objects/tasks", {"properties": props})
        task_id = task_res["id"]

        # ✅ Correct engagement association
        assoc_path = f"/engagements/v1/engagements/{task_id}/associations/COMPANY/{company_id}"
        print("\n----- HubSpot API CALL (Associate Task→Company) -----")
        print(f"PUT {self.base}{assoc_path}")
        r = requests.put(f"{self.base}{assoc_path}", headers=self.h, json={}, timeout=30)
        print("Response:", r.status_code, r.text)
        r.raise_for_status()
        return task_id


def _create_all(client_id: str, company_id: str, folder: Path) -> Path:
    hs = HubSpot(_env_token())
    today = datetime.now().strftime("%Y%m%d")
    pk = folder / f"{client_id}-{today}-knowledge-private.txt"
    if not pk.exists():
        pk = _find_latest(folder, f"{client_id}-*-knowledge-private.txt")

    letter = folder / f"{client_id}-{today}-letter.txt"
    if not letter.exists():
        letter = _find_latest(folder, f"{client_id}-*-letter.txt")

    if not pk or not letter:
        raise FileNotFoundError("Required files missing.")

    pk_txt = _read(pk)
    letter_txt = _read(letter)

    for label, txt in [("Private Knowledge", pk_txt), ("Letter", letter_txt)]:
        print(f"Creating HubSpot note: {label}")
        hs.create_note(company_id, txt, label)
        time.sleep(1)

    hs.update_company_property(company_id, "price_increase_letter", "No")
    hs.create_task_and_associate(company_id, "Send Pricing Email", "cfossenier@membersolutions.com")

    log = folder / "hubspot_notes.json"
    log.write_text(
        json.dumps(
            {
                "client_id": client_id,
                "company_id": company_id,
                "timestamp": datetime.utcnow().isoformat()
            },
            indent=2
        )
    )
    print(f"✅ All HubSpot updates complete for {client_id}")
    return log


def run(client_row: Dict[str, Any], client_folder: Path) -> Optional[Path]:
    client_id = (client_row.get("client_id") or "").strip()
    company_id = (
        (os.getenv("TEST_MODE") or client_row.get("hubspot_recordid")
         or client_row.get("hubspot_record_id") or client_row.get("recordId") or "").strip()
    )

    if not client_id or not company_id.isdigit():
        print("❌ Missing client_id or valid company id")
        return None

    try:
        return _create_all(client_id, company_id, client_folder)
    except Exception as e:
        fail = client_folder / "hubspot_notes_failed.json"
        fail.write_text(json.dumps({"client_id": client_id, "error": str(e)}, indent=2))
        print(f"❌ HubSpot operation failed: {e}")
        return None


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Usage: python hubnote.py <client_id> <company_id>")
    _create_all(sys.argv[1], sys.argv[2], Path("client_data") / sys.argv[1])
