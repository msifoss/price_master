#!/usr/bin/env python3
"""
scrapee.py - Website Scraper Module
Scrapes client websites with detailed logging.
"""

import csv
import os
import sys
import logging
import time
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse, urljoin
from html import unescape
import json
import traceback

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: Required packages not installed.")
    print("Please run: pip install requests beautifulsoup4")
    sys.exit(1)

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class WebsiteScraper:
    """Website scraper with detailed logging."""
    
    def __init__(self, domain, max_pages=10, client_id=None):
        """Initialize the scraper."""
        self.client_id = client_id
        self.domain = self._clean_domain(domain)
        self.max_pages = max_pages
        self.visited_urls = set()
        self.scraped_data = []
        self.errors = []
        
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def _clean_domain(self, domain):
        """Clean and validate domain URL."""
        if not domain:
            return None
        
        domain = domain.strip()
        if not domain.startswith(('http://', 'https://')):
            # Try https first
            domain = f'https://{domain}'
        
        parsed = urlparse(domain)
        return f"{parsed.scheme}://{parsed.netloc}"
    
    def scrape_with_logging(self):
        """Scrape website with detailed logging."""
        results = {
            'success': False,
            'pages_scraped': 0,
            'data': [],
            'errors': [],
            'url_tested': self.domain
        }
        
        if not self.domain:
            results['errors'].append("No valid domain provided")
            return results
        
        logging.info(f"Starting scrape of {self.domain}")
        
        # Try HTTPS first, then HTTP if it fails
        urls_to_try = [self.domain]
        if self.domain.startswith('https://'):
            urls_to_try.append(self.domain.replace('https://', 'http://'))
        
        page_scraped = False
        for url in urls_to_try:
            try:
                logging.info(f"Attempting to connect to: {url}")
                response = self.session.get(url, timeout=10, allow_redirects=True)
                
                # Log response details
                logging.info(f"Response status: {response.status_code}")
                logging.info(f"Final URL after redirects: {response.url}")
                
                if response.status_code == 200:
                    # Update domain if redirected
                    if response.url != url:
                        self.domain = self._clean_domain(response.url)
                        logging.info(f"Domain updated to: {self.domain}")
                    
                    # Parse the page
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # Remove scripts and styles
                    for element in soup(['script', 'style', 'noscript']):
                        element.decompose()
                    
                    # Get title
                    title = soup.find('title')
                    title = title.get_text(strip=True) if title else 'No title'
                    
                    # Get all text
                    text = soup.get_text(separator=' ', strip=True)
                    
                    # Clean text
                    text = re.sub(r'\s+', ' ', text)
                    
                    # Log content details
                    logging.info(f"Page title: {title}")
                    logging.info(f"Content length: {len(text)} characters")
                    
                    if len(text) > 100:  # Only save if meaningful content
                        page_data = {
                            'url': response.url,
                            'title': title,
                            'content': text[:10000],  # Limit content length
                            'full_length': len(text)
                        }
                        results['data'].append(page_data)
                        results['pages_scraped'] += 1
                        page_scraped = True
                        
                        # Try to find and scrape a few more pages
                        links = self._extract_links(soup, response.url)
                        logging.info(f"Found {len(links)} links on the page")
                        
                        # If this looks like an old-style website with minimal content on homepage
                        if len(text) < 500 and len(links) > 0:
                            logging.info("Homepage has minimal content, likely old-style site with navigation images")
                        
                        # Scrape up to 5 more pages
                        for link in links[:5]:
                            if results['pages_scraped'] >= self.max_pages:
                                break
                            
                            try:
                                time.sleep(0.5)  # Be polite
                                logging.info(f"Scraping additional page: {link}")
                                
                                sub_response = self.session.get(link, timeout=10)
                                if sub_response.status_code == 200:
                                    sub_soup = BeautifulSoup(sub_response.text, 'html.parser')
                                    
                                    # Remove scripts and styles
                                    for element in sub_soup(['script', 'style', 'noscript']):
                                        element.decompose()
                                    
                                    sub_title = sub_soup.find('title')
                                    sub_title = sub_title.get_text(strip=True) if sub_title else 'No title'
                                    
                                    sub_text = sub_soup.get_text(separator=' ', strip=True)
                                    sub_text = re.sub(r'\s+', ' ', sub_text)
                                    
                                    if len(sub_text) > 100:
                                        results['data'].append({
                                            'url': link,
                                            'title': sub_title,
                                            'content': sub_text[:10000],
                                            'full_length': len(sub_text)
                                        })
                                        results['pages_scraped'] += 1
                                        logging.info(f"Successfully scraped: {link}")
                                
                            except Exception as e:
                                logging.warning(f"Failed to scrape {link}: {str(e)}")
                        
                        results['success'] = True
                        break
                    else:
                        error_msg = f"Page has insufficient content ({len(text)} chars)"
                        logging.warning(error_msg)
                        results['errors'].append(error_msg)
                
                else:
                    error_msg = f"HTTP {response.status_code} error for {url}"
                    logging.warning(error_msg)
                    results['errors'].append(error_msg)
                    
            except requests.exceptions.Timeout:
                error_msg = f"Timeout connecting to {url}"
                logging.warning(error_msg)
                results['errors'].append(error_msg)
                
            except requests.exceptions.ConnectionError as e:
                error_msg = f"Connection error for {url}: {str(e)}"
                logging.warning(error_msg)
                results['errors'].append(error_msg)
                
            except Exception as e:
                error_msg = f"Unexpected error for {url}: {str(e)}"
                logging.error(error_msg)
                logging.error(traceback.format_exc())
                results['errors'].append(error_msg)
        
        if not page_scraped:
            results['errors'].append("Could not scrape any content from the website")
        
        return results
    
    def _extract_links(self, soup, base_url):
        """Extract valid links from the page, including old-style image map links."""
        links = []
        base_parsed = urlparse(base_url)
        
        # First, try standard link extraction
        all_links = soup.find_all('a', href=True)
        logging.info(f"Found {len(all_links)} total <a> tags with href attributes")
        
        for link in all_links:
            href = link.get('href', '').strip()
            
            # Skip empty, anchor, javascript, mailto, tel links
            if not href or href.startswith(('#', 'javascript:', 'mailto:', 'tel:')):
                continue
            
            # Build absolute URL
            if href.startswith('http'):
                full_url = href
            elif href.startswith('/'):
                full_url = f"{base_parsed.scheme}://{base_parsed.netloc}{href}"
            else:
                # For relative URLs like page001.html
                full_url = urljoin(base_url, href)
            
            # Only include same-domain links
            parsed = urlparse(full_url)
            if parsed.netloc == base_parsed.netloc or parsed.netloc == '':
                # Don't skip HTML files for old sites
                if not any(full_url.lower().endswith(ext) for ext in ['.pdf', '.jpg', '.jpeg', '.png', '.gif', '.zip', '.doc', '.docx', '.xls']):
                    links.append(full_url)
                    logging.debug(f"Added link: {href} -> {full_url}")
        
        # Special handling for old-style sites with page001.html, page002.html pattern
        # These are VERY common in old Dreamweaver sites
        if len(links) > 0:
            # Check if we have the old page pattern
            page_pattern_found = any('page' in link.lower() and '.html' in link.lower() for link in links)
            if page_pattern_found:
                logging.info("Detected old-style Dreamweaver/FrontPage site with page###.html pattern")
                
                # Try to find all page files by pattern
                # If we found page002.html, also try page001, page003, etc.
                for i in range(1, 10):  # Check for page001.html through page009.html
                    page_url = urljoin(base_url, f"page{i:03d}.html")
                    if page_url not in links:
                        links.append(page_url)
                        logging.debug(f"Added pattern-based link: page{i:03d}.html")
        
        # Additional detection for image-based navigation
        # Look for links with onmouseover attributes (classic image rollover navigation)
        image_nav_links = soup.find_all('a', onmouseover=True)
        if image_nav_links:
            logging.info(f"Found {len(image_nav_links)} image-based navigation links (with onmouseover)")
            for link in image_nav_links:
                href = link.get('href', '').strip()
                if href and not href.startswith(('#', 'javascript:', 'mailto:')):
                    full_url = urljoin(base_url, href)
                    if full_url not in links:
                        links.append(full_url)
                        logging.debug(f"Added image nav link: {href}")
        
        # If still very few links, try regex pattern matching as last resort
        if len(links) < 3:
            logging.info("Very few links found, trying regex pattern matching...")
            html_text = str(soup)
            
            # Look for any .html or .htm files mentioned
            html_pattern = re.findall(r'(?:href=["\']?)([^"\'\s>]*\.html?)', html_text, re.IGNORECASE)
            if html_pattern:
                logging.info(f"Found {len(html_pattern)} HTML files via regex")
                for page_link in html_pattern:
                    if not page_link.startswith(('http://', 'https://', 'mailto:', 'javascript:')):
                        full_url = urljoin(base_url, page_link)
                        if full_url not in links:
                            links.append(full_url)
                            logging.debug(f"Added regex-found link: {page_link}")
        
        # Return unique links, prioritizing numbered pages
        unique_links = list(set(links))
        
        # Sort to prioritize page001, page002, etc.
        def sort_key(url):
            if 'page001' in url or 'home' in url.lower() or 'index' in url.lower():
                return 0
            elif 'page002' in url or 'about' in url.lower():
                return 1
            elif 'page003' in url or 'services' in url.lower():
                return 2
            elif 'page' in url.lower():
                # Extract page number if possible
                match = re.search(r'page(\d+)', url.lower())
                if match:
                    return int(match.group(1))
            return 999
        
        unique_links.sort(key=sort_key)
        
        logging.info(f"Total unique links extracted: {len(unique_links)}")
        if unique_links:
            logging.info(f"First few links: {unique_links[:5]}")
        
        return unique_links

