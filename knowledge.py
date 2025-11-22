#!/usr/bin/env python3
"""
knowledge.py - Knowledge Base Generator Module
Creates public and private knowledge files using OpenAI.
Integrates with the pipeline system.

Version: 3.0
- Added build_pricing_text() to calculate pricing in Python
- Injects pre-calculated pricing_text into letter instructions
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, List

try:
    from openai import OpenAI
except ImportError:
    print("Error: OpenAI package not installed.")
    print("Please run: pip install openai")
    sys.exit(1)

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

def build_pricing_text(current_price: float, monthly_volume: float) -> str:
    """
    Return the correct pricing paragraph based on current_price
    and monthly_billing_volume.
    """

    if monthly_volume >= 5000:
        return (
            "Your monthly rate will be $99 starting November 1, 2025. "
            "This update reflects the significant service improvements we’ve made "
            "and helps ensure we can continue delivering reliable, top-tier support."
        )

    elif monthly_volume < 5000 and current_price <= 68:
        return (
            "Your monthly rate will be $69 starting November 1, 2025 and will "
            "transition to $99 in 2026. We truly value your long partnership and "
            "will be available to answer any questions as you plan for this change."
        )

    else:  # monthly_volume < 5000 and current_price >= 69
        return (
            "Your monthly rate will be $99 starting January 1, 2026. "
            "We’re providing this extended notice so you have ample time to plan, "
            "and we welcome any questions or concerns you may have along the way."
        )

class KnowledgeGenerator:
    """Generates knowledge base files using OpenAI."""

    def __init__(self, api_key: str):
        if not api_key:
            raise ValueError("OpenAI API key is required")

        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4-1106-preview"
        self.temperature = 0.3

        # System prompt for knowledge extraction
        self.system_prompt = (
            "You are an expert business analyst and documentation architect. "
            "Extract structured, detailed, logically organized knowledge about a small business "
            "from unstructured data. Focus on the client's current state, challenges, and essentials."
        )

        # Prompt to create the knowledge file
        self.user_prompt_template = """Using the following business data:

{data}

Generate a focused knowledge file with these specific sections ONLY. Use placeholders like '[INFO NEEDED]' where data is missing.

## 1. CLIENT HEALTH ASSESSMENT
### Overall Health Score
Provide a rating (1-10) and one-word status (Critical/Poor/Fair/Good/Excellent)
### Key Health Indicators
- **Support Issues**: ...
- **Customer Sentiment**: ...
- **Business Stress Signals**: ...
- **Technology Pain Points**: ...
- **Financial Stress Indicators**: ...
- **Communication Patterns**: ...
### Mental/Emotional State Assessment
### Recommended Support Approach
### Red Flags

## 2. Business Identity & Background
## 3. Products & Core Offerings
## 4. People & Roles

Return ONLY the knowledge content for these sections. Do not add any other sections or explanations.
"""

        # Letter instruction template now expects {pricing_text}
        self.lis_system_prompt = (
            "You are an expert at analyzing business data and creating detailed instructions "
            "for personalized client communications."
        )

        self.lis_prompt_template = """Using the following business data and knowledge base analysis:

{data}

