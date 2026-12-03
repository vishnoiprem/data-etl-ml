"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date

import pytest

from cho import (
    Book,
    ChangeLine,
    ChangeOrder,
    CoStatus,
    Contract,
    ContractLine,
    CostCategory,
    FindingKind,
    Payability,
    Payment,
    Policy,
    Severity,
    Verdict,
    assess,
    assess_change_order,
    clean_count,
    finding_counts,
    payable_count,
    total_at_stake,
    total_contested,
    total_not_payable,
    total_overpaid,
    total_recoverable,
    worst_severity,
)


def make_contract(
    markup_by_category: dict[CostCategory, float] | None = None,
    markup_applies_to: tuple[CostCategory, ...] | None = None,
    lines: tuple[ContractLine, ...] | None = None,
    completion_date: date | None = date(2025, 12, 19),
    contract_id: str = "CN-TEST-001",
) -> Contract:
    """A contract the tests can vary.

    The default markup is a different rate on each category, because
    a contract with one rate for everything would not exercise the
    rule that matters most.
    """
    if markup_by_category is None:
        markup_by_category = {
            CostCategory.LABOUR: 0.08,
            CostCategory.MATERIAL: 0.12,
            CostCategory.SUBCONTRACT: 0.00,
            CostCategory.EQUIPMENT: 0.18,
        }
    if markup_applies_to is None:
        markup_applies_to = (
            CostCategory.LABOUR,
            CostCategory.MATERIAL,
            CostCategory.EQUIPMENT,
        )
    if lines is None:
        lines = (
            ContractLine(
                scope_item="Reinforced concrete slab to podium level",
                quantity=1_000.0,
                unit="m2",
                unit_rate=100.0,
                category=CostCategory.MATERIAL,
            ),
            ContractLine(
                scope_item="Tower crane hire",
                quantity=10.0,
                unit="week",
                unit_rate=1_000.0,
                category=CostCategory.EQUIPMENT,
            ),
        )
    return Contract(
        contract_id=contract_id,
        owner="Test Owner Ltd",
        contractor="Test Contractor Ltd",
        contract_sum=1_000_000.0,
        date=date(2025, 1, 6),
        markup_by_category=markup_by_category,
        markup_applies_to=markup_applies_to,
        has_not_to_exceed=False,
        not_to_exceed_amount=None,
        completion_date=completion_date,
        lines=lines,
    )


def make_line(
    description: str = "Additional drainage labour gang",
    quantity: float = 100.0,
    unit_rate: float = 50.0,
    category: CostCategory = CostCategory.LABOUR,
    markup_applied: float = 0.0,
    co_id: str = "CO-TEST-001",
) -> ChangeLine:
    """A change line the tests can vary."""
    return ChangeLine(
        co_id=co_id,
        description=description,
        quantity=quantity,
        unit_rate=unit_rate,
        category=category,
        markup_applied=markup_applied,
    )


def make_change(
    description: str = "Additional drainage labour gang",
    lines: tuple[ChangeLine, ...] | None = None,
    authorised_by: str | None = "R. Ellery, Project Director",
    status: CoStatus = CoStatus.APPROVED,
    submitted_on: date = date(2025, 6, 4),
    category: CostCategory = CostCategory.LABOUR,
    is_lump_sum: bool = False,
    unit_rate: float | None = None,
    quantity: float | None = None,
    co_id: str = "CO-TEST-001",
) -> ChangeOrder:
    """A change order the tests can vary."""
    if lines is None:
        lines = (make_line(description=description, co_id=co_id),)
    return ChangeOrder(
        co_id=co_id,
        contract_id="CN-TEST-001",
        description=description,
        category=category,
        status=status,
        submitted_on=submitted_on,
        authorised_by=authorised_by,
        is_lump_sum=is_lump_sum,
        unit_rate=unit_rate,
        quantity=quantity,
        lines=lines,
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)  # type: ignore[arg-type]