def run(client, folder):
    """
    Pipeline interface function with detailed logging.
    
    Args:
        client: Dictionary containing client data from CSV row
        folder: Path to the client's folder
    
    Returns:
        Path to the created file or None
    """
    client_id = client.get('client_id', '')
    website = client.get('website', '').strip()
    
    if not client_id:
        raise ValueError("Missing client_id")
    
    if not website:
        logging.info(f"No website for client {client_id}, skipping scraping")
        return None
    
    logging.info(f"[SCRAPER] Starting scrape for client {client_id}: {website}")
    
    try:
        # Ensure folder exists
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        
        # Create scraper and get data
        scraper = WebsiteScraper(website, max_pages=5, client_id=client_id)
        results = scraper.scrape_with_logging()
        
        # Always create an output file, even if scraping failed
        timestamp = datetime.now().strftime('%Y%m%d')
        filename = f"{client_id}-{timestamp}-webscrape.txt"
        filepath = folder / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(f"# Website Scraping Report for Client: {client_id}\n")
            f.write(f"# Website: {website}\n")
            f.write(f"# Attempted URL: {results['url_tested']}\n")
            f.write(f"# Scraped on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"# Status: {'SUCCESS' if results['success'] else 'FAILED'}\n")
            f.write(f"# Pages scraped: {results['pages_scraped']}\n")
            
            if results['errors']:
                f.write(f"# Errors encountered: {len(results['errors'])}\n")
                f.write("\n## ERRORS:\n")
                for error in results['errors']:
                    f.write(f"  - {error}\n")
            
            f.write("=" * 80 + "\n\n")
            
            if results['data']:
                for idx, page in enumerate(results['data'], 1):
                    f.write(f"\n## Page {idx}: {page['title']}\n")
                    f.write(f"URL: {page['url']}\n")
                    f.write(f"Content length: {page['full_length']} characters\n\n")
                    f.write(f"{page['content']}\n")
                    f.write("\n" + "=" * 80 + "\n")
            else:
                f.write("\n## NO CONTENT SCRAPED\n\n")
                f.write("The scraper was unable to retrieve any content from the website.\n")
                f.write("Please check the errors above and verify the URL is correct.\n")
                f.write("\nPossible issues:\n")
                f.write("  - Website may be down or unreachable\n")
                f.write("  - URL may be incorrect or outdated\n")
                f.write("  - Website may block automated requests\n")
                f.write("  - Website may require JavaScript (not supported by this scraper)\n")
        
        if results['success']:
            logging.info(f"[SCRAPER] Success! Scraped {results['pages_scraped']} pages for {client_id}")
        else:
            logging.warning(f"[SCRAPER] Failed to scrape content for {client_id}. Check output file for details.")
        
        return filepath
            
    except Exception as e:
        logging.error(f"[SCRAPER] Critical error for {client_id}: {str(e)}")
        logging.error(traceback.format_exc())
        
        # Still try to create an error report file
        try:
            timestamp = datetime.now().strftime('%Y%m%d')
            filename = f"{client_id}-{timestamp}-webscrape.txt"
            filepath = folder / filename
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(f"# Website Scraping Report for Client: {client_id}\n")
                f.write(f"# Website: {website}\n")
                f.write(f"# Status: CRITICAL ERROR\n")
                f.write(f"# Error: {str(e)}\n")
                f.write("=" * 80 + "\n\n")
                f.write("A critical error occurred during scraping.\n")
                f.write(f"Error details: {str(e)}\n")
            
            return filepath
        except:
            return None

def process_csv_file(csv_filepath, output_dir="client_data", max_clients=None):
    """
    Process CSV file - for standalone use only.
    """
    success_count = 0
    error_count = 0
    skipped_count = 0
    
    with open(csv_filepath, 'r', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        
        for row_num, row in enumerate(reader, start=1):
            if max_clients and success_count >= max_clients:
                break
            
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
                
                # Run scraping
                result = run(row, client_dir)
                
                if result:
                    print(f"[OK] Scraped: {client_id}")
                    success_count += 1
                else:
                    print(f"[WARN] Issues with: {client_id}")
                    error_count += 1
                
                # Delay between clients
                time.sleep(1)
                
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
        description='Scrape websites for clients'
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
    
    print(f"Processing: {csv_filepath}")
    print("=" * 60)
    
    success, errors, skipped = process_csv_file(csv_filepath, args.output)
    
    print("=" * 60)
    print(f"Complete - Success: {success}, Skipped: {skipped}, Errors: {errors}")
    
    sys.exit(0 if errors == 0 else 1)

if __name__ == "__main__":
    main()