#!/usr/bin/env python3
"""
cs.py - Client Summary Module
Creates client summary files from client data.
Works with pipeline.py
"""

import csv
import os
import sys
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def run(client, folder):
    """
    Pipeline interface function.
    Creates a client summary file.
    
    Args:
        client: Dictionary containing client data from CSV row
        folder: Path to the client's folder
    
    Returns:
        Path to the created file
    """
    client_id = client.get('client_id', '')
    if not client_id:
        raise ValueError("Missing client_id in client data")
    
    # Ensure folder exists
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    
    # Generate filename with current date
    current_date = datetime.now().strftime("%Y%m%d")
    filename = f"{client_id}-{current_date}-client_summary.txt"
    filepath = folder / filename
    
    # Write client summary
    with open(filepath, 'w', encoding='utf-8') as f:
        for field_name, field_value in client.items():
            value = field_value if field_value else ""
            f.write(f"{field_name}: {value}\n")
    
    return filepath

def process_csv_file(csv_filepath, output_dir="client_data"):
    """
    Process entire CSV file - for standalone use only.
    
    Args:
        csv_filepath: Path to the input CSV file
        output_dir: Base directory for output
    
    Returns:
        Tuple of (success_count, error_count)
    """
    success_count = 0
    error_count = 0
    
    with open(csv_filepath, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row_num, row in enumerate(reader, start=2):
            try:
                client_id = row.get('client_id', '').strip()
                
                if not client_id:
                    print(f"Row {row_num}: Missing client_id, skipping")
                    error_count += 1
                    continue
                
                # Create client directory
                client_dir = Path(output_dir) / client_id
                
                # Create summary file using run function
                filepath = run(row, client_dir)
                print(f"✓ Created: {filepath}")
                success_count += 1
                
            except Exception as e:
                print(f"✗ Error processing row {row_num}: {e}")
                error_count += 1
    
    return success_count, error_count

def main():
    """Main function for standalone execution."""
    
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate client summary files from CSV data'
    )
    parser.add_argument(
        'csv_file',
        nargs='?',
        help='Path to the CSV file to process'
    )
    parser.add_argument(
        '-o', '--output',
        default='client_data',
        help='Output directory (default: client_data)'
    )
    
    args = parser.parse_args()
    
    # Get CSV file
    csv_filepath = args.csv_file or os.getenv('CSV_FILE_PATH')
    
    if not csv_filepath:
        print("Error: No CSV file specified.")
        print("Use: python cs.py <csv_file> or set CSV_FILE_PATH in .env")
        sys.exit(1)
    
    if not Path(csv_filepath).exists():
        print(f"Error: CSV file not found: {csv_filepath}")
        sys.exit(1)
    
    print(f"Processing CSV: {csv_filepath}")
    print(f"Output directory: {args.output}")
    print()
    
    success_count, error_count = process_csv_file(csv_filepath, args.output)
    
    print()
    print("=" * 60)
    print("Processing Complete")
    print(f"Successfully processed: {success_count} clients")
    print(f"Errors encountered: {error_count}")
    print("=" * 60)
    
    sys.exit(0 if error_count == 0 else 1)

if __name__ == "__main__":
    main()