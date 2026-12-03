"""The judgement.

The authority screens every shipment against its lists. So does the
business, and it has to do it before the goods move, because a
shipment that is stopped at the border cannot be un-shipped.

This module works out what a shipment matches, what matching it costs,
and whether it should be held or cleared.
"""

from __future__ import annotations

import re
from datetime import date

from scr.model import (
    Book,
    ListedParty,
    ListKind,
    MatchBasis,
    MatchStrength,
    Party,
    PartyOnShipment,
    Policy,
    Risk,
    RiskKind,
    Severity,
    Shipment,
    ShipmentAssessment,
)

#: The words that carry no identifying information. A company called
#: "The Eastern Trading Company Limited" has told you almost nothing,
#: so the words that say nothing are dropped before the names are
#: compared.
_NOISE = frozenset(
    {
        "co",
        "company",
        "corp",
        "corporation",
        "gmbh",
        "group",
        "holding",
        "holdings",
        "inc",
        "incorporated",
        "kg",
        "limited",
        "llc",
        "ltd",
        "plc",
        "sa",
        "sarl",
        "the",
    }
)

#: The parties whose involvement does not, on its own, mean the goods
#: are going to a restricted party. A restricted carrier or a
#: restricted bank is a problem to report, but it does not make the
#: goods themselves contraband.
_LOW_IMPACT_ROLES = frozenset({Party.CARRIER, Party.BANK})


def _normalise(name: str) -> frozenset[str]:
    """The words in a name, with the ones that say nothing dropped.

    The order of the words is not part of the name's identity -- "The
    Acme Trading Company" and "Acme Company Trading" are the same
    company to anybody reading a list -- so the words are compared as
    a set.
    """
    words = re.split(r"[^a-z0-9]+", name.lower())
    return frozenset(word for word in words if word and word not in _NOISE)


def _name_overlap(a: frozenset[str], b: frozenset[str]) -> float:
    """How much of the smaller name appears in the larger one."""
    if not a or not b:
        return 0.0
    smaller, larger = (a, b) if len(a) <= len(b) else (b, a)
    return len(smaller & larger) / len(smaller)


def _match(
    party: PartyOnShipment,
    listed: ListedParty,
) -> tuple[MatchStrength, MatchBasis]:
    """How well one party on a shipment matches one listed party.

    The registration number is the strongest evidence there is: it is
    a number the authority issued to one company and no other. The
    name on its own is the weakest, because names repeat.
    """
    party_words = _normalise(party.name)
    listed_words = _normalise(listed.name)

    if (
        party.registration
        and listed.registration
        and party.registration == listed.registration
    ):
        return MatchStrength.EXACT, MatchBasis.NAME_AND_REGISTRATION

    if not party_words or not listed_words:
        return MatchStrength.NONE, MatchBasis.NAME

    identical = party_words == listed_words
    overlap = 1.0 if identical else _name_overlap(party_words, listed_words)

    if (
        party.registration
        and listed.registration
        and party.registration != listed.registration
    ):
        # A registration number is issued to one company and no other.
        # Two parties with different registration numbers are two
        # different companies, whatever their names say -- and plenty
        # of companies share a name. The name alone cannot overturn
        # the identifier.
        #
        # But the identifier settles that they are two companies, not
        # that there is nothing to see. A party whose name contains
        # every word of a listed party's name is exactly what a
        # screening tool exists to put in front of a person, and the
        # person is the only one who can tell whether the paperwork
        # has the wrong registration number on it. Silently dropping
        # it would hide a mistyped registration behind a name match,
        # which is the mistake the tool exists to catch.
        if overlap < 0.60:
            return MatchStrength.NONE, MatchBasis.NAME
        return MatchStrength.POSSIBLE, MatchBasis.REGISTRATION_DIFFERS

    if identical:
        if party.country and listed.country and party.country == listed.country:
            return MatchStrength.EXACT, MatchBasis.NAME_AND_COUNTRY
        if party.country and listed.country:
            return MatchStrength.POSSIBLE, MatchBasis.NAME
        return MatchStrength.STRONG, MatchBasis.NAME

    if overlap >= 0.99:
        return MatchStrength.STRONG, MatchBasis.NAME
    if overlap >= 0.60:
        return MatchStrength.POSSIBLE, MatchBasis.NAME
    return MatchStrength.NONE, MatchBasis.NAME


