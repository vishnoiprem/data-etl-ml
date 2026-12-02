"""The judgement: what each shipment is worth getting back.

The engine answers one question per shipment: *is there money here that
the business can get back?* Answering it needs three separate decisions,
kept separate because each has its own failure mode.

**1. Does the goods qualify?** A preference that was never available
cannot be reclaimed. The qualification is a fact about the goods, carried
on the shipment.

**2. Was the preference claimed?** If the preference was claimed and
allowed, the money is already saved — nothing to recover. If it was
claimed and refused, the claim can be appealed. If it was not claimed at
all, the business paid the standard rate and may be owed the difference.

**3. Was the claim made too late?** A qualification established after
the shipment was declared does not travel backwards. Recovering a
preference for a shipment that was declared before the business knew it
had one is a different claim, and a weaker one.

The output carries the three duty figures separately, because they are
three different numbers and a reader who merges them cannot check the
work against a customs bill:

- ``duty_paid`` -- what happened;
- ``duty_at_preferential`` -- what should have been paid if the
  preference had been claimed and qualified; and
- ``duty_at_standard`` -- what should have been paid if it had not been
  claimed and did not qualify.

The difference between two of them is the money. Which two depends on
what was actually claimed, which is why the difference is computed in
``_overpaid_for`` rather than once, up front.
"""

from __future__ import annotations

from datetime import date

from pcr.model import (
    SEVERITY_ORDER,
    Agreement,
    ClaimKind,
    Policy,
    Qualification,
    Recovery,
    Severity,
    Shipment,
    Status,
)


def _duty_at(rate: float, value: float) -> float:
    """The duty on a value at a rate."""
    return max(0.0, value) * rate


def _agreement_in_force(agreement: Agreement, declared_on: date | None) -> bool:
    """Whether the agreement's preference was available on the day.

    A preference that expired before the shipment was declared cannot be
    claimed on it, and one that had not yet begun cannot either. When the
    declaration date is not known, the preference is treated as
    available: the shipment is real, the agreement is in force now, and
    the reader is better served by a number to check than by silence.
    """
    if declared_on is None:
        return True
    if agreement.effective_from is not None and declared_on < agreement.effective_from:
        return False
    if agreement.expires_on is not None and declared_on > agreement.expires_on:
        return False
    return True


def _qualification_applies(qualification: Qualification, declared_on: date | None) -> bool:
    """Whether the qualification was established in time to be used.

    A qualification established after the shipment was declared does not
    help with that shipment. This is the difference between "this is what
    the goods are" and "this is what the business knew at the time".
    """
    if qualification.established_on is None or declared_on is None:
        return True
    return qualification.established_on <= declared_on


def _status_for(shipment: Shipment, policy: Policy) -> Status:
    """Where the shipment stands.

    The order matters. A shipment that does not qualify is
    ``QUALIFIES_NOT`` whatever else is true of it, because there is
    nothing to recover and telling the business otherwise would send it
    to prove a claim that cannot succeed.
    """
    qualification = shipment.qualification

    if shipment.agreement is None:
        # There is no preference in force, so there is nothing to
        # claim. Not an error: some goods simply have no preference.
        return Status.QUALIFIES_NOT

    if not shipment.agreement.preferential_rate < shipment.agreement.standard_rate:
        # The preference is worth nothing. A recovery of zero is not a
        # recovery, and calling it one would put a zero on the page
        # next to an instruction to go and claim it.
        return Status.QUALIFIES_NOT

    if not _agreement_in_force(shipment.agreement, shipment.declared_on):
        return Status.QUALIFIES_NOT

    if not qualification.qualifies:
        return Status.QUALIFIES_NOT

    if not _qualification_applies(qualification, shipment.declared_on):
        # It qualifies now, but not on the day. The claim was available
        # and was not taken in time.
        return Status.QUALIFIES_NOT

    if shipment.claim_kind is ClaimKind.CLAIMED_ALLOWED:
        # The money was already saved. Nothing to recover.
        return Status.RECOVERED

    if shipment.claim_kind is ClaimKind.CLAIMED_REFUSED:
        # The claim was made and refused. It can be appealed.
        if shipment.claim_submitted:
            return Status.APPEALABLE_APPEALED
        return Status.APPEALABLE

    # The preference was not claimed. The goods qualify. The money that
    # was overpaid can be recovered.
    if shipment.claim_submitted:
        # A recovery has already been asked for. It is not money in the
        # bank and it is not money available; it is money being chased.
        return Status.RECOVERABLE_CLAIMED

    return Status.RECOVERABLE


