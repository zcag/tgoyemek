"""Typed views over the Trendyol GO API responses.

Only the fields we actually use are declared; everything else is ignored, so the
models stay robust as the upstream payloads grow.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


# --- listing (discovery) ---------------------------------------------------


class RestaurantLocation(_Model):
    neighborhood_name: str | None = Field(default=None, alias="neighborhoodName")
    distance: float | None = None


class Promotion(_Model):
    id: int | None = None
    promotion_name: str | None = Field(default=None, alias="promotionName")


class RestaurantSummary(_Model):
    id: int
    name: str
    kitchen: str | None = None
    rating: float | None = None
    rating_text: str | None = Field(default=None, alias="ratingText")
    min_basket_price: float | None = Field(default=None, alias="minBasketPrice")
    average_delivery_interval: str | None = Field(default=None, alias="averageDeliveryInterval")
    working_hours: str | None = Field(default=None, alias="workingHours")
    closed: bool = False
    location: RestaurantLocation | None = None
    campaign_text: str | None = Field(default=None, alias="campaignText")
    promotions: list[Promotion] = []
    image_url: str | None = Field(default=None, alias="imageUrl")


class RestaurantList(_Model):
    restaurant_count: int = Field(default=0, alias="restaurantCount")
    restaurants: list[RestaurantSummary] = []


# --- detail + menu ---------------------------------------------------------


class Price(_Model):
    sale_price: float | None = Field(default=None, alias="salePrice")
    original_price: float | None = Field(default=None, alias="originalPrice")


class Product(_Model):
    id: int
    name: str
    price: Price | None = None
    description: str | None = None
    active: bool = True
    image_url: str | None = Field(default=None, alias="imageUrl")


class Section(_Model):
    name: str | None = None
    slug: str | None = None
    products: list[Product] = []


class Score(_Model):
    overall: float | None = None
    rating_text: str | None = Field(default=None, alias="ratingText")


class Kitchen(_Model):
    id: int | None = None
    name: str | None = None


class DeliveryInfo(_Model):
    eta: str | None = None
    min_price: float | None = Field(default=None, alias="minPrice")
    title: str | None = None


class RestaurantInfo(_Model):
    id: int
    name: str
    score: Score | None = None
    closed: bool = False
    kitchens: list[Kitchen] = []
    delivery_info: DeliveryInfo | None = Field(default=None, alias="deliveryInfo")
    working_hours: str | list[str] | None = Field(default=None, alias="workingHours")


class RestaurantDetail(_Model):
    info: RestaurantInfo
    sections: list[Section] = []


class _DetailEnvelope(_Model):
    restaurant: RestaurantDetail


# --- addresses -------------------------------------------------------------


class Address(_Model):
    id: int
    address_name: str | None = Field(default=None, alias="addressName")
    address_line: str | None = Field(default=None, alias="addressLine")
    neighborhood_name: str | None = Field(default=None, alias="neighborhoodName")
    district_name: str | None = Field(default=None, alias="districtName")
    city_name: str | None = Field(default=None, alias="cityName")
    latitude: float
    longitude: float
