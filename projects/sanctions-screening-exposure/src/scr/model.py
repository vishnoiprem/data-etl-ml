"""The inputs: the shipments, and what the business knows about them.

A shipment is screened against the restricted lists before it moves.
The lists change, and a name that was clear last month is not clear
this month, so every shipment is screened against the list as it
stands today rather than as it stood when the order was placed.

The business has to be told what it has found, because the names on
the lists are facts about the world and not about its books.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class MatchStrength(str, Enum):
    """How close a name on a shipment is to a name on a list.

    The strength decides what happens. A shipment that merely sounds
    like a listed party is not the same as one that is the listed
    party, and a tool that treats them the same either stops a
    shipment that should move or lets one move that should not.
    """

    #: The names are the same name.
    EXACT = "exact"

    #: The names are the same name with the words in a different
    #: order, or with a company suffix in a different place.
    STRONG = "strong"

    #: The names share enough to be worth a look, but not enough to
    #: act on.
    POSSIBLE = "possible"

    #: The names do not match.
    NONE = "none"


class MatchBasis(str, Enum):
    """What the match was made on.

    A name on its own is weak evidence: plenty of companies are
    called something generic. A name, a country and a registration
    number together are much stronger.
    """

    #: The name alone matched.
    NAME = "name"

    #: The name and the country matched.
    NAME_AND_COUNTRY = "name_and_country"

    #: The name and the registration number matched.
    NAME_AND_REGISTRATION = "name_and_registration"

    #: The names are close but the registration numbers differ, so the
    #: match was put in front of a person to look at.
    REGISTRATION_DIFFERS = "registration_differs"

    #: The registration number matched on its own.
    REGISTRATION = "registration"


class Party(str, Enum):
    """Who is on the shipment.

    The role decides what happens when the party is restricted. A
    restricted consignee is a very different problem from a
    restricted bank.
    """

    #: The party supplying the goods.
    SUPPLIER = "supplier"

    #: The party buying the goods.
    CONSIGNEE = "consignee"

    #: The party carrying the goods.
    CARRIER = "carrier"

    #: The party financing the goods.
    FINANCER = "financier"

    #: The party the goods are shipped to, if it is not the
    #: consignee.
    END_USER = "end_user"

    #: The bank handling the payment.
    BANK = "bank"


class ListKind(str, Enum):
    """A list of restricted parties.

    The authority maintains several. A party on one of them is
    restricted; which one decides how the match is treated.
    """

    #: Parties the authority will not deal with at all.
    SANCTIONED = "sanctioned"

    #: Parties that are watched but not barred.
    WATCHLIST = "watchlist"

    #: Parties owned by a state that is sanctioned. A business can
    #: trade with them and the risk is in the ownership, not in the
    #: name.
    STATE_OWNED = "state_owned"


@dataclass(frozen=True, slots=True)
class ListedParty:
    """One party on one of the lists.

    The lists change. A party carries the date it was last seen on
    the list, so a business can tell a name that has been there for
    years from one added this morning.
    """

    #: The name as it appears on the list.
    name: str

    #: The list the party is on.
    list_kind: ListKind

    #: The registration number, if the party has one.
    registration: str | None = None

    #: The country the party is in.
    country: str | None = None

    #: The date the party was last seen on the list.
    listed_on: date | None = None

    #: A note on why the party is on the list.
    note: str = ""


@dataclass(frozen=True, slots=True)
class PartyOnShipment:
    """One party on one shipment.

    This is what the business says about the shipment: the name, the
    country and the registration number, as they appear on the
    paperwork.
    """

    #: The name as it appears on the paperwork.
    name: str

    #: The role the party plays on the shipment.
    role: Party

    #: The country the party is in.
    country: str | None = None

    #: The registration number, if the party has one.
    registration: str | None = None

    #: Whether a state owns the party.

    #: The ownership is a fact about the party, not about its name. A
    #: state-owned business usually trades under a name that appears on
    #: no list at all, so the tool cannot work it out from a name and
    #: has to be told.
    state_owned: bool = False


@dataclass(frozen=True, slots=True)
class Shipment:
    """One shipment that is being screened."""

    #: The business's own reference for the shipment.
    shipment_number: str

    #: The party selling the goods.
    supplier: PartyOnShipment

    #: The party buying the goods.
    consignee: PartyOnShipment

    #: The party carrying the goods, if there is one.
    carrier: PartyOnShipment | None = None

    #: The party the goods are shipped to, if it is not the
    #: consignee.
    end_user: PartyOnShipment | None = None

    #: The bank handling the payment, if there is one.
    bank: PartyOnShipment | None = None

    #: The value of the goods on the shipment.
    value: float = 0.0

    #: The date the shipment is due to move.
    shipping_on: date | None = None

    def parties(self) -> list[PartyOnShipment]:
        """Every party on the shipment, in the order they are checked."""
        found = [self.supplier, self.consignee]
        if self.carrier is not None:
            found.append(self.carrier)
        if self.end_user is not None:
            found.append(self.end_user)
        if self.bank is not None:
            found.append(self.bank)
        return found


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the law
    sets, and they are the numbers the report is written against.
    """

    #: The share of a shipment's value that is at risk when it is
    #: held: the cost of holding the goods and the penalty on the
    #: deal.
    penalty_rate: float = 0.50

    #: What it costs the business to clear a shipment it has held,
    #: as a share of the value of the goods.
    clearance_cost_rate: float = 0.03

    #: The smallest it costs to clear a shipment, whatever the
    #: shipment is worth.
    #:
    #: Clearing a shipment is storage, paperwork and legal advice. The
    #: work of doing it barely changes with the size of the shipment,
    #: so a proportional cost alone is wrong at the small end: it says
    #: a shipment worth a hundred pounds costs three pounds to clear,
    #: which is not true of anything.
    #:
    #: This floor is what lets a shipment that is too small to be
    #: worth holding be recognised as such. Without it the clearing
    #: always costs less than the goods, however small the goods are,
    #: and every possible match is held.
    min_clearance_cost: float = 2_500.0

    #: The share of the value of the goods that is not recoverable
    #: when a shipment is held: the cost of the goods themselves.
    goods_loss_rate: float = 0.85

    #: The share of the shipment value that is at risk when a
    #: possible match has to be looked into.
    review_cost_rate: float = 0.05

    #: What it costs the business to fix a shipment whose match is on
    #: a party that can be swapped out, as a share of the value of
    #: the goods: finding another bank or carrier, reissuing the
    #: paperwork, having the check done again.
    remediation_rate: float = 0.01

    #: The values the severity bands are cut at.
    critical_value: float = 500_000.0
    high_value: float = 200_000.0
    medium_value: float = 50_000.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The shipments and the lists they are screened against."""

    shipments: tuple[Shipment, ...]
    listed_parties: tuple[ListedParty, ...]
    policy: Policy = field(default_factory=Policy)


class RiskKind(str, Enum):
    """A way a shipment is exposed."""

    #: A listed party has been matched exactly.
    EXACT_MATCH = "exact_match"

    #: A listed party has been matched closely.
    STRONG_MATCH = "strong_match"

    #: A name sounds like a listed party but does not match.
    POSSIBLE_MATCH = "possible_match"

    #: The shipment is on the list as a state-owned entity.
    STATE_OWNED = "state_owned"

    #: The party matched is not the party the authority would stop.
    LOW_IMPACT_ROLE = "low_impact_role"


class Severity(str, Enum):
    """How much a shipment is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Risk:
    """One thing wrong with a shipment."""

    kind: RiskKind
    shipment_number: str
    severity: Severity
    reason_text: str
    action_text: str


