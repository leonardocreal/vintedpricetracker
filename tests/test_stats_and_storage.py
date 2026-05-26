from pathlib import Path

from vinted_price_tracker.models import Listing
from vinted_price_tracker.parser import parse_listings_from_html, parse_price
from vinted_price_tracker.stats import calculate_price_stats
from vinted_price_tracker.storage import load_listings_csv, save_listings_csv


def test_calculate_price_stats_ignores_missing_prices():
    listings = [
        Listing.create(title="A", price=10, currency="€", url="https://example.com/a", status="sold"),
        Listing.create(title="B", price=20, currency="€", url="https://example.com/b", status="sold"),
        Listing.create(title="C", price=None, currency="€", url="https://example.com/c", status="sold"),
    ]

    stats = calculate_price_stats(listings)

    assert stats is not None
    assert stats.average == 15
    assert stats.median == 15
    assert stats.lowest == 10
    assert stats.highest == 20
    assert stats.count == 2


def test_csv_round_trip(tmp_path: Path):
    path = tmp_path / "listings.csv"
    listings = [Listing.create(title="A", price=10.5, currency="€", url="https://example.com/a", status="sold")]

    save_listings_csv(listings, path)
    loaded = load_listings_csv(path)

    assert len(loaded) == 1
    assert loaded[0].title == "A"
    assert loaded[0].price == 10.5
    assert loaded[0].currency == "€"


def test_parse_price_requires_currency_marker():
    assert parse_price("Nike TN black size 12") == (None, "")
    assert parse_price("Nike TN black size 12 sold 150 €") == (150.0, "€")
    assert parse_price("£85.50 incl. buyer protection") == (85.5, "£")


def test_parse_listing_prefers_currency_price_over_size():
    html = """
    <div class="feed-grid__item" data-testid="grid-item">
      <div data-testid="product-item-id-123">
        <a href="/items/123-nike-tn?referrer=catalog" title="Nike TN black">
          Nike TN black size 12 sold
        </a>
        <div data-testid="item-box-price-text">150 €</div>
      </div>
    </div>
    """

    listings = parse_listings_from_html(html, "https://www.vinted.pt")

    assert len(listings) == 1
    assert listings[0].price == 150.0
    assert listings[0].currency == "€"


def test_parse_listing_ignores_horizontal_recommendation_rails():
    html = """
    <div class="feed-grid__item" data-testid="grid-item">
      <div data-testid="product-item-id-123">
        <a href="/items/123-iphone-12?referrer=catalog" title="iPhone 12">
          iPhone 12
        </a>
        <div data-testid="item-box-price-text">150 €</div>
      </div>
    </div>
    <div class="horizontal-scroll__rail">
      <article class="horizontal-scroll__item">
        <div data-testid="closet-item-456">
          <a href="/items/456-samsung-watch" title="Samsung watch">
            Samsung watch
          </a>
          <div data-testid="item-box-price-text">40 €</div>
        </div>
      </article>
    </div>
    """

    listings = parse_listings_from_html(html, "https://www.vinted.pt")

    assert len(listings) == 1
    assert listings[0].title == "iPhone 12"
    assert listings[0].price == 150.0


def test_parse_listing_trims_vinted_metadata_from_title():
    html = """
    <div class="feed-grid__item" data-testid="grid-item">
      <div data-testid="product-item-id-123">
        <a href="/items/123-iphone-12?referrer=catalog"
           title="iPhone 12, marca: Apple, modelo: iPhone 12, estado: Muito bom, €150.00">
        </a>
        <div data-testid="item-box-price-text">150 €</div>
      </div>
    </div>
    """

    listings = parse_listings_from_html(html, "https://www.vinted.pt")

    assert listings[0].title == "iPhone 12"
