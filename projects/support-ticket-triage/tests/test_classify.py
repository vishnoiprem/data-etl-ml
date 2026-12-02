"""Tests for the ticket classifier."""

from __future__ import annotations

from conftest import make_ticket
from support_ticket_triage import (
    Category,
    Priority,
    RoutingRule,
    classify_category,
    classify_priority,
    route,
)


def test_a_billing_ticket_is_classified_as_billing():
    t = make_ticket(subject="Charged twice for the invoice",
                    body="We were charged twice and want a refund")
    category, _ = classify_category(t)
    assert category is Category.BILLING


def test_a_bug_ticket_is_classified_as_a_bug():
    t = make_ticket(subject="API returns 500 on every request",
                    body="Every call throws an exception. It is broken.")
    category, _ = classify_category(t)
    assert category is Category.BUG


def test_a_how_to_ticket_is_classified_as_how_to():
    t = make_ticket(subject="How do I export a report?",
                    body="Looking for a guide or tutorial")
    category, _ = classify_category(t)
    assert category is Category.HOW_TO


def test_a_feature_request_is_classified_as_a_feature_request():
    t = make_ticket(subject="Feature request: bulk import",
                    body="Please add this feature, it would be great")
    category, _ = classify_category(t)
    assert category is Category.FEATURE_REQUEST


def test_an_account_ticket_is_classified_as_account():
    t = make_ticket(subject="Cannot log in after reset",
                    body="I reset my password and am locked out")
    category, _ = classify_category(t)
    assert category is Category.ACCOUNT


def test_an_integration_ticket_is_classified_as_integration():
    t = make_ticket(subject="Zapier integration stopped syncing",
                    body="The webhook is not firing")
    category, _ = classify_category(t)
    assert category is Category.INTEGRATION


def test_a_performance_ticket_is_classified_as_performance():
    t = make_ticket(subject="Dashboard is very slow",
                    body="Requests are timing out, performance problem")
    category, _ = classify_category(t)
    assert category is Category.PERFORMANCE


def test_an_unrecognisable_ticket_is_other():
    t = make_ticket(subject="Hello", body="Just saying hi")
    category, _ = classify_category(t)
    assert category is Category.OTHER


def test_a_security_ticket_overrides_its_keywords():
    # "webhook" would normally make this an integration ticket.
    t = make_ticket(subject="Possible data leak in webhook logs",
                    body="Customer data leaked into our webhook logs")
    category, signals = classify_category(t)
    assert category is Category.OTHER
    assert signals["override"] == "security"


def test_a_full_outage_overrides_the_login_keywords():
    # "log in" would normally make this an account ticket.
    t = make_ticket(subject="Site is down for everyone",
                    body="None of our team can log in at all. A total outage.")
    category, signals = classify_category(t)
    assert category is Category.BUG
    assert signals["override"] == "outage"


def test_a_churn_threat_is_not_filed_as_billing():
    t = make_ticket(subject="Third time asking about SSO",
                    body="This is unacceptable. We are cancelling our subscription.")
    category, _ = classify_category(t)
    assert category is not Category.BILLING


def test_a_bug_beats_a_how_to_in_the_same_ticket():
    t = make_ticket(subject="How do I fix the error?",
                    body="The export fails with an exception. It is broken.")
    category, _ = classify_category(t)
    assert category is Category.BUG


def test_a_single_user_is_low_priority():
    t = make_ticket(subject="Question about billing", affected_users=1)
    priority, _ = classify_priority(t, Category.BILLING)
    assert priority is Priority.P4


def test_many_affected_users_raises_the_priority():
    t = make_ticket(subject="Something is wrong", affected_users=150)
    priority, _ = classify_priority(t, Category.BUG)
    assert priority is Priority.P1


def test_revenue_at_risk_raises_the_priority():
    t = make_ticket(subject="Something is wrong", revenue_at_risk=20000.0)
    priority, _ = classify_priority(t, Category.BILLING)
    assert priority is Priority.P1


def test_a_security_ticket_is_always_p1():
    t = make_ticket(subject="We think there was a breach")
    priority, signals = classify_priority(t, Category.OTHER)
    assert priority is Priority.P1
    assert signals["security_signals"]


def test_a_blocked_user_is_p2():
    t = make_ticket(subject="Cannot log in", affected_users=1)
    priority, _ = classify_priority(t, Category.ACCOUNT)
    assert priority is Priority.P2


def test_priority_signals_never_lower_an_already_high_priority():
    t = make_ticket(subject="Breach", affected_users=1, revenue_at_risk=0.0)
    priority, _ = classify_priority(t, Category.OTHER)
    assert priority is Priority.P1


def test_an_angry_customer_is_tagged_not_raised():
    t = make_ticket(subject="This is unacceptable", body="worst support ever")
    priority, signals = classify_priority(t, Category.BILLING)
    assert priority is Priority.P4
    assert signals["angry_signals"]


def test_a_rule_routes_by_category():
    t = make_ticket(subject="Charged twice for the invoice")
    rules = (RoutingRule(name="billing", category=Category.BILLING, queue="billing"),)
    a = route(t, rules)
    assert a.queue == "billing"
    assert a.category is Category.BILLING


def test_the_first_matching_rule_wins():
    t = make_ticket(subject="Charged twice for the invoice")
    rules = (
        RoutingRule(name="first", category=Category.BILLING, queue="first"),
        RoutingRule(name="second", category=Category.BILLING, queue="second"),
    )
    assert route(t, rules).queue == "first"


def test_an_unmatched_ticket_goes_to_the_general_queue():
    t = make_ticket(subject="Something is wrong")
    assert route(t, ()).queue == "general"


def test_a_rule_can_raise_the_priority():
    t = make_ticket(subject="Question about billing")
    rules = (
        RoutingRule(name="vip", category=Category.BILLING, queue="vip",
                    priority=Priority.P1),
    )
    assert route(t, rules).priority is Priority.P1


def test_a_rule_can_require_an_account_tier():
    t = make_ticket(subject="Charged twice for the invoice", tier="free")
    rules = (
        RoutingRule(name="enterprise", category=Category.BILLING, queue="ent",
                    account_tier="enterprise"),
    )
    assert route(t, rules).queue == "general"


def test_a_security_rule_fires_regardless_of_category():
    t = make_ticket(subject="Data leak in the webhook logs")
    rules = (
        RoutingRule(name="sec", category=Category.OTHER, queue="security",
                    priority=Priority.P1, tag="security",
                    keywords=("data leak",)),
    )
    a = route(t, rules)
    assert a.queue == "security"
    assert "security" in a.tags


def test_a_security_ticket_is_tagged_even_without_a_rule():
    t = make_ticket(subject="Possible data leak")
    a = route(t, ())
    assert "security" in a.tags


def test_the_assignment_is_json_friendly():
    a = route(make_ticket(subject="Charged twice"), ())
    payload = a.as_dict()
    assert payload["category"] == "billing"
    assert isinstance(payload["tags"], list)
