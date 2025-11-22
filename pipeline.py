#!/usr/bin/env python3
"""
Pipeline Script
Processes each client through configurable pipeline stages row by row.
"""

import os
import sys
import csv
import logging
import argparse
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

# Import processing modules
import cs  # The client summary script
import scrapee  # The website scraper script
import hubby  # The HubSpot engagement fetcher
import builtwith  # The BuiltWith technology fetcher
import knowledge  # The knowledge base generator
import letter  # The letter generator
import hubnote  # The HubSpot note creator

# Load environment variables
load_dotenv()

# Define available stages
AVAILABLE_STAGES = {
    'summary': 'Client summary generation',
    'scrape': 'Website scraping',
    'hubspot': 'HubSpot data fetching',
    'builtwith': 'BuiltWith technology analysis',
    'knowledge': 'Knowledge base generation',
    'letter': 'Personalized letter generation',
    'hubnote': 'HubSpot note creation',
}

def setup_logging():
    """Set up basic logging."""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    log_file = log_dir / f"pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger(__name__)

def setup_client_folder(client_id, base_dir="client_data"):
    """Create and return the client folder path."""
    folder = Path(base_dir) / client_id
    folder.mkdir(parents=True, exist_ok=True)
    return folder

def process_client(client_row, logger, enabled_stages):
    """
    Process a single client through selected pipeline stages.
    
    Args:
        client_row: Dictionary containing client data from CSV
        logger: Logger instance
        enabled_stages: Set of stage names to run
    
    Returns:
        Dictionary with processing results
    """
    client_id = client_row.get('client_id', '').strip()
    
    if not client_id:
        logger.warning("Skipping row with missing client_id")
        return {'status': 'skipped', 'reason': 'missing_client_id'}
    
    logger.info(f"Processing client: {client_id}")
    logger.info(f"  Enabled stages: {', '.join(enabled_stages)}")
    
    results = {
        'client_id': client_id,
        'status': 'success',
        'stages': {}
    }
    
    try:
        # Set up client folder
        client_folder = setup_client_folder(client_id)
        logger.info(f"  Created folder: {client_folder}")
        
        # Stage 1: Client Summary
        if 'summary' in enabled_stages:
            try:
                logger.info(f"  Stage 1: Creating client summary...")
                summary_file = cs.run(client_row, client_folder)
                results['stages']['summary'] = {'status': 'success', 'file': str(summary_file)}
                logger.info(f"    [OK] Summary created: {Path(summary_file).name}")
            except Exception as e:
                results['stages']['summary'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] Summary failed: {e}")
        else:
            logger.info(f"  Stage 1: Client summary - SKIPPED")
        
        # Stage 2: Website Scraping
        if 'scrape' in enabled_stages:
            try:
                logger.info(f"  Stage 2: Scraping website...")
                scrape_file = scrapee.run(client_row, client_folder)
                if scrape_file:
                    results['stages']['scraping'] = {'status': 'success', 'file': str(scrape_file)}
                    logger.info(f"    [OK] Scraping completed: {Path(scrape_file).name}")
                else:
                    results['stages']['scraping'] = {'status': 'skipped', 'reason': 'no_website_or_data'}
                    logger.info(f"    [SKIP] Scraping skipped: No website or no data retrieved")
            except Exception as e:
                results['stages']['scraping'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] Scraping failed: {e}")
        else:
            logger.info(f"  Stage 2: Website scraping - SKIPPED")
        
        # Stage 3: HubSpot Data
        if 'hubspot' in enabled_stages:
            try:
                logger.info(f"  Stage 3: Fetching HubSpot data...")
                hubspot_file = hubby.run(client_row, client_folder)
                if hubspot_file:
                    results['stages']['hubspot'] = {'status': 'success', 'file': str(hubspot_file)}
                    logger.info(f"    [OK] HubSpot data fetched: {Path(hubspot_file).name}")
                else:
                    results['stages']['hubspot'] = {'status': 'skipped', 'reason': 'no_hubspot_id'}
                    logger.info(f"    [SKIP] HubSpot skipped: No valid HubSpot ID")
            except Exception as e:
                results['stages']['hubspot'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] HubSpot failed: {e}")
        else:
            logger.info(f"  Stage 3: HubSpot data - SKIPPED")
        
        # Stage 4: BuiltWith Data
        if 'builtwith' in enabled_stages:
            try:
                logger.info(f"  Stage 4: Fetching BuiltWith data...")
                builtwith_file = builtwith.run(client_row, client_folder)
                if builtwith_file:
                    results['stages']['builtwith'] = {'status': 'success', 'file': str(builtwith_file)}
                    logger.info(f"    [OK] BuiltWith data fetched: {Path(builtwith_file).name}")
                else:
                    results['stages']['builtwith'] = {'status': 'skipped', 'reason': 'no_website'}
                    logger.info(f"    [SKIP] BuiltWith skipped: No website")
            except Exception as e:
                results['stages']['builtwith'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] BuiltWith failed: {e}")
        else:
            logger.info(f"  Stage 4: BuiltWith data - SKIPPED")
        
        # Stage 5: Knowledge Base Generation
        if 'knowledge' in enabled_stages:
            try:
                logger.info(f"  Stage 5: Generating knowledge bases...")
                public_file, private_file = knowledge.run(client_row, client_folder)
                if public_file and private_file:
                    results['stages']['knowledge'] = {
                        'status': 'success',
                        'public_file': str(public_file),
                        'private_file': str(private_file)
                    }
                    logger.info(f"    [OK] Knowledge bases created")
                else:
                    results['stages']['knowledge'] = {'status': 'error', 'error': 'Generation failed'}
                    logger.error(f"    [ERROR] Knowledge generation failed")
            except Exception as e:
                results['stages']['knowledge'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] Knowledge failed: {e}")
        else:
            logger.info(f"  Stage 5: Knowledge generation - SKIPPED")
            
                # Stage 6: Letter Generation
        if 'letter' in enabled_stages:
            try:
                logger.info(f"  Stage 6: Generating personalized letter...")
                letter_file = letter.run(client_row, client_folder)
                if letter_file:
                    results['stages']['letter'] = {
                        'status': 'success',
                        'letter_file': str(letter_file)
                    }
                    logger.info(f"    [OK] Letter created: {letter_file.name}")
                else:
                    results['stages']['letter'] = {'status': 'error', 'error': 'Generation failed'}
                    logger.error(f"    [ERROR] Letter generation failed")
            except Exception as e:
                results['stages']['letter'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] Letter failed: {e}")
        else:
            logger.info(f"  Stage 6: Letter generation - SKIPPED")
            
        # Stage 7: HubSpot Note Creation
        if 'hubnote' in enabled_stages:
            try:
                logger.info(f"  Stage 7: Creating HubSpot notes...")
                note_file = hubnote.run(client_row, client_folder)
                if note_file:
                    results['stages']['hubnote'] = {
                        'status': 'success',
                        'file': str(note_file)
                    }
                    logger.info(f"    [OK] HubSpot notes created: {Path(note_file).name}")
                else:
                    results['stages']['hubnote'] = {'status': 'failed', 'reason': 'Note creation failed'}
                    logger.info(f"    [FAILED] HubSpot note creation failed")
            except Exception as e:
                results['stages']['hubnote'] = {'status': 'error', 'error': str(e)}
                logger.error(f"    [ERROR] HubSpot notes failed: {e}")
        else:
            logger.info(f"  Stage 7: HubSpot notes - SKIPPED")
            

        
        logger.info(f"  [DONE] Completed processing for {client_id}")
        
    except Exception as e:
        results['status'] = 'error'
        results['error'] = str(e)
        logger.error(f"  [FAILED] Failed to process {client_id}: {e}")
    
    return results

