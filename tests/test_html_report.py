import tempfile
import unittest
from datetime import date
from pathlib import Path

from olist_agents.html_report import render_html_report, write_html_report
from olist_agents.models import (
    LogisticsRisk,
    RetentionRecommendation,
    ReviewInsight,
    SellerQualitySignal,
    SupportDraft,
)
from olist_agents.orchestrator import OrchestrationResult


class HtmlReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.result = OrchestrationResult(
            review_insights=(
                ReviewInsight("review-001", "order-001", "seller-001", 2, "logistics", True),
                ReviewInsight("review-002", "order-002", "seller-002", 5, "product", True),
            ),
            logistics_risks=(
                LogisticsRisk(
                    order_id="order-001",
                    customer_id="customer-001",
                    seller_id="seller-001",
                    customer_state="SP",
                    level="high",
                    reasons=("<img src=x>",),
                    recommended_action='<script>alert("x")</script>',
                ),
            ),
            support_drafts=(
                SupportDraft(
                    "order-001",
                    "A previsao passou; um atendente deve verificar.",
                    escalated=True,
                    escalation_reason="previsao vencida",
                ),
            ),
            retention_recommendations=(
                RetentionRecommendation(
                    "customer-001",
                    False,
                    "pedido em risco requer atendimento primeiro",
                ),
                RetentionRecommendation(
                    "customer-002",
                    True,
                    "experiencia validada e dentro da janela",
                    "Sugerir contato sujeito a aprovacao.",
                ),
            ),
            seller_quality_signals=(
                SellerQualitySignal(
                    "seller-001",
                    2.0,
                    1.0,
                    1.0,
                    1,
                    "Revisar causas com acompanhamento humano.",
                ),
            ),
        )

    def test_report_contains_dashboard_and_escapes_dynamic_content(self) -> None:
        report = render_html_report(self.result, date(2026, 12, 14), 2, 1)

        self.assertIn('<html lang="pt-BR">', report)
        self.assertIn("Painel de operações", report)
        self.assertIn("Risco Alto", report)
        self.assertIn("&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;", report)
        self.assertIn("&lt;img src=x&gt;", report)
        self.assertNotIn("<script>alert", report)

    def test_writer_creates_utf8_report_in_requested_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "reports" / "olist.html"

            written_path = write_html_report(
                self.result,
                date(2026, 12, 14),
                2,
                1,
                output_path,
            )

            self.assertEqual(written_path, output_path)
            self.assertIn(
                "Avaliações analisadas",
                output_path.read_text(encoding="utf-8"),
            )

    def test_report_explains_academic_relevance_and_scope(self) -> None:
        report = render_html_report(self.result, date(2026, 12, 14), 2, 1)

        self.assertIn("Fundamentação acadêmica do Tech Challenge", report)
        for topic in (
            "Reviews e voz do cliente",
            "Logística e priorização",
            "Atendimento assistido",
            "Retenção responsável",
            "Qualidade de vendedores",
            "Orquestração multiagente",
            "Reprodutibilidade e validação",
            "Ética, privacidade e governança",
        ):
            self.assertIn(topic, report)
        self.assertIn("não representam resultados empíricos", report)
        self.assertEqual(report.count("Alta relevância"), 8)

    def test_report_maps_agents_to_actions_and_run_results(self) -> None:
        report = render_html_report(self.result, date(2026, 12, 14), 2, 1)

        for agent in (
            "OlistOrchestrator",
            "ReviewsAgent",
            "LogisticsAgent",
            "SupportAgent",
            "RetentionAgent",
            "SellerQualityAgent (opcional)",
        ):
            self.assertIn(agent, report)
        self.assertIn("Resultado nesta execução", report)
        self.assertIn("order-001 (alto)", report)
        self.assertIn("2 avaliação(ões) classificada(s): 1 de logística, 1 de produto", report)
        self.assertIn("1 rascunho(s), 1 escalado(s), 0 enviado(s)", report)
        self.assertIn("1 de 2 cliente(s) elegível(is): customer-002", report)
        self.assertIn("seller-001", report)


if __name__ == "__main__":
    unittest.main()
