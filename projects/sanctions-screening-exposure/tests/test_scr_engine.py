"""The judgement.

These tests pin the rules the engine works out: which shipments match
a listed party, what a match is worth, and which shipments are held.
"""

from __future__ import annotations

from datetime import date

import pytest

from scr import (
    Book,
    ListKind,
    ListedParty,
    MatchBasis,
    MatchStrength,
    Party,
    PartyOnShipment,
    Policy,
    RiskKind,
    Severity,
    Shipment,
    assess,
    total_clearance_cost,
    total_exposure,
    total_remediation_cost,
    worst_severity,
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
    end_user: PartyOnShipment | None = None,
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
        end_user=end_user,
        bank=bank,
        value=value,
        shipping_on=date(2025, 12, 15),
    )


def screen(
    shipment: Shipment,
    listed: tuple[ListedParty, ...] | None = None,
    policy: Policy | None = None,
):
    """Screen one shipment and hand back the assessment."""
    book = Book(
        shipments=(shipment,),
        listed_parties=listed if listed is not None else (make_listed(),),
        policy=policy if policy is not None else make_policy(),
    )
    return assess(book)[0]


class TestTheMatch:
    """What counts as a match."""

    def test_the_same_registration_number_is_an_exact_match(self):
        assessment = screen(make_shipment())
        assert assessment.match_strength is MatchStrength.EXACT
        assert assessment.match_basis is MatchBasis.NAME_AND_REGISTRATION

    def test_a_different_registration_number_is_not_the_listed_party(self):
        # A registration number is issued to one company and no other.
        # Two parties with different registration numbers are two
        # different companies, whatever their names say.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021")),
        )
        assert assessment.match_strength is MatchStrength.POSSIBLE
        assert assessment.match_basis is MatchBasis.REGISTRATION_DIFFERS

    def test_a_name_close_to_a_listed_name_with_a_different_number_is_still_looked_at(self):
        # The registration number settles that they are two companies.
        # It does not settle that there is nothing to see: a name close
        # to a listed name is exactly what the check exists for.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Volkov Industrial Group",
                                    registration="CY-889021"),
            ),
        )
        assert assessment.match_strength is MatchStrength.POSSIBLE
        assert assessment.risks
        assert assessment.risks[0].kind is RiskKind.POSSIBLE_MATCH

    def test_a_name_sharing_no_words_with_a_listed_name_is_no_match(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
            ),
        )
        assert assessment.match_strength is MatchStrength.NONE
        assert assessment.risks == ()

    def test_the_company_suffix_is_not_part_of_the_name(self):
        # "The Acme Trading Company Limited" tells a reader almost
        # nothing, so the words that say nothing are dropped before the
        # names are compared.
        #
        # The two names here are the same company: "Acme Company" and
        # "Acme Company Ltd" differ only in the suffix. Once the
        # suffix is dropped they are the same name, and two parties
        # in the same country with the same name are the same party.
        # Without the dropping they would be merely similar, and the
        # match would be a strong one rather than an exact one.
        listed = (make_listed(name="Acme Company", country="GB"),)
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Acme Company Ltd", country="GB",
                                    registration=None),
            ),
            listed=listed,
        )
        assert assessment.match_strength is MatchStrength.EXACT
        assert assessment.match_basis is MatchBasis.NAME_AND_COUNTRY

    def test_a_company_suffix_alone_does_not_make_a_match(self):
        # The point of dropping the words that say nothing is that
        # they must not be able to hold a match up on their own. These
        # two companies share nothing but the word "company", and if
        # that word were kept they would look like a match.
        listed = (make_listed(name="Acme Company Holdings"),)
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Widgets Company",
                                    registration=None, country=None),
            ),
            listed=listed,
        )
        assert assessment.match_strength is MatchStrength.NONE

    def test_the_word_order_is_not_part_of_the_name(self):
        listed = (make_listed(name="Acme Trading Company Limited"),)
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Company Acme Limited Trading",
                                    registration=None, country=None),
            ),
            listed=listed,
        )
        assert assessment.match_strength is MatchStrength.STRONG


