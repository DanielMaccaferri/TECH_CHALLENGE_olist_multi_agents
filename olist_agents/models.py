from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class ExperienceStatus(str, Enum):
    GOOD = "good"
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Review:
    review_id: str
    order_id: str
    seller_id: str
    score: int
    comment: str = ""

    def __post_init__(self) -> None:
        if not 1 <= self.score <= 5:
            raise ValueError("review score must be between 1 and 5")


@dataclass(frozen=True)
class Order:
    order_id: str
    customer_id: str
    seller_id: str
    status: str
    purchased_at: date
    shipping_limit_at: date | None = None
    shipped_at: date | None = None
    estimated_delivery_at: date | None = None
    delivered_at: date | None = None
    customer_state: str = ""
    seller_state: str = ""
    product_category: str = ""
    amount: float = 0.0


@dataclass(frozen=True)
class CustomerProfile:
    customer_id: str
    purchase_count: int
    last_purchase_at: date
    experience_status: ExperienceStatus = ExperienceStatus.UNKNOWN
    categories: tuple[str, ...] = ()
    opted_out: bool = False

    def __post_init__(self) -> None:
        if self.purchase_count < 1:
            raise ValueError("purchase_count must be at least 1")
        if not isinstance(self.categories, tuple):
            object.__setattr__(self, "categories", tuple(self.categories))


@dataclass(frozen=True)
class ReviewInsight:
    review_id: str
    order_id: str
    seller_id: str
    score: int
    cause: str
    has_comment: bool


@dataclass(frozen=True)
class LogisticsRisk:
    order_id: str
    customer_id: str
    seller_id: str
    customer_state: str
    level: str
    reasons: tuple[str, ...]
    recommended_action: str
    requires_human_approval: bool = True


@dataclass(frozen=True)
class SupportDraft:
    order_id: str
    message: str
    escalated: bool
    escalation_reason: str = ""
    sent: bool = False


@dataclass(frozen=True)
class RetentionRecommendation:
    customer_id: str
    eligible: bool
    reason: str
    recommendation: str = ""
    requires_marketing_approval: bool = True


@dataclass(frozen=True)
class SellerQualitySignal:
    seller_id: str
    average_score: float | None
    negative_review_rate: float | None
    late_shipping_rate: float | None
    logistics_review_count: int
    recommendation: str
    requires_human_review: bool = True
