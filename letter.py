#!/usr/bin/env python3
"""
letter.py - Personalized Letter Generator Module
Reads private knowledge files and generates personalized client letters using OpenAI.
Outputs plain text formatted for clean paste into HubSpot (no markdown artifacts,
tight bullets, consistent spacing, clear Subject at top).
"""

import os, sys, logging, re
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict

try:
    from openai import OpenAI
except ImportError:
    print("Error: OpenAI package not installed.")
    sys.exit(1)

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

# -------------------------------------------------------------------
# Utilities
# -------------------------------------------------------------------
def read_file(path: Path) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()

# -------------------------------------------------------------------
# Letter Generator
# -------------------------------------------------------------------
class LetterGenerator:
    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("OpenAI API key is required")
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4-1106-preview"
        self.temperature = 0.7
        self.todd_email = "president@membersolutions.com"
        self.todd_phone = "(416) 434-1273"
        self.system_prompt = (
            "You are an expert business communication specialist who crafts warm, "
            "professional, and personalized letters. You write in a conversational yet "
            "professional tone that builds relationships while delivering important "
            "business updates."
        )
        # ✅ Updated prompt to require <b></b> tags for headings
        self.letter_prompt_template = """Rewrite the provided raw text into the official
Member Solutions Inc. (MSI) client letter format exactly as specified.

### Letter Formatting Requirements ###
{letter_instructions}

Important: For every section heading, wrap the heading text in <b></b> HTML tags
(not Markdown **). Example:
<b>Why the Rate Update</b>

--- Contact for Signature ---
Todd Blyth
President, Member Solutions Inc.
Email: {todd_email}
Phone: {todd_phone}

Return ONLY the fully formatted MSI client letter (subject line, greeting,
sections, bullets, and signature) with correct spacing and bold headers
using <b></b> tags. Do not add extra commentary.
"""

    def generate_letter(self, instructions: str) -> Optional[str]:
        try:
            msg = self.letter_prompt_template.format(
                letter_instructions=instructions,
                todd_email=self.todd_email,
                todd_phone=self.todd_phone
            )
            r = self.client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": msg}
                ],
                max_tokens=2000
            )
            if r.choices and r.choices[0].message:
                return r.choices[0].message.content
            return None
        except Exception as e:
            logger.error(f"OpenAI error: {e}")
            return None

# -------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------
def extract_letter_instruction_section(knowledge_text: str) -> Optional[str]:
    if "## LETTER INSTRUCTION SECTION" not in knowledge_text:
        return None
    parts = knowledge_text.split("## LETTER INSTRUCTION SECTION")
    if len(parts) < 2:
        return None
    return parts[1].strip() or None

def find_latest_knowledge_file(folder: Path, client_id: str) -> Optional[Path]:
    pattern = f"{client_id}-*-knowledge-private.txt"
    files = list(folder.glob(pattern))
    return max(files, key=lambda f: f.stat().st_mtime) if files else None

def create_fallback_letter(client_id: str) -> str:
    return (
        "Subject: Thank you for your loyalty—service improvements and upcoming rate change\n\n"
        f"Dear Valued Client,\n\n"
        f"We hope this message finds you well...\n"
        f"(Client ID: {client_id}, Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')})\n"
    )

def _strip_markdown_bold(s: str) -> str:
    # still strips any stray **markdown** but leaves <b></b> intact
    return re.sub(r"\*\*(.*?)\*\*", r"\1", s)

def _format_for_hubspot_text(letter_body: str) -> str:
    """
    Minimal formatting: preserve <b></b> tags as produced by OpenAI,
    clean up bullets and extra blank lines.
    """
    lines = letter_body.splitlines()

    # Extract subject if present
    subject = ""
    content_start_idx = 0
    if lines and lines[0].strip().lower().startswith("subject:"):
        subject = lines[0].strip()[8:].strip()
        content_start_idx = 1
    else:
        subject = "Thank you for your loyalty—service improvements and upcoming rate change"

    body_lines = lines[content_start_idx:]
    out_lines, in_bullets = [], False

    def flush_blank():
        if out_lines and out_lines[-1] != "":
            out_lines.append("")

    for raw in body_lines:
        ln = _strip_markdown_bold(raw.rstrip())

        if not ln.strip():
            if in_bullets:
                continue
            flush_blank()
            continue

        stripped = ln.strip()

        # Detect bullet lines
        if stripped.startswith(("- ", "* ", "• ")):
            if not in_bullets:
                if out_lines and out_lines[-1] != "":
                    out_lines.append("")
                in_bullets = True
            bullet_text = re.sub(r"^[-*•]\s*", "", stripped)
            bullet_text = re.sub(r"\s{2,}", " ", bullet_text)
            out_lines.append(f"• {bullet_text}")
            continue

        if in_bullets:
            in_bullets = False
            flush_blank()

        # keep <b></b> tags untouched
        out_lines.append(stripped)

    if in_bullets:
        flush_blank()

    text = "\n".join(out_lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return f"Subject: {subject}\n\n{text}"

# -------------------------------------------------------------------
# Main run function
# -------------------------------------------------------------------
def run(client: Dict, folder: Path) -> Optional[Path]:
    """
    Generate the letter using knowledge file instructions only.
    """
    client_id = client.get('client_id', '').strip()
    if not client_id:
        logger.error("Missing client_id")
        return None

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("Missing OPENAI_API_KEY")
        return None

    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)

    knowledge_file = find_latest_knowledge_file(folder, client_id)
    if not knowledge_file:
        logger.error("No knowledge file found")
        return None

    knowledge_text = read_file(knowledge_file)
    instructions = extract_letter_instruction_section(knowledge_text)
    if not instructions:
        logger.error("No Letter Instruction Section found")
        return None

    generator = LetterGenerator(api_key)
    letter_body = generator.generate_letter(instructions)

    date_str = datetime.now().strftime('%Y%m%d')
    out_file = folder / f"{client_id}-{date_str}-letter.txt"

    if not letter_body:
        out_file.write_text(create_fallback_letter(client_id), encoding="utf-8")
        return out_file

    final_content = _format_for_hubspot_text(letter_body)
    out_file.write_text(final_content, encoding="utf-8")
    logger.info(f"[LETTER] Created {out_file.name}")
    return out_file

# -------------------------------------------------------------------
def main():
    import argparse, csv
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    p = argparse.ArgumentParser()
    p.add_argument("csv_file", nargs="?", help="Path to CSV")
    p.add_argument("-o", "--output", default="client_data")
    p.add_argument("-c", "--client", help="Single client ID")
    args = p.parse_args()

    if args.client:
        run({"client_id": args.client}, Path(args.output) / args.client)
        return

    csv_file = args.csv_file or os.getenv("CSV_FILE_PATH")
    if not csv_file:
        sys.exit("CSV file required unless using -c")
    with open(csv_file, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            run(row, Path(args.output) / row.get("client_id", "").strip())

if __name__ == "__main__":
    main()
