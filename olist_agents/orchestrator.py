from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date
from typing import Iterable

from .agents import (
    LogisticsAgent,
    RetentionAgent,
    ReviewsAgent,
    SellerQualityAgent,
    SupportAgent,
)
from .models import (
    CustomerProfile,
    LogisticsRisk,
    Order,
    RetentionRecommendation,
    Review,
    ReviewInsight,
    SellerQualitySignal,
    SupportDraft,
)


@dataclass(frozen=True)
class OrchestrationResult:
    review_insights: tuple[ReviewInsight, ...]
    logistics_risks: tuple[LogisticsRisk, ...]
    support_drafts: tuple[SupportDraft, ...]
    retention_recommendations: tuple[RetentionRecommendation, ...]
    seller_quality_signals: tuple[SellerQualitySignal, ...]


class OlistOrchestrator:
    def __init__(self, include_seller_quality: bool = False) -> None:
        self.include_seller_quality = include_seller_quality
        self.reviews_agent = ReviewsAgent()
        self.logistics_agent = LogisticsAgent()
        self.support_agent = SupportAgent()
        self.retention_agent = RetentionAgent()
        self.seller_quality_agent = SellerQualityAgent()

    def run(
        self,
        reviews: Iterable[Review],
        orders: Iterable[Order],
        customers: Iterable[CustomerProfile],
        as_of: date,
    ) -> OrchestrationResult:
        review_records = tuple(reviews)
        order_records = tuple(orders)
        customer_records = tuple(customers)

        insights = self.reviews_agent.analyze(review_records)
        order_by_id = {order.order_id: order for order in order_records}
        reviews_by_state = Counter(
            order_by_id[insight.order_id].customer_state
            for insight in insights
            if insight.cause == "logistics" and insight.order_id in order_by_id
        )
        risks = self.logistics_agent.analyze(
            order_records,
            as_of,
            logistics_reviews_by_state=dict(reviews_by_state),
        )
        risky_order_ids = {risk.order_id for risk in risks}
        drafts = tuple(
            self.support_agent.draft(order, "status do pedido", as_of)
            for order in order_records
            if order.order_id in risky_order_ids
        )
        blocked_customers = {risk.customer_id for risk in risks}
        retention = tuple(
            self.retention_agent.recommend(customer, as_of, blocked_customers)
            for customer in customer_records
        )
        seller_signals = (
            tuple(
                self.seller_quality_agent.analyze(
                    order_records,
                    review_records,
                    insights,
                )
            )
            if self.include_seller_quality
            else ()
        )
        return OrchestrationResult(
            review_insights=tuple(insights),
            logistics_risks=tuple(risks),
            support_drafts=drafts,
            retention_recommendations=retention,
            seller_quality_signals=seller_signals,
        )
