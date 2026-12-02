"""The judgement: whether a preferential origin claim will hold, and
what it is worth.

The tests are grouped by the question they answer, and each one pins
a single thing the tool has to get right.
"""

from __future__ import annotations

from datetime import date

import pytest

from roo import Agreement, Policy, Rule, RuleKind, Severity, Shipment, Status, assess

AGREEMENT_EXPIRES = date(2030, 12, 31)

#: The agreement the shipments are made under.
AGREEMENT = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=AGREEMENT_EXPIRES,
    rules=(
        Rule(
            rule_id="R-VALUE",
            description="frozen concentrated orange juice",
            kind=RuleKind.VALUE_TOLERANCE,
            domestic_value_share=0.40,
            required_tariff_code="2009.12",
        ),
        Rule(
            rule_id="R-CHANGE",
            description="stainless steel butt weld fittings",
            kind=RuleKind.TARIFF_CHANGE,
            required_tariff_code="7307.29",
        ),
        Rule(
            rule_id="R-WHOLLY",
            description="woven polyester filtration cloth",
            kind=RuleKind.WHOLLY_OBTAINED,
            required_tariff_code="5602.11",
        ),
        Rule(
            rule_id="R-DIRECT",
            description="aluminium sheet coils",
            kind=RuleKind.DIRECT_TRANSPORT,
            required_tariff_code="7606.11",
        ),
    ),
)

#: The policy the book is judged under.
POLICY = Policy(
    domestic_value_tolerance=0.40,
    de_minimis_value=1_000.0,
    direct_transport_required=True,
    value_threshold=5_000.0,
)


def make_shipment(
    shipment_id: str = "RO-1",
    tariff_code: str = "2009.12",
    claimed_origin: str = "Vietnam",
    shipped_from: str = "Vietnam",
    value: float = 100_000.0,
    duty_paid: float = 0.0,
    domestic_value_share: float = 0.60,
    origin_tariff_code: str = "",
    evidence_on_file: bool = True,
    claim_made: bool = True,
    agreement: Agreement | None = AGREEMENT,
    claimed_on: date | None = date(2026, 3, 14),
) -> Shipment:
    """A shipment with the facts that matter."""
    return Shipment(
        shipment_id=shipment_id,
        description="a thing",
        tariff_code=tariff_code,
        claimed_origin=claimed_origin,
        shipped_from=shipped_from,
        value=value,
        duty_paid=duty_paid,
        domestic_value_share=domestic_value_share,
        origin_tariff_code=origin_tariff_code,
        evidence_on_file=evidence_on_file,
        claim_made=claim_made,
        agreement=agreement,
        claimed_on=claimed_on,
    )


