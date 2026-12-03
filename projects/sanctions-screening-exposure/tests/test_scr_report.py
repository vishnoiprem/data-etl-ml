"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from datetime import date

import pytest

from scr import (
    Book,
    ListKind,
    ListedParty,
    Party,
    PartyOnShipment,
    Policy,
    Shipment,
    assess,
    render_book,
    render_report,
    render_shipment,
)


def make_policy(**overrides: float) -> Policy:
    """A policy with the defaults the demo uses."""
    settings: dict[str, object] = {
        "penalty_rate": 0.50,
        "clearance_cost_rate": 0.03,
        "goods_loss_rate": 0.85,
        "review_cost_rate": 0.05,
        "remediation_rate": 0.01,
        "critical_value": 400_000.0,
        "high_value": 150_000.0,
        "medium_value": 40_000.0,
        "as_at": date(2025, 12, 1),
    }
    settings.update(overrides)
    return Policy(**settings)


def make_listed(
    name: str = "Volkov Industrial Group",
    registration: str = "RU-774512",
    country: str = "RU",
    list_kind: ListKind = ListKind.SANCTIONED,
) -> ListedParty:
    """One entry on one of the lists."""
    return ListedParty(
        name=name,
        list_kind=list_kind,
        registration=registration,
        country=country,
        listed_on=date(2023, 3, 14),
    )


def make_party(
    name: str = "Volkov Industrial",
    role: Party = Party.SUPPLIER,
    registration: str = "RU-774512",
    country: str = "RU",
    state_owned: bool = False,
) -> PartyOnShipment:
    """One party on a shipment."""
    return PartyOnShipment(
        name=name,
        role=role,
        country=country,
        registration=registration,
        state_owned=state_owned,
    )


def make_shipment(
    number: str = "SH-2025-0001",
    supplier: PartyOnShipment | None = None,
    consignee: PartyOnShipment | None = None,
    carrier: PartyOnShipment | None = None,
    bank: PartyOnShipment | None = None,
    value: float = 100_000.0,
) -> Shipment:
    """One shipment."""
    return Shipment(
        shipment_number=number,
        supplier=supplier if supplier is not None else make_party(),
        consignee=(
            consignee
            if consignee is not None
            else make_party(name="Harbour Textiles Ltd", role=Party.CONSIGNEE,
                            registration="GB-441902", country="GB")
        ),
        carrier=carrier,
        bank=bank,
        value=value,
        shipping_on=date(2025, 12, 15),
    )


def build(
    shipments: tuple[Shipment, ...],
    listed: tuple[ListedParty, ...] | None = None,
    policy: Policy | None = None,
):
    """A book and its assessments."""
    book = Book(
        shipments=shipments,
        listed_parties=listed if listed is not None else (make_listed(),),
        policy=policy if policy is not None else make_policy(),
    )
    return book, assess(book)