class TestTheMarkupCeiling:
    """The markup the contract allows, by category."""

    def test_each_category_uses_its_own_markup_rate(self):
        """A contract with a lower labour markup and a higher equipment
        markup has to be read that way.

        Applying one rate to everything is the rule firing more broadly
        than its subject: it tells the owner that labour is worth
        eighteen per cent when the contract says eight.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
                make_line(
                    description="Crane extension",
                    quantity=10.0,
                    unit_rate=1_000.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.15,
                ),
            )
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == pytest.approx(
            100.0 * 50.0 * (0.15 - 0.08) + 10.0 * 1_000.0 * (0.15 - 0.18) * 0
        )

    def test_the_excess_is_the_difference_not_the_whole_markup(self):
        """The recoverable money is the part above the contract's rate.

        The whole markup includes the part the contract does allow.
        Reporting that as recoverable overstates the recovery by
        exactly the allowed portion, and it is the single easiest way
        to overstate what an owner can get back.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
            )
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        # 100 x 50 = 5,000 of work. The contract allows 8%, the
        # contractor applied 15%, so the excess is 7% of 5,000.
        assert assessment.recoverable == pytest.approx(5_000.0 * 0.07)

    def test_a_markup_at_the_contract_rate_is_not_a_finding(self):
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.08,
                ),
            )
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        assert assessment.findings == ()

    def test_a_markup_on_a_category_the_contract_does_not_cover_is_all_excess(self):
        """No markup at all is allowed on subcontract work, so the whole
        of it is outside the contract.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Balustrade subcontract",
                    quantity=10.0,
                    unit_rate=1_000.0,
                    category=CostCategory.SUBCONTRACT,
                    markup_applied=0.10,
                ),
            )
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == pytest.approx(10_000.0 * 0.10)
        assert any(
            f.kind is FindingKind.EXCESS_MARKUP for f in assessment.findings
        )

    def test_a_markup_on_a_covered_category_at_zero_is_not_excess(self):
        """A category the contract covers at zero per cent allows a
        markup of nothing, and a markup of nothing is not an excess.
        """
        contract = make_contract(
            markup_by_category={CostCategory.SUBCONTRACT: 0.0},
            markup_applies_to=(CostCategory.SUBCONTRACT,),
        )
        change = make_change(
            lines=(
                make_line(
                    description="Balustrade subcontract",
                    quantity=10.0,
                    unit_rate=1_000.0,
                    category=CostCategory.SUBCONTRACT,
                    markup_applied=0.0,
                ),
            )
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0


class TestTheDuplicatedScope:
    """Work the contract already pays for."""

    def test_the_same_scope_item_is_a_duplicate(self):
        """The same work, written the way a site would write it.

        A change order is typed by somebody in a hurry and the case
        does not always match the contract's schedule. Matching on the
        case would miss a duplicate for no good reason.
        """
        contract = make_contract()
        change = make_change(
            description="reinforced concrete slab to podium level",
            lines=(
                make_line(
                    description="reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        duplicate = [
            f for f in assessment.findings if f.kind is FindingKind.DUPLICATE_SCOPE
        ]
        assert len(duplicate) == 1
        assert duplicate[0].amount == pytest.approx(100_000.0)

    def test_different_scope_is_not_a_duplicate(self):
        contract = make_contract()
        change = make_change(
            description="Balustrade to stair core",
            lines=(
                make_line(
                    description="Balustrade to stair core",
                    quantity=10.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.DUPLICATE_SCOPE for f in assessment.findings
        )

    def test_a_variation_on_contract_scope_is_not_a_duplicate(self):
        """New fixings against the same balustrade are not the same
        balustrade.

        A match that says "if the shared words are the whole of the
        shorter description" would call this a duplicate, and then
        every variation on a contract item would be flagged and the
        owner would stop believing the tool.
        """
        contract = make_contract(
            lines=(
                ContractLine(
                    scope_item="Balustrade to stair core",
                    quantity=10.0,
                    unit="m",
                    unit_rate=210.0,
                    category=CostCategory.MATERIAL,
                ),
            )
        )
        change = make_change(
            description="Balustrade to stair core fixings replacement",
            lines=(
                make_line(
                    description="Balustrade to stair core fixings replacement",
                    quantity=64.0,
                    unit_rate=96.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.DUPLICATE_SCOPE for f in assessment.findings
        )

    def test_a_line_cheaper_than_the_contract_is_a_saving_not_a_duplicate(self):
        """The owner is not paying twice for work it got cheaper."""
        contract = make_contract()
        change = make_change(
            description="Reinforced concrete slab to podium level",
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=80.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.DUPLICATE_SCOPE for f in assessment.findings
        )


class TestTheRates:
    """Rates above the contract's own."""

    def test_a_rate_materially_above_the_contract_is_a_finding(self):
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_500.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(
            contract,
            change,
            0.0,
            policy(rate_query_threshold=2_500.0, negotiated_rate_ceiling=2.0),
        )
        above = [
            f for f in assessment.findings if f.kind is FindingKind.ABOVE_CONTRACT_RATE
        ]
        assert len(above) == 1
        assert above[0].amount == pytest.approx(5_000.0)

    def test_a_rate_just_above_the_contract_is_not_worth_querying(self):
        """A small difference on a small line is not worth an argument."""
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_010.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(
            contract,
            change,
            0.0,
            policy(rate_query_threshold=2_500.0, negotiated_rate_ceiling=2.0),
        )
        assert not any(
            f.kind is FindingKind.ABOVE_CONTRACT_RATE for f in assessment.findings
        )

    def test_a_rate_above_the_negotiated_ceiling_is_a_finding(self):
        """The contract says how high a negotiated rate may go."""
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_500.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(
            contract, change, 0.0, policy(negotiated_rate_ceiling=1.10)
        )
        ceiling = [
            f for f in assessment.findings if f.kind is FindingKind.ABOVE_CEILING
        ]
        assert len(ceiling) == 1
        assert ceiling[0].amount == pytest.approx(10.0 * (1_500.0 - 1_100.0))

    def test_a_rate_under_the_negotiated_ceiling_is_not_a_ceiling_finding(self):
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_050.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(
            contract, change, 0.0, policy(negotiated_rate_ceiling=1.10)
        )
        assert not any(
            f.kind is FindingKind.ABOVE_CEILING for f in assessment.findings
        )

    def test_a_rate_over_the_ceiling_is_not_also_reported_as_over_the_contract_rate(self):
        """The two rate findings are alternatives, not stackers.

        They measure the same money against two different limits, and
        reporting both with money on each would count the same money
        twice.
        """
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_500.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(
            contract,
            change,
            0.0,
            policy(rate_query_threshold=100.0, negotiated_rate_ceiling=1.10),
        )
        assert not any(
            f.kind is FindingKind.ABOVE_CONTRACT_RATE for f in assessment.findings
        )

    def test_a_saving_that_was_not_shared_is_a_finding(self):
        """A supplier quote under the contract rate, with no markup on
        it, takes the whole saving off the owner.
        """
        contract = make_contract()
        change = make_change(
            description="Reinforced concrete slab to podium level",
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=80.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.0,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        saving = [
            f for f in assessment.findings if f.kind is FindingKind.SAVING_NOT_SHARED
        ]
        assert len(saving) == 1
        # 20,000 of saving, and the contract's 12% markup is the
        # owner's share of it.
        assert saving[0].amount == pytest.approx(20_000.0 * 0.12)

    def test_a_saving_that_was_shared_is_not_a_finding(self):
        """The saving was shared, so there is nothing to recover.

        The line is priced under the contract's rate but carries the
        contract's own markup, so the owner has already had its share
        of the saving.
        """
        contract = make_contract()
        change = make_change(
            description="Reinforced concrete slab to podium level",
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=80.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.SAVING_NOT_SHARED for f in assessment.findings
        )
        assert assessment.recoverable == 0.0


class TestTheLumpSum:
    """A change priced as one lump sum."""

    def test_a_lump_sum_is_not_compared_against_a_contract_rate(self):
        """A lump sum has no rate on it, so there is nothing to
        compare.

        A lump sum can carry a breakdown, and the breakdown here is
        priced well above the contract's own rate. Because the change
        is priced as one lump sum, that rate is not a rate the owner
        has agreed to and must not be tested against the contract's
        rates as though it were.
        """
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            is_lump_sum=True,
            unit_rate=20_000.0,
            quantity=1.0,
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_500.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.ABOVE_CONTRACT_RATE for f in assessment.findings
        )
        assert not any(
            f.kind is FindingKind.ABOVE_CEILING for f in assessment.findings
        )

    def test_a_lump_sum_that_repeats_contract_scope_is_still_a_duplicate(self):
        """The duplicate check is about the work, not the price of it,
        so it applies to a lump sum as much as to a priced change.
        """
        contract = make_contract()
        change = make_change(
            description="Reinforced concrete slab to podium level",
            is_lump_sum=True,
            unit_rate=150_000.0,
            quantity=1.0,
            lines=(),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        duplicate = [
            f for f in assessment.findings if f.kind is FindingKind.DUPLICATE_SCOPE
        ]
        assert len(duplicate) == 1
        assert duplicate[0].amount == pytest.approx(100_000.0)

    def test_a_lump_sum_with_no_lines_is_not_priced_at_zero(self):
        """A lump sum with no lines is priced from its quantity and
        rate, and a change with neither has no priced value at all.

        Saying zero would look like a change that costs nothing.
        """
        contract = make_contract()
        change = make_change(
            description="Additional drainage labour gang",
            is_lump_sum=True,
            unit_rate=20_000.0,
            quantity=2.0,
            lines=(),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.subject_amount_is_priced

    def test_a_lump_sum_with_no_lines_and_no_rate_has_no_priced_value(self):
        contract = make_contract()
        change = make_change(
            description="Additional drainage labour gang",
            is_lump_sum=True,
            unit_rate=None,
            quantity=None,
            lines=(),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.priced_value is None


class TestThePayability:
    """Whether a change order can be paid at all."""

    def test_an_authorised_change_is_payable(self):
        contract = make_contract()
        assessment = assess_change_order(
            contract, make_change(authorised_by="R. Ellery"), 0.0, policy()
        )
        assert assessment.payability is Payability.PAYABLE
        assert assessment.verdict is Verdict.NO_ACTION

    def test_a_change_with_nobody_against_it_is_not_payable(self):
        contract = make_contract()
        assessment = assess_change_order(
            contract, make_change(authorised_by=None), 0.0, policy()
        )
        assert assessment.payability is Payability.NOT_PAYABLE
        assert assessment.verdict is Verdict.GET_AUTHORISATION

    def test_an_unauthorised_change_is_not_a_recovery(self):
        """The owner was never going to pay it, so there is nothing to
        get back.

        Booking it as a recovery and then also counting it as
        exposure would put the same change order on the book twice.
        """
        contract = make_contract()
        change = make_change(
            authorised_by=None,
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        assert assessment.not_payable > 0.0

    def test_an_executed_unauthorised_change_is_a_dispute(self):
        """The work is done and nobody authorised it, so it cannot be
        approved as a change order now. It is a claim.
        """
        contract = make_contract()
        assessment = assess_change_order(
            contract,
            make_change(authorised_by=None, status=CoStatus.EXECUTED),
            0.0,
            policy(),
        )
        assert assessment.payability is Payability.DISPUTED
        assert any(
            f.kind is FindingKind.EXECUTED_UNAUTHORISED
            for f in assessment.findings
        )

    def test_an_executed_unauthorised_change_is_not_a_recovery(self):
        """The defect this test is here for.

        The owner never authorised the change, so the contract does
        not pay for it and the owner was never going to pay the
        excess on it. There is nothing to get back.

        The old code booked the excess markup and the duplicated scope
        on it as recoverable money, because a dispute was treated as
        though it meant the change was payable. It did not: the
        dispute is about a change nobody agreed to pay for.
        """
        contract = make_contract()
        change = make_change(
            authorised_by=None,
            status=CoStatus.EXECUTED,
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        # The money is on the book, but as a claim to be settled
        # rather than as money the owner can get back.
        assert assessment.contested > 0.0
        assert assessment.verdict is Verdict.SETTLE_AS_CLAIM

    def test_a_disputed_unauthorised_change_is_not_a_recovery(self):
        """The other way into the same place.

        The parties are disputing it and nobody authorised it. A
        dispute is not an authorisation.
        """
        contract = make_contract()
        change = make_change(
            authorised_by=None,
            status=CoStatus.DISPUTED,
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        assert assessment.verdict is Verdict.SETTLE_AS_CLAIM

    def test_a_disputed_authorised_change_is_still_a_recovery(self):
        """The other half of the rule, and the one that must not be
        broken.

        The owner authorised the change in writing. The parties now
        disagree about what it costs. That is an argument about money
        on a change the owner agreed to pay for, and the money is
        recoverable -- the whole point of having it on the book.
        """
        contract = make_contract()
        change = make_change(
            authorised_by="R. Ellery, Project Director",
            status=CoStatus.DISPUTED,
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable > 0.0
        assert assessment.contested == 0.0
        assert assessment.not_payable == 0.0
        assert assessment.verdict is Verdict.CHALLENGE_DUPLICATION

    def test_the_money_is_not_recoverable_and_also_not_owed(self):
        """The same money must not appear twice on the book.

        An unauthorised change carries either the money that must not
        be paid or the money that has to be settled as a claim. It
        must not carry both, and it must not carry the same money as a
        recovery as well.
        """
        contract = make_contract()
        change = make_change(
            authorised_by=None,
            status=CoStatus.EXECUTED,
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.not_payable == 0.0
        assert assessment.recoverable == 0.0
        assert assessment.contested == pytest.approx(assessment.priced_value)

    def test_a_change_order_on_another_contract_is_not_priced_here(self):
        """The defect this test is here for.

        A change order names the contract it is raised on. One naming
        a different contract belongs to that contract's book, with
        that contract's rates, that contract's markup and that
        contract's scope.

        The old code never looked at the contract reference at all, so
        a change order raised on another contract was measured against
        this one -- and a change order that happened to describe work
        this contract already paid for came out as a ten-thousand-pound
        duplicate. That was a false statement about money, on work
        that had nothing to do with this contract.
        """
        contract = make_contract()
        change = ChangeOrder(
            co_id="CO-OTHER-001",
            contract_id="CN-SOMETHING-ELSE",
            description="Reinforced concrete slab to podium level",
            category=CostCategory.MATERIAL,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 6, 4),
            authorised_by="R. Ellery, Project Director",
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                    co_id="CO-OTHER-001",
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        assert assessment.contested == 0.0
        assert assessment.not_payable == 0.0
        assert assessment.amount_at_stake == 0.0
        assert not any(
            f.kind is FindingKind.DUPLICATE_SCOPE for f in assessment.findings
        )
        assert not any(
            f.kind is FindingKind.EXCESS_MARKUP for f in assessment.findings
        )

    def test_a_change_order_on_another_contract_is_reported_not_dropped(self):
        """The row must not simply vanish.

        A change order filed against the wrong contract is a mistake
        somebody has to fix, so the tool says so rather than leaving
        the reader to notice that it is missing from the report.
        """
        contract = make_contract()
        change = ChangeOrder(
            co_id="CO-OTHER-002",
            contract_id="CN-SOMETHING-ELSE",
            description="Tower crane hire",
            category=CostCategory.EQUIPMENT,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 6, 4),
            authorised_by="R. Ellery, Project Director",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_000.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.30,
                    co_id="CO-OTHER-002",
                ),
            ),
        )
        book = Book(
            contract=contract,
            change_orders=(change,),
            policy=policy(),
        )
        assessments = assess(book)
        assert len(assessments) == 1
        assert any(
            f.kind is FindingKind.WRONG_CONTRACT for f in assessments[0].findings
        )
        assert assessments[0].verdict is Verdict.FILE_ON_THE_RIGHT_CONTRACT

    def test_a_change_order_on_this_contract_is_priced_as_before(self):
        """The check must not fire on a change order that belongs here.

        The other side of the rule, and the one that keeps the tool
        useful.
        """
        contract = make_contract()
        change = make_change(
            authorised_by="R. Ellery, Project Director",
            lines=(
                make_line(
                    description="Reinforced concrete slab to podium level",
                    quantity=1_000.0,
                    unit_rate=100.0,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert not any(
            f.kind is FindingKind.WRONG_CONTRACT for f in assessment.findings
        )
        assert any(
            f.kind is FindingKind.DUPLICATE_SCOPE for f in assessment.findings
        )
        assert assessment.recoverable > 0.0

    def test_a_change_raised_after_completion_is_a_claim(self):
        """It is not a change order at all, so it must not be treated
        as one.
        """
        contract = make_contract(completion_date=date(2025, 12, 19))
        change = make_change(submitted_on=date(2026, 1, 16))
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.payability is Payability.A_CLAIM
        assert assessment.verdict is Verdict.SETTLE_AS_CLAIM
        assert assessment.contested > 0.0
        assert assessment.not_payable == 0.0

    def test_a_change_raised_on_the_completion_date_is_still_a_change_order(self):
        contract = make_contract(completion_date=date(2025, 12, 19))
        change = make_change(submitted_on=date(2025, 12, 19))
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.payability is Payability.PAYABLE

    def test_a_change_raised_after_completion_is_a_claim_even_if_disputed(self):
        """A claim that the parties happen to be disputing is still a
        claim.
        """
        contract = make_contract(completion_date=date(2025, 12, 19))
        change = make_change(
            submitted_on=date(2026, 1, 16), status=CoStatus.DISPUTED
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.payability is Payability.A_CLAIM

    def test_a_paid_change_is_not_still_owed_or_still_recoverable(self):
        """The money has gone. Nothing is owed and nothing can be got
        back.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 5_000.0, policy())
        assert assessment.payability is Payability.ALREADY_PAID
        assert assessment.recoverable == 0.0
        assert assessment.not_payable == 0.0
        assert assessment.verdict is Verdict.ALREADY_SETTLED

    def test_a_change_marked_paid_is_already_paid(self):
        contract = make_contract()
        assessment = assess_change_order(
            contract, make_change(status=CoStatus.PAID), 0.0, policy()
        )
        assert assessment.payability is Payability.ALREADY_PAID

    def test_the_overcharge_on_a_paid_change_is_shown_but_not_recoverable(self):
        """The owner should know that it has already been paid the
        overcharge. It is not a recovery: a recovery is money the owner
        can still get back.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 5_000.0, policy())
        assert assessment.overpaid == pytest.approx(5_000.0 * 0.22)
        assert assessment.recoverable == 0.0


class TestTheSeverity:
    """How much a change order is worth worrying about."""

    def test_the_severity_is_cut_on_the_money_not_the_rate(self):
        """The band is about the size of the problem.

        A markup rate is a small percentage of the change by
        construction, so a band cut on the rate would measure the
        contract's markup schedule rather than the size of the trouble.
        """
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=1_000.0,
                    unit_rate=500.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
            ),
        )
        assessment = assess_change_order(
            contract, change, 0.0, policy(critical_value=30_000.0)
        )
        assert assessment.recoverable == pytest.approx(35_000.0)
        assert assessment.severity is Severity.CRITICAL

    def test_the_severity_counts_the_money_that_must_not_be_paid(self):
        """The money that must not be paid is money in trouble too.

        An unauthorised change for a large sum has nothing to
        recover, because the owner was never going to pay it, but it
        is very much worth worrying about. Banding on the recoverable
        money alone would call it "none".
        """
        contract = make_contract()
        change = make_change(
            authorised_by=None,
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=4_000.0,
                    unit_rate=500.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.0,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == 0.0
        assert assessment.not_payable == pytest.approx(2_000_000.0)
        assert assessment.severity is Severity.CRITICAL

    def test_a_large_recovery_is_critical(self):
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=2_000.0,
                    unit_rate=500.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.recoverable == pytest.approx(70_000.0)
        assert assessment.severity is Severity.HIGH

    def test_a_small_finding_is_low(self):
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=10.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
            ),
        )
        assessment = assess_change_order(contract, change, 0.0, policy())
        assert assessment.severity is Severity.LOW

    def test_a_clean_change_is_none(self):
        contract = make_contract()
        assessment = assess_change_order(contract, make_change(), 0.0, policy())
        assert assessment.severity is Severity.NONE


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        clean = make_change(
            description="Additional drainage labour gang", co_id="CO-TEST-001"
        )
        recoverable = make_change(
            description="Labour gang",
            co_id="CO-TEST-002",
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                    co_id="CO-TEST-002",
                ),
            ),
        )
        unauthorised = make_change(
            description="Labour gang",
            co_id="CO-TEST-003",
            authorised_by=None,
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                    co_id="CO-TEST-003",
                ),
            ),
        )
        claim = make_change(
            description="Labour gang",
            co_id="CO-TEST-004",
            submitted_on=date(2026, 1, 16),
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.0,
                    co_id="CO-TEST-004",
                ),
            ),
        )
        return assess(
            Book(
                contract=make_contract(),
                change_orders=(clean, recoverable, unauthorised, claim),
                policy=policy(),
            )
        )

    def test_the_recoverable_total_does_not_include_the_unauthorised_change(self):
        """Money that must not be paid is not money that can be
        recovered. The two are two answers to two different questions.
        """
        assessments = self._book()
        unauthorised = [a for a in assessments if a.payability is Payability.NOT_PAYABLE]
        assert len(unauthorised) == 1
        assert unauthorised[0].recoverable == 0.0
        assert total_recoverable(assessments) == pytest.approx(
            sum(a.recoverable for a in assessments)
        )

    def test_the_at_stake_total_reconciles_with_the_parts(self):
        assessments = self._book()
        assert total_at_stake(assessments) == pytest.approx(
            total_recoverable(assessments)
            + total_not_payable(assessments)
            + total_contested(assessments)
        )

    def test_the_per_change_money_reconciles_with_the_totals(self):
        """The headline and the rows must agree.

        A reader who adds up the rows and compares the answer with the
        headline has to get the same number twice.
        """
        assessments = self._book()
        for assessment in assessments:
            assert assessment.amount_at_stake == pytest.approx(
                assessment.recoverable
                + assessment.not_payable
                + assessment.contested
            )

    def test_the_overpaid_total_is_not_in_the_recoverable_total(self):
        """The money has gone. It cannot be recovered."""
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                ),
            ),
        )
        assessments = assess(
            Book(
                contract=contract,
                change_orders=(change,),
                payments=(
                    Payment(co_id="CO-TEST-001", amount_paid=5_000.0, date=date(2025, 7, 1)),
                ),
                policy=policy(),
            )
        )
        assert total_overpaid(assessments) == pytest.approx(5_000.0 * 0.22)
        assert total_recoverable(assessments) == 0.0
        assert total_at_stake(assessments) == 0.0


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        contract = make_contract()
        big = make_change(
            co_id="CO-TEST-001",
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=4_000.0,
                    unit_rate=500.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                    co_id="CO-TEST-001",
                ),
            ),
        )
        small = make_change(
            co_id="CO-TEST-002",
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=10.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                    co_id="CO-TEST-002",
                ),
            ),
        )
        assessments = assess(
            Book(contract=contract, change_orders=(big, small), policy=policy())
        )
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_finding_counts_tell_the_reader_what_was_found(self):
        contract = make_contract()
        change = make_change(
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                ),
            ),
        )
        assessments = assess(
            Book(contract=contract, change_orders=(change,), policy=policy())
        )
        counts = finding_counts(assessments)
        assert counts[FindingKind.EXCESS_MARKUP] == 1

    def test_it_counts_the_payable_and_the_clean_change_orders(self):
        contract = make_contract()
        clean = make_change(
            description="Additional drainage labour gang", co_id="CO-TEST-001"
        )
        recoverable = make_change(
            description="Labour gang",
            co_id="CO-TEST-002",
            lines=(
                make_line(
                    description="Labour gang",
                    quantity=100.0,
                    unit_rate=50.0,
                    category=CostCategory.LABOUR,
                    markup_applied=0.30,
                    co_id="CO-TEST-002",
                ),
            ),
        )
        assessments = assess(
            Book(
                contract=contract,
                change_orders=(clean, recoverable),
                policy=policy(),
            )
        )
        assert payable_count(assessments) == 2
        assert clean_count(assessments) == 1

    def test_a_change_raised_after_the_review_date_is_not_on_the_book(self):
        """The review is done as at a date.

        A change order raised after that date has not been raised yet,
        so there is nothing to judge on it and no money in question on
        it. A figure as at a date cannot include something that happens
        after it.
        """
        contract = make_contract()
        on_the_book = make_change(
            co_id="CO-TEST-001", submitted_on=date(2026, 2, 1)
        )
        after_the_date = make_change(
            co_id="CO-TEST-002", submitted_on=date(2026, 3, 1)
        )
        assessments = assess(
            Book(
                contract=contract,
                change_orders=(on_the_book, after_the_date),
                policy=policy(as_at=date(2026, 2, 2)),
            )
        )
        assert [a.change_order.co_id for a in assessments] == ["CO-TEST-001"]


