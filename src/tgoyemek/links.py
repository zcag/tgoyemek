"""Shareable links for restaurants and products.

Two flavours:
- web URL — a real page anyone can open (restaurant page; the product variant
  lands on the restaurant and opens the item client-side).
- app deeplink (``tgo://``) — opens the Trendyol GO mobile app at the exact
  restaurant/product. The only link that targets a *specific* product.
"""

from __future__ import annotations

WEB = "https://tgoyemek.com"


def restaurant_url(restaurant_id: int) -> str:
    return f"{WEB}/restoranlar/{restaurant_id}"


def product_url(restaurant_id: int, product_id: int) -> str:
    return f"{WEB}/restoranlar/{restaurant_id}?productId={product_id}"


def restaurant_deeplink(restaurant_id: int) -> str:
    return f"tgo://?Channel=Meal&Page=RestaurantDetail&RestaurantId={restaurant_id}"


def product_deeplink(restaurant_id: int, product_id: int) -> str:
    return f"tgo://?Channel=Meal&Page=ProductDetail&RestaurantId={restaurant_id}&ProductId={product_id}"
