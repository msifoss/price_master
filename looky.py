#!/usr/bin/env python3
"""
contact_company_lookup.py

Usage:
    python contact_company_lookup.py <COMPANY_ID> [--debug]

Default output:
    [company recordid]:company name
    [contact id]-[contact name]-[contact email]
    - [associated company id]-[associated company name]

With --debug:
    Prints detailed JSON debug info for all API calls.
"""

import os
import sys
import json
import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------------
load_dotenv()
TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN")
if not TOKEN:
    sys.exit("❌ HUBSPOT_ACCESS_TOKEN not set in .env")

BASE = "https://api.hubapi.com"
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

def debug_print(enabled: bool, label: str, data: dict):
    if enabled:
        print(f"\n--- DEBUG: {label} ---")
        print(json.dumps(data, indent=2)[:1500])

# ---------------------------------------------------------------------
def get_company_name(company_id: str, debug=False) -> str:
    url = f"{BASE}/crm/v3/objects/companies/{company_id}"
    r = requests.get(url, headers=HEADERS, params={"properties": "name"}, timeout=30)
    r.raise_for_status()
    data = r.json()
    debug_print(debug, "company info", data)
    return data.get("properties", {}).get("name", "(no name)")

def get_associated_contacts(company_id: str, debug=False):
    """
    Return contacts as dicts: {id, firstname, lastname, email}
    """
    url = f"{BASE}/crm/v4/objects/companies/{company_id}/associations/contacts"
    contact_ids, after = [], None
    while True:
        params = {"limit": 100}
        if after:
            params["after"] = after
        r = requests.get(url, headers=HEADERS, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        debug_print(debug, "company->contacts response", data)
        contact_ids.extend([str(res["toObjectId"]) for res in data.get("results", [])])
        after = data.get("paging", {}).get("next", {}).get("after")
        if not after:
            break
    if not contact_ids:
        return []

    contacts = []
    for i in range(0, len(contact_ids), 100):
        chunk = contact_ids[i:i + 100]
        read_url = f"{BASE}/crm/v3/objects/contacts/batch/read"
        payload = {
            "inputs": [{"id": cid} for cid in chunk],
            "properties": ["firstname", "lastname", "email"]
        }
        r = requests.post(read_url, headers=HEADERS, json=payload, timeout=30)
        r.raise_for_status()
        read_data = r.json()
        debug_print(debug, "contacts batch read", read_data)
        for c in read_data.get("results", []):
            p = c.get("properties", {})
            contacts.append({
                "id": c.get("id"),
                "firstname": p.get("firstname"),
                "lastname": p.get("lastname"),
                "email": p.get("email")
            })
    return contacts

def get_contact_companies(contact_id: str, debug=False):
    """
    Return [(company_id, company_name)] for all companies linked to contact.
    """
    url = f"{BASE}/crm/v4/objects/contacts/{contact_id}/associations/companies"
    companies, after = [], None
    while True:
        params = {"limit": 100}
        if after:
            params["after"] = after
        r = requests.get(url, headers=HEADERS, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        debug_print(debug, f"contact {contact_id}->companies response", data)
        company_ids = [str(res["toObjectId"]) for res in data.get("results", [])]
        if company_ids:
            read_url = f"{BASE}/crm/v3/objects/companies/batch/read"
            payload = {"inputs": [{"id": cid} for cid in company_ids],
                       "properties": ["name"]}
            resp = requests.post(read_url, headers=HEADERS, json=payload, timeout=30)
            resp.raise_for_status()
            read_data = resp.json()
            debug_print(debug, f"company batch read for contact {contact_id}", read_data)
            for c in read_data.get("results", []):
                companies.append((c["id"], c["properties"].get("name", "(no name)")))
        after = data.get("paging", {}).get("next", {}).get("after")
        if not after:
            break
    return companies

# ---------------------------------------------------------------------
def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: python contact_company_lookup.py <COMPANY_ID> [--debug]")
    company_id = sys.argv[1]
    debug_mode = "--debug" in sys.argv

    company_name = get_company_name(company_id, debug_mode)
    print(f"{company_id}:{company_name}")

    contacts = get_associated_contacts(company_id, debug_mode)
    if not contacts:
        print("No contacts found for that company.")
        return

    for c in contacts:
        # Safely join first and last name
        first = c.get("firstname") or ""
        last = c.get("lastname") or ""
        full_name = (first + " " + last).strip() or "(no name)"
        email = c.get("email") or "no email"
        print(f"{c['id']}-{full_name}-{email}")

        companies = get_contact_companies(c["id"], debug_mode)
        for cid, name in companies:
            print(f"- {cid}-{name}")

if __name__ == "__main__":
    main()