def _best_match(
    party: PartyOnShipment,
    listed_parties: tuple[ListedParty, ...],
) -> tuple[MatchStrength, MatchBasis, ListedParty | None]:
    """The closest listed party to one party on the shipment.

    The closest match wins, and the basis is carried with it so the
    reader can see what it was made on.
    """
    order = {
        MatchStrength.EXACT: 3,
        MatchStrength.STRONG: 2,
        MatchStrength.POSSIBLE: 1,
        MatchStrength.NONE: 0,
    }
    best_strength = MatchStrength.NONE
    best_basis = MatchBasis.NAME
    best_listed: ListedParty | None = None

    for listed in listed_parties:
        strength, basis = _match(party, listed)
        if order[strength] > order[best_strength]:
            best_strength = strength
            best_basis = basis
            best_listed = listed
    return best_strength, best_basis, best_listed


def _exposure_for(
    shipment: Shipment,
    strength: MatchStrength,
    policy: Policy,
    held: bool,
) -> float:
    """What the shipment is worth if it is stopped.

    A shipment that matches is worth its value: the goods do not move,
    the money is committed, and the authority may take the goods and
    fine the deal.

    A shipment that only might match is worth the same, whether or not
    it is being held. This is the point that is easy to get wrong.

    Being held does not make the goods safer. A held shipment is one
    whose goods are in the warehouse until somebody has looked at the
    paperwork. A shipment that is let go to be looked at has not had
    the paperwork looked at yet either -- it has simply not been put
    in the warehouse. If the check comes back saying the party is the
    listed one, the goods are taken and the money goes with them, and
    that is true of a shipment that was let go exactly as it is of one
    that was held.

    So the goods and the penalty are on the exposure either way. What
    the hold changes is the clearance cost, which is the business's own
    money for storing and clearing goods it is holding, and that is
    charged only when the shipment is actually held.

    The review cost is added on top for a shipment that is let go,
    because the business still pays for the check it has to do. It is
    the business's own money and it is never part of the exposure: the
    exposure is what is lost if the authority stops the shipment, and
    the cost of finding out is not lost, it is spent.
    """
    if strength is MatchStrength.NONE:
        return 0.0
    penalty = shipment.value * policy.penalty_rate
    goods = shipment.value * policy.goods_loss_rate
    exposure = penalty + goods
    if strength is MatchStrength.POSSIBLE and not held:
        exposure += shipment.value * policy.review_cost_rate
    return exposure


def _remediation_for(shipment: Shipment, policy: Policy) -> float:
    """What it costs to make a shipment acceptable without holding it.

    The goods do not move differently because the bank changed. What
    the change costs is the work of finding another bank, having the
    paperwork reissued and having the check done again, and that is
    the whole of the money at stake on such a shipment.
    """
    return shipment.value * policy.remediation_rate


def _clearance_cost_for(shipment: Shipment, policy: Policy) -> float:
    """What it costs to clear a shipment that has been held.

    This is the business's own money -- the cost of the work, the
    storage and the legal advice -- and it is never added to the
    exposure.

    The cost is the greater of the share of the goods' value and a
    floor. Clearing a shipment is work rather than a commodity: the
    storage, the paperwork and the legal advice cost much the same
    whether the shipment carries a hundred thousand pounds or a
    hundred, so a purely proportional cost would say that a tiny
    shipment is free to clear, which is not true of anything.
    """
    return max(
        shipment.value * policy.clearance_cost_rate,
        policy.min_clearance_cost,
    )


def _worth_holding(
    shipment: Shipment,
    strength: MatchStrength,
    policy: Policy,
) -> bool:
    """Whether a shipment that only might match should be held.

    Holding a shipment costs the business the cost of clearing it.
    Not holding it costs whatever the goods are worth if it turns out
    that the party is the listed party after all. The first is
    certain and small; the second is uncertain and large.

    So the shipment is held when what is behind it is worth more than
    the work of finding out. The comparison is between the value of
    the shipment and the cost of clearing it, because the value of
    the shipment is what stands to be lost.

    A shipment that is worth less to clear than it is worth to move
    is not held. There is no point spending more on finding out than
    the thing is worth.
    """
    if strength is MatchStrength.POSSIBLE:
        return shipment.value > _clearance_cost_for(shipment, policy) > 0.0
    return False


