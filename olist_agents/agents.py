from __future__ import annotations

from collections import defaultdict
from datetime import date
from typing import Iterable

from .models import (
    CustomerProfile,
    ExperienceStatus,
    LogisticsRisk,
    Order,
    RetentionRecommendation,
    Review,
    ReviewInsight,
    SellerQualitySignal,
    SupportDraft,
)


class ReviewsAgent:
    _cause_terms = {
        "logistics": ("atras", "entrega", "transportadora", "frete", "prazo", "extravi"),
        "product": ("produto", "qualidade", "quebrad", "defeito", "tamanho"),
        "seller": ("vendedor", "loja", "anúncio", "anuncio"),
        "service": ("atendimento", "suporte", "resposta", "contato"),
        "payment": ("pagamento", "cobrança", "cobranca", "cartão", "cartao", "pix"),
    }

    def analyze(self, reviews: Iterable[Review]) -> list[ReviewInsight]:
        insights = []
        for review in reviews:
            text = review.comment.casefold()
            cause = next(
                (
                    category
                    for category, terms in self._cause_terms.items()
                    if any(term in text for term in terms)
                ),
                "other",
            )
            insights.append(
                ReviewInsight(
                    review_id=review.review_id,
                    order_id=review.order_id,
                    seller_id=review.seller_id,
                    score=review.score,
                    cause=cause,
                    has_comment=bool(review.comment.strip()),
                )
            )
        return insights


class LogisticsAgent:
    def analyze(
        self,
        orders: Iterable[Order],
        as_of: date,
        logistics_reviews_by_state: dict[str, int] | None = None,
    ) -> list[LogisticsRisk]:
        review_counts = logistics_reviews_by_state or {}
        risks = []
        for order in orders:
            reasons = []
            level = ""
            if order.shipped_at is None and order.shipping_limit_at is not None:
                days_to_limit = (order.shipping_limit_at - as_of).days
                if days_to_limit < 0:
                    reasons.append("postagem ainda não registrada após o limite")
                    level = "high"
                elif days_to_limit <= 1:
                    reasons.append("limite de postagem nas próximas 24 horas")
                    level = "medium"
            elif (
                order.shipped_at is not None
                and order.delivered_at is None
                and order.shipping_limit_at is not None
                and order.shipped_at > order.shipping_limit_at
            ):
                reasons.append("postagem registrada após o limite")
                level = "high"

            if (
                order.delivered_at is None
                and order.estimated_delivery_at is not None
            ):
                days_to_delivery = (order.estimated_delivery_at - as_of).days
                if days_to_delivery < 0:
                    reasons.append("previsão de entrega já ultrapassada")
                    level = "high"
                elif days_to_delivery <= 1 and not level:
                    reasons.append("previsão de entrega nas próximas 24 horas")
                    level = "medium"

            if not reasons:
                continue
            state_count = review_counts.get(order.customer_state, 0)
            if state_count:
                reasons.append(
                    f"{state_count} comentário(s) logístico(s) no lote "
                    f"para {order.customer_state}"
                )
            action = (
                "Verificar o andamento com a operação; qualquer mudança de prazo "
                "ou transportadora requer aprovação humana."
            )
            risks.append(
                LogisticsRisk(
                    order_id=order.order_id,
                    customer_id=order.customer_id,
                    seller_id=order.seller_id,
                    customer_state=order.customer_state,
                    level=level,
                    reasons=tuple(reasons),
                    recommended_action=action,
                )
            )
        return risks


class SupportAgent:
    _sensitive_terms = (
        "reembolso",
        "estorno",
        "cancelar",
        "cancelamento",
        "chargeback",
        "fraude",
        "processo",
        "advogado",
    )

    def draft(self, order: Order, request: str, as_of: date) -> SupportDraft:
        normalized_request = request.casefold()
        if any(term in normalized_request for term in self._sensitive_terms):
            return SupportDraft(
                order_id=order.order_id,
                message="Vou encaminhar sua solicitação para atendimento humano.",
                escalated=True,
                escalation_reason="solicitação sensível ou financeira",
            )

        if order.delivered_at is not None:
            return SupportDraft(
                order_id=order.order_id,
                message=f"O pedido consta como entregue em {order.delivered_at.isoformat()}.",
                escalated=False,
            )
        if order.shipped_at is not None:
            if order.estimated_delivery_at is None:
                return self._missing_facts(order)
            message = (
                "O pedido consta como enviado. "
                f"A previsão registrada é {order.estimated_delivery_at.isoformat()}."
            )
            if order.estimated_delivery_at < as_of:
                return SupportDraft(
                    order_id=order.order_id,
                    message=(
                        f"A previsão registrada ({order.estimated_delivery_at.isoformat()}) "
                        "já passou. Não há uma nova data confirmada; um atendente "
                        "precisa verificar o caso."
                    ),
                    escalated=True,
                    escalation_reason="previsão de entrega ultrapassada",
                )
            return SupportDraft(
                order_id=order.order_id,
                message=message,
                escalated=False,
            )
        if order.status.casefold() in {"processing", "approved", "created"}:
            if order.shipping_limit_at is None:
                return self._missing_facts(order)
            return SupportDraft(
                order_id=order.order_id,
                message=(
                    "O pedido ainda não consta como enviado. "
                    f"O limite de postagem registrado é {order.shipping_limit_at.isoformat()}."
                ),
                escalated=False,
            )
        return self._missing_facts(order)

    @staticmethod
    def _missing_facts(order: Order) -> SupportDraft:
        return SupportDraft(
            order_id=order.order_id,
            message="Não consigo confirmar o status com os dados disponíveis; um atendente precisa verificar.",
            escalated=True,
            escalation_reason="dados insuficientes para informar o status",
        )


