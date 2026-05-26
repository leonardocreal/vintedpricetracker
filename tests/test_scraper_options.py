import pytest

from vinted_price_tracker.scraper import (
    SearchOptions,
    VintedScraperError,
    build_proxy_config,
    matches_title_filters,
    normalize_vinted_url,
    resolve_search_target,
)
from vinted_price_tracker.models import Listing


def test_resolve_search_target_uses_existing_vinted_catalog_url():
    url, base_url = resolve_search_target(
        SearchOptions(search_url="https://www.vinted.pt/catalog?search_text=carhartt&status_ids[]=2")
    )

    assert url == "https://www.vinted.pt/catalog?search_text=carhartt&status_ids[]=2"
    assert base_url == "https://www.vinted.pt"


def test_normalize_vinted_url_rejects_non_vinted_urls():
    with pytest.raises(ValueError):
        normalize_vinted_url("https://example.com/catalog?search_text=carhartt")


def test_normalize_vinted_url_rejects_non_catalog_urls():
    with pytest.raises(ValueError):
        normalize_vinted_url("https://www.vinted.pt/items/123")


def test_build_proxy_config_adds_default_scheme_and_credentials():
    config = build_proxy_config(
        SearchOptions(
            proxy_server="127.0.0.1:8080",
            proxy_username="user",
            proxy_password="pass",
        )
    )

    assert config == {
        "server": "http://127.0.0.1:8080",
        "username": "user",
        "password": "pass",
    }


def test_build_proxy_config_rejects_authenticated_socks_proxy():
    with pytest.raises(VintedScraperError, match="SOCKS proxies"):
        build_proxy_config(
            SearchOptions(
                proxy_server="socks5://127.0.0.1:1080",
                proxy_username="user",
                proxy_password="pass",
            )
        )


def test_build_proxy_config_allows_unauthenticated_socks_proxy():
    config = build_proxy_config(SearchOptions(proxy_server="socks5://127.0.0.1:1080"))

    assert config == {"server": "socks5://127.0.0.1:1080"}


def test_matches_title_filters_requires_and_excludes_terms():
    iphone_12 = Listing.create(title="iPhone 12 128GB", price=150, currency="€", url="https://example.com/1")
    iphone_11 = Listing.create(title="iPhone 11", price=50, currency="€", url="https://example.com/2")

    options = SearchOptions(required_title_terms="iphone 12", excluded_title_terms="case, box")

    assert matches_title_filters(iphone_12, options)
    assert not matches_title_filters(iphone_11, options)
