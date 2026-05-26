# Vinted Sold Price Tracker

A small Python app for estimating sold prices for a Vinted product search. Enter a query such as `Nike TN black size 42` or `Carhartt Detroit jacket`; the app tries to collect publicly visible listing data, saves the listings to CSV, and calculates average, median, lowest, highest, and count.

## Important limitation

Vinted often changes its frontend, rate limits automation, and may not expose sold listings consistently in public search pages. This app only collects publicly visible data and uses polite delays. If Vinted blocks scraping or sold listings are not visible, use the manual CSV import fallback.

The scraper includes `status_ids[]=2`, which is commonly used to request sold listings, but Vinted may ignore or block it depending on market, cookies, A/B tests, or login requirements. Treat results as an estimate and verify samples manually.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Streamlit app

```bash
streamlit run app.py
```

Then open the local URL printed by Streamlit. You can:

- enter a search query
- paste an existing Vinted `/catalog` search link instead
- choose a country/market
- add optional brand and size text
- choose the max number of listings
- optionally require or exclude title terms to remove bad matches from broad/faceted Vinted results
- route Playwright through an optional proxy
- view summary stats and a price distribution chart
- export the results as CSV

## CLI usage

Scrape public Vinted data:

```bash
python -m vinted_price_tracker.cli "Carhartt Detroit jacket" --country pt --max-listings 50 --output data/carhartt.csv
```

Show the browser while scraping:

```bash
python -m vinted_price_tracker.cli "Nike TN black size 42" --country fr --show-browser
```

Analyze an existing Vinted search link:

```bash
python -m vinted_price_tracker.cli --search-url "https://www.vinted.pt/catalog?search_text=carhartt%20detroit&status_ids[]=2"
```

Filter broad Vinted results by title:

```bash
python -m vinted_price_tracker.cli --search-url "https://www.vinted.pt/catalog?catalog[]=3661&brand_ids[]=54661&brand_collection_ids[]=4044&status_ids[]=2" --require-title "iphone 12" --exclude-title "iphone 11, case, box"
```

Use a proxy:

```bash
python -m vinted_price_tracker.cli "Nike TN black size 42" --country fr --proxy "http://127.0.0.1:8080"
```

Use an authenticated proxy:

```bash
python -m vinted_price_tracker.cli "Nike TN black size 42" --proxy "http://proxy.example:8000" --proxy-username "$PROXY_USER" --proxy-password "$PROXY_PASS"
```

SOCKS note: Chromium/Playwright supports unauthenticated SOCKS proxies such as `socks5://127.0.0.1:1080`, but it does not support username/password authentication for SOCKS proxies. If your proxy requires credentials, use an HTTP or HTTPS proxy.

Use manual CSV import instead of scraping:

```bash
python -m vinted_price_tracker.cli --import-csv data/example_manual_import.csv
```

## CSV format

Scraped and imported CSV files use these columns:

```text
title,price,currency,URL,date scraped,status/sold indicator
```

Example:

```csv
title,price,currency,URL,date scraped,status/sold indicator
Carhartt Detroit Jacket black,120,€,https://www.vinted.pt/items/example-1,2026-05-26T12:00:00+00:00,sold
```

## Project structure

```text
vinted_price_tracker/
  cli.py        # command line interface
  models.py     # listing dataclass
  parser.py     # HTML/listing parsing helpers
  scraper.py    # Playwright browser automation
  stats.py      # average, median, min, max calculations
  storage.py    # CSV save/load helpers
app.py          # Streamlit web UI
tests/          # basic unit tests
```

## Responsible scraping notes

- The app uses Playwright and random delays between page reads.
- It caps the number of listings collected.
- It scrapes only data visible in the public page HTML.
- It does not bypass login, captchas, paywalls, or private data.
- Proxy support is intended for legitimate network routing, not for aggressive scraping or bypassing access controls.
- If the site blocks access, the app stops and explains the manual CSV fallback.
