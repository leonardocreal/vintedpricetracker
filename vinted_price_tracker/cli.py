from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from .scraper import SearchOptions, VintedScraperError, scrape_sold_listings
from .stats import calculate_price_stats
from .storage import load_listings_csv, save_listings_csv


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.import_csv:
        listings = load_listings_csv(args.import_csv)
        output_path = None
    else:
        options = SearchOptions(
            query=args.query,
            country=args.country,
            brand=args.brand,
            size=args.size,
            search_url=args.search_url,
            required_title_terms=args.require_title,
            excluded_title_terms=args.exclude_title,
            max_listings=args.max_listings,
            min_delay=args.min_delay,
            max_delay=args.max_delay,
            headless=not args.show_browser,
            proxy_server=args.proxy,
            proxy_username=args.proxy_username,
            proxy_password=args.proxy_password,
        )
        try:
            listings = asyncio.run(scrape_sold_listings(options))
        except VintedScraperError as exc:
            print(f"Scraping limitation: {exc}")
            print("Use --import-csv with a manually exported CSV to calculate prices without scraping.")
            raise SystemExit(2) from exc

        output_path = save_listings_csv(listings, args.output)

    stats = calculate_price_stats(listings)
    if output_path:
        print(f"Saved listings: {output_path}")

    if not stats:
        print("No valid prices found.")
        raise SystemExit(1)

    currency = next((listing.currency for listing in listings if listing.currency), "")
    print()
    print("Sold price statistics")
    print(f"Listings used: {stats.count}")
    print(f"Average: {format_money(stats.average, currency)}")
    print(f"Median: {format_money(stats.median, currency)}")
    print(f"Lowest: {format_money(stats.lowest, currency)}")
    print(f"Highest: {format_money(stats.highest, currency)}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Track average sold prices for Vinted listings.")
    parser.add_argument("query", nargs="?", default="", help="Product/search query, e.g. 'Nike TN black size 42'.")
    parser.add_argument("--country", default="pt", help="Market code, e.g. pt, fr, de, es, uk, us.")
    parser.add_argument("--brand", help="Optional brand text to add to the query.")
    parser.add_argument("--size", help="Optional size text to add to the query.")
    parser.add_argument("--search-url", help="Use an existing Vinted /catalog search URL instead of building one.")
    parser.add_argument("--require-title", help="Comma-separated title terms that every listing title must contain.")
    parser.add_argument("--exclude-title", help="Comma-separated title terms that listing titles must not contain.")
    parser.add_argument("--max-listings", type=int, default=50, help="Maximum listings to analyze.")
    parser.add_argument("--min-delay", type=float, default=2.0, help="Minimum random delay between page reads.")
    parser.add_argument("--max-delay", type=float, default=5.0, help="Maximum random delay between page reads.")
    parser.add_argument("--proxy", help="Optional proxy server, e.g. http://host:port or socks5://host:port.")
    parser.add_argument("--proxy-username", help="Optional proxy username.")
    parser.add_argument("--proxy-password", help="Optional proxy password.")
    parser.add_argument("--show-browser", action="store_true", help="Run Playwright with a visible browser.")
    parser.add_argument("--output", default="data/vinted_listings.csv", help="CSV path for scraped listings.")
    parser.add_argument("--import-csv", type=Path, help="Skip scraping and calculate stats from a CSV file.")
    return parser


def format_money(value: float, currency: str) -> str:
    return f"{value:.2f} {currency}".strip()


if __name__ == "__main__":
    main()
