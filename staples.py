import os
import csv
import sys
import re
import json
import requests
from dotenv import load_dotenv
from pathlib import Path
from datetime import datetime
from openai import OpenAI

# --------------------
# Setup
# --------------------
load_dotenv()

HUBSPOT_ACCESS_TOKEN = os.getenv("HUBSPOT_ACCESS_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SUBJECT_THEME = os.getenv("SUBJECT_THEME")

BASE_URL = "https://api.hubapi.com"
client = OpenAI(api_key=OPENAI_API_KEY)

if not HUBSPOT_ACCESS_TOKEN:
    print("❌ No HUBSPOT_ACCESS_TOKEN found in .env")
    sys.exit(1)
if not OPENAI_API_KEY:
    print("❌ No OPENAI_API_KEY found in .env")
    sys.exit(1)
if not SUBJECT_THEME:
    print("❌ No SUBJECT_THEME found in .env")
    sys.exit(1)

print(f"🎯 Matching against theme: '{SUBJECT_THEME}'")

# --------------------
# Helpers
# --------------------
def sanitize_filename(name: str) -> str:
    """Sanitize string for safe filename usage."""
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip() or "untitled"

def wrap_subject(subject: str, width: int = 70) -> str:
    """Wrap subject line if it's too long for neat formatting."""
    words = subject.split()
    lines, current = [], []
    length = 0
    for w in words:
        if length + len(w) + 1 > width:
            lines.append(" ".join(current))
            current = [w]
            length = len(w)
        else:
            current.append(w)
            length += len(w) + 1
    if current:
        lines.append(" ".join(current))
    return "\n".join(lines)

def format_formal_date(date_str: str) -> str:
    """Convert YYYY-MM-DD or ISO8601 into formal wording (e.g., September 19, 2025)."""
    if not date_str:
        return "a recent date"
    try:
        dt = datetime.fromisoformat(date_str.replace("Z", "").split("T")[0])
        return dt.strftime("%B %d, %Y")
    except Exception:
        return date_str

def get_company_details(company_id: str):
    """Fetch business header (inline), salutation, and send date."""
    url = f"{BASE_URL}/crm/v3/objects/companies/{company_id}"
    params = {
        "properties": "name,address,address2,city,state,zip,country,price_email_send_date,price_salutation",
        "associations": "emails",
    }
    headers = {"Authorization": f"Bearer {HUBSPOT_ACCESS_TOKEN}"}
    resp = requests.get(url, headers=headers, params=params)
    resp.raise_for_status()
    data = resp.json()
    props = data.get("properties", {})

    name = props.get("name") or "Unknown Business"

    address1 = props.get("address") or ""
    address2 = props.get("address2") or ""
    street = f"{address1} {address2}".strip()

    city = (props.get("city") or "").title()
    state = (props.get("state") or "").upper()
    zip_code = props.get("zip") or ""
    country = props.get("country") or ""

    line2_parts = [p for p in [city, state, zip_code] if p]
    line2 = " ".join(line2_parts)
    if country:
        line2 = f"{line2}, {country}" if line2 else country

    business_header = " | ".join(p for p in [name, street, line2] if p)

    salutation = props.get("price_salutation") or "Valued Customer"
    send_date_raw = props.get("price_email_send_date") or ""
    send_date_formal = format_formal_date(send_date_raw)

    return business_header, salutation, send_date_formal

def get_company_emails(company_id: str, limit: int = 100):
    """Fetch associated email objects for a company, sorted by most recent."""
    url = f"{BASE_URL}/crm/v3/objects/companies/{company_id}"
    params = {"associations": "emails"}
    headers = {"Authorization": f"Bearer {HUBSPOT_ACCESS_TOKEN}"}
    resp = requests.get(url, headers=headers, params=params)
    resp.raise_for_status()
    data = resp.json()

    email_assocs = data.get("associations", {}).get("emails", {}).get("results", [])
    email_ids = [assoc["id"] for assoc in email_assocs]

    emails = []
    for email_id in email_ids:
        eurl = f"{BASE_URL}/crm/v3/objects/emails/{email_id}"
        eparams = {"properties": "hs_email_subject,hs_email_text,hs_email_html,createdate"}
        eresp = requests.get(eurl, headers=headers, params=eparams)
        if eresp.status_code == 200:
            emails.append(eresp.json())

    # Sort by createdate desc
    emails_sorted = sorted(
        emails,
        key=lambda e: int(e.get("properties", {}).get("createdate", "0")),
        reverse=True,
    )

    return emails_sorted[:limit]

def filter_emails_with_openai(emails: list, theme: str):
    """Ask OpenAI which single subject best matches the theme."""
    subjects = [e.get("properties", {}).get("hs_email_subject", "No Subject") for e in emails]
    if not subjects:
        return []

    print("📬 Subjects being considered:")
    for s in subjects:
        print(f"  - {s}")

    prompt = f"""
You are given a list of email subjects. The theme we are looking for is:

THEME: "{theme}"

Subjects:
{chr(10).join(f"- {s}" for s in subjects)}

Return ONLY the single subject that is the closest match to this theme.
If none are relevant, return [].
Respond strictly as JSON list with zero or one string.
"""

    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    text = resp.choices[0].message.content.strip()
    print(f"🤖 OpenAI raw response: {text}")

    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:].strip()

    try:
        matches = json.loads(text)
    except Exception as e:
        print(f"⚠️ Failed to parse OpenAI response: {e}")
        matches = []

    return [e for e in emails if e.get("properties", {}).get("hs_email_subject", "No Subject") in matches]

