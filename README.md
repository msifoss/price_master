# Price Master - Client Intelligence Pipeline

A Python-based automation pipeline for processing client data, generating personalized pricing letters, and managing HubSpot CRM interactions.

## Overview

Price Master processes client data through configurable stages to:
- Generate client summaries and insights
- Scrape and analyze client websites
- Fetch HubSpot engagement history
- Analyze technology stacks using BuiltWith
- Generate AI-powered knowledge bases
- Create personalized pricing letters
- Automatically update HubSpot with notes

## Features

- **Modular Pipeline**: Run all stages or select specific ones
- **HubSpot Integration**: Automatic CRM updates and data fetching
- **AI-Powered Analysis**: Uses OpenAI for intelligent content generation
- **PDF Letter Generation**: Creates professional personalized letters with reportlab
- **Technology Profiling**: Identifies client technology stacks via BuiltWith
- **Batch Processing**: Process multiple clients from CSV input

## Available Pipeline Stages

| Stage | Description |
|-------|-------------|
| `summary` | Client summary generation |
| `scrape` | Website scraping and content extraction |
| `hubspot` | HubSpot engagement data fetching |
| `builtwith` | Technology stack analysis |
| `knowledge` | AI-generated knowledge base creation |
| `letter` | Personalized letter generation |
| `hubnote` | HubSpot note creation and updates |

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd price_master
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp ".env sample" .env
```

Edit `.env` and add your API keys:
```
CSV_FILE_PATH=path/to/your/clients.csv
HUBSPOT_ACCESS_TOKEN=your_hubspot_token
BUILTWITH_API_KEY=your_builtwith_key
OPENAI_API_KEY=your_openai_key
```

## Usage

### Run Full Pipeline
```bash
python pipeline.py
```

### Run Specific Stages
```bash
python pipeline.py --stages summary,scrape,knowledge
```

### Individual Module Usage
```bash
python letter.py          # Generate letters with PDF output
python emailstatus.py     # Check email delivery status
python looky.py           # Search and analyze data
python staples.py         # Batch processing utilities
```

## Output Structure

The pipeline generates organized output for each client:

```
client_data/
└── CLIENT_ID/
    ├── CLIENT_ID-YYYYMMDD-client_summary.txt
    ├── CLIENT_ID-YYYYMMDD-webscrape.txt
    ├── CLIENT_ID-YYYYMMDD-hubspot_notes.txt
    ├── CLIENT_ID-YYYYMMDD-builtwith-cost.txt
    ├── CLIENT_ID-YYYYMMDD-knowledge-public.txt
    ├── CLIENT_ID-YYYYMMDD-knowledge-private.txt
    └── CLIENT_ID-YYYYMMDD-letter.txt
```

## Core Modules

- **pipeline.py** - Main orchestrator for multi-stage client processing
- **cs.py** - Client summary generation
- **scrapee.py** - Website scraping and content extraction
- **hubby.py** - HubSpot engagement data fetcher
- **builtwith.py** - Technology stack analysis
- **knowledge.py** - AI-powered knowledge base generator
- **letter.py** - Personalized letter creation with PDF export
- **hubnote.py** - HubSpot note creator
- **hubemail.py** - HubSpot email management
- **emailstatus.py** - Email delivery status tracking
- **looky.py** - Data search and analysis
- **staples.py** - Batch processing utilities
- **pdfme.py** - PDF generation utilities

## Requirements

- Python 3.8+
- OpenAI API access
- HubSpot API access
- BuiltWith API key
- CSV file with client data

## CSV Input Format

Your input CSV should include columns such as:
- `client_id` - Unique client identifier
- `company_name` - Client company name
- `website` - Client website URL
- Additional fields as needed by specific stages

## Security Notes

- Never commit `.env` files or API keys
- Client data directories are excluded from version control
- Keep logs and generated files local only

## License

Proprietary - Internal use only
