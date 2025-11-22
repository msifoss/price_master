#!/usr/bin/env python3
"""
hubby.py - HubSpot Engagement Module
Fetches HubSpot engagement activities for clients.
Integrates with the pipeline system.
"""

import logging
import os
import sys
import re
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from html.parser import HTMLParser

try:
    import requests
    from dotenv import load_dotenv
except ImportError:
    print("Error: Required packages not installed.")
    print("Please run: pip install requests python-dotenv")
    sys.exit(1)

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)


class HTMLStripper(HTMLParser):
    """Simple HTML tag stripper."""
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []
    
    def handle_data(self, data):
        self.text.append(data)
    
    def get_text(self):
        return ''.join(self.text)


def strip_html(html: str) -> str:
    """Remove HTML tags from text."""
    if not html:
        return ""
    
    # Clean up HTML
    html = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'<p\s*/?>', '\n', html, flags=re.IGNORECASE)
    html = re.sub(r'&nbsp;', ' ', html, flags=re.IGNORECASE)
    
    # Strip remaining HTML
    stripper = HTMLStripper()
    stripper.feed(html)
    text = stripper.get_text()
    
    # Clean up whitespace
    text = re.sub(r'\n\s*\n', '\n\n', text)
    return text.strip()


class HubSpotFetcher:
    """Simplified HubSpot engagement fetcher."""
    
    BASE_URL = "https://api.hubapi.com"
    
    def __init__(self, access_token: str):
        """Initialize with HubSpot access token."""
        if not access_token:
            raise ValueError("HubSpot access token is required")
        
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
    
    def get_company_engagements(self, company_id: str) -> Dict:
        """Fetch all engagements for a company."""
        engagements = {
            'notes': [],
            'emails': [],
            'calls': [],
            'meetings': [],
            'tasks': []
        }
        
        if not company_id or company_id == '0':
            logger.info(f"Invalid company ID: {company_id}")
            return engagements
        
        # Fetch each engagement type
        for eng_type in ['notes', 'emails', 'calls', 'meetings', 'tasks']:
            try:
                url = f"{self.BASE_URL}/crm/v3/objects/companies/{company_id}/associations/{eng_type}"
                response = self.session.get(url, params={"limit": 100}, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    if 'results' in data:
                        # Get engagement IDs
                        eng_ids = [r.get('id') for r in data['results']]
                        
                        # Fetch details for each engagement
                        for eng_id in eng_ids[:20]:  # Limit to 20 per type
                            details = self._get_engagement_details(eng_type, eng_id)
                            if details:
                                engagements[eng_type].append(details)
                
            except Exception as e:
                logger.debug(f"Could not fetch {eng_type}: {e}")
        
        return engagements
    
    def _get_engagement_details(self, eng_type: str, eng_id: str) -> Optional[Dict]:
        """Fetch details for a specific engagement."""
        try:
            # Define which properties to fetch for each type
            property_map = {
                'notes': ['hs_note_body', 'hs_timestamp'],
                'emails': ['hs_email_subject', 'hs_email_text', 'hs_timestamp'],
                'calls': ['hs_call_title', 'hs_call_body', 'hs_timestamp'],
                'meetings': ['hs_meeting_title', 'hs_meeting_body', 'hs_timestamp'],
                'tasks': ['hs_task_subject', 'hs_task_body', 'hs_timestamp']
            }
            
            properties = property_map.get(eng_type, [])
            url = f"{self.BASE_URL}/crm/v3/objects/{eng_type}/{eng_id}"
            
            response = self.session.get(
                url, 
                params={"properties": ",".join(properties)},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('properties', {})
                
        except Exception as e:
            logger.debug(f"Could not fetch {eng_type} {eng_id}: {e}")
        
        return None


def format_engagements(engagements: Dict, client_id: str, hubspot_id: str) -> str:
    """Format engagements into a readable text report."""
    output = []
    
    # Header
    output.append(f"# HubSpot Engagement Report for Client: {client_id}")
    output.append(f"# HubSpot Record ID: {hubspot_id}")
    output.append(f"# Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    output.append("=" * 80)
    output.append("")
    
    # Summary
    total = sum(len(v) for v in engagements.values())
    output.append(f"Total engagements found: {total}")
    output.append("")
    output.append("Summary by type:")
    for eng_type, items in engagements.items():
        if items:
            output.append(f"  - {eng_type.capitalize()}: {len(items)}")
    output.append("")
    output.append("=" * 80)
    output.append("")
    
    # Details by type
    for eng_type, items in engagements.items():
        if items:
            output.append(f"\n## {eng_type.upper()} ({len(items)})")
            output.append("-" * 40)
            
            for idx, item in enumerate(items, 1):
                output.append(f"\n### {eng_type.capitalize()[:-1]} #{idx}")
                
                # Format timestamp
                if 'hs_timestamp' in item and item['hs_timestamp']:
                    try:
                        dt = datetime.fromisoformat(item['hs_timestamp'].replace('Z', '+00:00'))
                        output.append(f"Date: {dt.strftime('%Y-%m-%d %H:%M:%S')}")
                    except:
                        pass
                
                # Format content based on type
                if eng_type == 'notes':
                    body = item.get('hs_note_body', '')
                    if body:
                        output.append(strip_html(body))
                
                elif eng_type == 'emails':
                    subject = item.get('hs_email_subject', '')
                    text = item.get('hs_email_text', '')
                    if subject:
                        output.append(f"Subject: {subject}")
                    if text:
                        output.append(strip_html(text))
                
                elif eng_type == 'calls':
                    title = item.get('hs_call_title', '')
                    body = item.get('hs_call_body', '')
                    if title:
                        output.append(f"Title: {title}")
                    if body:
                        output.append(strip_html(body))
                
                elif eng_type == 'meetings':
                    title = item.get('hs_meeting_title', '')
                    body = item.get('hs_meeting_body', '')
                    if title:
                        output.append(f"Title: {title}")
                    if body:
                        output.append(strip_html(body))
                
                elif eng_type == 'tasks':
                    subject = item.get('hs_task_subject', '')
                    body = item.get('hs_task_body', '')
                    if subject:
                        output.append(f"Subject: {subject}")
                    if body:
                        output.append(strip_html(body))
                
                output.append("")
            
            output.append("-" * 70)
    
    if total == 0:
        output.append("No engagements found for this company.")
    
    return "\n".join(output)


def run(client, folder):
    """
    Pipeline interface function.
    
    Args:
        client: Dictionary containing client data from CSV row
        folder: Path to the client's folder
    
    Returns:
        Path to the created file or None
    """
    client_id = client.get('client_id', '')
    hubspot_id = str(client.get('hubspot_recordid', '')).strip()
    
    if not client_id:
        raise ValueError("Missing client_id")
    
    if not hubspot_id or hubspot_id == '0' or hubspot_id.lower() == 'nan':
        logging.info(f"No valid HubSpot ID for client {client_id}, skipping")
        return None
    
    # Get access token from environment
    access_token = os.getenv("HUBSPOT_ACCESS_TOKEN")
    if not access_token:
        logging.error("HUBSPOT_ACCESS_TOKEN not found in environment variables")
        return None
    
    logging.info(f"[HUBSPOT] Fetching engagements for client {client_id} (HubSpot ID: {hubspot_id})")
    
    try:
        # Ensure folder exists
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        
        # Fetch engagements from HubSpot
        fetcher = HubSpotFetcher(access_token)
        engagements = fetcher.get_company_engagements(hubspot_id)
        
        # Create output file
        timestamp = datetime.now().strftime('%Y%m%d')
        filename = f"{client_id}-{timestamp}-hubspot_notes.txt"
        filepath = folder / filename
        
        # Format and write the report
        report = format_engagements(engagements, client_id, hubspot_id)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report)
        
        total_count = sum(len(v) for v in engagements.values())
        logging.info(f"[HUBSPOT] Exported {total_count} engagements for {client_id}")
        
        return filepath
        
    except Exception as e:
        logging.error(f"[HUBSPOT] Error fetching data for {client_id}: {str(e)}")
        
        # Create error report file
        try:
            timestamp = datetime.now().strftime('%Y%m%d')
            filename = f"{client_id}-{timestamp}-hubspot_notes.txt"
            filepath = folder / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(f"# HubSpot Engagement Report for Client: {client_id}\n")
                f.write(f"# Status: ERROR\n")
                f.write(f"# Error: {str(e)}\n")
                f.write("=" * 80 + "\n\n")
                f.write("Failed to fetch HubSpot engagements.\n")
            
            return filepath
        except:
            return None


def process_csv_file(csv_filepath, output_dir="client_data"):
    """
    Process CSV file - for standalone use only.
    """
    import csv
    
    success_count = 0
    error_count = 0
    skipped_count = 0
    
    with open(csv_filepath, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row_num, row in enumerate(reader, start=1):
            try:
                client_id = row.get('client_id', '').strip()
                hubspot_id = str(row.get('hubspot_recordid', '')).strip()
                
                if not client_id:
                    print(f"Row {row_num}: Missing client_id")
                    error_count += 1
                    continue
                
                if not hubspot_id or hubspot_id == '0':
                    print(f"Client {client_id}: No HubSpot ID, skipping")
                    skipped_count += 1
                    continue
                
                # Create client directory
                client_dir = Path(output_dir) / client_id
                
                # Run HubSpot fetch
                result = run(row, client_dir)
                
                if result:
                    print(f"[OK] Fetched HubSpot data: {client_id}")
                    success_count += 1
                else:
                    print(f"[SKIP] No data: {client_id}")
                    skipped_count += 1
                
            except Exception as e:
                print(f"[ERROR] Failed: {client_id} - {e}")
                error_count += 1
    
    return success_count, error_count, skipped_count


def main():
    """Main function for standalone execution."""
    import argparse
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    parser = argparse.ArgumentParser(
        description='Fetch HubSpot engagements for clients'
    )
    parser.add_argument(
        'csv_file',
        nargs='?',
        help='Path to the CSV file'
    )
    parser.add_argument(
        '-o', '--output',
        default='client_data',
        help='Output directory (default: client_data)'
    )
    
    args = parser.parse_args()
    
    csv_filepath = args.csv_file or os.getenv('CSV_FILE_PATH')
    
    if not csv_filepath:
        print("Error: No CSV file specified.")
        sys.exit(1)
    
    if not Path(csv_filepath).exists():
        print(f"Error: CSV file not found: {csv_filepath}")
        sys.exit(1)
    
    # Check for HubSpot token
    if not os.getenv("HUBSPOT_ACCESS_TOKEN"):
        print("Error: HUBSPOT_ACCESS_TOKEN not set in environment")
        print("Add to .env file: HUBSPOT_ACCESS_TOKEN=your_token_here")
        sys.exit(1)
    
    print(f"Processing: {csv_filepath}")
    print("=" * 60)
    
    success, errors, skipped = process_csv_file(csv_filepath, args.output)
    
    print("=" * 60)
    print(f"Complete - Success: {success}, Skipped: {skipped}, Errors: {errors}")
    
    sys.exit(0 if errors == 0 else 1)


if __name__ == "__main__":
    main()