def _severity_for(exposure: float, risks: list[Risk], policy: Policy) -> Severity:
    """How much a shipment is worth worrying about.

    Severity follows the money at stake, not the size of the
    shipment. A shipment with nothing at stake on it but something
    wrong with it is still worth knowing about, so it is not "none":
    "none" means nothing here is wrong at all.
    """
    if not risks:
        return Severity.NONE
    if exposure <= 0.0:
        return Severity.LOW
    if exposure >= policy.critical_value:
        return Severity.CRITICAL
    if exposure >= policy.high_value:
        return Severity.HIGH
    if exposure >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _screen_shipment(
    shipment: Shipment,
    listed_parties: tuple[ListedParty, ...],
    policy: Policy,
) -> ShipmentAssessment:
    """Screen one shipment against the lists."""
    best_strength = MatchStrength.NONE
    best_basis = MatchBasis.NAME
    best_party: PartyOnShipment | None = None
    best_listed: ListedParty | None = None
    best_role: Party | None = None

    for party in shipment.parties():
        strength, basis, listed = _best_match(party, listed_parties)
        if strength is MatchStrength.NONE:
            continue
        order = {
            MatchStrength.EXACT: 3,
            MatchStrength.STRONG: 2,
            MatchStrength.POSSIBLE: 1,
            MatchStrength.NONE: 0,
        }
        if order[strength] > order[best_strength]:
            best_strength = strength
            best_basis = basis
            best_party = party
            best_listed = listed
            best_role = party.role

    risks: list[Risk] = []

    # The state-owned check is about the ownership of a party, not
    # about its name. A state-owned business usually trades under a
    # name that is on no list at all, so this is checked on every
    # party and not only on the ones that matched.
    for party in shipment.parties():
        if not party.state_owned:
            continue
        risks.append(
            Risk(
                kind=RiskKind.STATE_OWNED,
                shipment_number=shipment.shipment_number,
                severity=Severity.NONE,
                reason_text=(
                    f"The {party.role.value} on this shipment, {party.name}, "
                    f"is state-owned. The authority does not bar trade with a "
                    f"state-owned business, but it does look at who owns it, "
                    f"and a deal that pays the wrong entity is the thing it "
                    f"looks for."
                ),
                action_text=(
                    f"Find out who owns {party.name} and how the payment "
                    f"reaches them, before the shipment moves."
                ),
            )
        )

    if best_strength is MatchStrength.NONE:
        exposure = 0.0
        clearance_cost = 0.0
        severity = _severity_for(exposure, risks, policy)
        return ShipmentAssessment(
            shipment=shipment,
            risks=tuple(risks),
            match_strength=best_strength,
            match_basis=best_basis,
            matched_party=None,
            matched_listed=None,
            exposure=exposure,
            clearance_cost=clearance_cost,
            severity=severity,
            clear_to_ship=True,
        )

    listed_name = best_listed.name if best_listed is not None else ""
    party_name = best_party.name if best_party is not None else ""
    party_role = best_role if best_role is not None else Party.CONSIGNEE
    # A party that can be swapped out is not the same problem as one
    # that cannot. The action and the reason have to say so.
    replaceable = party_role in _LOW_IMPACT_ROLES

    # The verdict.
    #
    # A match on the goods, their buyer or the party they are going
    # to is the authority's business and the shipment has to be held.
    #
    # A match on a party that can be swapped out -- a carrier, a
    # bank -- is not: the business changes the party and the goods
    # move, so the shipment is let go with a note on the file.
    #
    # A match that is not certain -- the names are close but the
    # identifiers do not agree -- is held only when holding it is
    # cheaper than letting it go. If the parties turn out to be the
    # same company and the registration number on the paperwork is
    # wrong, the goods are taken and the money goes with them. That
    # is worth more than the cost of checking, so it is worth
    # holding the shipment until somebody has looked.
    #
    # The verdict is worked out before the risks are written because
    # the action has to say what to do about this shipment, and what
    # to do about it depends on whether it is being held.
    if replaceable:
        clear_to_ship = True
    elif best_strength in (MatchStrength.EXACT, MatchStrength.STRONG):
        clear_to_ship = False
    else:
        clear_to_ship = not _worth_holding(shipment, best_strength, policy)

    # The authority stops shipments because the goods are going to a
    # restricted party. A shipment whose match is on a party that can
    # be swapped out is not stopped -- the business changes the bank
    # or the carrier and the goods move. So the goods' full value is
    # not at risk on such a shipment, and counting it as though it
    # were would tell the reader to panic about a shipment that is
    # going to sail through.
    if replaceable and best_strength is MatchStrength.EXACT:
        exposure = 0.0
        remediation_cost = _remediation_for(shipment, policy)
        clearance_cost = 0.0
    else:
        exposure = _exposure_for(shipment, best_strength, policy, not clear_to_ship)
        remediation_cost = 0.0
        # The clearance cost is what clearing this shipment would cost.
        # It is charged whether or not the shipment is held, because
        # it is the yardstick the holding decision was made on, and a
        # reader looking at a shipment that was let go needs to see
        # what the hold would have cost. Only the shipments that are
        # actually held are counted in the total, because only those
        # are being stored and cleared.
        clearance_cost = _clearance_cost_for(shipment, policy)

    if best_strength is MatchStrength.EXACT:
        risks.append(
            Risk(
                kind=RiskKind.EXACT_MATCH,
                shipment_number=shipment.shipment_number,
                severity=Severity.NONE,
                reason_text=(
                    f"The {party_role.value} on this shipment, {party_name}, is "
                    f"the listed party {listed_name}, matched on the "
                    f"{best_basis.value}. "
                    + (
                        f"The authority will stop this shipment."
                        if not replaceable
                        else f"The goods are not themselves restricted, but "
                        f"the authority will ask about the "
                        f"{party_role.value}."
                    )
                ),
                action_text=(
                    f"Do not ship this. The {party_role.value} is a listed "
                    f"party, and the goods will be taken and the deal "
                    f"penalised if they move."
                    if not replaceable
                    else f"Change the {party_role.value} on this shipment. "
                    f"{party_name} is a listed party, and the authority will "
                    f"not let the payment go through it."
                ),
            )
        )
    elif best_strength is MatchStrength.STRONG:
        risks.append(
            Risk(
                kind=RiskKind.STRONG_MATCH,
                shipment_number=shipment.shipment_number,
                severity=Severity.NONE,
                reason_text=(
                    f"The {party_role.value} on this shipment, {party_name}, is "
                    f"very close to the {best_listed.list_kind.value} list "
                    f"entry {listed_name}. The match is on the "
                    f"{best_basis.value}."
                ),
                action_text=(
                    f"Find out whether {party_name} is {listed_name} before "
                    f"this shipment moves. If it is, it cannot ship."
                ),
            )
        )
    else:
        if best_basis is MatchBasis.REGISTRATION_DIFFERS:
            if party_name == listed_name:
                reason_text = (
                    f"The {party_role.value} on this shipment, {party_name}, "
                    f"carries exactly the name of the {best_listed.list_kind.value} "
                    f"list entry {listed_name}, but a different registration "
                    f"number. A registration number is issued to one company "
                    f"and no other, so these are two different companies that "
                    f"happen to share a name, and this is not the listed "
                    f"party. It still has to be looked at, because a "
                    f"registration number that is wrong on the paperwork is "
                    f"exactly the mistake the check is for."
                )
                action_text = (
                    f"Check the registration number on {party_name}'s "
                    f"paperwork against the list entry {listed_name}. If the "
                    f"number on the paperwork is wrong, this shipment can "
                    f"move once the paperwork is reissued; if the number is "
                    f"right and the name on the list is wrong, the list entry "
                    f"has to be corrected instead."
                )
            else:
                reason_text = (
                    f"The {party_role.value} on this shipment, {party_name}, "
                    f"carries a name very close to the "
                    f"{best_listed.list_kind.value} list entry {listed_name}, "
                    f"but a different registration number. The two are "
                    f"different companies on the paperwork, so this is not "
                    f"the listed party. It still has to be looked at, "
                    f"because a registration number that is wrong on the "
                    f"paperwork is exactly the mistake the check is for."
                )
                action_text = (
                    f"Check the registration number on {party_name}'s "
                    f"paperwork against the list entry {listed_name}. If the "
                    f"name on the paperwork is right and the number is "
                    f"wrong, this shipment can move once the paperwork is "
                    f"reissued; if the number is right and the name is "
                    f"wrong, it cannot move at all."
                )
        else:
            reason_text = (
                f"The {party_role.value} on this shipment, {party_name}, "
                f"resembles the {best_listed.list_kind.value} list entry "
                f"{listed_name}, but does not match it. It has to be "
                f"looked into rather than acted on."
            )
            action_text = (
                f"Check whether {party_name} is {listed_name}. If it is, "
                f"this shipment cannot move; if it is not, screen it "
                f"again and keep the record of the check."
            )
        if not clear_to_ship:
            # The shipment is being held, so the action has to say what
            # to do while it is held. Telling the reader that the
            # shipment can move once the paperwork is reissued, on a
            # shipment the tool has just said is held, is a page that
            # says two contradictory things at once.
            action_text = (
                f"Hold this shipment. "
                f"{action_text} "
                f"The shipment does not move until somebody has looked at it."
            )
        risks.append(
            Risk(
                kind=RiskKind.POSSIBLE_MATCH,
                shipment_number=shipment.shipment_number,
                severity=Severity.NONE,
                reason_text=reason_text,
                action_text=action_text,
            )
        )

    if replaceable:
        risks.append(
            Risk(
                kind=RiskKind.LOW_IMPACT_ROLE,
                shipment_number=shipment.shipment_number,
                severity=Severity.NONE,
                reason_text=(
                    f"The match is on the {party_role.value}, not on the goods "
                    f"or their buyer. A restricted carrier or bank is a "
                    f"matter to report, but it does not make the goods "
                    f"themselves restricted."
                ),
                action_text=(
                    f"Screening note for the file: the {party_role.value} on "
                    f"this shipment is a listed party. The shipment itself "
                    f"does not have to be held."
                ),
            )
        )

    severity = _severity_for(exposure, risks, policy)

    return ShipmentAssessment(
        shipment=shipment,
        risks=tuple(risks),
        match_strength=best_strength,
        match_basis=best_basis,
        matched_party=best_party,
        matched_listed=best_listed,
        exposure=exposure,
        clearance_cost=clearance_cost,
        severity=severity,
        remediation_cost=remediation_cost,
        clear_to_ship=clear_to_ship,
    )