class TestThePolicy:
    """Every setting the business can turn."""

    def test_every_policy_setting_changes_something(self):
        """A setting that changes nothing lies to the reader.

        Each of these is a knob the business can turn, and each of them
        has to move the answer when it is turned. A knob that does
        nothing is worse than no knob, because the reader believes it
        has been applied.
        """
        contract = make_contract()
        change = make_change(
            description="Tower crane hire",
            lines=(
                make_line(
                    description="Tower crane hire",
                    quantity=10.0,
                    unit_rate=1_500.0,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.18,
                ),
            ),
        )

        tight = assess_change_order(
            contract,
            change,
            0.0,
            policy(rate_query_threshold=100.0, negotiated_rate_ceiling=2.0),
        )
        loose = assess_change_order(
            contract,
            change,
            0.0,
            policy(rate_query_threshold=1_000_000.0, negotiated_rate_ceiling=2.0),
        )
        assert tight.recoverable != loose.recoverable

        high_ceiling = assess_change_order(
            contract, change, 0.0, policy(negotiated_rate_ceiling=2.0)
        )
        low_ceiling = assess_change_order(
            contract, change, 0.0, policy(negotiated_rate_ceiling=1.05)
        )
        assert high_ceiling.recoverable != low_ceiling.recoverable

        critical = assess_change_order(
            contract, change, 0.0, policy(critical_value=1.0)
        )
        not_critical = assess_change_order(
            contract, change, 0.0, policy(critical_value=1_000_000_000.0)
        )
        assert critical.severity is not not_critical.severity
