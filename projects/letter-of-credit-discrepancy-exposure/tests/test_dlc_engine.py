"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.
"""

from __future__ import annotations

from datetime import date

import pytest

from dlc import (
    Book,
    Credit,
    DiscrepancyKind,
    DocumentKind,
    Policy,
    Presentation,
    PresentedDocument,
    Resolution,
    Severity,
    Waivable,
    assess,
    assess_presentation,
    discrepancy_counts,
    open_credit_count,
    total_exposure,
    total_waiver_cost,
    worst_severity,
)


def make_credit(
    amount: float = 100_000.0,
    expiry: date = date(2026, 6, 30),
    latest_shipment: date = date(2026, 4, 1),
    required_documents: tuple[DocumentKind, ...] = (
        DocumentKind.INVOICE,
        DocumentKind.BILL_OF_LADING,
    ),
    required_wording: dict[DocumentKind, str] | None = None,
    required_port: str | None = None,
    late_shipment_window_days: int = 21,
    credit_number: str = "LC-TEST-0001",
) -> Credit:
    """A credit with terms the tests can vary."""
    return Credit(
        credit_number=credit_number,
        amount=amount,
        expiry=expiry,
        latest_shipment=latest_shipment,
        required_documents=required_documents,
        required_wording=required_wording or {},
        required_port=required_port,
        goods_description="Test goods",
        late_shipment_window_days=late_shipment_window_days,
    )


def make_presentation(
    credit: Credit | None = None,
    documents: tuple[PresentedDocument, ...] = (),
    presented_on: date = date(2026, 4, 15),
    shipped_on: date | None = date(2026, 4, 1),
) -> Presentation:
    """A presentation the tests can vary."""
    return Presentation(
        credit=credit if credit is not None else make_credit(),
        documents=documents,
        presented_on=presented_on,
        shipped_on=shipped_on,
    )


def clean_documents(amount: float = 100_000.0) -> tuple[PresentedDocument, ...]:
    """The documents a clean presentation carries."""
    return (
        PresentedDocument(
            kind=DocumentKind.INVOICE,
            dated_on=date(2026, 4, 2),
            amount=amount,
        ),
        PresentedDocument(
            kind=DocumentKind.BILL_OF_LADING,
            dated_on=date(2026, 4, 1),
            port="Haiphong",
        ),
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    return Policy(**overrides)  # type: ignore[arg-type]


class TestTheDiscrepancies:
    """What the tool notices."""

    def test_a_credit_with_matching_documents_has_no_discrepancies(self):
        assessment = assess_presentation(
            make_presentation(documents=clean_documents()), policy()
        )
        assert assessment.discrepancies == ()

    def test_a_missing_document_is_a_discrepancy(self):
        credit = make_credit(
            required_documents=(DocumentKind.INVOICE, DocumentKind.INSURANCE_POLICY)
        )
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(PresentedDocument(kind=DocumentKind.INVOICE),),
            ),
            policy(),
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISSING_DOCUMENT
        assert assessment.discrepancies[0].document is DocumentKind.INSURANCE_POLICY

    def test_a_missing_document_is_waivable(self):
        credit = make_credit(
            required_documents=(DocumentKind.INVOICE, DocumentKind.INSURANCE_POLICY)
        )
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(PresentedDocument(kind=DocumentKind.INVOICE),),
            ),
            policy(),
        )
        assert assessment.discrepancies[0].waivable is Waivable.WAIVABLE

    def test_the_wrong_wording_is_a_discrepancy(self):
        credit = make_credit(
            required_documents=(DocumentKind.CERTIFICATE_OF_ORIGIN,),
            required_wording={DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam"},
        )
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                        wording="Made in Cambodia",
                    ),
                ),
            ),
            policy(),
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISMATCH

    def test_the_right_wording_is_not_a_discrepancy(self):
        credit = make_credit(
            required_documents=(DocumentKind.CERTIFICATE_OF_ORIGIN,),
            required_wording={DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam"},
        )
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                        wording="Made in Vietnam",
                    ),
                ),
            ),
            policy(),
        )
        assert assessment.discrepancies == ()

    def test_the_wrong_port_is_a_discrepancy(self):
        credit = make_credit(required_port="Haiphong")
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, amount=100_000.0
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Cat Lai"
                    ),
                ),
            ),
            policy(),
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISMATCH

    def test_the_right_port_is_not_a_discrepancy(self):
        credit = make_credit(required_port="Haiphong")
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, amount=100_000.0
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Haiphong"
                    ),
                ),
            ),
            policy(),
        )
        assert assessment.discrepancies == ()

    def test_the_wrong_amount_is_a_discrepancy(self):
        credit = make_credit(amount=100_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, amount=104_500.0
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Haiphong"
                    ),
                ),
            ),
            policy(),
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISMATCH

    def test_a_missing_document_is_not_also_a_mismatch(self):
        """The document is missing. That is the one discrepancy.

        A missing document has no wording and no port to be wrong
        about, so it must not also be counted as a mismatch on each.
        """
        credit = make_credit(
            required_documents=(DocumentKind.CERTIFICATE_OF_ORIGIN,),
            required_wording={DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam"},
            required_port="Haiphong",
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()), policy()
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISSING_DOCUMENT

    def test_an_invoice_dated_after_the_expiry_is_a_discrepancy(self):
        """Even where the papers are handed in before the credit runs out.

        The invoice has to be dated no later than the expiry date. A
        document dated after the credit has run out is a discrepancy
        whatever the date the papers were handed in, and the folder
        here is handed in five days before the credit expires.
        """
        credit = make_credit(expiry=date(2026, 4, 30))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, dated_on=date(2026, 5, 10)
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Haiphong"
                    ),
                ),
                presented_on=date(2026, 4, 25),
            ),
            policy(),
        )
        assert len(assessment.discrepancies) == 1
        assert assessment.discrepancies[0].kind is DiscrepancyKind.MISMATCH
        assert assessment.discrepancies[0].document is DocumentKind.INVOICE

    def test_an_invoice_dated_on_the_expiry_is_not_a_discrepancy(self):
        credit = make_credit(expiry=date(2026, 4, 30))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, dated_on=date(2026, 4, 30)
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Haiphong"
                    ),
                ),
                presented_on=date(2026, 4, 25),
            ),
            policy(),
        )
        assert assessment.discrepancies == ()


class TestTheExpiredCredit:
    """A credit that has run out."""

    def test_presenting_after_the_expiry_is_a_discrepancy(self):
        credit = make_credit(expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert any(
            d.kind is DiscrepancyKind.EXPIRED for d in assessment.discrepancies
        )

    def test_an_expired_credit_cannot_be_waived(self):
        """There is nothing left to waive it against.

        The bank's obligation to pay ends when the credit expires, so
        there is no obligation for a waiver to operate on.
        """
        credit = make_credit(expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        expired = [
            d for d in assessment.discrepancies if d.kind is DiscrepancyKind.EXPIRED
        ]
        assert len(expired) == 1
        assert expired[0].waivable is Waivable.NOT_WAIVABLE

    def test_an_expired_credit_is_not_to_be_presented(self):
        credit = make_credit(expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert assessment.presentable is False
        assert assessment.resolution is Resolution.DO_NOT_PRESENT

    def test_presenting_on_the_expiry_is_still_in_time(self):
        credit = make_credit(expiry=date(2026, 4, 15))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert assessment.presentable is True
        assert assessment.discrepancies == ()


class TestTheLateShipment:
    """The goods shipped after the credit's last date."""

    def test_a_late_shipment_is_a_discrepancy(self):
        credit = make_credit(latest_shipment=date(2026, 3, 1))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                shipped_on=date(2026, 3, 20),
            ),
            policy(),
        )
        assert any(
            d.kind is DiscrepancyKind.LATE_SHIPMENT
            for d in assessment.discrepancies
        )

    def test_a_shipment_inside_the_window_can_be_waived(self):
        credit = make_credit(latest_shipment=date(2026, 3, 1))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                shipped_on=date(2026, 3, 20),
            ),
            policy(),
        )
        late = [
            d for d in assessment.discrepancies if d.kind is DiscrepancyKind.LATE_SHIPMENT
        ]
        assert late[0].waivable is Waivable.WAIVABLE_WITHIN_LATE_WINDOW

    def test_a_shipment_outside_the_window_cannot_be_waived(self):
        """Twenty-one days after the last date, and no further.

        The window is a deadline and not a formality: past it the bank
        must refuse the presentation.
        """
        credit = make_credit(latest_shipment=date(2026, 3, 1))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                shipped_on=date(2026, 3, 23),
            ),
            policy(),
        )
        late = [
            d for d in assessment.discrepancies if d.kind is DiscrepancyKind.LATE_SHIPMENT
        ]
        assert late[0].waivable is Waivable.NOT_WAIVABLE

    def test_a_shipment_outside_the_window_is_not_to_be_presented(self):
        credit = make_credit(latest_shipment=date(2026, 3, 1))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                shipped_on=date(2026, 3, 23),
            ),
            policy(),
        )
        assert assessment.presentable is False

    def test_a_shipment_on_the_last_date_is_not_late(self):
        credit = make_credit(latest_shipment=date(2026, 3, 20))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                shipped_on=date(2026, 3, 20),
            ),
            policy(),
        )
        assert not any(
            d.kind is DiscrepancyKind.LATE_SHIPMENT
            for d in assessment.discrepancies
        )


