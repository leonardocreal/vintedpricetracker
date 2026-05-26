from __future__ import annotations

import csv
from pathlib import Path

from .models import Listing

CSV_FIELDS = ["title", "price", "currency", "URL", "date scraped", "status/sold indicator"]


def save_listings_csv(listings: list[Listing], output_path: str | Path) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for listing in listings:
            writer.writerow(
                {
                    "title": listing.title,
                    "price": "" if listing.price is None else listing.price,
                    "currency": listing.currency,
                    "URL": listing.url,
                    "date scraped": listing.date_scraped,
                    "status/sold indicator": listing.status,
                }
            )

    return path


def load_listings_csv(input_path: str | Path) -> list[Listing]:
    path = Path(input_path)
    listings: list[Listing] = []

    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            title = row.get("title", "")
            price_raw = row.get("price", "")
            price = parse_float(price_raw)
            currency = row.get("currency", "")
            url = row.get("URL") or row.get("url", "")
            date_scraped = row.get("date scraped") or row.get("date_scraped", "")
            status = row.get("status/sold indicator") or row.get("status", "")
            listings.append(
                Listing(
                    title=title,
                    price=price,
                    currency=currency,
                    url=url,
                    date_scraped=date_scraped,
                    status=status,
                )
            )

    return listings


def parse_float(value: object) -> float | None:
    if value is None:
        return None
    text = str(value).strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None
