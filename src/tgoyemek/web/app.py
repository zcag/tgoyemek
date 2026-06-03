"""FastAPI backend for the discovery dashboard.

Wraps :class:`tgoyemek.client.TgoClient`: pages the full nearby restaurant set
(with a short per-location cache) and proxies menu/search. The browser can't call
``api.tgoapis.com`` directly (no CORS), so everything goes through here. All
filtering/sorting happens client-side in the SPA over the pooled set.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from ..client import TgoClient, TgoError
from ..config import Config
from ..discovery import cuisine_counts
from ..models import RestaurantSummary

STATIC = Path(__file__).parent / "static"

app = FastAPI(title="tgoyemek discovery", docs_url="/api/docs")

_cache: dict[tuple, tuple[float, list[RestaurantSummary]]] = {}
_CACHE_TTL = 300  # seconds


def _client() -> TgoClient:
    return TgoClient(Config.load().token)


def _card(r: RestaurantSummary) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "cuisines": r.cuisines,
        "rating": r.rating,
        "ratingText": r.rating_text,
        "minBasketPrice": r.min_basket_price,
        "eta": r.average_delivery_interval,
        "distance": r.location.distance if r.location else None,
        "neighborhood": r.location.neighborhood_name if r.location else None,
        "campaignText": r.campaign_text,
        "deliveryType": r.delivery_type,
        "flashsale": r.flashsale,
        "hasDiscount": r.has_discount,
        "closed": r.closed,
        "imageUrl": r.image_url,
        "logoUrl": r.logo_url,
    }


def _pool(lat: float, lng: float, pool: int) -> list[RestaurantSummary]:
    key = (round(lat, 4), round(lng, 4), pool)
    hit = _cache.get(key)
    if hit and (time.time() - hit[0]) < _CACHE_TTL:
        return hit[1]
    with _client() as c:
        rows = c.restaurants_all(lat, lng, max_results=pool)
    _cache[key] = (time.time(), rows)
    return rows


@app.get("/api/restaurants")
def restaurants(
    lat: float = Query(...), lng: float = Query(...), pool: int = Query(600, le=1500)
) -> dict:
    rows = _pool(lat, lng, pool)
    return {
        "count": len(rows),
        "cuisines": [{"name": n, "count": c} for n, c in cuisine_counts(rows)],
        "restaurants": [_card(r) for r in rows],
    }


_menu_cache: dict[tuple, tuple[float, dict]] = {}


def _menu_payload(c: TgoClient, rid: int, lat: float, lng: float) -> dict:
    key = (rid, round(lat, 4), round(lng, 4))
    hit = _menu_cache.get(key)
    if hit and (time.time() - hit[0]) < _CACHE_TTL:
        return hit[1]
    detail = c.restaurant(rid, lat, lng)
    info = detail.info
    payload = {
        "id": info.id,
        "name": info.name,
        "score": info.score.overall if info.score else None,
        "kitchens": [k.name for k in info.kitchens if k.name],
        "closed": info.closed,
        "eta": info.delivery_info.eta if info.delivery_info else None,
        "minBasketPrice": info.delivery_info.min_price if info.delivery_info else None,
        "sections": [
            {
                "name": s.name,
                "products": [
                    {
                        "id": p.id,
                        "name": p.name,
                        "price": p.price.sale_price if p.price else None,
                        "description": p.description,
                        "active": p.active,
                        "imageUrl": p.image_url,
                    }
                    for p in s.products
                ],
            }
            for s in detail.sections
            if s.products
        ],
    }
    _menu_cache[key] = (time.time(), payload)
    return payload


@app.get("/api/menu/{restaurant_id}")
def menu(restaurant_id: int, lat: float = Query(...), lng: float = Query(...)) -> dict:
    try:
        with _client() as c:
            return _menu_payload(c, restaurant_id, lat, lng)
    except TgoError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/api/items")
def items(
    ids: str = Query(..., description="comma-separated restaurant ids"),
    lat: float = Query(...),
    lng: float = Query(...),
    limit: int = Query(60, le=120),
) -> dict:
    """Flatten menu items across the given restaurants (the frontend passes the
    currently-filtered set). Menus are fetched concurrently and cached."""
    rids = [int(x) for x in ids.split(",") if x.strip()][:limit]

    def fetch(c: TgoClient, rid: int) -> list[dict]:
        try:
            m = _menu_payload(c, rid, lat, lng)
        except Exception:
            return []
        return [
            {
                "restaurantId": rid,
                "restaurant": m["name"],
                "productId": p["id"],
                "name": p["name"],
                "price": p["price"],
                "description": p["description"],
                "imageUrl": p["imageUrl"],
                "active": p["active"],
                "section": s["name"],
            }
            for s in m["sections"]
            for p in s["products"]
        ]

    out: list[dict] = []
    with _client() as c:
        with ThreadPoolExecutor(max_workers=8) as ex:
            for res in ex.map(lambda r: fetch(c, r), rids):
                out.extend(res)
    return {"scanned": len(rids), "items": out}


@app.get("/api/search")
def search(q: str, lat: float = Query(...), lng: float = Query(...)) -> dict:
    with _client() as c:
        res = c.search(q, lat, lng)
    return {
        "keywords": res.keywords,
        "restaurants": [
            {
                "id": r.id,
                "name": r.name,
                "cuisines": [c.strip() for c in (r.kitchen or "").split(",") if c.strip()],
                "rating": r.rating,
                "ratingText": r.rating_text,
                "minBasketPrice": r.min_basket_price,
                "eta": r.average_delivery_interval,
                "distance": r.location.distance if r.location else None,
                "neighborhood": r.location.neighborhood_name if r.location else None,
                "campaignText": r.campaign_text,
                "closed": r.closed,
            }
            for r in res.restaurants
        ],
    }


@app.get("/api/addresses")
def addresses() -> list[dict]:
    """Saved addresses (needs a token) — used to populate the location presets."""
    try:
        with _client() as c:
            items = c.addresses()
    except TgoError:
        return []
    return [
        {
            "id": a.id,
            "label": a.address_name,
            "lat": a.latitude,
            "lng": a.longitude,
            "where": ", ".join(
                x for x in (a.neighborhood_name, a.district_name, a.city_name) if x
            ),
        }
        for a in items
    ]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/", StaticFiles(directory=STATIC), name="static")
