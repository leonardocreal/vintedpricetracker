from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass
from urllib.parse import unquote, urlencode, urlparse

from playwright.async_api import Page, TimeoutError as PlaywrightTimeoutError, async_playwright

from .models import Listing
from .parser import parse_listings_from_html


COUNTRY_HOSTS = {
    "at": "https://www.vinted.at",
    "be": "https://www.vinted.be",
    "cz": "https://www.vinted.cz",
    "de": "https://www.vinted.de",
    "es": "https://www.vinted.es",
    "fr": "https://www.vinted.fr",
    "it": "https://www.vinted.it",
    "lt": "https://www.vinted.lt",
    "nl": "https://www.vinted.nl",
    "pl": "https://www.vinted.pl",
    "pt": "https://www.vinted.pt",
    "uk": "https://www.vinted.co.uk",
    "us": "https://www.vinted.com",
}


@dataclass(frozen=True)
class SearchOptions:
    query: str = ""
    country: str = "pt"
    brand: str | None = None
    size: str | None = None
    search_url: str | None = None
    required_title_terms: str | None = None
    excluded_title_terms: str | None = None
    max_listings: int = 50
    min_delay: float = 2.0
    max_delay: float = 5.0
    headless: bool = True
    proxy_server: str | None = None
    proxy_username: str | None = None
    proxy_password: str | None = None


class VintedScraperError(RuntimeError):
    pass


async def scrape_sold_listings(options: SearchOptions) -> list[Listing]:
    if not options.query.strip() and not options.search_url:
        raise ValueError("Provide either a search query or a Vinted search URL.")
    if options.max_listings < 1:
        raise ValueError("max_listings must be at least 1.")

    url, base_url = resolve_search_target(options)

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=options.headless,
            proxy=build_proxy_config(options),
        )
        try:
            page = await browser.new_page(
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                )
            )
            await open_search_page(page, url)
            listings = await collect_listings(page, base_url, options)
        finally:
            await browser.close()

    if not listings:
        raise VintedScraperError(
            "No publicly visible sold listings could be collected. Vinted may be hiding sold data, "
            "requiring login, rate limiting, or using markup this parser does not recognize."
        )

    return listings[: options.max_listings]


def resolve_search_target(options: SearchOptions) -> tuple[str, str]:
    if options.search_url:
        url = normalize_vinted_url(options.search_url)
        parsed = urlparse(url)
        return url, f"{parsed.scheme}://{parsed.netloc}"

    base_url = COUNTRY_HOSTS.get(options.country.lower(), COUNTRY_HOSTS["pt"])
    return build_search_url(base_url, options), base_url


def normalize_vinted_url(url: str) -> str:
    text = url.strip()
    if not text:
        raise ValueError("Vinted search URL cannot be empty.")
    if not text.startswith(("http://", "https://")):
        text = f"https://{text}"

    parsed = urlparse(text)
    host = parsed.netloc.lower()
    if not host.endswith("vinted.com") and ".vinted." not in host:
        raise ValueError("Search URL must be a Vinted URL.")
    if "/catalog" not in parsed.path:
        raise ValueError("Search URL should be a Vinted catalog/search URL containing /catalog.")

    return text


def build_search_url(base_url: str, options: SearchOptions) -> str:
    query_parts = [options.query.strip()]
    if options.brand:
        query_parts.append(options.brand.strip())
    if options.size:
        query_parts.append(str(options.size).strip())

    params = {
        "search_text": " ".join(part for part in query_parts if part),
        "status_ids[]": "2",
        "order": "newest_first",
    }
    return f"{base_url}/catalog?{urlencode(params, doseq=True)}"


def build_proxy_config(options: SearchOptions) -> dict[str, str] | None:
    if not options.proxy_server:
        return None

    server = options.proxy_server.strip()
    if not server:
        return None
    if "://" not in server:
        server = f"http://{server}"

    parsed = urlparse(server)
    scheme = parsed.scheme.lower()
    username = options.proxy_username or (unquote(parsed.username) if parsed.username else None)
    password = options.proxy_password or (unquote(parsed.password) if parsed.password else None)

    if scheme.startswith("socks") and (username or password):
        raise VintedScraperError(
            "Chromium/Playwright does not support username/password authentication for SOCKS proxies. "
            "Use a SOCKS proxy without authentication, or switch to an authenticated HTTP/HTTPS proxy."
        )

    proxy = {"server": server}
    if username:
        proxy["username"] = username
    if password:
        proxy["password"] = password
    return proxy


async def open_search_page(page: Page, url: str) -> None:
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=45_000)
        await page.wait_for_load_state("networkidle", timeout=20_000)
    except PlaywrightTimeoutError:
        await page.wait_for_timeout(3_000)

    await dismiss_cookie_banner(page)


async def dismiss_cookie_banner(page: Page) -> None:
    labels = ["Accept all", "Accept", "Accepter", "Tout accepter", "Aceitar", "Aceptar", "Alle akzeptieren"]
    for label in labels:
        button = page.get_by_role("button", name=label)
        try:
            if await button.count():
                await button.first.click(timeout=2_000)
                await page.wait_for_timeout(1_000)
                return
        except PlaywrightTimeoutError:
            continue


async def collect_listings(page: Page, base_url: str, options: SearchOptions) -> list[Listing]:
    listings: list[Listing] = []
    seen_urls: set[str] = set()
    unchanged_rounds = 0

    while len(listings) < options.max_listings and unchanged_rounds < 4:
        await polite_delay(options.min_delay, options.max_delay)
        html = await page.content()
        parsed = parse_listings_from_html(html, base_url)
        before = len(listings)

        for listing in parsed:
            if listing.url not in seen_urls and looks_sold(listing) and matches_title_filters(listing, options):
                listings.append(listing)
                seen_urls.add(listing.url)
            if len(listings) >= options.max_listings:
                break

        unchanged_rounds = unchanged_rounds + 1 if len(listings) == before else 0
        await page.mouse.wheel(0, random.randint(900, 1600))
        await page.wait_for_timeout(random.randint(800, 1800))

    return listings


def looks_sold(listing: Listing) -> bool:
    if listing.status.lower() == "sold":
        return True
    return "/items/" in listing.url and listing.price is not None


def matches_title_filters(listing: Listing, options: SearchOptions) -> bool:
    title = listing.title.lower()
    required = split_terms(options.required_title_terms)
    excluded = split_terms(options.excluded_title_terms)

    if required and not all(term in title for term in required):
        return False
    if excluded and any(term in title for term in excluded):
        return False
    return True


def split_terms(value: str | None) -> list[str]:
    if not value:
        return []
    return [part.strip().lower() for part in value.split(",") if part.strip()]


async def polite_delay(min_delay: float, max_delay: float) -> None:
    low = max(0.5, min(min_delay, max_delay))
    high = max(low, max(min_delay, max_delay))
    await asyncio.sleep(random.uniform(low, high))