class TestTheStateOwnedRule:
    """State ownership is a fact about the party, not about its name."""

    def test_a_state_owned_party_is_flagged_even_when_its_name_is_on_no_list(self):
        # A state-owned business usually trades under a name that
        # appears on no list at all, so the check cannot be made from a
        # name and has to be told.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Caspian Petrochem",
                                    registration="AZ-330127", country="AZ",
                                    state_owned=True),
            ),
            listed=(make_listed(),),
        )
        assert [risk.kind for risk in assessment.risks] == [RiskKind.STATE_OWNED]

    def test_a_state_owned_party_is_flagged_even_when_nothing_else_matches(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Caspian Petrochem",
                                    registration="AZ-330127", country="AZ",
                                    state_owned=True),
            ),
        )
        assert assessment.risks
        assert assessment.risks[0].kind is RiskKind.STATE_OWNED

    def test_a_state_owned_party_is_not_barred(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Caspian Petrochem",
                                    registration="AZ-330127", country="AZ",
                                    state_owned=True),
            ),
        )
        assert assessment.clear_to_ship is True

    def test_a_state_owned_party_that_is_not_on_a_list_is_not_barred(self):
        # The authority does not bar trade with a state-owned
        # business. It looks at who owns it. A shipment to a
        # state-owned party whose name is on no list moves; the
        # ownership is a thing to find out about, not a reason to
        # stop the goods.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Caspian Petrochem",
                                    registration="AZ-330127", country="AZ",
                                    state_owned=True),
            ),
            listed=(make_listed(),),
        )
        assert assessment.clear_to_ship is True
        assert assessment.risks[0].kind is RiskKind.STATE_OWNED


class TestTheSeverity:
    """Severity follows the money at stake."""

    def test_a_clean_shipment_is_none_and_not_low(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
            ),
        )
        assert assessment.severity is Severity.NONE

    def test_a_shipment_with_a_risk_and_no_money_is_low_and_not_none(self):
        # "None" means nothing here is wrong at all. Something is
        # wrong here, so it is not none.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Caspian Petrochem",
                                    registration="AZ-330127", country="AZ",
                                    state_owned=True),
            ),
        )
        assert assessment.severity is Severity.LOW

    def test_a_big_exposure_is_critical(self):
        assessment = screen(make_shipment(value=850_000.0))
        assert assessment.severity is Severity.CRITICAL


class TestTheVerdict:
    """Which shipments are held."""

    def test_a_match_on_the_supplier_is_held(self):
        assessment = screen(make_shipment())
        assert assessment.clear_to_ship is False

    def test_a_match_on_the_consignee_is_held(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                consignee=make_party(name="Volkov Industrial Group",
                                     role=Party.CONSIGNEE),
            ),
        )
        assert assessment.clear_to_ship is False

    def test_a_match_on_the_carrier_is_not_held(self):
        # The carrier can be swapped out. The goods are not themselves
        # restricted, so the shipment does not have to be stopped.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
        )
        assert assessment.clear_to_ship is True

    def test_a_match_on_the_bank_is_not_held(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                bank=make_party(name="Eastgate Logistics", role=Party.BANK,
                                registration="SG-901144", country="SG"),
            ),
            listed=(make_listed(name="Eastgate Logistics",
                                registration="SG-901144", country="SG",
                                list_kind=ListKind.WATCHLIST),),
        )
        assert assessment.clear_to_ship is True

    def test_a_possible_match_on_the_supplier_is_held_when_it_is_worth_holding(self):
        # If the check comes back saying the party is the listed one,
        # the goods are taken. That is worth more than the cost of
        # looking, so the shipment is held until somebody has looked.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=140_000.0),
        )
        assert assessment.clear_to_ship is False

    def test_a_possible_match_is_not_held_when_it_is_not_worth_holding(self):
        # There is no point spending more on finding out than the
        # thing is worth. This shipment is worth 100 and clearing it
        # costs 200, so it is let go to be looked at rather than held.
        policy = make_policy(clearance_cost_rate=2.0)
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100.0),
            policy=policy,
        )
        assert assessment.clear_to_ship is True