class RetentionAgent:
    def recommend(
        self,
        profile: CustomerProfile,
        as_of: date,
        blocked_customer_ids: set[str] | None = None,
    ) -> RetentionRecommendation:
        if profile.opted_out:
            return self._ineligible(profile.customer_id, "cliente optou por não receber comunicações")
        if profile.customer_id in (blocked_customer_ids or set()):
            return self._ineligible(profile.customer_id, "pedido em risco requer atendimento primeiro")
        if profile.experience_status == ExperienceStatus.UNRESOLVED:
            return self._ineligible(profile.customer_id, "problema do cliente ainda não resolvido")
        if profile.experience_status not in {
            ExperienceStatus.GOOD,
            ExperienceStatus.RESOLVED,
        }:
            return self._ineligible(profile.customer_id, "experiência não validada como boa ou resolvida")
        if profile.purchase_count != 1:
            return self._ineligible(profile.customer_id, "cliente não está no segmento de compra única")

        days_since_purchase = (as_of - profile.last_purchase_at).days
        if days_since_purchase < 0 or days_since_purchase > 30:
            return self._ineligible(profile.customer_id, "fora da janela de reengajamento de 30 dias")
        return RetentionRecommendation(
            customer_id=profile.customer_id,
            eligible=True,
            reason="compra única, experiência validada e dentro da janela de 30 dias",
            recommendation="Sugerir uma mensagem relevante à categoria, sujeita à aprovação de Marketing.",
        )

    @staticmethod
    def _ineligible(customer_id: str, reason: str) -> RetentionRecommendation:
        return RetentionRecommendation(
            customer_id=customer_id,
            eligible=False,
            reason=reason,
        )


class SellerQualityAgent:
    def analyze(
        self,
        orders: Iterable[Order],
        reviews: Iterable[Review],
        insights: Iterable[ReviewInsight],
    ) -> list[SellerQualitySignal]:
        orders_by_seller: dict[str, list[Order]] = defaultdict(list)
        reviews_by_seller: dict[str, list[Review]] = defaultdict(list)
        logistics_reviews = defaultdict(int)
        for order in orders:
            orders_by_seller[order.seller_id].append(order)
        for review in reviews:
            reviews_by_seller[review.seller_id].append(review)
        for insight in insights:
            if insight.cause == "logistics":
                logistics_reviews[insight.seller_id] += 1

        signals = []
        for seller_id in sorted(set(orders_by_seller) | set(reviews_by_seller)):
            seller_reviews = reviews_by_seller[seller_id]
            seller_orders = orders_by_seller[seller_id]
            scores = [review.score for review in seller_reviews]
            average_score = sum(scores) / len(scores) if scores else None
            negative_rate = (
                sum(score <= 2 for score in scores) / len(scores) if scores else None
            )
            eligible_shipments = [
                order
                for order in seller_orders
                if order.shipping_limit_at is not None and order.shipped_at is not None
            ]
            late_rate = (
                sum(order.shipped_at > order.shipping_limit_at for order in eligible_shipments)
                / len(eligible_shipments)
                if eligible_shipments
                else None
            )
            needs_attention = (
                (average_score is not None and average_score < 3.5)
                or (negative_rate is not None and negative_rate > 0.25)
            )
            if not needs_attention:
                continue
            signals.append(
                SellerQualitySignal(
                    seller_id=seller_id,
                    average_score=average_score,
                    negative_review_rate=negative_rate,
                    late_shipping_rate=late_rate,
                    logistics_review_count=logistics_reviews[seller_id],
                    recommendation=(
                        "Revisar causas e oferecer apoio ao vendedor; qualquer sanção "
                        "ou restrição depende de decisão humana."
                    ),
                )
            )
        return signals