def assess(book: Book) -> tuple[ShipmentAssessment, ...]:
    """Screen every shipment against the lists.

    Every shipment is screened, including the clean ones: a reader
    needs to see the shipments that were screened and found sound, or
    the report cannot be trusted to have screened them at all.
    """
    return tuple(
        _screen_shipment(shipment, book.listed_parties, book.policy)
        for shipment in book.shipments
    )


def total_exposure(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """The money at risk across the book.

    This is the money lost if the authority stops the shipments that
    are going to be stopped. A shipment that is not going to be
    stopped is not counted here, whatever it is worth: the goods on
    it are not going to be taken.
    """
    return sum(assessment.exposure for assessment in assessments)


def total_clearance_cost(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """What it would cost to clear the shipments that are held."""
    return sum(
        assessment.clearance_cost
        for assessment in assessments
        if not assessment.clear_to_ship
    )


def total_remediation_cost(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """What it costs to fix the shipments that do not have to be held.

    This is never added to the exposure. The exposure is money lost if
    the authority stops a shipment; this is money spent to make sure
    it does not.
    """
    return sum(assessment.remediation_cost for assessment in assessments)


def worst_severity(assessments: tuple[ShipmentAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def risk_counts(assessments: tuple[ShipmentAssessment, ...]) -> dict[RiskKind, int]:
    """How many of each kind of risk the book carries."""
    counts = {kind: 0 for kind in RiskKind}
    for assessment in assessments:
        for risk in assessment.risks:
            counts[risk.kind] += 1
    return counts
