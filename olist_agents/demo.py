from datetime import date
from pathlib import Path

from .html_report import write_html_report
from .models import CustomerProfile, ExperienceStatus, Order, Review
from .orchestrator import OrchestrationResult, OlistOrchestrator


def _print_section(title: str, count: int) -> None:
    print(f"\n{'=' * 68}\n{title.upper()} ({count})\n{'-' * 68}")


def _format_percentage(value: float | None) -> str:
    return f"{value:.0%}" if value is not None else "Sem dados"


def _print_report(
    result: OrchestrationResult,
    as_of: date,
    order_count: int,
    review_count: int,
) -> None:
    eligible_customers = sum(
        recommendation.eligible
        for recommendation in result.retention_recommendations
    )
    print("=" * 68)
    print("  OLIST | PAINEL DE OPERACOES")
    print(f"  Data da analise: {as_of:%d/%m/%Y}")
    print("=" * 68)
    print(
        f"  {order_count} pedidos  |  {review_count} avaliacoes  |  "
        f"{len(result.logistics_risks)} risco(s) logistico(s)  |  "
        f"{eligible_customers} cliente(s) elegivel(is) a retencao"
    )
    print("  Modo demonstracao: nenhuma mensagem enviada ou pedido alterado.")

    _print_section("Avaliacoes analisadas", len(result.review_insights))
    causes = {"logistics": "Logistica", "product": "Produto", "other": "Outro"}
    for insight in result.review_insights:
        cause = causes.get(insight.cause, insight.cause)
        comment_status = "comentario disponivel" if insight.has_comment else "sem comentario"
        print(
            f"  Pedido {insight.order_id} | Nota {insight.score}/5 | "
            f"Categoria: {cause} | {comment_status}"
        )

    _print_section("Alertas logisticos", len(result.logistics_risks))
    if not result.logistics_risks:
        print("  Nenhum pedido sinalizado.")
    level_labels = {"high": "ALTO", "medium": "MEDIO", "low": "BAIXO"}
    for risk in result.logistics_risks:
        level = level_labels.get(risk.level.lower(), risk.level.upper())
        print(
            f"  [{level}] Pedido {risk.order_id} "
            f"(cliente {risk.customer_id})"
        )
        print(f"    Motivos: {'; '.join(risk.reasons)}")
        print(f"    Proximo passo: {risk.recommended_action}")
        if risk.requires_human_approval:
            print("    Aprovacao humana necessaria.")

    _print_section("Atendimento - rascunhos", len(result.support_drafts))
    if not result.support_drafts:
        print("  Nenhum rascunho necessario.")
    for draft in result.support_drafts:
        status = "ESCALADO" if draft.escalated else "Pronto para revisao"
        print(f"  [{status}] Pedido {draft.order_id} - NAO ENVIADO")
        print(f'    "{draft.message}"')
        if draft.escalation_reason:
            print(f"    Motivo do escalonamento: {draft.escalation_reason}")

    _print_section("Retencao - recomendacoes", len(result.retention_recommendations))
    if not result.retention_recommendations:
        print("  Nenhuma recomendacao nesta analise.")
    for recommendation in result.retention_recommendations:
        status = "ELEGIVEL" if recommendation.eligible else "NAO ELEGIVEL"
        print(f"  [{status}] Cliente {recommendation.customer_id}")
        print(f"    Motivo: {recommendation.reason}")
        if recommendation.recommendation:
            print(f"    Sugestao: {recommendation.recommendation}")
        if recommendation.requires_marketing_approval:
            print("    Sujeito a aprovacao de Marketing; nenhuma campanha foi enviada.")

    _print_section("Qualidade de vendedores", len(result.seller_quality_signals))
    if not result.seller_quality_signals:
        print("  Nenhum sinal identificado.")
    for signal in result.seller_quality_signals:
        print(f"  Vendedor {signal.seller_id}")
        average_score = (
            f"{signal.average_score:.1f}/5"
            if signal.average_score is not None
            else "Sem dados"
        )
        print(f"    Nota media: {average_score}")
        print(f"    Avaliacoes negativas: {_format_percentage(signal.negative_review_rate)}")
        print(f"    Envios atrasados: {_format_percentage(signal.late_shipping_rate)}")
        print(f"    Avaliacoes sobre logistica: {signal.logistics_review_count}")
        print(f"    Recomendacao: {signal.recommendation}")
        if signal.requires_human_review:
            print("    Revisao humana necessaria; nenhuma sancao foi aplicada.")


def main() -> None:
    as_of = date(2026, 12, 14)
    orders = [
        Order(
            order_id="order-001",
            customer_id="customer-001",
            seller_id="seller-001",
            status="shipped",
            purchased_at=date(2026, 12, 1),
            shipping_limit_at=date(2026, 12, 3),
            shipped_at=date(2026, 12, 4),
            estimated_delivery_at=date(2026, 12, 12),
            customer_state="AL",
            seller_state="SP",
            product_category="casa",
            amount=129.90,
        ),
        Order(
            order_id="order-002",
            customer_id="customer-002",
            seller_id="seller-002",
            status="processing",
            purchased_at=date(2026, 12, 13),
            shipping_limit_at=date(2026, 12, 18),
            estimated_delivery_at=date(2026, 12, 23),
            customer_state="SP",
            seller_state="MG",
        ),
    ]
    reviews = [
        Review(
            review_id="review-001",
            order_id="order-001",
            seller_id="seller-001",
            score=2,
            comment="A entrega atrasou e o pedido ainda não chegou.",
        ),
        Review(
            review_id="review-002",
            order_id="order-002",
            seller_id="seller-002",
            score=5,
            comment="Produto excelente.",
        ),
    ]
    customers = [
        CustomerProfile(
            customer_id="customer-001",
            purchase_count=1,
            last_purchase_at=date(2026, 12, 1),
            experience_status=ExperienceStatus.UNRESOLVED,
        ),
        CustomerProfile(
            customer_id="customer-002",
            purchase_count=1,
            last_purchase_at=date(2026, 12, 13),
            experience_status=ExperienceStatus.GOOD,
            categories=("casa",),
        ),
    ]

    result = OlistOrchestrator(include_seller_quality=True).run(
        reviews=reviews,
        orders=orders,
        customers=customers,
        as_of=as_of,
    )
    _print_report(result, as_of, len(orders), len(reviews))
    report_path = Path(__file__).resolve().parents[1] / "olist_report.html"
    write_html_report(result, as_of, len(orders), len(reviews), report_path)
    print(f"\nRelatorio HTML gerado: {report_path}")


if __name__ == "__main__":
    main()
