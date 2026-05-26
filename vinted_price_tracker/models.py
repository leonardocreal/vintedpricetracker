from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(slots=True)
class Listing:
    title: str
    price: float | None
    currency: str
    url: str
    date_scraped: str
    status: str = ""

    @classmethod
    def create(
        cls,
        *,
        title: str,
        price: float | None,
        currency: str,
        url: str,
        status: str = "",
    ) -> "Listing":
        return cls(
            title=title.strip(),
            price=price,
            currency=currency.strip(),
            url=url.strip(),
            status=status.strip(),
            date_scraped=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