class TestTheCosts:
    """What each way out costs."""

    def test_a_clean_credit_costs_nothing_to_pay_now(self):
        """Nothing is pulled forward, because nothing is pulled forward.

        A credit with nothing wrong with it is paid on the terms the
        credit says. Charging it the cost of money that was never
        pulled forward puts a figure on the book that is not a cost the
        business can incur.
        """
        assessment = assess_presentation(
            make_presentation(documents=clean_documents()), policy()
        )
        assert assessment.pay_now_cost == 0.0

    def test_a_clean_credit_costs_nothing_to_waive(self):
        """There is nothing to ask the bank to overlook.

        A clean presentation is not waived at all, so the bank charges
        nothing for the request and the money is not delayed while the
        bank considers it.
        """
        assessment = assess_presentation(
            make_presentation(documents=clean_documents()), policy()
        )
        assert assessment.waiver_cost == 0.0

    def test_paying_now_costs_the_money_pulled_forward(self):
        """Ninety days at the financing rate on the face of the credit."""
        assessment = assess_presentation(
            make_presentation(
                documents=(
                    PresentedDocument(
                        kind=DocumentKind.INVOICE, amount=99_000.0
                    ),
                    PresentedDocument(
                        kind=DocumentKind.BILL_OF_LADING, port="Haiphong"
                    ),
                ),
            ),
            policy(financing_rate=0.08, payment_days=90),
        )
        expected = 100_000.0 * 0.08 * 90 / 365.0
        expected += 750.0
        assert assessment.pay_now_cost == pytest.approx(expected)

    def test_each_discrepancy_costs_a_discrepancy_fee(self):
        credit = make_credit(
            required_documents=(
                DocumentKind.INVOICE,
                DocumentKind.BILL_OF_LADING,
                DocumentKind.CERTIFICATE_OF_ORIGIN,
            )
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()),
            policy(discrepancy_fee=750.0, financing_rate=0.0),
        )
        assert assessment.pay_now_cost == pytest.approx(3 * 750.0)

    def test_each_waivable_discrepancy_costs_a_waiver_fee(self):
        credit = make_credit(
            required_documents=(
                DocumentKind.INVOICE,
                DocumentKind.BILL_OF_LADING,
                DocumentKind.CERTIFICATE_OF_ORIGIN,
            )
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()),
            policy(waiver_fee=400.0, financing_rate=0.0),
        )
        assert assessment.waiver_cost == pytest.approx(3 * 400.0 + 3 * 750.0)

    def test_the_waiver_also_costs_the_delay_it_causes(self):
        """The money is not paid while the bank considers the request."""
        credit = make_credit(
            required_documents=(
                DocumentKind.INVOICE,
                DocumentKind.BILL_OF_LADING,
                DocumentKind.CERTIFICATE_OF_ORIGIN,
            )
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()),
            policy(
                waiver_fee=0.0,
                discrepancy_fee=0.0,
                financing_rate=0.08,
                waiver_delay_days=5,
            ),
        )
        expected = 100_000.0 * 0.08 * 15 / 365.0
        assert assessment.waiver_cost == pytest.approx(expected)

    def test_the_waiver_costs_more_as_the_delay_grows(self):
        """The bank takes time over each discrepancy on the presentation."""
        one = assess_presentation(
            make_presentation(
                credit=make_credit(
                    required_documents=(
                        DocumentKind.INVOICE,
                        DocumentKind.BILL_OF_LADING,
                    )
                ),
                documents=(),
            ),
            policy(waiver_delay_days=5),
        )
        two = assess_presentation(
            make_presentation(
                credit=make_credit(
                    required_documents=(
                        DocumentKind.INVOICE,
                        DocumentKind.BILL_OF_LADING,
                        DocumentKind.CERTIFICATE_OF_ORIGIN,
                    )
                ),
                documents=(),
            ),
            policy(waiver_delay_days=5),
        )
        assert two.waiver_cost > one.waiver_cost


