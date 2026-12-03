"""The judgement: whether a preferential origin claim will hold, and
what it is worth.

The arithmetic has to survive being checked against a customs bill,
because the difference between two duty rates is money:

- the **duty at the preferential rate** is what the business paid;
- the **duty at the standard rate** is what it would have paid without
  the preference; and
- the difference between them is what the claim is worth, and what the
  business loses if the claim fails.

Those are three different numbers and they are never merged. A report
that shows only one of them cannot be checked against a bill.

The rules the judgement applies, in the order they are applied:

- the claim needs a **rule**. A product with no rule under the
  agreement has no preference to claim;
- the rule has to have been **in force when the claim was made**, and
  the agreement has to have been in force too;
- the rule has to be **met on the facts** -- and a fact the business
  has not supplied is not a fact that is satisfied;
- the **evidence** has to be on file, which is a separate thing from
  the facts being right; and
- the goods have to have come **straight through**, which is a
  condition of the preference rather than of the rule.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .model import (
    SEVERITY_ORDER,
    Agreement,
    Exposure,
    Policy,
    Rule,
    RuleKind,
    Severity,
    Shipment,
    Status,
)

#: How close two amounts have to be before they are the same. Money is
#: not a measurement, so a difference of a hundredth of a cent did not
#: happen.
MONEY_EPSILON = 1e-9


def _rule_is_met(rule: Rule, shipment: Shipment, policy: Policy) -> bool:
    """Whether the rule is met on the facts of this shipment.

    A rule that needs a fact the business has not supplied is not
    met. An unknown is not a yes.
    """
    if rule.kind is RuleKind.WHOLLY_OBTAINED:
        # The goods have to be the product of the country. The share
        # of the value added there is how that is shown.
        return shipment.domestic_value_share >= 1.0 - MONEY_EPSILON

    if rule.kind is RuleKind.VALUE_TOLERANCE:
        # The share of the value from the country has to reach the
        # threshold, and the threshold is the stricter of the rule's
        # and the business's own tolerance.
        #
        # Two yardsticks, not one. The business may hold itself to a
        # higher standard than the agreement, and it may not claim a
        # preference the agreement does not give: a tolerance looser
        # than the rule's is not a loosening, it is an attempt to
        # claim something the agreement does not offer.
        threshold = max(rule.domestic_value_share, policy.domestic_value_tolerance)
        return shipment.domestic_value_share >= threshold

    if rule.kind is RuleKind.TARIFF_CHANGE:
        # The goods have to have moved to the heading the rule names.
        # The rule names the heading the goods must *end up* in, which
        # is the shipment's own heading; the heading they started
        # from is the shipment's origin heading. The change is
        # satisfied by the goods being in the required heading and
        # having come from somewhere else.
        if shipment.origin_tariff_code == "":
            # The heading the goods came from has not been supplied.
            # An unknown is not a yes.
            return False
        return (
            shipment.tariff_code == rule.required_tariff_code
            and shipment.origin_tariff_code != rule.required_tariff_code
        )

    if rule.kind is RuleKind.DIRECT_TRANSPORT:
        # The goods have to have come straight through. This is a
        # condition of the preference as well as a rule, and the
        # business can turn the condition off. A business that has
        # turned it off has not left a rule behind that can never be
        # met: the rule goes with the condition.
        if not policy.direct_transport_required:
            return True
        return _came_straight_through(shipment)

    return False


def _rule_in_force(rule: Rule, shipment: Shipment) -> bool:
    """Whether the rule was in force when the claim was made."""
    if rule.expires_on is None or shipment.claimed_on is None:
        return True
    return shipment.claimed_on <= rule.expires_on


def _agreement_in_force(agreement: Agreement, shipment: Shipment) -> bool:
    """Whether the agreement was in force when the claim was made."""
    if agreement.expires_on is None or shipment.claimed_on is None:
        return True
    return shipment.claimed_on <= agreement.expires_on


def _came_straight_through(shipment: Shipment) -> bool:
    """Whether the goods came straight through without being touched.

    A good that has been in another country on the way has been
    worked on there, or at least presented as if it had. The
    preference is lost either way.
    """
    return shipment.shipped_from == shipment.claimed_origin


def _status_for(
    shipment: Shipment,
    rule: Rule | None,
    policy: Policy,
) -> Status:
    """Where the claim stands."""
    if not shipment.claim_made:
        # No preferential claim was made on this shipment. Nothing was
        # claimed, so nothing is at stake and nothing is wrong. The
        # difference between the two rates on this shipment is an
        # opportunity the business passed up, not a bill it is about
        # to be handed.
        return Status.UNKNOWN

    if shipment.agreement is None or rule is None:
        # There is no preference to claim. Nothing is at risk and
        # nothing is wrong.
        return Status.UNKNOWN

    if policy.de_minimis_value > 0 and shipment.value < policy.de_minimis_value:
        # Below the de minimis no duty is collected at all, so there is
        # no duty to be short of and no preference to lose. This is a
        # rule about whether the exposure exists, not about how serious
        # it is: the money is not at stake on a shipment that carries
        # no duty in the first place.
        return Status.UNKNOWN

    if not _agreement_in_force(shipment.agreement, shipment):
        # The preference was gone by the time the claim was made.
        return Status.AT_RISK

    if not _rule_in_force(rule, shipment):
        return Status.AT_RISK

    if policy.direct_transport_required and not _came_straight_through(shipment):
        # The goods did not come straight through. This is a condition
        # of the preference, and it is not met whatever the rule says.
        return Status.AT_RISK

    if not _rule_is_met(rule, shipment, policy):
        # The rule is not met on the facts. The preference cannot be
        # claimed on this shipment.
        return Status.NOT_MET

    if not shipment.evidence_on_file:
        # The rule is met on the facts, but the evidence that supports
        # it is not on file. The claim cannot be defended without it.
        return Status.EVIDENCE_MISSING

    return Status.QUALIFIED


def _severity_for(
    status: Status,
    shipment: Shipment,
    duty_at_risk: float,
    policy: Policy,
) -> Severity:
    """How much it matters.

    What matters first is the kind of problem: a claim that cannot be
    defended at all is a different kind of problem from one that is
    merely undocumented. The second thing that matters is the money.
    """
    if status is Status.QUALIFIED:
        return Severity.NONE

    if status is Status.UNKNOWN:
        return Severity.NONE

    if status is Status.EVIDENCE_MISSING:
        # The claim is right on the facts and undocumented. That is
        # work to do, not a bill to budget for.
        return Severity.MEDIUM

    if status is Status.AT_RISK:
        # The preference cannot be claimed on this shipment at all.
        # The whole of the benefit is at stake.
        if duty_at_risk <= policy.value_threshold:
            return Severity.LOW
        return Severity.CRITICAL

    if status is Status.NOT_MET:
        # The rule is not met. The preference cannot be claimed and the
        # duty has to be paid at the standard rate.
        if duty_at_risk <= policy.value_threshold:
            return Severity.LOW
        return Severity.HIGH

    return Severity.NONE


def _exposure_for(shipment: Shipment, policy: Policy) -> Exposure:
    """Work out what one shipment is exposed to."""
    agreement = shipment.agreement
    rule = shipment.rule

    if agreement is None:
        standard_rate = 0.0
        preferential_rate = 0.0
    else:
        standard_rate = agreement.standard_rate
        preferential_rate = agreement.preferential_rate

    duty_at_preferential = shipment.value * preferential_rate
    duty_at_standard = shipment.value * standard_rate

    status = _status_for(shipment, rule, policy)

    # What the preference was worth, and what is at stake if it fails.
    #
    # These are three different numbers and they are never merged.
    #
    # What the preference was worth is the difference between the two
    # rates, and it is worth something only where a preference was
    # actually claimed under a rule. On a shipment with no rule, or one
    # declared at the standard rate, there is no preference, and
    # calling it worth 20,000.00 tells the reader it has a preference
    # it never took.
    #
    # What is at stake is the money that is genuinely in question: the
    # preference was claimed, and something about the shipment puts it
    # in doubt. A claim that holds is not at stake, and neither is a
    # shipment where nothing was claimed.
    if rule is not None and shipment.claim_made:
        duty_saved = duty_at_standard - duty_at_preferential
    else:
        duty_saved = 0.0

    if status is Status.QUALIFIED:
        # A claim that holds is not at stake. The preference is
        # secured and the money is not in question. Reporting
        # 288,000.00 "at stake" on a shipment that qualifies is a bill
        # the reader budgets for that is never going to arrive.
        duty_at_risk = 0.0
    elif status is Status.UNKNOWN:
        # There is no claim in question: either nothing was claimed,
        # or there was no rule to claim under. Nothing is at stake.
        duty_at_risk = 0.0
    else:
        duty_at_risk = max(0.0, duty_saved)

    severity = _severity_for(status, shipment, duty_at_risk, policy)

    return Exposure(
        shipment=shipment,
        status=status,
        severity=severity,
        duty_at_preferential=duty_at_preferential,
        duty_at_standard=duty_at_standard,
        duty_saved=duty_saved,
        duty_at_risk=duty_at_risk,
        reason_text=_reason_for(shipment, rule, status, duty_saved, duty_at_risk, policy),
        action_text=_action_for(status, shipment, rule, duty_at_risk),
    )


def _reason_for(
    shipment: Shipment,
    rule: Rule | None,
    status: Status,
    duty_saved: float,
    duty_at_risk: float,
    policy: Policy,
) -> str:
    """Why it is what it is, in a sentence."""
    if status is Status.QUALIFIED:
        return (
            f"the {shipment.claimed_origin} origin claim is supported by the"
            f" evidence on file and the rule is met, so the {duty_saved:,.2f}"
            f" preference holds"
        )

    if status is Status.EVIDENCE_MISSING:
        return (
            f"the {shipment.claimed_origin} origin claim is supported by the facts"
            f" and the rule is met, but the evidence is not on file, so the"
            f" {duty_saved:,.2f} preference cannot be defended yet"
        )

    if status is Status.NOT_MET:
        if rule is not None and rule.kind is RuleKind.TARIFF_CHANGE:
            if shipment.origin_tariff_code == "":
                return (
                    f"the rule needs the goods to move to"
                    f" {rule.required_tariff_code} and the heading they came"
                    f" from has not been supplied, so the"
                    f" {shipment.claimed_origin} origin claim is not met and"
                    f" the {duty_at_risk:,.2f} preference is at stake"
                )
            return (
                f"the goods stayed in {shipment.origin_tariff_code} and the rule"
                f" needs them to move to {rule.required_tariff_code}, so the"
                f" {shipment.claimed_origin} origin claim is not met and the"
                f" {duty_at_risk:,.2f} preference is at stake"
            )
        if rule is not None and rule.kind is RuleKind.VALUE_TOLERANCE:
            # The threshold the reader is told is the one that was
            # applied, which is the stricter of the rule's and the
            # business's own tolerance. Telling them the rule's figure
            # when the business's own was the binding one is how a
            # reader ends up looking for the wrong number.
            threshold = max(rule.domestic_value_share, policy.domestic_value_tolerance)
            if threshold > rule.domestic_value_share:
                return (
                    f"only {shipment.domestic_value_share * 100:.1f}% of the value"
                    f" was added in {shipment.claimed_origin} and the"
                    f" {threshold * 100:.1f}% tolerance this business applies is"
                    f" higher than the {rule.domestic_value_share * 100:.1f}% the"
                    f" rule needs, so the {shipment.claimed_origin} origin claim"
                    f" is not met and the {duty_at_risk:,.2f} preference is at"
                    f" stake"
                )
            return (
                f"only {shipment.domestic_value_share * 100:.1f}% of the value was"
                f" added in {shipment.claimed_origin} and the rule needs"
                f" {rule.domestic_value_share * 100:.1f}%, so the"
                f" {shipment.claimed_origin} origin claim is not met and the"
                f" {duty_at_risk:,.2f} preference is at stake"
            )
        if rule is not None and rule.kind is RuleKind.WHOLLY_OBTAINED:
            # The rule needs the goods to be the product of the country
            # outright. Saying the value share fell short is enough to
            # show the rule was not met, and the reader can see what
            # would have to change.
            return (
                f"the goods have to be the product of {shipment.claimed_origin}"
                f" outright, and only"
                f" {shipment.domestic_value_share * 100:.1f}% of the value was"
                f" added there, so the {shipment.claimed_origin} origin claim"
                f" is not met and the {duty_at_risk:,.2f} preference is at stake"
            )
        return (
            f"the {shipment.claimed_origin} origin claim is not met and the"
            f" {duty_at_risk:,.2f} preference is at stake"
        )

    if status is Status.AT_RISK:
        if not _came_straight_through(shipment):
            return (
                f"the goods were shipped from {shipment.shipped_from} and the"
                f" claim is for {shipment.claimed_origin}, so the goods did not"
                f" come straight through and the {duty_at_risk:,.2f} preference"
                f" is at stake"
            )
        return (
            f"the {shipment.claimed_origin} origin claim was made outside the"
            f" life of the agreement, so the {duty_at_risk:,.2f} preference is at"
            f" stake"
        )

    if status is Status.UNKNOWN:
        if not shipment.claim_made:
            # The shipment was declared at the standard rate. The
            # reader is not looking for a rule that was never needed.
            return (
                "no preferential origin claim was made on this shipment, so"
                " there is nothing at stake"
            )
        if shipment.agreement is None:
            return (
                "no agreement is named for this shipment, so there is no"
                " preference to claim"
            )
        if policy.de_minimis_value > 0 and shipment.value < policy.de_minimis_value:
            # The goods are worth less than the de minimis, so no duty
            # is collected on them at all.
            return (
                f"the {shipment.value:,.2f} of goods is below the"
                f" {policy.de_minimis_value:,.2f} de minimis, so no duty is"
                f" collected on it and there is nothing at stake"
            )
        return (
            f"there is no rule for {shipment.tariff_code} under the agreement, so"
            f" there is no preference to claim"
        )

    return ""


def _action_for(
    status: Status,
    shipment: Shipment,
    rule: Rule | None,
    duty_at_risk: float,
) -> str:
    """What to do about it."""
    if status is Status.QUALIFIED:
        return "nothing to do"

    if status is Status.UNKNOWN:
        return "nothing to do"

    if status is Status.EVIDENCE_MISSING:
        return (
            "put the evidence for this origin claim on file -- the supplier's"
            " declaration, the origin statement and the supporting records --"
            " because the authority has to be able to see the claim is right"
        )

    if status is Status.NOT_MET:
        return (
            f"set aside {duty_at_risk:,.2f} for the duty at the standard rate,"
            f" because this shipment does not qualify for the preference"
        )

    if status is Status.AT_RISK:
        return (
            f"set aside {duty_at_risk:,.2f} for the duty at the standard rate,"
            f" and check whether this shipment can be declared under another"
            f" arrangement"
        )

    return "nothing to do"


@dataclass(frozen=True)
class Book:
    """Every shipment, worked out."""

    #: The exposures.
    exposures: tuple[Exposure, ...] = ()

    #: The policy they were worked out under.
    policy: Policy = field(default_factory=Policy)

    @property
    def problems(self) -> tuple[Exposure, ...]:
        """The exposures that are worth telling someone about."""
        return tuple(
            e for e in self.exposures if e.severity not in (Severity.NONE, Severity.LOW)
        )

    @property
    def worst_severity(self) -> Severity:
        """The worst severity in the book."""
        if not self.exposures:
            return Severity.NONE
        return min(self.exposures, key=lambda e: SEVERITY_ORDER[e.severity]).severity

    @property
    def total_at_risk(self) -> float:
        """What is at stake across the book."""
        return sum(e.duty_at_risk for e in self.exposures)


def assess(
    shipments: tuple[Shipment, ...],
    policy: Policy | None = None,
) -> Book:
    """Work out what every shipment is exposed to."""
    policy = policy or Policy()

    exposures = [_exposure_for(shipment, policy) for shipment in shipments]

    exposures.sort(
        key=lambda e: (
            SEVERITY_ORDER[e.severity],
            -e.duty_at_risk,
            e.shipment.shipment_id,
        )
    )

    return Book(exposures=tuple(exposures), policy=policy)
