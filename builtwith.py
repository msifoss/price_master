#!/usr/bin/env python3
"""
builtwith.py - BuiltWith Technology and Financial Module
Fetches technology stack and financial data for client websites.
Integrates with the pipeline system.
"""

import os
import sys
import json
import logging
import requests
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)


class BuiltWithFetcher:
    """Fetches technology and financial data from BuiltWith API."""
    
    def __init__(self, api_key):
        """Initialize with BuiltWith API key."""
        if not api_key:
            raise ValueError("BuiltWith API key is required")
        
        self.api_key = api_key
        self.tech_url = "https://api.builtwith.com/v22/api.json"
        self.financial_url = "https://api.builtwith.com/financial1/api.json"
    
    def get_technology_data(self, domain):
        """Fetch technology stack for a domain."""
        params = {
            "KEY": self.api_key,
            "LOOKUP": domain
        }
        
        try:
            response = requests.get(self.tech_url, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.warning(f"Could not fetch technology data: {e}")
            return None
    
    def get_financial_data(self, domain):
        """Fetch financial data for a domain."""
        params = {
            "KEY": self.api_key,
            "LOOKUP": domain
        }
        
        try:
            response = requests.get(self.financial_url, params=params, timeout=30)
            if response.status_code == 200:
                return response.json()
            else:
                logger.debug(f"Financial API returned status {response.status_code}")
                return None
        except Exception as e:
            logger.debug(f"Could not fetch financial data: {e}")
            return None
    
    def extract_monthly_cost(self, financial_data):
        """
        Extract monthly cost from financial data.
        Returns cost in dollars (integer) or None if not found.
        """
        if not financial_data:
            return None
        
        try:
            if 'Results' in financial_data and financial_data['Results']:
                for result in financial_data['Results']:
                    if 'Result' in result and result['Result']:
                        r = result['Result']
                        
                        # Look for revenue or spending data
                        # Check various fields that might contain cost/revenue info
                        if 'MonthlySpend' in r and r['MonthlySpend']:
                            return int(r['MonthlySpend'])
                        elif 'EstimatedMonthlySpend' in r and r['EstimatedMonthlySpend']:
                            return int(r['EstimatedMonthlySpend'])
                        elif 'TechSpend' in r and r['TechSpend']:
                            # Assume tech spend is annual, divide by 12
                            return int(r['TechSpend'] / 12)
                        elif 'Revenue' in r and r['Revenue']:
                            # If we have revenue, estimate tech spend as 2% of revenue / 12
                            annual_revenue = r['Revenue']
                            estimated_tech_spend = annual_revenue * 0.02
                            return int(estimated_tech_spend / 12)
                        elif 'RevenueEstimated' in r and r['RevenueEstimated']:
                            # Same calculation with estimated revenue
                            annual_revenue = r['RevenueEstimated']
                            estimated_tech_spend = annual_revenue * 0.02
                            return int(estimated_tech_spend / 12)
        except Exception as e:
            logger.debug(f"Error extracting cost: {e}")
        
        return None


def format_technology_report(tech_data, financial_data, domain):
    """Format full technology and financial report."""
    output = []
    
    # Header
    output.append("=" * 60)
    output.append("BUILTWITH TECHNOLOGY & FINANCIAL REPORT")
    output.append("=" * 60)
    output.append(f"Domain: {domain}")
    output.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    output.append("=" * 60)
    
    # Financial Section
    output.append("\nSECTION 1: FINANCIAL INFORMATION")
    output.append("-" * 40)
    
    if financial_data and 'Results' in financial_data and financial_data['Results']:
        for result in financial_data['Results']:
            if 'Result' in result and result['Result']:
                r = result['Result']
                
                if 'CompanyName' in r and r['CompanyName']:
                    output.append(f"Company Name:     {r['CompanyName']}")
                if 'Revenue' in r and r['Revenue']:
                    output.append(f"Revenue:          ${r['Revenue']:,}")
                elif 'RevenueEstimated' in r and r['RevenueEstimated']:
                    output.append(f"Revenue (Est.):   ${r['RevenueEstimated']:,}")
                if 'Employees' in r and r['Employees']:
                    output.append(f"Employees:        {r['Employees']:,}")
                elif 'EmployeesEstimated' in r and r['EmployeesEstimated']:
                    output.append(f"Employees (Est.): {r['EmployeesEstimated']:,}")
                if 'Industry' in r and r['Industry']:
                    output.append(f"Industry:         {r['Industry']}")
                if 'City' in r and r['City']:
                    output.append(f"City:             {r['City']}")
                if 'State' in r and r['State']:
                    output.append(f"State:            {r['State']}")
                if 'Country' in r and r['Country']:
                    output.append(f"Country:          {r['Country']}")
    else:
        output.append("No financial data available (using default estimate: $50/month)")
    
    # Technology Section
    output.append("\nSECTION 2: TECHNOLOGY STACK")
    output.append("-" * 40)
    
    if tech_data and 'Results' in tech_data and tech_data['Results']:
        for result in tech_data['Results']:
            if 'Result' in result and 'Paths' in result['Result']:
                for path in result['Result']['Paths']:
                    if 'Technologies' in path:
                        # Group by category
                        tech_by_category = {}
                        for tech in path['Technologies']:
                            category = tech.get('Tag', 'Other')
                            if category not in tech_by_category:
                                tech_by_category[category] = []
                            tech_by_category[category].append(tech)
                        
                        for category in sorted(tech_by_category.keys()):
                            output.append(f"\n{category.upper()}:")
                            for tech in tech_by_category[category]:
                                output.append(f"  • {tech.get('Name', 'Unknown')}")
                                if 'Description' in tech and tech['Description']:
                                    desc = tech['Description']
                                    if len(desc) > 80:
                                        desc = desc[:77] + "..."
                                    output.append(f"    {desc}")
    else:
        output.append("No technology data available")
    
    # Raw JSON Section
    output.append("\n\n" + "=" * 60)
    output.append("RAW JSON DATA")
    output.append("=" * 60)
    
    if tech_data:
        output.append("\n--- Technology Data ---")
        output.append(json.dumps(tech_data, indent=2))
    
    if financial_data:
        output.append("\n--- Financial Data ---")
        output.append(json.dumps(financial_data, indent=2))
    
    return "\n".join(output)


def clean_domain(url):
    """Clean and extract domain from URL."""
    if not url:
        return None
    
    # Remove protocol and path
    domain = url.replace("http://", "").replace("https://", "").strip("/")
    
    # Remove path if present
    if "/" in domain:
        domain = domain.split("/")[0]
    
    # Remove www. prefix
    if domain.startswith("www."):
        domain = domain[4:]
    
    return domain


def run(client, folder):
    """
    Pipeline interface function.
    
    Args:
        client: Dictionary containing client data from CSV row
        folder: Path to the client's folder
    
    Returns:
        Path to the cost file or None
    """
    client_id = client.get('client_id', '')
    website = client.get('website', '').strip()
    
    if not client_id:
        raise ValueError("Missing client_id")
    
    if not website:
        logging.info(f"No website for client {client_id}, skipping BuiltWith")
        return None
    
    # Get API key from environment
    api_key = os.getenv("BUILTWITH_API_KEY")
    if not api_key:
        logging.error("BUILTWITH_API_KEY not found in environment variables")
        return None
    
    # Clean the domain
    domain = clean_domain(website)
    if not domain:
        logging.warning(f"Could not extract valid domain from {website}")
        return None
    
    logging.info(f"[BUILTWITH] Fetching data for client {client_id}, domain: {domain}")
    
    try:
        # Ensure folder exists
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize fetcher
        fetcher = BuiltWithFetcher(api_key)
        
        # Fetch technology data
        tech_data = fetcher.get_technology_data(domain)
        
        # Fetch financial data
        financial_data = fetcher.get_financial_data(domain)
        
        # Extract monthly cost
        monthly_cost = fetcher.extract_monthly_cost(financial_data)
        
        # Use default if no cost found
        if monthly_cost is None:
            monthly_cost = 50
            logging.info(f"[BUILTWITH] No financial data found, using default: $50/month")
        else:
            logging.info(f"[BUILTWITH] Found monthly cost: ${monthly_cost}")
        
        # Create output files
        timestamp = datetime.now().strftime('%Y%m%d')
        
        # 1. Cost file (simple)
        cost_filename = f"{client_id}-{timestamp}-builtwith-cost.txt"
        cost_filepath = folder / cost_filename
        
        with open(cost_filepath, 'w', encoding='utf-8') as f:
            f.write(f"cost={monthly_cost}\n")
        
        # 2. Full report file
        full_filename = f"{client_id}-{timestamp}-builtwith-full.txt"
        full_filepath = folder / full_filename
        
        report = format_technology_report(tech_data, financial_data, domain)
        
        with open(full_filepath, 'w', encoding='utf-8') as f:
            f.write(report)
        
        logging.info(f"[BUILTWITH] Created reports for {client_id}")
        
        # Return the cost file path (primary output)
        return cost_filepath
        
    except Exception as e:
        logging.error(f"[BUILTWITH] Error processing {client_id}: {str(e)}")
        
        # Create error files
        try:
            timestamp = datetime.now().strftime('%Y%m%d')
            
            # Cost file with default
            cost_filename = f"{client_id}-{timestamp}-builtwith-cost.txt"
            cost_filepath = folder / cost_filename
            with open(cost_filepath, 'w', encoding='utf-8') as f:
                f.write("cost=50\n")
            
            # Full file with error
            full_filename = f"{client_id}-{timestamp}-builtwith-full.txt"
            full_filepath = folder / full_filename
            with open(full_filepath, 'w', encoding='utf-8') as f:
                f.write(f"# BuiltWith Report for Client: {client_id}\n")
                f.write(f"# Status: ERROR\n")
                f.write(f"# Error: {str(e)}\n")
                f.write("# Using default cost: $50/month\n")
            
            return cost_filepath
        except:
            return None


def process_csv_file(csv_filepath, output_dir="client_data"):
    """Process CSV file - for standalone use only."""
    import csv
    
    success_count = 0
    error_count = 0
    skipped_count = 0
    
    with open(csv_filepath, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row_num, row in enumerate(reader, start=1):
            try:
                client_id = row.get('client_id', '').strip()
                website = row.get('website', '').strip()
                
                if not client_id:
                    print(f"Row {row_num}: Missing client_id")
                    error_count += 1
                    continue
                
                if not website:
                    print(f"Client {client_id}: No website, skipping")
                    skipped_count += 1
                    continue
                
                # Create client directory
                client_dir = Path(output_dir) / client_id
                
                # Run BuiltWith fetch
                result = run(row, client_dir)
                
                if result:
                    print(f"[OK] Fetched BuiltWith data: {client_id}")
                    success_count += 1
                else:
                    print(f"[ERROR] Failed: {client_id}")
                    error_count += 1
                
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
        description='Fetch BuiltWith technology and financial data'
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
    
    # Check for BuiltWith key
    if not os.getenv("BUILTWITH_API_KEY"):
        print("Error: BUILTWITH_API_KEY not set in environment")
        print("Add to .env file: BUILTWITH_API_KEY=your_key_here")
        sys.exit(1)
    
    print(f"Processing: {csv_filepath}")
    print("=" * 60)
    
    success, errors, skipped = process_csv_file(csv_filepath, args.output)
    
    print("=" * 60)
    print(f"Complete - Success: {success}, Skipped: {skipped}, Errors: {errors}")
    
    sys.exit(0 if errors == 0 else 1)


if __name__ == "__main__":
    main()