#: The statuses that describe money the business can go and get.
RECOVERABLE_STATUSES = (
    Status.RECOVERABLE,
    Status.RECOVERABLE_CLAIMED,
    Status.APPEALABLE,
    Status.APPEALABLE_APPEALED,
)

#: The statuses that describe money already asked for. It is in flight,
#: so it is not money still to be won.
IN_FLIGHT_STATUSES = (
    Status.RECOVERABLE_CLAIMED,
    Status.APPEALABLE_APPEALED,
)


def _overpaid_for(shipment: Shipment, status: Status) -> tuple[float, float, float]:
    """The duty that was paid that should not have been, the duty paid
    above the standard rate, and the duty never paid.

    This is the gross difference, before the cost of getting it back.

    The figure is bounded twice, and both bounds matter:

    - by what was **actually paid**: a business that under-declared and
      paid 2,000 against a standard rate of 8,000 has not overpaid
      8,000. It has paid 2,000, and the other 6,000 was never
      collected. There is nothing to get back on the part that was
      never paid.
    - by what the **preference is worth**: the preference can at most
      turn the standard rate into the preferential rate. A business
      that paid 16,000 against a standard rate of 8,000 has 8,000 of
      preference in it and 8,000 of over-declaration, and only the
      first is recoverable.

    The two debts are returned separately rather than being swallowed.
    They are money the business owes, and a report that hides a
    liability inside a recovery figure cannot be checked.
    """
    agreement = shipment.agreement
    if agreement is None:
        return 0.0, 0.0, 0.0

    duty_at_standard = _duty_at(agreement.standard_rate, shipment.value)
    duty_at_preferential = _duty_at(agreement.preferential_rate, shipment.value)

    # What was over-declared and what was under-declared. These are
    # debts whichever way the preference question goes, so they are
    # computed before the status is considered.
    over_declared = max(0.0, shipment.duty_paid - duty_at_standard)
    under_declared = max(0.0, duty_at_standard - shipment.duty_paid)

    if status not in RECOVERABLE_STATUSES:
        return 0.0, over_declared, under_declared

    # What was actually paid, up to the standard rate, less what was
    # owed at the preferential rate.
    #
    # There are two bounds, in opposite directions, and they are kept
    # apart so that each can be checked on its own:
    #
    # - the **upper** bound: a shipment that paid more than the
    #   standard rate does not show a bigger recovery. The preference
    #   can at most turn the standard rate into the preferential one.
    # - the **lower** bound: a shipment that paid less than the
    #   standard rate has not overpaid the difference. The part that
    #   was never collected is a debt, not a recovery.
    overpaid = _recovery_from(shipment, duty_at_standard, duty_at_preferential)
    return overpaid, over_declared, under_declared


def _recovery_from(
    shipment: Shipment,
    duty_at_standard: float,
    duty_at_preferential: float,
) -> float:
    """The duty paid above the preferential rate, bounded both ways.

    The two bounds are separate steps so that each can be checked on
    its own: the upper bound stops a big over-declaration being
    reported as a recovery, and the lower bound stops an unpaid
    difference being reported as one.
    """
    paid_up_to_standard = min(shipment.duty_paid, duty_at_standard)
    return max(0.0, paid_up_to_standard - duty_at_preferential)


def _net_recovery_for(shipment: Shipment, overpaid: float, policy: Policy) -> float:
    """What the business can actually bank.

    Two things come between the gross overpayment and the money: the
    cost of the work of claiming it, and the share of claims that
    succeed. A recovery that costs more than it returns is not a
    recovery, and neither is one that is unlikely to be allowed.
    """
    if overpaid <= 0.0:
        return 0.0
    net = (overpaid - policy.recovery_cost) * policy.recovery_rate
    return max(0.0, net)


def _severity_for(status: Status, net_recovery: float, policy: Policy) -> Severity:
    """How much it matters.

    Severity is about the money that can actually be recovered, not
    about the gross figure. A recovery of eight thousand that costs
    seven thousand to chase is worth less than a recovery of one
    thousand that costs nothing, and the page should say so.

    The bands are the policy's own. They are not built out of the
    minimum recovery value by multiplication, because that would mean
    that raising the threshold for the small cases also raised the bar
    for the worst ones.
    """
    if status not in RECOVERABLE_STATUSES:
        return Severity.NONE
    if net_recovery <= 0.0:
        # Nothing comes back. There is nothing to chase, so there is
        # nothing to be urgent about.
        return Severity.NONE
    if net_recovery >= policy.critical_recovery_value > 0.0:
        return Severity.CRITICAL
    if net_recovery >= policy.high_recovery_value > 0.0:
        return Severity.HIGH
    if net_recovery >= policy.medium_recovery_value > 0.0:
        return Severity.MEDIUM
    return Severity.LOW


