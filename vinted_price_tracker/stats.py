from __future__ import annotations

from dataclasses import dataclass
from statistics import mean, median

from .models import Listing


@dataclass(frozen=True)
class PriceStats:
    average: float
    median: float
    lowest: float
    highest: float
    count: int


def valid_prices(listings: list[Listing]) -> list[float]:
    return [listing.price for listing in listings if listing.price is not None and listing.price >= 0]


def calculate_price_stats(listings: list[Listing]) -> PriceStats | None:
    prices = valid_prices(listings)
    if not prices:
        return None

    return PriceStats(
        average=round(mean(prices), 2),
        median=round(median(prices), 2),
        lowest=round(min(prices), 2),
        highest=round(max(prices), 2),
        count=len(prices),
    )