class TestTheExposure:
    """What a match is worth."""

    def test_a_held_shipment_carries_the_value_of_the_goods(self):
        assessment = screen(make_shipment(value=100_000.0))
        assert assessment.exposure == pytest.approx(100_000.0 * 1.35)

    def test_a_match_on_a_carrier_carries_no_exposure(self):
        # The authority will not stop this shipment. The goods are not
        # going to be taken, so the value of the goods is not at risk.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
        )
        assert assessment.exposure == 0.0

    def test_a_match_on_a_carrier_carries_the_cost_of_putting_it_right(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
                value=58_000.0,
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
            policy=make_policy(remediation_rate=0.01),
        )
        assert assessment.remediation_cost == pytest.approx(58_000.0 * 0.01)

    def test_a_held_possible_match_carries_the_value_of_the_goods(self):
        # A shipment that is being held has the whole of its value
        # behind the question. A shipment that is being let go to be
        # looked at has only the cost of the looking behind it.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=140_000.0),
        )
        assert assessment.exposure == pytest.approx(140_000.0 * 1.35)

    def test_a_let_go_possible_match_still_carries_the_goods_at_risk(self):
        # Being held does not make the goods safer. A held shipment is
        # one whose goods are in the warehouse until somebody has
        # looked at the paperwork. A shipment that is let go has not
        # had the paperwork looked at either -- it has just not been
        # put in the warehouse.
        #
        # If the check comes back saying the party is the listed one,
        # the goods are taken and the money goes with them, and that is
        # true of a shipment that was let go exactly as it is of one
        # that was held. So the goods and the penalty are on the
        # exposure either way.
        #
        # The review cost is added on top for the shipment that was let
        # go, because the business still pays for the check. It is the
        # business's own money and it is never part of the exposure:
        # the exposure is what is lost if the authority stops the
        # shipment, and the cost of finding out is spent, not lost.
        policy = make_policy(clearance_cost_rate=1.1)
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100_000.0),
            policy=policy,
        )
        assert assessment.clear_to_ship is True
        assert assessment.exposure == pytest.approx(
            100_000.0 * (0.50 + 0.85 + 0.05)
        )

    def test_the_review_cost_is_never_added_to_a_held_shipment(self):
        # A held shipment is not paying for a check that has already
        # been ordered; it is paying for storage and for the work of
        # clearing it. The review cost belongs to the shipment that
        # was let go to be looked at.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100_000.0),
        )
        assert assessment.clear_to_ship is False
        assert assessment.exposure == pytest.approx(100_000.0 * 1.35)

    def test_a_clearance_cost_is_never_added_to_the_exposure(self):
        # The exposure is what is lost if the authority stops the
        # shipment. The clearance cost is the business's own money for
        # finding out, and the two are never added together.
        assessment = screen(make_shipment(value=100_000.0))
        assert assessment.exposure == pytest.approx(135_000.0)
        assert assessment.clearance_cost == pytest.approx(3_000.0)

    def test_holding_is_worth_it_when_the_goods_are_worth_more_than_the_clearing(self):
        # The verdict is made on the value of the shipment against the
        # cost of clearing it. If it were made on the exposure, the
        # exposure would have the clearance cost inside it and the
        # comparison would be circular.
        assessment = screen(make_shipment(value=100_000.0))
        assert assessment.clearance_cost == pytest.approx(3_000.0)
        assert assessment.worth_holding is True
        assert assessment.exposure == pytest.approx(135_000.0)

    def test_holding_is_not_worth_it_when_the_clearing_costs_more_than_the_goods(self):
        # The rule applies to a match that is not certain. A shipment
        # that has been found to match a listed party is held whatever
        # it is worth, because no amount of money makes it right.
        #
        # The comparison is between the value of the shipment and the
        # cost of clearing it. The exposure is not the yardstick: it
        # has the goods' loss in it, so a shipment worth 100,000 with
        # an exposure of 135,000 would look like there was more behind
        # it than there was.
        policy = make_policy(clearance_cost_rate=1.1)
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100_000.0),
            policy=policy,
        )
        assert assessment.clearance_cost == pytest.approx(110_000.0)
        assert assessment.worth_holding is False

    def test_the_holding_verdict_is_made_on_the_value_and_not_on_the_exposure(self):
        # A shipment worth 100,000 whose clearance costs 110,000 is
        # not worth holding. Its exposure -- the value of the goods
        # plus the penalty -- is 135,000, and judging it on that
        # would say the shipment is worth holding.
        policy = make_policy(clearance_cost_rate=1.1)
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100_000.0),
            policy=policy,
        )
        assert assessment.shipment.value == 100_000.0
        assert assessment.clearance_cost > assessment.shipment.value
        assert assessment.worth_holding is False

    def test_a_shipment_that_matches_a_listed_party_is_held_whatever_it_is_worth(self):
        # The goods are going to a restricted party. No amount of money
        # makes that right, so the cost of finding out is never the
        # reason to let it go.
        policy = make_policy(clearance_cost_rate=2.0)
        assessment = screen(make_shipment(value=100_000.0), policy=policy)
        assert assessment.clearance_cost == pytest.approx(200_000.0)
        assert assessment.worth_holding is True
        assert assessment.clear_to_ship is False