def _worth_acting(status: Status, net_recovery: float, policy: Policy) -> bool:
    """Whether this recovery is worth the work of chasing.

    The policy's threshold decides this, and only this. It never
    decides whether money is owed -- a shipment can owe money that is
    too small to be worth claiming, and the two facts are separate.
    """
    if status not in RECOVERABLE_STATUSES:
        return False
    if net_recovery <= 0.0:
        return False
    return net_recovery >= policy.minimum_recovery_value


def _reason_for(shipment: Shipment, status: Status, net_recovery: float) -> str:
    """Why it is what it is, in a sentence.

    The reader needs to know which, and on what grounds, because a
    recovery is argued on the grounds.

    The reason describes **this** shipment's bill, not the typical one.
    A shipment that paid more than the standard rate did not pay it "in
    full", and a shipment that paid half of it did not either. Saying
    otherwise puts a sentence on the page that contradicts the figures
    above it.
    """
    agreement = shipment.agreement
    if agreement is None:
        return "There is no trade agreement on this shipment, so there is no preference to claim."
    if status is Status.RECOVERED:
        return (
            f"The preference was claimed under {agreement.agreement_id} and allowed. "
            "The duty was paid at the preferential rate and there is nothing to get back."
        )
    if status is Status.APPEALABLE:
        return (
            f"The preference was claimed under {agreement.agreement_id} and refused. "
            "The duty was paid at the standard rate and the refusal can be appealed."
        )
    if status is Status.APPEALABLE_APPEALED:
        return (
            f"The preference was claimed under {agreement.agreement_id} and refused. "
            "The refusal has been appealed and the claim is in flight."
        )
    if status is Status.QUALIFIES_NOT:
        if not shipment.qualification.qualifies:
            reason = shipment.qualification.reason or "the goods do not qualify"
            return (
                f"The goods do not qualify for the preference under "
                f"{agreement.agreement_id}: {reason}. The duty paid was the duty owed, "
                "so there is nothing to get back."
            )
        if not _agreement_in_force(agreement, shipment.declared_on):
            return (
                f"The preference under {agreement.agreement_id} was not in force on the day "
                "the shipment was declared, so it could not be claimed on this shipment."
            )
        if not _qualification_applies(shipment.qualification, shipment.declared_on):
            return (
                "The goods qualify, but the qualification was established after the "
                "shipment was declared, so it does not travel back to this shipment."
            )
        return (
            f"The preference under {agreement.agreement_id} is worth nothing beyond the "
            "standard rate, so there is no difference to recover."
        )
    if status is Status.RECOVERABLE_CLAIMED:
        return (
            f"The goods qualify for the preference under {agreement.agreement_id} but it was "
            "not claimed on the declaration. A recovery has been asked for and is in flight."
        )
    return (
        f"The goods qualify for the preference under {agreement.agreement_id} but it was not "
        f"claimed on the declaration. {_what_was_paid(shipment)}"
    )


def _what_was_paid(shipment: Shipment) -> str:
    """How the duty on the bill compares with the standard rate.

    The three cases are genuinely different and the reader has to be
    told which one applies, because the money depends on it.
    """
    agreement = shipment.agreement
    if agreement is None:
        return "There is nothing to claim."
    duty_at_standard = _duty_at(agreement.standard_rate, shipment.value)
    if shipment.duty_paid > duty_at_standard:
        return (
            f"The duty paid was {shipment.duty_paid:,.2f}, which is above the "
            f"{duty_at_standard:,.2f} the standard rate calls for."
        )
    if shipment.duty_paid < duty_at_standard:
        return (
            f"The duty paid was {shipment.duty_paid:,.2f}, which is below the "
            f"{duty_at_standard:,.2f} the standard rate calls for."
        )
    return "The standard rate was paid in full."