def write_emails(master_folder: str, company_id: str, emails: list):
    """Write matching emails to text files with inline business header + preamble."""
    business_header, salutation, send_date = get_company_details(company_id)
    folder = Path(master_folder) / str(company_id)
    folder.mkdir(parents=True, exist_ok=True)

    today = datetime.today().strftime("%B %d, %Y")

    for email in emails:
        props = email.get("properties", {})
        subject = props.get("hs_email_subject", "No Subject")
        body = props.get("hs_email_text") or props.get("hs_email_html") or ""

        preamble = f"""{business_header}

{today}

Dear {salutation},

On {send_date}, I sent you an email regarding an upcoming price adjustment. I am following up with this letter to ensure the information reaches you directly. Please find the original message below, and feel free to contact me at any time with questions or concerns.

Sincerely,

Todd 

------------------------------------------------------------
Subject: {wrap_subject(subject)}


"""

        filename = sanitize_filename(subject) + ".txt"
        filepath = folder / filename

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(preamble + body)

        print(f"💾 Wrote '{subject}' → {filepath}")

# --------------------
# Main
# --------------------
def main():
    if len(sys.argv) < 2:
        print("Usage: python staples.py <recordids.csv>")
        sys.exit(1)

    csv_filename = sys.argv[1]
    master_folder = "staples"

    no_email_file = Path(master_folder) / "no_email_found.txt"
    no_email_file.parent.mkdir(parents=True, exist_ok=True)

    with open(csv_filename, "r") as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            company_id = row[0].strip()
            if not company_id:
                continue

            print(f"\n🚀 Processing company {company_id}")
            try:
                emails = get_company_emails(company_id)
                if not emails:
                    print(f"⚠️ No emails found for {company_id}")
                    with open(no_email_file, "a", encoding="utf-8") as f:
                        f.write(company_id + "\n")
                    print(f"📝 Logged {company_id} to no_email_found.txt")
                    continue

                filtered = filter_emails_with_openai(emails, SUBJECT_THEME)
                if not filtered:
                    print(f"⚠️ No emails matched theme for {company_id}")
                    with open(no_email_file, "a", encoding="utf-8") as f:
                        f.write(company_id + "\n")
                    print(f"📝 Logged {company_id} to no_email_found.txt")
                    continue

                write_emails(master_folder, company_id, filtered)
                print(f"✔ Finished company {company_id}")
            except Exception as e:
                print(f"❌ Error with {company_id}: {e}")

if __name__ == "__main__":
    main()