class TestTheClearanceFloor:
    """Clearing a shipment costs what it costs, not a share of nothing.

    Clearing a shipment is storage, paperwork and legal advice. The
    work of doing it barely changes with the size of the shipment, so a
    purely proportional cost says that a tiny shipment is free to
    clear, which is not true of anything.
    """

    def test_a_small_shipment_still_costs_something_to_clear(self):
        assessment = screen(make_shipment(value=100.0))
        assert assessment.clearance_cost == pytest.approx(2_500.0)

    def test_a_large_shipment_costs_the_share_of_its_value(self):
        # The rate is above the floor on a big shipment, so the rate
        # is what applies.
        assessment = screen(make_shipment(value=1_000_000.0))
        assert assessment.clearance_cost == pytest.approx(30_000.0)

    def test_a_small_shipment_is_not_worth_holding(self):
        # This is the case the floor exists for. A shipment worth 100
        # with a clearing cost of 2,500 is not worth holding: there is
        # no point spending more on finding out than the thing is
        # worth.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100.0),
        )
        assert assessment.clear_to_ship is True
        assert assessment.worth_holding is False

    def test_the_floor_is_the_policy_s_own_figure(self):
        # The floor is a fact about the business, so it comes from the
        # policy rather than being baked into the engine.
        policy = make_policy(min_clearance_cost=8_000.0)
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100.0),
            policy=policy,
        )
        assert assessment.clearance_cost == pytest.approx(8_000.0)
        assert assessment.clear_to_ship is True


class TestTheVerdictWords:
    """What the tool says about a shipment, in words."""

    def test_a_held_shipment_is_said_to_be_held(self):
        assessment = screen(make_shipment())
        assert assessment.verdict == "hold it"

    def test_a_shipment_with_a_swappable_party_is_clear_to_ship(self):
        # The carrier can be changed and the goods move. The goods are
        # not going to be stopped, so there is nothing to check.
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
        )
        assert assessment.verdict == "clear to ship"
        assert assessment.needs_checking is False

    def test_a_let_go_possible_match_has_to_be_checked_before_it_moves(self):
        # "Not held" is not the same as "free to go". The shipment has
        # been let go of the hold because holding it would cost more
        # than it is worth, but the question on it is still open, and
        # the action on the same block says so.
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=100.0),
        )
        assert assessment.clear_to_ship is True
        assert assessment.verdict == "check it before it moves"
        assert assessment.needs_checking is True

    def test_a_clean_shipment_is_clear_to_ship(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
            ),
        )
        assert assessment.verdict == "clear to ship"
        assert assessment.needs_checking is False


class TestTheActions:
    """What the tool tells the business to do."""

    def test_a_held_shipment_is_told_not_to_ship(self):
        assessment = screen(make_shipment())
        assert "Do not ship this" in assessment.risks[0].action_text

    def test_a_carrier_match_is_told_to_change_the_carrier(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
        )
        actions = " ".join(risk.action_text for risk in assessment.risks)
        assert "Change the carrier" in actions
        assert "Do not ship this" not in actions

    def test_a_carrier_match_does_not_tell_the_business_to_hold_the_goods(self):
        assessment = screen(
            make_shipment(
                supplier=make_party(name="Verdant Fibre Co",
                                    registration="ES-771902"),
                carrier=make_party(name="Northwind Shipping", role=Party.CARRIER,
                                   registration="MT-554820", country="MT"),
            ),
            listed=(make_listed(name="Northwind Shipping",
                                registration="MT-554820", country="MT",
                                list_kind=ListKind.WATCHLIST),),
        )
        actions = " ".join(risk.action_text for risk in assessment.risks)
        assert "does not have to be held" in actions

    def test_a_held_possible_match_is_told_to_hold(self):
        assessment = screen(
            make_shipment(supplier=make_party(registration="CY-889021"),
                          value=140_000.0),
        )
        assert assessment.risks[0].action_text.startswith("Hold this shipment")

    def test_a_registration_mismatch_is_not_a_question_about_whether_a_name_is_itself(self):
        # "Check whether Volkov Industrial Group is Volkov Industrial
        # Group" is a question with no answer. The question is whether
        # the registration number on the paperwork is right.
        assessment = screen(
            make_shipment(supplier=make_party(name="Volkov Industrial Group",
                                              registration="CY-889021")),
        )
        action = assessment.risks[0].action_text
        assert "is Volkov Industrial Group" not in action.replace(
            "Check the registration number on Volkov Industrial Group's", ""
        )
        assert "registration number" in action