def _action_for(
    shipment: Shipment,
    status: Status,
    overpaid: float,
    over_declared: float,
    under_declared: float,
    net_recovery: float,
    worth_acting: bool,
) -> str:
    """What to do about it."""
    agreement = shipment.agreement
    name = agreement.agreement_id if agreement is not None else "the agreement"
    if status is Status.RECOVERED:
        return "Nothing to do. Keep the evidence on file in case the rate is checked."
    if status is Status.APPEALABLE:
        return (
            f"Appeal the refusal of the {name} claim, and gather the origin evidence "
            "the appeal will ask for."
        )
    if status is Status.APPEALABLE_APPEALED:
        return (
            f"Chase the appeal already made on the {name} claim. Set aside "
            f"{net_recovery:,.2f} if it is allowed."
        )
    if status is Status.QUALIFIES_NOT:
        return "Nothing to do. The duty paid was the duty owed."
    if status is Status.RECOVERABLE_CLAIMED:
        return (
            f"Chase the recovery already asked for. Set aside {net_recovery:,.2f} if it "
            "is allowed."
        )

    parts: list[str] = []
    if over_declared > 0.0:
        parts.append(
            f"Settle the {over_declared:,.2f} of duty paid above the standard "
            "rate -- that is owed, not recoverable."
        )
    if under_declared > 0.0:
        parts.append(
            f"Settle the {under_declared:,.2f} of duty that was never paid "
            "-- that is owed, and a recovery does not cancel it."
        )
    if not worth_acting:
        parts.append(
            f"The gross amount overpaid is {overpaid:,.2f}, but that is below the "
            "threshold for the work of claiming it, so it is not worth chasing."
        )
        return " ".join(parts)
    parts.append(
        f"Claim the {name} preference and set aside {net_recovery:,.2f} if it is allowed. "
        f"The gross amount overpaid is {overpaid:,.2f}."
    )
    return " ".join(parts)


def _recovery_for(shipment: Shipment, policy: Policy) -> Recovery:
    """Work out where one shipment stands."""
    status = _status_for(shipment, policy)
    agreement = shipment.agreement

    if agreement is None:
        preferential_rate = 0.0
        standard_rate = policy.default_standard_rate
        duty_at_preferential = 0.0
        duty_at_standard = _duty_at(standard_rate, shipment.value)
    else:
        preferential_rate = agreement.preferential_rate
        standard_rate = agreement.standard_rate
        duty_at_preferential = _duty_at(preferential_rate, shipment.value)
        duty_at_standard = _duty_at(standard_rate, shipment.value)

    overpaid, over_declared, under_declared = _overpaid_for(shipment, status)
    net_recovery = _net_recovery_for(shipment, overpaid, policy)
    severity = _severity_for(status, net_recovery, policy)
    worth_acting = _worth_acting(status, net_recovery, policy)

    return Recovery(
        shipment=shipment,
        status=status,
        severity=severity,
        duty_paid=shipment.duty_paid,
        preferential_rate=preferential_rate,
        standard_rate=standard_rate,
        duty_at_preferential=duty_at_preferential,
        duty_at_standard=duty_at_standard,
        overpaid=overpaid,
        over_declared=over_declared,
        under_declared=under_declared,
        worth_acting=worth_acting,
        submitted=shipment.claim_submitted,
        net_recovery=net_recovery,
        reason_text=_reason_for(shipment, status, net_recovery),
        action_text=_action_for(
            shipment,
            status,
            overpaid,
            over_declared,
            under_declared,
            net_recovery,
            worth_acting,
        ),
    )


def assess(shipments: tuple[Shipment, ...], policy: Policy) -> tuple[Recovery, ...]:
    """Work out where every shipment stands.

    The order of the returned recoveries is the order of the shipments,
    so a reader can match a row on the page to a row in the file.
    """
    return tuple(_recovery_for(shipment, policy) for shipment in shipments)


def total_recoverable(recoveries: tuple[Recovery, ...]) -> float:
    """The money the business can bank across the book.

    Only money that is still to be won. A recovery already asked for is
    in flight, and counting it here would tell the business to expect
    it twice.
    """
    return sum(
        recovery.net_recovery
        for recovery in recoveries
        if recovery.worth_acting and recovery.status not in IN_FLIGHT_STATUSES
    )


def total_in_flight(recoveries: tuple[Recovery, ...]) -> float:
    """The money that has been asked for and is being chased."""
    return sum(
        recovery.net_recovery for recovery in recoveries
        if recovery.status in IN_FLIGHT_STATUSES
    )


def total_over_declared(recoveries: tuple[Recovery, ...]) -> float:
    """The duty paid above the standard rate across the book.

    This is money the business owes. It is reported so that a liability
    is never hidden behind a recovery figure.
    """
    return sum(recovery.over_declared for recovery in recoveries)


def total_under_declared(recoveries: tuple[Recovery, ...]) -> float:
    """The duty that was never paid across the book.

    The mirror image of the over-declaration, and the same kind of
    money: a debt the business owes to customs.
    """
    return sum(recovery.under_declared for recovery in recoveries)


def worst_severity(recoveries: tuple[Recovery, ...]) -> Severity:
    """The worst severity in the book."""
    if not recoveries:
        return Severity.NONE
    return min(
        (recovery.severity for recovery in recoveries),
        key=lambda severity: SEVERITY_ORDER[severity],
    )