def carrier_book():
    """A book where the only match is on a carrier."""
    return build(
        (
            make_shipment(
                "SH-2025-0513",
                supplier=make_party(name="Saltmarsh Ceramics",
                                    registration="ES-990411"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
                value=58_000.0,
            ),
        ),
        listed=(
            make_listed(name="Northwind Shipping", registration="MT-554820",
                        country="MT", list_kind=ListKind.WATCHLIST),
        ),
    )


def check_book():
    """A book where the match is uncertain and too small to be worth holding.

    The shipment is worth 100 and clearing it costs 2,500, so there is
    no point holding it. But the question on it is still open: the
    goods are exposed until somebody looks at the paperwork.
    """
    return build(
        (
            make_shipment(
                "SH-2025-0558",
                supplier=make_party(name="Volkov Industrial",
                                    registration="RU-900113"),
                value=100.0,
            ),
        ),
    )


class TestTheBook:
    """The figures at the top of the page."""

    def test_the_book_counts_the_shipments_it_screened(self):
        _, assessments = build((make_shipment("SH-1"), make_shipment("SH-2")))
        book = render_book(assessments)
        assert "2 shipments screened" in book

    def test_the_held_count_matches_the_rows(self):
        _, assessments = build((make_shipment("SH-1"), make_shipment("SH-2")))
        book = render_book(assessments)
        assert "2 of them cannot be shipped as they stand" in book

    def test_the_look_into_count_matches_the_rows(self):
        # The headline said "0 of them have to be looked into first"
        # while a row said "look into it". The count and the verdict
        # have to be made on the same rule.
        #
        # A shipment whose match is on a carrier is not one that has
        # to be checked: it needs a different carrier, and then it
        # moves. Only a shipment with an uncertain match on it has a
        # question to answer.
        _, assessments = carrier_book()
        book = render_book(assessments)
        assert "0 of them have to be checked before they move" in book
        assert "0 of them cannot be shipped as they stand" in book

    def test_the_exposure_does_not_count_a_shipment_that_will_not_be_stopped(self):
        _, assessments = carrier_book()
        book = render_book(assessments)
        assert "0.00 is at risk" in book

    def test_the_remediation_cost_is_stated_separately(self):
        _, assessments = carrier_book()
        book = render_book(assessments)
        assert "580.00 is what it would cost to put right" in book

    def test_the_exposure_and_the_remediation_are_not_added_together(self):
        _, assessments = carrier_book()
        book = render_book(assessments)
        assert "580.00 is at risk" not in book

    def test_the_worst_severity_is_stated(self):
        _, assessments = build((make_shipment("SH-1", value=850_000.0),))
        book = render_book(assessments)
        assert "the worst of them is critical" in book

    def test_the_risk_counts_are_stated(self):
        _, assessments = build((make_shipment("SH-1"),))
        book = render_book(assessments)
        assert "1 exact_match" in book


class TestTheAttentionRows:
    """The rows under WHAT NEEDS ATTENTION."""

    def test_a_row_shows_the_money_at_stake(self):
        _, assessments = build((make_shipment("SH-1", value=850_000.0),))
        book = render_book(assessments)
        assert "SH-1  1,147,500.00  critical  hold it" in book

    def test_a_row_for_a_shipment_that_will_not_be_stopped_shows_the_cost_of_putting_it_right(self):
        # Putting the value of the goods there would tell the reader
        # the shipment is about to be seized.
        _, assessments = carrier_book()
        book = render_book(assessments)
        assert "SH-2025-0513  580.00  low  clear to ship" in book

    def test_the_worst_shipment_comes_first(self):
        _, assessments = build(
            (
                make_shipment("SH-A-SMALL", value=100_000.0),
                make_shipment("SH-Z-BIG", value=850_000.0),
            ),
        )
        book = render_book(assessments)
        assert book.index("SH-Z-BIG") < book.index("SH-A-SMALL")


class TestTheShipmentBlock:
    """One shipment's block."""

    def test_the_block_states_the_value(self):
        _, assessments = build((make_shipment("SH-1", value=850_000.0),))
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "value            850,000.00" in block

    def test_the_block_states_the_verdict(self):
        _, assessments = build((make_shipment("SH-1"),))
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "verdict          hold it" in block

    def test_the_block_does_not_contradict_the_verdict(self):
        # A block that says "at risk 243,000.00" beside "clear to ship"
        # is a page that says two contradictory things at once.
        _, assessments = carrier_book()
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "verdict          clear to ship" in block
        assert "at risk          0.00" in block

    def test_a_shipment_that_has_to_be_checked_does_not_say_it_is_clear_to_ship(self):
        # The action on the block says the shipment cannot move until
        # the paperwork has been checked. A verdict of "clear to ship"
        # beside that says the opposite of what the action says.
        _, assessments = check_book()
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "verdict          check it before it moves" in block
        assert "verdict          clear to ship" not in block

    def test_a_shipment_that_has_to_be_checked_still_shows_the_goods_at_risk(self):
        # The goods are not safe because the shipment is not being
        # held. If the check comes back saying the party is the listed
        # one, the goods are taken.
        #
        # The shipment is worth 100, so the goods and the penalty and
        # the cost of the check come to 140.
        _, assessments = check_book()
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "at risk          140.00" in block

    def test_a_shipment_that_is_not_held_is_not_charged_for_clearing(self):
        # It is not being stored, so there is nothing being cleared.
        _, assessments = check_book()
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "to clear it" not in block

    def test_the_block_states_the_cost_of_putting_it_right(self):
        _, assessments = carrier_book()
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "to put it right  580.00" in block

    def test_a_clean_shipment_says_the_risk_is_none_once(self):
        _, assessments = build(
            (make_shipment("SH-1",
                           supplier=make_party(name="Verdant Fibre Co",
                                                registration="ES-771902")),),
        )
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert block.count("risk                none") == 1

    def test_a_shipment_with_a_risk_does_not_also_say_the_risk_is_none(self):
        # "none" means nothing here is wrong at all. A shipment with a
        # risk on it must not carry that line as well as its own.
        _, assessments = build((make_shipment("SH-1"),))
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "risk                none" not in block
        assert "risk                exact_match" in block

    def test_the_block_names_the_matched_party_and_the_list_entry(self):
        _, assessments = build((make_shipment("SH-1"),))
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert "matched party    Volkov Industrial" in block
        assert "listed as        Volkov Industrial Group" in block

    def test_the_block_is_headed_with_the_shipment_number(self):
        # A reader has to be able to find the block for their
        # shipment among a dozen of them.
        _, assessments = build((make_shipment("SH-1"),))
        block = "\n".join(render_shipment(assessments[0], make_policy()))
        assert block.splitlines()[0].strip() == "SH-1"


class TestTheLegend:
    """The key at the bottom of the page."""

    def test_every_risk_kind_the_engine_can_produce_is_in_the_legend(self):
        from scr import RiskKind

        _, assessments = build((make_shipment("SH-1"),))
        book = render_book(assessments)
        for kind in RiskKind:
            assert kind.value in book

    def test_the_legend_does_not_claim_a_risk_the_engine_cannot_produce(self):
        # "already_screened" was in the legend and in the enum, and
        # the engine never produced it. A legend that lists a risk
        # that cannot happen is a legend that is wrong.
        _, assessments = build((make_shipment("SH-1"),))
        book = render_book(assessments)
        assert "already_screened" not in book


class TestTheWholeReport:
    """The whole page."""

    def test_the_report_has_the_book_and_the_shipments(self):
        _, assessments = build((make_shipment("SH-1"),))
        report = render_report(assessments, make_policy())
        assert "SANCTIONS SCREENING EXPOSURE" in report
        assert "THE SHIPMENTS" in report

    def test_the_report_states_what_to_do(self):
        _, assessments = build((make_shipment("SH-1"),))
        report = render_report(assessments, make_policy())
        # The action has to be in the WHAT TO DO section, not only in
        # the shipment's block: a reader who reads the top of the page
        # and stops must still be told what to do.
        section = report.split("WHAT TO DO")[1].split("WHAT THE RISKS MEAN")[0]
        assert "Do not ship this" in section
        assert "SH-1" in section

    def test_the_report_does_not_contradict_itself_on_a_carrier_match(self):
        _, assessments = carrier_book()
        report = render_report(assessments, make_policy())
        assert "Change the carrier" in report
        assert "Do not ship this" not in report