def parse_stages(stages_arg):
    """Parse the stages argument and return enabled stages."""
    if not stages_arg:
        # Default: all stages
        return set(AVAILABLE_STAGES.keys())
    
    if stages_arg.lower() == 'all':
        return set(AVAILABLE_STAGES.keys())
    
    # Parse comma-separated list
    requested = set(s.strip().lower() for s in stages_arg.split(','))
    
    # Validate stages
    valid_stages = set()
    invalid_stages = []
    
    for stage in requested:
        if stage in AVAILABLE_STAGES:
            valid_stages.add(stage)
        else:
            invalid_stages.append(stage)
    
    if invalid_stages:
        print(f"Warning: Invalid stages will be ignored: {', '.join(invalid_stages)}")
        print(f"Available stages: {', '.join(AVAILABLE_STAGES.keys())}")
    
    return valid_stages

def main():
    """Main pipeline function."""
    
    # Set up argument parser
    parser = argparse.ArgumentParser(
        description='Run the client processing pipeline with configurable stages',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Available stages:
{chr(10).join(f'  {name:10} - {desc}' for name, desc in AVAILABLE_STAGES.items())}

Examples:
  python pipeline.py data.csv                    # Run all stages
  python pipeline.py data.csv --stages summary   # Run only summary
  python pipeline.py data.csv --stages summary,scrape  # Run summary and scrape
  python pipeline.py data.csv --exclude hubspot  # Run all except hubspot
  python pipeline.py data.csv --only-new         # Skip existing client folders
        """
    )
    
    parser.add_argument(
        'csv_file',
        nargs='?',
        help='Path to the CSV file containing client data'
    )
    
    parser.add_argument(
        '--stages',
        help='Comma-separated list of stages to run (default: all)'
    )
    
    parser.add_argument(
        '--exclude',
        help='Comma-separated list of stages to exclude'
    )
    
    parser.add_argument(
        '--only-new',
        action='store_true',
        help='Skip clients that already have folders'
    )
    
    parser.add_argument(
        '--output',
        default='client_data',
        help='Output directory (default: client_data)'
    )
    
    parser.add_argument(
        '--max-clients',
        type=int,
        help='Maximum number of clients to process'
    )
    
    parser.add_argument(
        '--start-from',
        type=int,
        default=1,
        help='Start from row N in the CSV (default: 1)'
    )
    
    args = parser.parse_args()
    
    # Get CSV file
    csv_file = args.csv_file or os.getenv('CSV_FILE_PATH')
    
    if not csv_file:
        parser.error("No CSV file specified. Use: python pipeline.py <csv_file>")
    
    if not Path(csv_file).exists():
        parser.error(f"CSV file not found: {csv_file}")
    
    # Determine which stages to run
    if args.exclude:
        # Start with all stages, then remove excluded ones
        enabled_stages = set(AVAILABLE_STAGES.keys())
        excluded = set(s.strip().lower() for s in args.exclude.split(','))
        enabled_stages -= excluded
    else:
        # Use specified stages or default to all
        enabled_stages = parse_stages(args.stages)
    
    if not enabled_stages:
        parser.error("No stages to run. Check your --stages or --exclude arguments.")
    
    # Set up logging
    logger = setup_logging()
    
    logger.info("=" * 60)
    logger.info("Starting Pipeline - Row by Row Processing")
    logger.info(f"CSV File: {csv_file}")
    logger.info(f"Output Directory: {args.output}")
    logger.info(f"Enabled Stages: {', '.join(sorted(enabled_stages))}")
    if args.only_new:
        logger.info("Mode: Only processing new clients")
    if args.max_clients:
        logger.info(f"Max Clients: {args.max_clients}")
    if args.start_from > 1:
        logger.info(f"Starting from row: {args.start_from}")
    logger.info("=" * 60)
    
    # Track overall statistics
    stats = {
        'total': 0,
        'processed': 0,
        'successful': 0,
        'failed': 0,
        'skipped': 0
    }
    
    # Process each row in the CSV
    try:
        with open(csv_file, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            
            for row_num, client_row in enumerate(reader, start=1):
                # Skip rows before start_from
                if row_num < args.start_from:
                    continue
                
                # Check max_clients limit
                if args.max_clients and stats['processed'] >= args.max_clients:
                    logger.info(f"Reached maximum client limit ({args.max_clients})")
                    break
                
                stats['total'] += 1
                
                # Check if should skip existing
                if args.only_new:
                    client_id = client_row.get('client_id', '').strip()
                    client_folder = Path(args.output) / client_id
                    if client_folder.exists():
                        logger.info(f"Skipping existing client: {client_id}")
                        stats['skipped'] += 1
                        continue
                
                logger.info(f"\n--- Row {row_num} ---")
                stats['processed'] += 1
                
                # Process this client through selected stages
                result = process_client(client_row, logger, enabled_stages)
                
                # Update statistics
                if result['status'] == 'success':
                    stats['successful'] += 1
                elif result['status'] == 'skipped':
                    stats['skipped'] += 1
                else:
                    stats['failed'] += 1
        
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        sys.exit(1)
    
    # Print summary
    logger.info("\n" + "=" * 60)
    logger.info("Pipeline Complete")
    logger.info("=" * 60)
    logger.info(f"Total rows in CSV: {stats['total']}")
    logger.info(f"Clients processed: {stats['processed']}")
    logger.info(f"Successful: {stats['successful']}")
    logger.info(f"Failed: {stats['failed']}")
    logger.info(f"Skipped: {stats['skipped']}")
    
    # Calculate success rate
    if stats['processed'] > 0:
        success_rate = (stats['successful'] / stats['processed']) * 100
        logger.info(f"Success rate: {success_rate:.1f}%")
    
    logger.info("=" * 60)

if __name__ == "__main__":
    main()