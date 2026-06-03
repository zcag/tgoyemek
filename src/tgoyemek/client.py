"""HTTP client for the Trendyol GO consumer API (``api.tgoapis.com``).

The API is a set of bearer-authenticated JSON microservices keyed by path prefix
(``web-discovery-…``, ``web-restaurant-…``, ``web-user-…``, ``web-checkout-…``).
Only ``Authorization: Bearer <jwt>`` is required; the token captured from the web
app is long-lived (~years).
"""

from __future__ import annotations

import urllib.parse

import httpx

from .models import (
    Address,
    CouponList,
    Loyalty,
    OrderList,
    RestaurantDetail,
    RestaurantList,
    RestaurantSummary,
    Search,
    SearchRestaurant,
    _DetailEnvelope,
)

BASE_URL = "https://api.tgoapis.com"

DISCOVERY = "web-discovery-apidiscovery-santral"
RESTAURANT = "web-restaurant-apirestaurant-santral"
ADDRESS = "web-user-apimemberaddress-santral"
FAVORITE = "web-favorite-apifavorites-santral"
CHECKOUT = "web-checkout-apicheckout-santral"
LOYALTY = "web-user-apiloyalty-santral"


class TgoError(RuntimeError):
    pass


class TgoClient:
    """Client for the Trendyol GO consumer API.

    The token is optional: discovery (restaurants, search, menus) is public and
    works anonymously. Account endpoints (addresses, favorites, orders…) need a
    token and otherwise raise ``TgoError`` on the 401.
    """

    def __init__(self, token: str | None = None, *, base_url: str = BASE_URL, timeout: float = 15.0):
        headers = {
            "accept": "application/json, text/plain, */*",
            "user-agent": "tgoyemek/0.1 (+https://github.com/zcag/tgoyemek)",
        }
        if token:
            headers["authorization"] = f"Bearer {token}"
        self._authed = bool(token)
        self._http = httpx.Client(base_url=base_url, timeout=timeout, headers=headers)

    def __enter__(self) -> "TgoClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    # --- low-level ---------------------------------------------------------

    def get(self, path: str, **params) -> dict:
        params = {k: v for k, v in params.items() if v is not None}
        r = self._http.get("/" + path.lstrip("/"), params=params)
        if r.status_code == 401:
            if not self._authed:
                raise TgoError("this needs an account — run `tgo config token`")
            raise TgoError("401 unauthorized — token expired or invalid; re-run `tgo config token`")
        if r.status_code >= 400:
            raise TgoError(f"{r.status_code} on {path}: {r.text[:200]}")
        return r.json()

    # --- typed endpoints ---------------------------------------------------

    def restaurants(
        self, lat: float, lng: float, *, page: int = 1, page_size: int = 20, **filters
    ) -> RestaurantList:
        data = self.get(
            f"{DISCOVERY}/restaurants/filters",
            latitude=lat,
            longitude=lng,
            page=page,
            pageSize=page_size,
            **filters,
        )
        return RestaurantList.model_validate(data)

    def restaurants_all(
        self, lat: float, lng: float, *, max_results: int = 600, **filters
    ) -> list[RestaurantSummary]:
        """Page the listing by following links.next (re-appending coords, which the
        cursor omits) until exhausted or max_results unique restaurants collected."""
        path = f"{DISCOVERY}/restaurants/filters"
        params: dict = {"latitude": lat, "longitude": lng, "pageSize": 20, **filters}
        out: list[RestaurantSummary] = []
        seen: set[int] = set()
        while len(out) < max_results:
            data = self.get(path, **params)
            rows = data.get("restaurants", [])
            if not rows:
                break
            for r in rows:
                if r["id"] not in seen:
                    seen.add(r["id"])
                    out.append(RestaurantSummary.model_validate(r))
            nxt = (data.get("links") or {}).get("next", {}).get("href")
            if not nxt:
                break
            params = dict(urllib.parse.parse_qsl(nxt))
            params["latitude"], params["longitude"] = lat, lng  # cursor drops coords
        return out[:max_results]

    def search(self, query: str, lat: float, lng: float) -> Search:
        data = self.get(f"{DISCOVERY}/suggestions", text=query, latitude=lat, longitude=lng)
        keywords: list[str] = []
        restaurants: list[SearchRestaurant] = []
        for group in data.get("suggestions", []):
            items = group.get("items", [])
            if group.get("type") == "TEXT":
                keywords = [i["title"] for i in items if i.get("title")]
            elif group.get("type") == "RESTAURANT":
                restaurants = [SearchRestaurant.model_validate(i) for i in items]
        return Search(keywords=keywords, restaurants=restaurants)

    def restaurant(self, restaurant_id: int, lat: float, lng: float) -> RestaurantDetail:
        data = self.get(f"{RESTAURANT}/restaurants/{restaurant_id}", latitude=lat, longitude=lng)
        return _DetailEnvelope.model_validate(data).restaurant

    def addresses(self) -> list[Address]:
        data = self.get(f"{ADDRESS}/addresses")
        items = data.get("addresses", data) if isinstance(data, dict) else data
        return [Address.model_validate(a) for a in items]

    # --- account (token required) ------------------------------------------

    def favorites(self, *, page: int = 1, page_size: int = 50) -> list[RestaurantSummary]:
        data = self.get(f"{FAVORITE}/favorites", page=page, pageSize=page_size)
        return [RestaurantSummary.model_validate(r) for r in data.get("restaurants", [])]

    def coupons(self, lat: float, lng: float, *, page: int = 1, page_size: int = 50) -> CouponList:
        data = self.get(
            f"{CHECKOUT}/coupons", latitude=lat, longitude=lng, page=page, pageSize=page_size
        )
        return CouponList.model_validate(data)

    def orders(self, *, page: int = 1, page_size: int = 20) -> OrderList:
        return OrderList.model_validate(self.get(f"{CHECKOUT}/orders", page=page, pageSize=page_size))

    def loyalty(self) -> Loyalty:
        return Loyalty.model_validate(self.get(f"{LOYALTY}/progress"))