class TestTheTotals:
    """The figures at the top of the page."""

    def test_the_exposure_is_the_sum_of_the_exposures(self):
        book = Book(
            shipments=(make_shipment("SH-1", value=100_000.0),
                       make_shipment("SH-2", value=200_000.0)),
            listed_parties=(make_listed(),),
            policy=make_policy(),
        )
        assessments = assess(book)
        assert total_exposure(assessments) == pytest.approx(
            sum(a.exposure for a in assessments)
        )

    def test_the_exposure_does_not_count_a_shipment_that_will_not_be_stopped(self):
        book = Book(
            shipments=(
                make_shipment("SH-1", value=100_000.0),
                make_shipment(
                    "SH-2",
                    supplier=make_party(name="Verdant Fibre Co",
                                        registration="ES-771902"),
                    carrier=make_party(name="Northwind Shipping",
                                       role=Party.CARRIER,
                                       registration="MT-554820", country="MT"),
                    value=58_000.0,
                ),
            ),
            listed_parties=(
                make_listed(),
                make_listed(name="Northwind Shipping", registration="MT-554820",
                            country="MT", list_kind=ListKind.WATCHLIST),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        assert total_exposure(assessments) == pytest.approx(135_000.0)

    def test_the_clearance_cost_counts_only_the_shipments_that_are_held(self):
        # A shipment that is let go to be looked at is not held, so the
        # business does not pay to clear it. The cost of clearing is
        # the cost of storing and clearing goods that are in the
        # warehouse, and a shipment that is not in the warehouse costs
        # nothing to clear.
        #
        # The shipment still carries the cost of clearing, because that
        # is the figure the holding decision was made on: the shipment
        # was let go precisely because clearing it would have cost more
        # than it was worth. Only the shipments that are actually held
        # are counted in the total.
        policy = make_policy(clearance_cost_rate=2.0)
        book = Book(
            shipments=(
                make_shipment("SH-1", value=100_000.0),
                make_shipment(
                    "SH-2",
                    supplier=make_party(registration="CY-889021"),
                    value=100.0,
                ),
            ),
            listed_parties=(make_listed(),),
            policy=policy,
        )
        assessments = assess(book)
        held = [a for a in assessments if not a.clear_to_ship]
        let_go = [a for a in assessments if a.clear_to_ship]
        # The let-go shipment keeps the figure the decision was made
        # on, but it is not counted: it is not being stored.
        assert let_go[0].clearance_cost > 0.0
        assert held[0].clearance_cost > 0.0
        assert total_clearance_cost(assessments) == pytest.approx(
            sum(a.clearance_cost for a in held)
        )
        assert total_clearance_cost(assessments) < sum(
            a.clearance_cost for a in assessments
        )

    def test_the_remediation_cost_is_never_added_to_the_exposure(self):
        book = Book(
            shipments=(
                make_shipment("SH-1", value=100_000.0),
                make_shipment(
                    "SH-2",
                    supplier=make_party(name="Verdant Fibre Co",
                                        registration="ES-771902"),
                    carrier=make_party(name="Northwind Shipping",
                                       role=Party.CARRIER,
                                       registration="MT-554820", country="MT"),
                    value=58_000.0,
                ),
            ),
            listed_parties=(
                make_listed(),
                make_listed(name="Northwind Shipping", registration="MT-554820",
                            country="MT", list_kind=ListKind.WATCHLIST),
            ),
            policy=make_policy(),
        )
        assessments = assess(book)
        # The exposure is 135,000 and the remediation is 580. Added
        # together they would be 135,580, which is neither figure.
        assert total_exposure(assessments) == pytest.approx(135_000.0)
        assert total_remediation_cost(assessments) == pytest.approx(580.0)
        assert total_remediation_cost(assessments) != pytest.approx(
            total_exposure(assessments) + 580.0
        )

    def test_the_worst_severity_of_an_empty_book_is_none(self):
        assert worst_severity(()) is Severity.NONE