class TestTheRule:
    """Which rule applies, and whether it is met."""

    def test_a_rule_is_found_for_the_shipments_heading(self) -> None:
        shipment = make_shipment(tariff_code="2009.12")
        assert shipment.rule is not None
        assert shipment.rule.rule_id == "R-VALUE"

    def test_there_is_no_rule_for_a_heading_the_agreement_does_not_cover(self) -> None:
        shipment = make_shipment(tariff_code="3926.90")
        assert shipment.rule is None

    def test_a_value_tolerance_rule_is_met_above_the_threshold(self) -> None:
        shipment = make_shipment(domestic_value_share=0.60)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_value_tolerance_rule_is_not_met_below_the_threshold(self) -> None:
        shipment = make_shipment(domestic_value_share=0.30)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_value_tolerance_rule_is_met_exactly_on_the_threshold(self) -> None:
        shipment = make_shipment(domestic_value_share=0.40)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_wholly_obtained_rule_is_not_met_by_a_partial_share(self) -> None:
        shipment = make_shipment(tariff_code="5602.11", domestic_value_share=0.22)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_wholly_obtained_rule_is_met_by_the_whole_share(self) -> None:
        shipment = make_shipment(tariff_code="5602.11", domestic_value_share=1.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_tariff_change_rule_is_not_met_when_the_heading_did_not_change(self) -> None:
        # The goods stayed in the heading they started in, so nothing
        # changed.
        shipment = make_shipment(
            tariff_code="7307.29",
            origin_tariff_code="7307.29",
        )
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_tariff_change_rule_is_met_when_the_heading_changed(self) -> None:
        shipment = make_shipment(
            tariff_code="7307.29",
            origin_tariff_code="7307.21",
        )
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_tariff_change_rule_is_not_met_when_the_heading_is_not_supplied(self) -> None:
        # The heading the goods came from has not been supplied. An
        # unknown is not a yes.
        shipment = make_shipment(tariff_code="7307.29", origin_tariff_code="")
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_direct_transport_rule_is_not_met_when_the_goods_were_rerouted(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.AT_RISK


class TestTheEvidence:
    """The evidence is a separate thing from the facts."""

    def test_a_claim_without_the_evidence_is_not_qualified(self) -> None:
        shipment = make_shipment(evidence_on_file=False)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.EVIDENCE_MISSING

    def test_a_claim_without_the_evidence_is_not_at_risk(self) -> None:
        # The facts are right. The problem is the paperwork, and the
        # two are different problems.
        shipment = make_shipment(evidence_on_file=False)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is not Status.AT_RISK

    def test_missing_evidence_is_work_to_do_and_not_a_bill_to_budget(self) -> None:
        shipment = make_shipment(evidence_on_file=False, value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.MEDIUM


class TestTheStatus:
    """Where the claim stands."""

    def test_a_claim_that_holds_is_qualified(self) -> None:
        shipment = make_shipment()
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_shipment_with_no_agreement_is_unknown(self) -> None:
        shipment = make_shipment(agreement=None)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.UNKNOWN

    def test_a_shipment_with_no_rule_is_unknown(self) -> None:
        shipment = make_shipment(tariff_code="3926.90")
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.UNKNOWN

    def test_a_claim_made_after_the_agreement_expired_is_at_risk(self) -> None:
        shipment = make_shipment(claimed_on=date(2031, 6, 1))
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.AT_RISK

    def test_a_claim_made_before_the_agreement_expired_is_not_at_risk(self) -> None:
        shipment = make_shipment(claimed_on=date(2030, 12, 31))
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_claim_made_after_the_rule_expired_is_at_risk(self) -> None:
        expiring = Agreement(
            agreement_id="EVFTA",
            standard_rate=0.08,
            preferential_rate=0.00,
            expires_on=AGREEMENT_EXPIRES,
            rules=(
                Rule(
                    rule_id="R-EXPIRING",
                    kind=RuleKind.WHOLLY_OBTAINED,
                    required_tariff_code="2009.12",
                    expires_on=date(2026, 1, 1),
                ),
            ),
        )
        shipment = make_shipment(agreement=expiring, claimed_on=date(2026, 3, 14))
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.AT_RISK

    def test_direct_transport_can_be_switched_off(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), Policy(direct_transport_required=False))
        assert book.exposures[0].status is Status.QUALIFIED


class TestTheMoney:
    """The three duties are three different numbers."""

    def test_the_duty_at_the_preferential_rate_is_the_value_times_the_rate(self) -> None:
        shipment = make_shipment(value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_preferential == pytest.approx(0.0)

    def test_the_duty_at_the_standard_rate_is_the_value_times_the_rate(self) -> None:
        shipment = make_shipment(value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_standard == pytest.approx(8_000.0)

    def test_the_preference_is_worth_the_difference_between_the_two_rates(self) -> None:
        shipment = make_shipment(value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_saved == pytest.approx(8_000.0)

    def test_the_duty_already_paid_is_a_separate_number(self) -> None:
        shipment = make_shipment(value=100_000.0, duty_paid=1_234.56)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].shipment.duty_paid == pytest.approx(1_234.56)

    def test_a_shipment_with_no_agreement_has_no_duty_at_either_rate(self) -> None:
        shipment = make_shipment(agreement=None, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_standard == pytest.approx(0.0)
        assert book.exposures[0].duty_at_preferential == pytest.approx(0.0)


class TestWhatIsAtStake:
    """What is at stake is the money genuinely in question."""

    def test_a_claim_that_holds_has_nothing_at_stake(self) -> None:
        shipment = make_shipment(value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(0.0)

    def test_a_claim_that_is_not_met_has_the_whole_preference_at_stake(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(8_000.0)

    def test_a_claim_that_is_at_risk_has_the_whole_preference_at_stake(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(8_000.0)

    def test_a_shipment_where_nothing_was_claimed_has_nothing_at_stake(self) -> None:
        # It was declared at the standard rate. It paid the standard
        # rate and it is owed nothing.
        shipment = make_shipment(claim_made=False, value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(0.0)

    def test_a_shipment_with_no_rule_has_nothing_at_stake(self) -> None:
        shipment = make_shipment(tariff_code="3926.90", value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(0.0)

    def test_a_shipment_where_nothing_was_claimed_has_no_preference_worth(self) -> None:
        shipment = make_shipment(claim_made=False, value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_saved == pytest.approx(0.0)

    def test_a_shipment_with_no_rule_has_no_preference_worth(self) -> None:
        shipment = make_shipment(tariff_code="3926.90", value=1_000_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_saved == pytest.approx(0.0)

    def test_the_preference_worth_is_not_merged_with_what_is_at_stake(self) -> None:
        # A claim that holds saved 8,000.00 and has nothing at stake.
        shipment = make_shipment(value=100_000.0)
        book = assess((shipment,), POLICY)
        exposure = book.exposures[0]
        assert exposure.duty_saved == pytest.approx(8_000.0)
        assert exposure.duty_at_risk == pytest.approx(0.0)

    def test_the_money_at_stake_is_never_negative(self) -> None:
        shipment = make_shipment(value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk >= 0.0


class TestTheSeverity:
    """How much it matters."""

    def test_a_qualified_claim_is_of_no_severity(self) -> None:
        shipment = make_shipment()
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.NONE

    def test_a_shipment_with_nothing_at_stake_is_of_no_severity(self) -> None:
        shipment = make_shipment(claim_made=False)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.NONE

    def test_a_not_met_claim_above_the_threshold_is_high(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.HIGH

    def test_a_not_met_claim_below_the_threshold_is_low(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=10_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.LOW

    def test_an_at_risk_claim_above_the_threshold_is_critical(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.CRITICAL

    def test_an_at_risk_claim_below_the_threshold_is_low(self) -> None:
        shipment = make_shipment(
            tariff_code="7606.11",
            shipped_from="Malaysia",
            value=10_000.0,
        )
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.LOW

    def test_a_small_exposure_is_still_an_exposure(self) -> None:
        # The threshold decides how serious it is, not whether there is
        # one. A business that owes money on a small bill has
        # something to do.
        shipment = make_shipment(domestic_value_share=0.10, value=10_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET
        assert book.exposures[0].duty_at_risk > 0.0


class TestTheBook:
    """The book across every shipment."""

    def test_every_shipment_is_judged(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", evidence_on_file=False),
            make_shipment(shipment_id="RO-3", tariff_code="3926.90"),
        )
        book = assess(shipments, POLICY)
        assert len(book.exposures) == 3

    def test_the_worst_shipment_comes_first(self) -> None:
        good = make_shipment(shipment_id="RO-1")
        bad = make_shipment(
            shipment_id="RO-2",
            tariff_code="7606.11",
            shipped_from="Malaysia",
        )
        book = assess((good, bad), POLICY)
        assert book.exposures[0].shipment.shipment_id == "RO-2"

    def test_the_order_is_by_severity_and_not_by_the_money(self) -> None:
        # The critical one owes less than the high one. Severity is
        # the kind of problem first and the money second.
        critical = make_shipment(
            shipment_id="RO-1",
            tariff_code="7606.11",
            shipped_from="Malaysia",
            value=100_000.0,
        )
        high = make_shipment(
            shipment_id="RO-2",
            domestic_value_share=0.10,
            value=500_000.0,
        )
        book = assess((high, critical), POLICY)
        assert book.exposures[0].shipment.shipment_id == "RO-1"

    def test_the_money_at_stake_is_the_sum_over_the_book(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1", domestic_value_share=0.10, value=100_000.0),
            make_shipment(shipment_id="RO-2", tariff_code="7606.11", shipped_from="Malaysia"),
        )
        book = assess(shipments, POLICY)
        assert book.total_at_risk == pytest.approx(16_000.0)

    def test_the_money_at_stake_counts_nothing_that_is_not_in_question(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1", value=1_000_000.0),
            make_shipment(shipment_id="RO-2", claim_made=False, value=1_000_000.0),
            make_shipment(shipment_id="RO-3", tariff_code="3926.90", value=1_000_000.0),
        )
        book = assess(shipments, POLICY)
        assert book.total_at_risk == pytest.approx(0.0)

    def test_the_worst_severity_is_the_worst_in_the_book(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(
                shipment_id="RO-2",
                tariff_code="7606.11",
                shipped_from="Malaysia",
            ),
        )
        book = assess(shipments, POLICY)
        assert book.worst_severity is Severity.CRITICAL

    def test_an_empty_book_has_nothing_at_stake(self) -> None:
        book = assess((), POLICY)
        assert book.total_at_risk == pytest.approx(0.0)
        assert book.worst_severity is Severity.NONE

    def test_the_problems_are_the_ones_worth_acting_on(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", domestic_value_share=0.10),
        )
        book = assess(shipments, POLICY)
        assert [e.shipment.shipment_id for e in book.problems] == ["RO-2"]

    def test_a_low_exposure_is_not_a_problem_to_act_on(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1", domestic_value_share=0.10, value=1_000.0),
        )
        book = assess(shipments, POLICY)
        assert book.problems == ()


class TestTheDeMinimis:
    """Below the de minimis no duty is collected at all."""

    def test_a_shipment_below_the_de_minimis_has_nothing_at_stake(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=500.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].duty_at_risk == pytest.approx(0.0)

    def test_a_shipment_below_the_de_minimis_is_unknown(self) -> None:
        # The rule was not met, but there was never any duty on the
        # goods to be short of.
        shipment = make_shipment(domestic_value_share=0.10, value=500.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.UNKNOWN

    def test_a_shipment_below_the_de_minimis_is_of_no_severity(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=500.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].severity is Severity.NONE

    def test_a_shipment_above_the_de_minimis_is_still_judged(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_shipment_below_the_de_minimis_says_so(self) -> None:
        shipment = make_shipment(value=500.0)
        book = assess((shipment,), POLICY)
        assert "de minimis" in book.exposures[0].reason_text

    def test_a_de_minimis_of_zero_does_not_exclude_anything(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=500.0)
        book = assess((shipment,), Policy(de_minimis_value=0.0))
        assert book.exposures[0].status is Status.NOT_MET


class TestTheTolerance:
    """Two yardsticks: the rule's threshold and the business's own."""

    def test_a_share_above_both_thresholds_is_met(self) -> None:
        shipment = make_shipment(domestic_value_share=0.60)
        book = assess((shipment,), Policy(domestic_value_tolerance=0.50))
        assert book.exposures[0].status is Status.QUALIFIED

    def test_a_share_below_the_businesss_tolerance_is_not_met(self) -> None:
        # The rule would accept 40%, but this business holds itself to
        # 50%. The stricter measure is the one that applies.
        shipment = make_shipment(domestic_value_share=0.45)
        book = assess((shipment,), Policy(domestic_value_tolerance=0.50))
        assert book.exposures[0].status is Status.NOT_MET

    def test_a_loose_tolerance_cannot_claim_what_the_rule_does_not_give(self) -> None:
        # The rule needs 40%. A tolerance of 20% does not loosen the
        # rule: the stricter of the two still applies.
        shipment = make_shipment(domestic_value_share=0.30)
        book = assess((shipment,), Policy(domestic_value_tolerance=0.20))
        assert book.exposures[0].status is Status.NOT_MET

    def test_the_reason_names_the_businesss_tolerance_when_it_is_the_binding_one(
        self,
    ) -> None:
        shipment = make_shipment(domestic_value_share=0.45)
        book = assess((shipment,), Policy(domestic_value_tolerance=0.50))
        assert "50.0%" in book.exposures[0].reason_text

    def test_the_reason_names_the_rules_threshold_when_it_is_the_binding_one(
        self,
    ) -> None:
        shipment = make_shipment(domestic_value_share=0.30)
        book = assess((shipment,), Policy(domestic_value_tolerance=0.20))
        assert "40.0%" in book.exposures[0].reason_text


class TestTheReasons:
    """Why it is what it is, in a sentence."""

    def test_a_qualified_claim_says_the_preference_holds(self) -> None:
        shipment = make_shipment()
        book = assess((shipment,), POLICY)
        assert "preference holds" in book.exposures[0].reason_text

    def test_a_missing_evidence_claim_says_the_evidence_is_not_on_file(self) -> None:
        shipment = make_shipment(evidence_on_file=False)
        book = assess((shipment,), POLICY)
        assert "evidence is not on file" in book.exposures[0].reason_text

    def test_a_not_met_claim_names_the_heading_the_goods_stayed_in(self) -> None:
        shipment = make_shipment(tariff_code="7307.29", origin_tariff_code="7307.29")
        book = assess((shipment,), POLICY)
        assert "7307.29" in book.exposures[0].reason_text

    def test_a_not_met_claim_names_the_heading_the_rule_needs(self) -> None:
        shipment = make_shipment(tariff_code="7307.29", origin_tariff_code="7307.29")
        book = assess((shipment,), POLICY)
        assert "stayed in 7307.29" in book.exposures[0].reason_text

    def test_a_not_met_value_tolerance_names_the_share_it_reached(self) -> None:
        shipment = make_shipment(domestic_value_share=0.30)
        book = assess((shipment,), POLICY)
        assert "30.0%" in book.exposures[0].reason_text

    def test_a_not_met_value_tolerance_names_the_share_the_rule_needs(self) -> None:
        shipment = make_shipment(domestic_value_share=0.30)
        book = assess((shipment,), POLICY)
        assert "40.0%" in book.exposures[0].reason_text

    def test_a_not_met_wholly_obtained_rule_says_the_goods_have_to_be_the_product(self) -> None:
        # The rule needs the goods to be the product of the country
        # outright. Saying only "the claim is not met" does not tell
        # the reader what failed.
        shipment = make_shipment(tariff_code="5602.11", domestic_value_share=0.22)
        book = assess((shipment,), POLICY)
        assert "the product of Vietnam" in book.exposures[0].reason_text

    def test_a_not_met_wholly_obtained_rule_names_the_share_it_reached(self) -> None:
        shipment = make_shipment(tariff_code="5602.11", domestic_value_share=0.22)
        book = assess((shipment,), POLICY)
        assert "22.0%" in book.exposures[0].reason_text

    def test_a_rerouted_shipment_says_where_the_goods_were_shipped_from(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert "Malaysia" in book.exposures[0].reason_text

    def test_a_rerouted_shipment_says_it_did_not_come_straight_through(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert "straight through" in book.exposures[0].reason_text

    def test_a_shipment_with_no_agreement_says_so(self) -> None:
        shipment = make_shipment(agreement=None)
        book = assess((shipment,), POLICY)
        assert "no agreement is named" in book.exposures[0].reason_text

    def test_a_shipment_with_no_rule_names_the_heading(self) -> None:
        shipment = make_shipment(tariff_code="3926.90")
        book = assess((shipment,), POLICY)
        assert "3926.90" in book.exposures[0].reason_text

    def test_a_shipment_where_nothing_was_claimed_says_nothing_was_claimed(self) -> None:
        # It is not looking for a rule that was never needed.
        shipment = make_shipment(claim_made=False)
        book = assess((shipment,), POLICY)
        assert "no preferential origin claim was made" in book.exposures[0].reason_text

    def test_a_reason_names_the_money_that_is_at_stake(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert "8,000.00" in book.exposures[0].reason_text


class TestTheActions:
    """What to do about it."""

    def test_a_qualified_claim_says_there_is_nothing_to_do(self) -> None:
        shipment = make_shipment()
        book = assess((shipment,), POLICY)
        assert book.exposures[0].action_text == "nothing to do"

    def test_a_missing_evidence_claim_says_to_put_the_evidence_on_file(self) -> None:
        shipment = make_shipment(evidence_on_file=False)
        book = assess((shipment,), POLICY)
        assert "put the evidence" in book.exposures[0].action_text

    def test_a_not_met_claim_says_to_set_the_money_aside(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert "8,000.00" in book.exposures[0].action_text

    def test_a_not_met_claim_says_the_shipment_does_not_qualify(self) -> None:
        shipment = make_shipment(domestic_value_share=0.10, value=100_000.0)
        book = assess((shipment,), POLICY)
        assert "does not qualify" in book.exposures[0].action_text

    def test_an_at_risk_claim_says_to_check_another_arrangement(self) -> None:
        shipment = make_shipment(tariff_code="7606.11", shipped_from="Malaysia")
        book = assess((shipment,), POLICY)
        assert "another arrangement" in book.exposures[0].action_text

    def test_a_shipment_where_nothing_was_claimed_says_there_is_nothing_to_do(self) -> None:
        shipment = make_shipment(claim_made=False)
        book = assess((shipment,), POLICY)
        assert book.exposures[0].action_text == "nothing to do"
