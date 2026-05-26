from __future__ import annotations

import asyncio
from pathlib import Path

import pandas as pd
import streamlit as st

from vinted_price_tracker.scraper import COUNTRY_HOSTS, SearchOptions, VintedScraperError, scrape_sold_listings
from vinted_price_tracker.stats import calculate_price_stats
from vinted_price_tracker.storage import load_listings_csv, save_listings_csv


st.set_page_config(page_title="Vinted Sold Price Tracker", layout="wide")
st.title("Vinted Sold Price Tracker")


def listings_to_frame(listings):
    return pd.DataFrame(
        [
            {
                "title": listing.title,
                "price": listing.price,
                "currency": listing.currency,
                "URL": listing.url,
                "date scraped": listing.date_scraped,
                "status/sold indicator": listing.status,
            }
            for listing in listings
        ]
    )


def render_results(frame: pd.DataFrame, listings) -> None:
    stats = calculate_price_stats(listings)
    if not stats:
        st.warning("No valid prices found in the listings.")
        st.dataframe(frame, use_container_width=True)
        return

    currency = next((listing.currency for listing in listings if listing.currency), "")
    cols = st.columns(5)
    cols[0].metric("Listings", stats.count)
    cols[1].metric("Average", f"{stats.average:.2f} {currency}".strip())
    cols[2].metric("Median", f"{stats.median:.2f} {currency}".strip())
    cols[3].metric("Lowest", f"{stats.lowest:.2f} {currency}".strip())
    cols[4].metric("Highest", f"{stats.highest:.2f} {currency}".strip())

    price_frame = frame.dropna(subset=["price"])
    if not price_frame.empty:
        st.bar_chart(price_frame["price"].value_counts().sort_index())

    st.dataframe(frame, use_container_width=True)
    st.download_button(
        "Export results CSV",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name="vinted_price_results.csv",
        mime="text/csv",
    )


mode = st.sidebar.radio("Input source", ["Scrape Vinted", "Manual CSV import"])


if mode == "Scrape Vinted":
    search_source = st.radio("Search source", ["Build search from query", "Use Vinted search link"])

    with st.form("search_form"):
        query = ""
        country = "pt"
        brand = ""
        size = ""
        search_url = ""

        if search_source == "Build search from query":
            query = st.text_input("Search query", placeholder="Nike TN black size 42")
            country = st.selectbox(
                "Country/market",
                options=sorted(COUNTRY_HOSTS.keys()),
                index=sorted(COUNTRY_HOSTS.keys()).index("pt"),
            )
            brand = st.text_input("Optional brand filter")
            size = st.text_input("Optional size filter")
        else:
            search_url = st.text_input(
                "Vinted search link",
                placeholder="https://www.vinted.pt/catalog?search_text=carhartt%20detroit&status_ids[]=2",
            )

        max_listings = st.slider("Max listings to analyze", min_value=5, max_value=200, value=50, step=5)
        required_title_terms = st.text_input("Require title terms", placeholder="iphone 12")
        excluded_title_terms = st.text_input("Exclude title terms", placeholder="iphone 11, case, box")
        with st.expander("Proxy settings"):
            proxy_server = st.text_input("Proxy server", placeholder="http://host:port or socks5://host:port")
            proxy_username = st.text_input("Proxy username")
            proxy_password = st.text_input("Proxy password", type="password")
            st.caption("SOCKS proxies work without credentials. For username/password auth, use an HTTP or HTTPS proxy.")
        show_browser = st.checkbox("Show browser while scraping", value=False)
        submitted = st.form_submit_button("Analyze sold prices")

    if submitted:
        options = SearchOptions(
            query=query,
            country=country,
            brand=brand or None,
            size=size or None,
            search_url=search_url or None,
            required_title_terms=required_title_terms or None,
            excluded_title_terms=excluded_title_terms or None,
            max_listings=max_listings,
            headless=not show_browser,
            proxy_server=proxy_server or None,
            proxy_username=proxy_username or None,
            proxy_password=proxy_password or None,
        )
        with st.spinner("Collecting public listing data politely..."):
            try:
                listings = asyncio.run(scrape_sold_listings(options))
            except VintedScraperError as exc:
                st.error(str(exc))
                st.info("Fallback: export or create a CSV with title, price, currency, URL, date scraped, and status/sold indicator, then use Manual CSV import.")
                st.stop()
            except Exception as exc:
                st.error(f"Unexpected scraping error: {exc}")
                st.stop()

        output = save_listings_csv(listings, "data/vinted_listings.csv")
        st.success(f"Saved scraped listings to {output}")
        render_results(listings_to_frame(listings), listings)

else:
    uploaded = st.file_uploader("Upload CSV", type=["csv"])
    if uploaded:
        temp_path = Path("data/uploaded_manual_import.csv")
        temp_path.parent.mkdir(parents=True, exist_ok=True)
        temp_path.write_bytes(uploaded.getvalue())
        listings = load_listings_csv(temp_path)
        render_results(listings_to_frame(listings), listings)