class TestTheResolution:
    """Which way out the tool recommends."""

    def test_a_clean_credit_is_presented_as_it_is(self):
        assessment = assess_presentation(
            make_presentation(documents=clean_documents()), policy()
        )
        assert assessment.resolution is Resolution.PROCEED
        assert assessment.presentable is True

    def test_a_big_credit_is_worth_waiving(self):
        """The money saved is worth more than the fee and the delay."""
        assessment = assess_presentation(
            make_presentation(
                credit=make_credit(amount=320_000.0),
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=320_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.resolution is Resolution.WAIVE

    def test_a_small_credit_is_cheaper_to_pay_now(self):
        """The fee and the delay cost more than the money saved.

        On a credit this small the waiver's fixed costs are larger
        than the use of the money the waiver saves.
        """
        assessment = assess_presentation(
            make_presentation(
                credit=make_credit(amount=12_000.0),
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=14_500.0),
                ),
            ),
            policy(),
        )
        assert assessment.resolution is Resolution.PAY_NOW

    def test_a_credit_that_cannot_be_presented_is_not_resolved(self):
        credit = make_credit(expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert assessment.resolution is Resolution.DO_NOT_PRESENT

    def test_a_waiver_that_cannot_be_asked_for_in_time_is_not_asked_for(self):
        """The credit expires before the bank could answer.

        There is no point asking for a waiver that cannot be granted
        before the credit runs out, so the credit is not presented at
        all.
        """
        credit = make_credit(
            amount=320_000.0,
            expiry=date(2026, 4, 16),
            required_documents=(
                DocumentKind.INVOICE,
                DocumentKind.BILL_OF_LADING,
                DocumentKind.CERTIFICATE_OF_ORIGIN,
            ),
        )
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(),
                presented_on=date(2026, 4, 15),
            ),
            policy(waiver_delay_days=5),
        )
        assert assessment.presentable is False
        assert assessment.resolution is Resolution.DO_NOT_PRESENT

    def test_better_to_waive_is_false_on_a_credit_that_cannot_be_presented(self):
        credit = make_credit(expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert assessment.better_to_waive is False

    def test_better_to_waive_is_false_on_a_clean_credit(self):
        assessment = assess_presentation(
            make_presentation(documents=clean_documents()), policy()
        )
        assert assessment.better_to_waive is False


class TestTheSeverity:
    """How much a credit is worth worrying about."""

    def test_the_severity_is_cut_on_the_amount_not_the_cost(self):
        """The band is about the size of the problem.

        The cost of paying early is a small percentage of the credit
        by construction, so a band cut on the cost would call every
        credit "low" and would be measuring the financing rate rather
        than the size of the trouble.
        """
        credit = make_credit(amount=875_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=874_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.severity is Severity.CRITICAL

    def test_a_large_credit_is_critical(self):
        credit = make_credit(amount=600_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=599_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.severity is Severity.CRITICAL

    def test_a_medium_credit_is_high(self):
        credit = make_credit(amount=250_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=249_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.severity is Severity.HIGH

    def test_a_small_credit_is_low(self):
        credit = make_credit(amount=20_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=19_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.severity is Severity.LOW


class TestTheAmountAtStake:
    """The one number the reader weighs a credit by."""

    def test_it_is_the_face_value_of_the_credit(self):
        credit = make_credit(amount=875_000.0)
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=(
                    PresentedDocument(kind=DocumentKind.INVOICE, amount=874_000.0),
                ),
            ),
            policy(),
        )
        assert assessment.amount_at_stake == 875_000.0

    def test_it_is_the_face_value_on_a_credit_that_cannot_be_presented(self):
        """The same measure on every credit.

        On a credit the bank will refuse there is no payment to pull
        forward, so the cost of paying early is not available as a
        measure. Using the face value here and the cost there would
        mean the reader compares two different things under one
        heading.
        """
        credit = make_credit(amount=265_000.0, expiry=date(2026, 3, 31))
        assessment = assess_presentation(
            make_presentation(
                credit=credit,
                documents=clean_documents(265_000.0),
                presented_on=date(2026, 4, 15),
            ),
            policy(),
        )
        assert assessment.presentable is False
        assert assessment.amount_at_stake == 265_000.0


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        clean = make_presentation(documents=clean_documents())
        discrepant = make_presentation(
            credit=make_credit(
                credit_number="LC-TEST-0002",
                amount=320_000.0,
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                    DocumentKind.CERTIFICATE_OF_ORIGIN,
                ),
            ),
            documents=(
                PresentedDocument(kind=DocumentKind.INVOICE, amount=320_000.0),
            ),
        )
        dead = make_presentation(
            credit=make_credit(
                credit_number="LC-TEST-0003",
                amount=265_000.0,
                expiry=date(2026, 3, 31),
            ),
            documents=clean_documents(265_000.0),
            presented_on=date(2026, 4, 15),
        )
        return assess(Book(presentations=(clean, discrepant, dead), policy=policy()))

    def test_the_two_totals_cover_the_same_credits(self):
        """A reader who compares the two is comparing two answers to
        the same question, so they have to be about the same credits.

        If the totals covered different books, the smaller one would
        look like the better way out when it was only smaller because
        it left some credits out.
        """
        assessments = self._book()
        open_credits = [
            a for a in assessments if a.presentable and a.discrepancies
        ]
        assert open_credit_count(assessments) == len(open_credits)
        assert total_exposure(assessments) == pytest.approx(
            sum(a.pay_now_cost for a in open_credits)
        )
        assert total_waiver_cost(assessments) == pytest.approx(
            sum(a.waiver_cost for a in open_credits)
        )

    def test_a_credit_that_cannot_be_presented_is_in_neither_total(self):
        """There is nothing to pay and nothing to waive on it."""
        assessments = self._book()
        dead = [a for a in assessments if not a.presentable]
        assert len(dead) == 1
        assert dead[0].pay_now_cost > 0.0
        assert dead[0].waiver_cost > 0.0
        open_costs = [
            a.pay_now_cost for a in assessments if a.presentable and a.discrepancies
        ]
        open_waivers = [
            a.waiver_cost for a in assessments if a.presentable and a.discrepancies
        ]
        assert total_exposure(assessments) == pytest.approx(sum(open_costs))
        assert total_waiver_cost(assessments) == pytest.approx(sum(open_waivers))

    def test_a_clean_credit_is_in_neither_total(self):
        """There is no discrepancy on it, so there is nothing to cost."""
        assessments = self._book()
        clean = [a for a in assessments if not a.discrepancies]
        assert len(clean) == 1
        assert total_exposure(assessments) == pytest.approx(
            sum(
                a.pay_now_cost
                for a in assessments
                if a.presentable and a.discrepancies
            )
        )


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        assessments = assess(
            Book(
                presentations=(
                    make_presentation(
                        credit=make_credit(amount=875_000.0),
                        documents=(
                            PresentedDocument(
                                kind=DocumentKind.INVOICE, amount=874_000.0
                            ),
                        ),
                    ),
                    make_presentation(
                        credit=make_credit(amount=10_000.0),
                        documents=(
                            PresentedDocument(
                                kind=DocumentKind.INVOICE, amount=9_000.0
                            ),
                        ),
                    ),
                ),
                policy=policy(),
            )
        )
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_discrepancy_counts_tell_the_reader_what_the_bank_will_notice(self):
        assessments = assess(
            Book(
                presentations=(
                    make_presentation(
                        credit=make_credit(
                            required_documents=(
                                DocumentKind.INVOICE,
                                DocumentKind.INSURANCE_POLICY,
                            )
                        ),
                        documents=(PresentedDocument(kind=DocumentKind.INVOICE),),
                    ),
                ),
                policy=policy(),
            )
        )
        counts = discrepancy_counts(assessments)
        assert counts[DiscrepancyKind.MISSING_DOCUMENT] == 1


class TestTheDocumentNames:
    """The words in the report."""

    def test_an_insurance_policy_gets_an_an(self):
        assert DocumentKind.INSURANCE_POLICY.article == "an"
        assert DocumentKind.INSURANCE_POLICY.name == "insurance policy"

    def test_an_invoice_gets_an_an(self):
        assert DocumentKind.INVOICE.article == "an"

    def test_a_bill_of_lading_gets_an_a(self):
        assert DocumentKind.BILL_OF_LADING.article == "a"
        assert DocumentKind.BILL_OF_LADING.name == "bill of lading"

    def test_every_document_has_a_name_of_its_own(self):
        """The names are a table, not a rule.

        Every one of the documents happens to have an underscore in
        its machine name where a space belongs, so a rule that
        swapped the underscores for spaces would give the same answer
        and would be right by luck. The names are a table, and this
        pins the table.
        """
        assert DocumentKind.INVOICE.name == "invoice"
        assert DocumentKind.BILL_OF_LADING.name == "bill of lading"
        assert DocumentKind.CERTIFICATE_OF_ORIGIN.name == "certificate of origin"
        assert DocumentKind.INSURANCE_POLICY.name == "insurance policy"
        assert DocumentKind.PACKING_LIST.name == "packing list"
        assert DocumentKind.OTHER.name == "document"

    def test_the_other_document_has_a_name_a_reader_can_use(self):
        """"Other" is not something to put in a sentence."""
        assert DocumentKind.OTHER.name == "document"

    def test_the_missing_document_says_the_right_thing(self):
        credit = make_credit(
            required_documents=(DocumentKind.INSURANCE_POLICY,)
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()), policy()
        )
        text = assessment.discrepancies[0].reason_text
        assert "an insurance policy" in text
        assert "a insurance policy" not in text

    def test_the_missing_document_action_says_the_right_thing(self):
        credit = make_credit(
            required_documents=(DocumentKind.INSURANCE_POLICY,)
        )
        assessment = assess_presentation(
            make_presentation(credit=credit, documents=()), policy()
        )
        text = assessment.discrepancies[0].action_text
        assert "Get an insurance policy" in text