instructions: |
  You are to rewrite any raw client email or letter into the official
  Member Solutions Inc. (MSI) client letter format exactly as specified below.

  Follow these steps in order:

  1️⃣ Input & Context
      • Input: Raw email/letter text.
      • Data: Monthly billing volume and total days with MSI.
      • Goal: Transform the input into a polished MSI client letter.

  2️⃣ Subject Line
      • “Thank you for your loyalty with Member Solutions – upcoming rate change and service improvements”)

  3️⃣ Greeting
      • Begin with: Dear [First Name(s)], exactly as supplied.

  4️⃣ Opening Impact Paragraph
      • One warm appreciation paragraph.
      • Highlight the studio’s/community impact or dedication.
      • Include MSI partnership duration as days converted to years, e.g.:
        “…proud to have supported you for over 8,200 days—more than 22 years—of growth and student success.”
      • No bold text inside this paragraph.

  5️⃣ Pricing Section
      • Use this pre-calculated pricing paragraph:
        "{pricing_text}"
      • Place this paragraph under a bold header: **Why the Rate Update**.
      • Never mention internal thresholds or the words “exception” or “billing volume”.

  6️⃣ Recent Improvements
      • Use this exact bullet list under a bold header **Recent Improvements**:
        - <b>Cloud Infrastructure</b> – faster, more reliable performance for staff and members
        - <b>AI-Driven Support & Website Agents</b> – smarter assistance and real-time insights so your members are treated right
        - <b>Ongoing PCI & Security Enhancements</b> – stronger protection for your business and member data
        - <b>Revenue Recovery Engine</b> – updates to the technology (SMS, IVR, email, AI) and the call center team

  7️⃣ Closing Paragraph
      • Add:
        “These upgrades—faster service, intelligent AI support, stronger security,
         and advanced revenue-recovery tools—are designed to deliver exceptional value now and in the years ahead.”
      • Follow immediately with:
        “Feel free to reach out to me any time.”

  8️⃣ Signature Block
      • Finish with:
        Best regards,
        Todd Blyth
        President, Member Solutions Inc.
        president@membersolutions.com | (416) 434-1273

  9️⃣ Formatting Rules
      • Font size: Uniform throughout—no larger headers.
      • Bold: Only section headers (e.g., Why the Rate Update, Recent Improvements).
      • Never bold individual words or numbers inside paragraphs.
      • Keep tone professional, warm, and concise.
      • Use clear paragraph spacing and bullet lists exactly as shown.

  --- Additional Context & Fields for Knowledge Section ---
  Client ID: [client_id]
  Client Name: [business or school name]
  Primary Contact: [name, role/email if available]
  --- Profile ---
  Tenure: [convert total_days_with_msi to years, e.g. "over 8,200 days—more than 22 years"]
  Billing Volume: [$X/month]
  Billing Tier: [Low if < $5k | High if ≥ $5k]
  Tenure Tier: [Loyal if ≥5 yrs | New if <5 yrs]
  Phase-In Eligibility: [Yes if Tenure ≥5 yrs AND Billing < $5k/mo, else No]
  Risk Label: [choose: Loyal / Stable but Watch / Cost-Sensitive / High Churn Risk]
  --- Support Context ---
  Support Status: [Issues noted / Stable / Positive]
  Recent Issues Summary: [1–2 sentence summary or [INFO NEEDED]]
  Tone Recommendation: [Supportive | Balanced | Confident]
  --- Mission/Ethos ---
  Client Ethos: "[pull from client website/letter or summarize mission/values]"
  MSI Mission: "Growing communities one member at a time"

output:
  type: string
  description: >
    Return the complete rewritten MSI client letter following this template,
    with correct subject line, greeting, opening paragraph (including days → years),
    the pre-calculated pricing paragraph, the standard Recent Improvements list,
    standard closing sentence plus contact invitation, and the exact signature block.

