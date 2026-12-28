# Resale Live Finder

This Flask + pandas application is now in $0 manual-search mode. Paid automated scrapers and search APIs are disabled. It retains marketplace search links, filtering, CSV export, and local comparison workflows; it does not fabricate listings.

## Requirements

- Python 3.10 or newer
- Network access

## Setup

```bash
cd resale_live_app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Start the app:

```bash
python app.py
```

Open `http://127.0.0.1:5000`.

You can instead export environment variables:

```bash
export APIFY_TOKEN='your_apify_token'
export SEARCHAPI_KEY='your_searchapi_key'
export FACEBOOK_LOCATION='frederick'
python app.py
```

## $0 operating policy

Automated Apify and SearchAPI.io calls are disabled in code, and their SDK dependency has been removed. Do not add a paid API, paid scraper, proxy pool, metered search endpoint, or subscription service to this project. Use the built-in marketplace search links and free public sources instead. No credentials are needed for this app's manual-search mode.

## Features

- Live provider calls with no fake fallback data
- Title, description, price, currency, image, and listing URL collection
- Pandas cleaning and currency parsing
- Deduplication by listing URL
- Marketplace, brand, category, and numeric price filters
- CSV export of currently filtered listings
- Individual provider status and error details
- Marketplace search links for manual verification

## Verification

Run unit tests:

```bash
python -m unittest discover -s tests -v
```

Check provider configuration without making searches:

```bash
curl http://127.0.0.1:5000/api/health
```

To test a real search, add valid keys to `.env`, then open the website and search
for a common clothing term. Confirm at least one row and open the source listing
URL. A source status of `ok` means that source returned usable records; it does
not guarantee every marketplace or actor field.

## Public deployment

Before deploying publicly, add authentication and rate limiting, use a production
WSGI server such as Gunicorn, provide environment variables through the host
secret manager, and review provider terms and data retention rules.
