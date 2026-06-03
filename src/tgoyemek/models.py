"""Typed views over the Trendyol GO API responses.

Only the fields we actually use are declared; everything else is ignored, so the
models stay robust as the upstream payloads grow.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


# --- listing (discovery) ---------------------------------------------------


class RestaurantLocation(_Model):
    neighborhood_name: str | None = Field(default=None, alias="neighborhoodName")
    distance: float | None = None


class Promotion(_Model):
    id: int | None = None
    promotion_name: str | None = Field(default=None, alias="promotionName")


class StoreCustomValue(_Model):
    key: str
    value: str | None = None


class RestaurantSummary(_Model):
    id: int
    name: str
    kitchen: str | None = None
    kitchen_name_ids: str | None = Field(default=None, alias="kitchenNameIds")
    rating: float | None = None
    rating_text: str | None = Field(default=None, alias="ratingText")
    min_basket_price: float | None = Field(default=None, alias="minBasketPrice")
    average_delivery_interval: str | None = Field(default=None, alias="averageDeliveryInterval")
    working_hours: str | None = Field(default=None, alias="workingHours")
    closed: bool = False
    location: RestaurantLocation | None = None
    campaign_text: str | None = Field(default=None, alias="campaignText")
    promotions: list[Promotion] = []
    delivery_type: str | None = Field(default=None, alias="deliveryType")  # STORE | GO
    image_url: str | None = Field(default=None, alias="imageUrl")
    logo_url: str | None = Field(default=None, alias="logoUrl")
    sponsored: bool = False
    store_custom_values: list[StoreCustomValue] = Field(default=[], alias="storeCustomValues")

    @property
    def cuisines(self) -> list[str]:
        return [k.strip() for k in (self.kitchen or "").split(",") if k.strip()]

    @property
    def flashsale(self) -> bool:
        return any(v.key == "flashsale" and v.value == "true" for v in self.store_custom_values)

    @property
    def has_discount(self) -> bool:
        return bool(self.campaign_text) or bool(self.promotions)


class RestaurantList(_Model):
    restaurant_count: int = Field(default=0, alias="restaurantCount")
    restaurants: list[RestaurantSummary] = []


# --- search ----------------------------------------------------------------


class SearchRestaurant(_Model):
    """A restaurant hit from search; field names differ from the listing endpoint."""

    id: int = Field(alias="restaurantId")
    name: str = Field(alias="title")
    kitchen: str | None = None
    rating: float | None = None
    rating_text: str | None = Field(default=None, alias="ratingText")
    min_basket_price: float | None = Field(default=None, alias="minBasketPrice")
    average_delivery_interval: str | None = Field(default=None, alias="averageDeliveryInterval")
    status: str | None = None
    location: RestaurantLocation | None = None
    campaign_text: str | None = Field(default=None, alias="campaignText")

    @property
    def closed(self) -> bool:
        return self.status is not None and self.status.upper() != "OPEN"


class Search(_Model):
    keywords: list[str] = []
    restaurants: list[SearchRestaurant] = []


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


# --- account: coupons / loyalty / orders -----------------------------------


class Coupon(_Model):
    id: str | None = Field(default=None, alias="couponId")
    title: str | None = Field(default=None, alias="couponTitle")
    amount_text: str | None = Field(default=None, alias="couponDiscountAmountText")
    lower_limit_text: str | None = Field(default=None, alias="couponLowerLimitText")
    expires: str | None = Field(default=None, alias="couponExpirationDate")
    starts: str | None = Field(default=None, alias="couponStartDate")
    description: str | None = Field(default=None, alias="couponDescription")
    discount: float | None = None
    available: bool = Field(default=True, alias="isCouponAvailable")


class CouponList(_Model):
    coupons: list[Coupon] = []
    filtered_count: int = Field(default=0, alias="filteredCount")
    total_count: int = Field(default=0, alias="totalCount")


class Tier(_Model):
    remaining_points: int | None = Field(default=None, alias="remainingPoints")


class Loyalty(_Model):
    points: int | None = None
    completed: bool = False
    next_tier: Tier | None = Field(default=None, alias="nextTier")


class Pagination(_Model):
    current_page: int = Field(default=1, alias="currentPage")
    page_size: int = Field(default=0, alias="pageSize")
    total_count: int = Field(default=0, alias="totalCount")
    has_next: bool = Field(default=False, alias="hasNext")


class Order(_Model):
    """Loose by design — no order existed on the account to pin the exact shape,
    so unknown fields pass through and the CLI shows what's present."""

    id: int | str | None = Field(default=None, alias="orderId")
    code: str | None = Field(default=None, alias="orderCode")
    restaurant_name: str | None = Field(default=None, alias="restaurantName")
    status: str | None = None
    status_text: str | None = Field(default=None, alias="statusText")
    date: str | None = Field(default=None, alias="orderDate")
    total: float | None = Field(default=None, alias="totalPrice")


class OrderList(_Model):
    orders: list[Order] = []
    pagination: Pagination | None = None

    @field_validator("orders", mode="before")
    @classmethod
    def _none_to_list(cls, v):  # the API sends orders:null when empty
        return v or []