"""

    def generate_knowledge(self, data: str, scope: str) -> Optional[str]:
        """Generate public/private knowledge base content."""
        try:
            user_prompt = self.user_prompt_template.format(data=data)
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": self.system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=2000,
            )
            if resp.choices and resp.choices[0].message:
                return resp.choices[0].message.content
            return None
        except Exception as e:
            logger.error(f"Error generating {scope} knowledge: {e}")
            return None

    def generate_letter_instructions(
        self, data: str, knowledge_content: str, pricing_text: str
    ) -> Optional[str]:
        """Generate Letter Instruction Section (private file)."""
        try:
            combined_data = (
                f"{data}\n\n===== KNOWLEDGE BASE ANALYSIS =====\n{knowledge_content}"
            )
            # Insert the pre-calculated pricing_text into the prompt
            user_prompt = self.lis_prompt_template.format(
                data=combined_data, pricing_text=pricing_text
            )
            resp = self.client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                messages=[
                    {"role": "system", "content": self.lis_system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=2000,
            )
            if resp.choices and resp.choices[0].message:
                return resp.choices[0].message.content
            return None
        except Exception as e:
            logger.error(f"Error generating Letter Instruction Section: {e}")
            return None


def read_file_safely(filepath: Path, max_size: int = None) -> str:
    try:
        if not filepath.exists():
            return f"[File not found: {filepath.name}]"
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read(max_size) if max_size else f.read()
            if max_size and len(content) == max_size:
                content += "\n[Content truncated]"
            return content
    except Exception as e:
        return f"[Error reading {filepath.name}: {e}]"


def extract_cost_value(cost_file_content: str) -> str:
    try:
        if "cost=" in cost_file_content:
            line = [l for l in cost_file_content.splitlines() if "cost=" in l][0]
            return f"Monthly Technology Cost Estimate: ${line.split('=')[1].strip()}"
    except:
        pass
    return "Monthly Technology Cost Estimate: $50 (default)"


def create_header_section(folder: Path, client_id: str, date_str: str) -> str:
    header = []
    header.append("=" * 80)
    header.append(f"CLIENT KNOWLEDGE BASE: {client_id}")
    header.append(f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}")
    header.append("=" * 80 + "\n")
    header.append("## CLIENT SUMMARY DATA\n" + "-" * 40)
    summary_file = folder / f"{client_id}-{date_str}-client_summary.txt"
    header.append(read_file_safely(summary_file))
    header.append("\n## TECHNOLOGY COST\n" + "-" * 40)
    cost_file = folder / f"{client_id}-{date_str}-builtwith-cost.txt"
    header.append(extract_cost_value(read_file_safely(cost_file)))
    header.append("\n" + "=" * 80 + "\n")
    return "\n".join(header)


def combine_data_for_analysis(folder: Path, client_id: str, date_str: str, types: List[str]) -> str:
    combined = []
    for t in types:
        f = folder / f"{client_id}-{date_str}-{t}.txt"
        combined.append(f"\n===== {t.upper()} DATA =====\n")
        combined.append(read_file_safely(f, max_size=20000))
        combined.append("\n" + "=" * 50 + "\n")
    return "\n".join(combined)


def run(client, folder):
    client_id = client.get("client_id", "")
    if not client_id:
        raise ValueError("Missing client_id")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        logging.error("OPENAI_API_KEY not found in environment variables")
        return None, None

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")

    generator = KnowledgeGenerator(api_key)
    header_section = create_header_section(folder, client_id, date_str)

    public_data = combine_data_for_analysis(folder, client_id, date_str, ["webscrape"])
    private_data = combine_data_for_analysis(
        folder, client_id, date_str, ["webscrape", "client_summary", "hubspot_notes", "builtwith-full"]
    )

    public_llm = generator.generate_knowledge(public_data, "public")
    private_llm = generator.generate_knowledge(private_data, "private")

    # Compute pricing text from client data
    current_price = float(client.get("current_price", 0))
    monthly_volume = float(client.get("monthly_billing_volume", 0))
    pricing_text = build_pricing_text(current_price, monthly_volume)

    letter_section = None
    if private_llm:
        letter_section = generator.generate_letter_instructions(
            private_data, private_llm, pricing_text
        )

    public_file = folder / f"{client_id}-{date_str}-knowledge-public.txt"
    private_file = folder / f"{client_id}-{date_str}-knowledge-private.txt"

    # Write public
    with open(public_file, "w", encoding="utf-8") as f:
        f.write(header_section)
        f.write("## LLM ANALYSIS - PUBLIC DATA\n" + "=" * 80 + "\n\n")
        f.write(public_llm or "[Generation failed]\n")

    # Write private
    with open(private_file, "w", encoding="utf-8") as f:
        f.write(header_section)
        f.write("## LLM ANALYSIS - PRIVATE DATA\n" + "=" * 80 + "\n\n")
        if private_llm:
            f.write(private_llm)
            f.write("\n\n" + "=" * 80 + "\n## LETTER INSTRUCTION SECTION\n" + "=" * 80 + "\n\n")
            f.write(letter_section or "[Letter Instruction generation failed]\n")
        else:
            f.write("[Generation failed]\n")

    return public_file, private_file


def process_csv_file(csv_filepath, output_dir="client_data"):
    import csv
    success = error = 0
    with open(csv_filepath, "r", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for i, row in enumerate(reader, start=1):
            cid = row.get("client_id", "").strip()
            if not cid:
                print(f"Row {i}: Missing client_id")
                error += 1
                continue
            try:
                client_dir = Path(output_dir) / cid
                p, q = run(row, client_dir)
                if p and q:
                    print(f"[OK] Generated knowledge bases: {cid}")
                    success += 1
                else:
                    print(f"[ERROR] Failed: {cid}")
                    error += 1
            except Exception as e:
                print(f"[ERROR] Failed: {cid} - {e}")
                error += 1
    return success, error


def main():
    import argparse
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    parser = argparse.ArgumentParser(description="Generate knowledge bases using OpenAI")
    parser.add_argument("csv_file", nargs="?", help="Path to the CSV file")
    parser.add_argument("-o", "--output", default="client_data", help="Output directory")
    args = parser.parse_args()

    csv_path = args.csv_file or os.getenv("CSV_FILE_PATH")
    if not csv_path or not Path(csv_path).exists():
        print("Error: Valid CSV file not provided.")
        sys.exit(1)

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not set in environment")
        sys.exit(1)

    print(f"Processing: {csv_path}\n" + "=" * 60)
    success, errors = process_csv_file(csv_path, args.output)
    print("=" * 60)
    print(f"Complete - Success: {success}, Errors: {errors}")
    sys.exit(0 if errors == 0 else 1)


if __name__ == "__main__":
    main()
