"""Client-side filtering & sorting over a restaurant set.

The API doesn't honour sort/filter query params, so we pull a large nearby set
(``TgoClient.restaurants_all``) and refine it here. Shared by the CLI and the web
backend so behaviour is identical in both.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .models import RestaurantSummary

_ETA_RE = re.compile(r"(\d+)\s*-\s*(\d+)")

SORTS = ("rating", "distance", "eta", "min_basket", "name")


def eta_bounds(interval: str | None) -> tuple[int, int] | None:
    """'25-35dk' -> (25, 35)."""
    if not interval:
        return None
    m = _ETA_RE.search(interval)
    return (int(m.group(1)), int(m.group(2))) if m else None


@dataclass
class Filters:
    cuisines: list[str] | None = None  # match if restaurant has ANY of these (case-insensitive)
    min_rating: float | None = None
    max_min_basket: float | None = None
    max_eta: int | None = None  # upper ETA bound must be <= this
    max_distance: float | None = None
    open_only: bool = False
    discount: bool = False
    flashsale: bool = False
    go: bool = False  # Trendyol GO courier delivery only
    query: str | None = None  # substring match on name


def _matches(r: RestaurantSummary, f: Filters) -> bool:
    if f.open_only and r.closed:
        return False
    if f.min_rating is not None and (r.rating or 0) < f.min_rating:
        return False
    if f.max_min_basket is not None and (r.min_basket_price or 0) > f.max_min_basket:
        return False
    if f.max_distance is not None and (r.location.distance if r.location else 1e9) > f.max_distance:
        return False
    if f.max_eta is not None:
        b = eta_bounds(r.average_delivery_interval)
        if b is None or b[1] > f.max_eta:
            return False
    if f.discount and not r.has_discount:
        return False
    if f.flashsale and not r.flashsale:
        return False
    if f.go and r.delivery_type != "GO":
        return False
    if f.cuisines:
        want = {c.lower() for c in f.cuisines}
        if not {c.lower() for c in r.cuisines} & want:
            return False
    if f.query and f.query.lower() not in r.name.lower():
        return False
    return True


def _sort_key(sort: str):
    def key(r: RestaurantSummary):
        if sort == "rating":
            return -(r.rating or 0)
        if sort == "distance":
            return r.location.distance if r.location and r.location.distance is not None else 1e9
        if sort == "eta":
            b = eta_bounds(r.average_delivery_interval)
            return b[0] if b else 1e9
        if sort == "min_basket":
            return r.min_basket_price if r.min_basket_price is not None else 1e9
        if sort == "name":
            return r.name.lower()
        return 0

    return key


def apply(
    restaurants: list[RestaurantSummary],
    filters: Filters | None = None,
    *,
    sort: str | None = None,
    desc: bool = False,
) -> list[RestaurantSummary]:
    rows = [r for r in restaurants if filters is None or _matches(r, filters)]
    if sort:
        rows.sort(key=_sort_key(sort), reverse=desc)
    return rows


def cuisine_counts(restaurants: list[RestaurantSummary]) -> list[tuple[str, int]]:
    """Distinct cuisines present in the set, with restaurant counts, most common first."""
    c: Counter[str] = Counter()
    for r in restaurants:
        for k in r.cuisines:
            c[k] += 1
    return c.most_common()
