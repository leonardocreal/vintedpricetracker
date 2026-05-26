from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from bs4.element import Tag

from .models import Listing

PRICE_TEXT_RE = re.compile(
    r"(?:(?P<prefix_currency>€|£|USD|EUR|GBP|zł|Kč|kr)\s*(?P<prefix_amount>\d+(?:[.,]\d{1,2})?)"
    r"|(?P<suffix_amount>\d+(?:[.,]\d{1,2})?)\s*(?P<suffix_currency>€|£|USD|EUR|GBP|zł|Kč|kr))",
    re.IGNORECASE,
)
SOLD_WORDS = ("sold", "vendu", "verkauft", "vendido", "sprzedane", "myyty", "såld", "solds")


def parse_price(text: str) -> tuple[float | None, str]:
    normalized = " ".join(text.split())
    match = PRICE_TEXT_RE.search(normalized)
    if not match:
        return None, ""

    amount = (match.group("prefix_amount") or match.group("suffix_amount") or "").replace(",", ".")
    currency = match.group("prefix_currency") or match.group("suffix_currency") or ""
    try:
        return float(amount), currency
    except ValueError:
        return None, currency


def status_from_text(text: str) -> str:
    lowered = text.lower()
    return "sold" if any(word in lowered for word in SOLD_WORDS) else ""


def parse_listings_from_html(html: str, base_url: str) -> list[Listing]:
    soup = BeautifulSoup(html, "html.parser")
    listings: list[Listing] = []
    seen_urls: set[str] = set()

    for anchor in soup.select('a[href*="/items/"]'):
        href = anchor.get("href")
        if not href:
            continue

        container = nearest_card(anchor)
        if container is None:
            continue

        url = urljoin(base_url, href.split("?")[0])
        if url in seen_urls:
            continue
        seen_urls.add(url)

        text = container.get_text(" ", strip=True)
        price, currency = extract_price(container, text)
        title = extract_title(anchor, container, text)
        status = status_from_text(text)

        if title or price is not None:
            listings.append(
                Listing.create(
                    title=title or "Untitled Vinted listing",
                    price=price,
                    currency=currency,
                    url=url,
                    status=status,
                )
            )

    return listings


def extract_price(container: Tag | None, fallback_text: str) -> tuple[float | None, str]:
    if container:
        price_texts = []
        for selector in (
            '[data-testid*="price"]',
            '[class*="price"]',
            '[data-testid*="item-box"]',
        ):
            price_texts.extend(element.get_text(" ", strip=True) for element in container.select(selector))

        for text in price_texts:
            price, currency = parse_price(text)
            if price is not None:
                return price, currency

    return parse_price(fallback_text)


def nearest_card(anchor) -> object | None:
    for parent in anchor.parents:
        if not getattr(parent, "name", None):
            continue
        classes = " ".join(parent.get("class", []))
        data_testid = parent.get("data-testid", "")

        if "horizontal-scroll" in classes or data_testid.startswith("closet-item-"):
            return None
        if data_testid == "grid-item" or "feed-grid__item" in classes:
            return parent

    return None


def extract_title(anchor, container, fallback_text: str) -> str:
    for source in (anchor, container):
        if not source:
            continue
        for attr in ("title", "aria-label"):
            value = source.get(attr)
            if value:
                return clean_title(str(value))
        image = source.select_one("img[alt]") if hasattr(source, "select_one") else None
        if image and image.get("alt"):
            return clean_title(str(image.get("alt")))

    cleaned = PRICE_TEXT_RE.sub("", fallback_text).strip(" -|")
    return clean_title(cleaned[:140])


def clean_title(value: str) -> str:
    title = " ".join(value.split()).strip()
    metadata_markers = (", marca:", ", estado:", ", tamanho:", ", modelo:")
    marker_positions = [title.lower().find(marker) for marker in metadata_markers if marker in title.lower()]
    if marker_positions:
        title = title[: min(marker_positions)]
    return title.strip(" ,")
