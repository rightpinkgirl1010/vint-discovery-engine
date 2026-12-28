# Resale Live Finder

This Flask + pandas application combines authorized live listings from Poshmark,
Mercari, Depop, Vinted, and Facebook Marketplace. It does not create or display
sample listings. Provider access, blocking, and result quality are reported by
the source status panel.

## Requirements

- Python 3.10 or newer
- Network access
- An Apify account token for Poshmark, Mercari, Depop, and Vinted
- A SearchAPI.io account key for Facebook Marketplace

## Setup

```bash
cd resale_live_app
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `.env`:

```dotenv
APIFY_TOKEN=your_apify_token
SEARCHAPI_KEY=your_searchapi_key
FACEBOOK_LOCATION=frederick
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

## API keys

- Create an Apify token in your Apify account settings and keep it private.
- Create a SearchAPI.io key in your SearchAPI.io account and keep it private.
- `.env` is ignored by Git. Never put a key in HTML, JavaScript, `app.py`,
  commit history, screenshots, or chat logs.
- The backend sends keys in server-side API requests only.

## Integrations

The backend calls:

- Apify actor `brilliant_gum/reseller-market-scraper` for Poshmark, Mercari,
  Depop, and Vinted.
- SearchAPI.io `facebook_marketplace` for Facebook Marketplace.

No integration is reported as working unless the provider returns usable listing
records. `not_configured`, `empty_or_blocked`, and `error` are shown separately.
Marketplace access may change, and login/CAPTCHA restrictions must be respected.
The app does not bypass access controls.

Use `FACEBOOK_LOCATION` for the SearchAPI.io Facebook location parameter.

## Costs

Apify and SearchAPI.io generally use paid usage credits after free/trial limits.
Check their current pricing and actor cost calculation before running. Apify
can also charge for actor compute and proxy usage. SearchAPI.io charges based on
returned API searches. The app makes one Facebook search and one Apify actor run
per website search.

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
