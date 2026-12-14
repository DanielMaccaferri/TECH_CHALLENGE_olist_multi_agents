import unittest
from datetime import date

from olist_agents.agents import LogisticsAgent, RetentionAgent, ReviewsAgent, SupportAgent
from olist_agents.models import (
    CustomerProfile,
    ExperienceStatus,
    Order,
    Review,
)
from olist_agents.orchestrator import OlistOrchestrator


class ReviewsAgentTests(unittest.TestCase):
    def test_classifies_logistics_comment_and_keeps_empty_comment(self) -> None:
        insights = ReviewsAgent().analyze(
            [
                Review("r1", "o1", "s1", 1, "A entrega atrasou."),
                Review("r2", "o2", "s2", 4, "   "),
            ]
        )

        self.assertEqual(insights[0].cause, "logistics")
        self.assertTrue(insights[0].has_comment)
        self.assertEqual(insights[1].cause, "other")
        self.assertFalse(insights[1].has_comment)

    def test_rejects_review_score_outside_document_scale(self) -> None:
        with self.assertRaises(ValueError):
            Review("r1", "o1", "s1", 0)


class LogisticsAndSupportTests(unittest.TestCase):
    def test_flags_overdue_order_but_not_order_with_future_dates(self) -> None:
        orders = [
            Order(
                "late",
                "c1",
                "s1",
                "shipped",
                date(2026, 12, 1),
                shipping_limit_at=date(2026, 12, 2),
                shipped_at=date(2026, 12, 3),
                estimated_delivery_at=date(2026, 12, 10),
            ),
            Order(
                "future",
                "c2",
                "s2",
                "processing",
                date(2026, 12, 13),
                shipping_limit_at=date(2026, 12, 16),
                estimated_delivery_at=date(2026, 12, 20),
            ),
            Order(
                "already-delivered",
                "c3",
                "s3",
                "delivered",
                date(2026, 12, 1),
                shipping_limit_at=date(2026, 12, 2),
                shipped_at=date(2026, 12, 3),
                estimated_delivery_at=date(2026, 12, 10),
                delivered_at=date(2026, 12, 11),
            ),
        ]

        risks = LogisticsAgent().analyze(orders, date(2026, 12, 14))

        self.assertEqual([risk.order_id for risk in risks], ["late"])
        self.assertEqual(risks[0].level, "high")
        self.assertTrue(risks[0].requires_human_approval)

    def test_sensitive_request_escalates_and_draft_is_never_sent(self) -> None:
        order = Order("o1", "c1", "s1", "shipped", date(2026, 12, 1))

        draft = SupportAgent().draft(order, "Quero reembolso", date(2026, 12, 14))

        self.assertTrue(draft.escalated)
        self.assertFalse(draft.sent)


class RetentionAndOrchestrationTests(unittest.TestCase):
    def test_retention_requires_resolved_experience_and_30_day_window(self) -> None:
        agent = RetentionAgent()
        as_of = date(2026, 12, 14)
        good_profile = CustomerProfile(
            "c1", 1, date(2026, 12, 1), ExperienceStatus.GOOD
        )
        unresolved_profile = CustomerProfile(
            "c2", 1, date(2026, 12, 1), ExperienceStatus.UNRESOLVED
        )

        self.assertTrue(agent.recommend(good_profile, as_of).eligible)
        self.assertFalse(agent.recommend(unresolved_profile, as_of).eligible)
        self.assertFalse(
            agent.recommend(good_profile, as_of, {"c1"}).eligible
        )

    def test_orchestrator_routes_risk_to_support_and_blocks_retention(self) -> None:
        order = Order(
            "o1",
            "c1",
            "s1",
            "shipped",
            date(2026, 12, 1),
            shipping_limit_at=date(2026, 12, 2),
            shipped_at=date(2026, 12, 3),
            estimated_delivery_at=date(2026, 12, 10),
            customer_state="AL",
        )
        profile = CustomerProfile(
            "c1", 1, date(2026, 12, 1), ExperienceStatus.GOOD
        )
        result = OlistOrchestrator().run(
            reviews=[],
            orders=[order],
            customers=[profile],
            as_of=date(2026, 12, 14),
        )

        self.assertEqual(len(result.logistics_risks), 1)
        self.assertEqual(len(result.support_drafts), 1)
        self.assertFalse(result.support_drafts[0].sent)
        self.assertFalse(result.retention_recommendations[0].eligible)
        self.assertEqual(result.seller_quality_signals, ())


if __name__ == "__main__":
    unittest.main()