@dataclass(frozen=True, slots=True)
class ShipmentAssessment:
    """What the tool worked out about one shipment."""

    shipment: Shipment
    risks: tuple[Risk, ...]
    match_strength: MatchStrength
    match_basis: MatchBasis
    matched_party: PartyOnShipment | None
    matched_listed: ListedParty | None
    exposure: float
    clearance_cost: float
    severity: Severity
    clear_to_ship: bool

    #: What the business has to spend to make this shipment
    #: acceptable, when it is not going to be held.
    #:
    #: This is a different figure from the exposure and the two are
    #: never added together. The exposure is what is lost if the
    #: authority stops the shipment. The remediation cost is what it
    #: costs to stop the authority stopping it -- finding another
    #: bank, getting the paperwork reissued, paying for the check.
    #:
    #: A shipment whose match is on a party that can be swapped out
    #: has a large exposure on paper and a small one in practice,
    #: because the authority will not stop it once the party has been
    #: changed. Counting the goods' full value as at risk on such a
    #: shipment would tell the reader to panic about a shipment that
    #: is going to sail through.
    remediation_cost: float = 0.0

    @property
    def needs_checking(self) -> bool:
        """Whether this shipment has to be checked before it moves.

        This is the question a shipment with an uncertain match is
        asking, and it is a different question from whether the
        shipment is being held. A shipment is held because somebody
        has to look at it and the goods are in the warehouse while
        they do. A shipment that is let go to be looked at is not in
        the warehouse, but the question on it is still open.

        A shipment whose match is on a party that can be swapped out
        does not need checking. It needs a different carrier or a
        different bank, and then it moves.
        """
        if not self.clear_to_ship:
            return False
        return any(risk.kind is RiskKind.POSSIBLE_MATCH for risk in self.risks)

    @property
    def verdict(self) -> str:
        """What the tool says about this shipment, in words.

        There are three verdicts and not two, because "not held" and
        "free to go" are not the same thing.

        A shipment with a party on it that has to be changed -- a
        carrier, a bank -- is free to go once the party has been
        changed. The goods are not going to be stopped.

        A shipment with an uncertain match is not free to go. It has
        been let go of the hold because holding it would cost more
        than the shipment is worth, but the question on it has not
        been answered, and the action says what has to be done about
        it. Calling that "clear to ship" says the opposite of what the
        action on the same block says.

        So the three are: held, to be checked before it moves, and
        clear to go once a party has been changed.
        """
        if not self.clear_to_ship:
            return "hold it"
        if self.needs_checking:
            return "check it before it moves"
        return "clear to ship"

    @property
    def worth_holding(self) -> bool:
        """Whether holding this shipment is worth the cost of holding it.

        Holding a shipment costs the business the cost of clearing it.
        Not holding it costs whatever the goods are worth if the party
        turns out to be the listed party after all. The first is
        certain and small; the second is uncertain and large. So the
        shipment is held when what is behind it is worth more than the
        work of finding out.

        A shipment that has already been found to match a listed
        party is not judged on this: it is held whatever it is worth,
        because the goods are going to a restricted party and no
        amount of money makes that right.

        The yardstick is the value of the shipment, not the exposure.
        The exposure has the goods' loss and the penalty in it, so it
        is bigger than the thing that stands to be lost, and judging
        the two against each other would say a shipment is worth
        holding whenever the penalty is worth more than the clearing.

        This is the same answer the engine came to. A shipment the
        engine let go is not worth holding, and one it held is.
        """
        if self.match_strength in (MatchStrength.EXACT, MatchStrength.STRONG):
            return not self.clear_to_ship
        if self.clear_to_ship:
            return False
        return self.shipment.value > self.clearance_cost > 0.0
