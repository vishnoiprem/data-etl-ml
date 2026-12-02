"""The judgement.

What the tool works out for each entry: what the invoice says, what was
declared, what duty should have been paid, what was, and what it costs to
put right.

Two things have to be got right before anything can be compared.

**The basis.** A FOB invoice and a CIF declaration differ by freight and
insurance. Comparing them without putting them on the same basis makes
every difference look like a misdeclaration. The invoice's freight and
insurance are given, so the invoice is grossed up to CIF and the entry
is compared with that.

**The declared tariff code.** The duty customs actually assessed is the
duty on the declared value at the rate of the tariff line that was
*declared*, not the rate of the line on the invoice. When the two codes
differ, that is the whole of the difference.
"""

from __future__ import annotations

from dataclasses import replace

from euv.model import (
    Charge,
    Discrepancy,
    Entry,
    EntryAssessment,
    Policy,
    Resolution,
    Severity,
    ValuationBasis,
)


def _invoice_goods_value(charges: tuple[Charge, ...]) -> float:
    """What the goods on the invoice are worth, before freight."""
    return sum(charge.invoice_value for charge in charges)


def _invoice_cif(entry: Entry) -> float:
    """The invoice put on a CIF basis.

    A CIF value is the goods plus freight plus insurance. An invoice
    that is already CIF carries its freight and insurance inside the
    line prices, so the freight and insurance are only added when the
    invoice is not already on that basis.
    """
    goods = _invoice_goods_value(entry.charges)
    if entry.invoice_basis is ValuationBasis.CIF:
        return goods
    return goods + entry.freight + entry.insurance


def _declared_cif(entry: Entry) -> float:
    """The declared value put on a CIF basis.

    Both sides of the comparison are put on CIF, because that is the
    basis customs values on. A CIF entry is left alone. A FOB or EXW
    entry has the invoice's freight and insurance added to it, because
    that is the only figure available for what those cost.

    Putting one side on a basis and not the other is how a comparison
    ends up nonsense, so both are converted the same way.
    """
    declared = sum(line.declared_value for line in entry.declared)
    if entry.basis is ValuationBasis.CIF:
        return declared
    return declared + entry.freight + entry.insurance


def _duty_on(charges: tuple[Charge, ...], policy: Policy) -> float:
    """The duty on the invoice's goods, at the invoice's tariff codes."""
    duty = 0.0
    for charge in charges:
        duty += charge.invoice_value * policy.exchange_rate * charge.duty_rate
    return duty


def _duty_at_declared_codes(entry: Entry, policy: Policy) -> float:
    """The duty on the declared value, at the codes that were declared.

    This is what customs assessed, because customs assessed the entry as
    it was declared.
    """
    duty = 0.0
    for line in entry.declared:
        duty += (
            line.declared_value
            * policy.exchange_rate
            * line.declared_duty_rate
        )
    return duty


def _tariff_mismatch(entry: Entry) -> bool:
    """Whether any line was declared under a different tariff code."""
    codes = {charge.reference: charge.tariff_code for charge in entry.charges}
    for line in entry.declared:
        invoiced = codes.get(line.reference)
        if invoiced is not None and invoiced != line.tariff_code:
            return True
    return False


def _quantity_gap(entry: Entry) -> float:
    """The quantity the entry and the invoice disagree by.

    A declared quantity that does not match the invoice is a
    misdeclaration even when the declared total happens to be right,
    because it means the entry does not describe the goods.
    """
    gap = 0.0
    quantities = {charge.reference: charge.quantity for charge in entry.charges}
    for line in entry.declared:
        invoiced = quantities.get(line.reference)
        if invoiced is None:
            continue
        gap = max(gap, abs(line.quantity - invoiced))
    return gap


def _quantity_value_gap(entry: Entry, policy: Policy) -> float:
    """What the goods the entry did not declare are worth.

    The difference in quantity, at the invoice's own unit price, plus
    the duty that would be due on them. That is what is behind the
    misdeclaration.
    """
    prices = {charge.reference: charge.unit_price for charge in entry.charges}
    rates = {charge.reference: charge.duty_rate for charge in entry.charges}
    quantities = {charge.reference: charge.quantity for charge in entry.charges}
    gap = 0.0
    for line in entry.declared:
        invoiced = quantities.get(line.reference)
        price = prices.get(line.reference)
        if invoiced is None or price is None:
            continue
        missing = abs(line.quantity - invoiced) * price * policy.exchange_rate
        rate = rates.get(line.reference, 0.0)
        gap = max(gap, missing + missing * rate)
    return gap


def _quantity_mismatch(entry: Entry, policy: Policy) -> bool:
    """Whether any line's quantity is outside the tolerance."""
    quantities = {charge.reference: charge.quantity for charge in entry.charges}
    for line in entry.declared:
        invoiced = quantities.get(line.reference)
        if invoiced is None:
            continue
        if invoiced == 0.0:
            if line.quantity != 0.0:
                return True
            continue
        gap = abs(line.quantity - invoiced) / invoiced
        if gap > policy.quantity_tolerance:
            return True
    return False


def _severity_for(risk_amount: float, policy: Policy) -> Severity:
    """The band, cut on the money that is actually at risk.

    It is cut on the risk and not on the invoice value: a large
    shipment declared correctly is not a problem, and a small shipment
    declared at a third of its value is.
    """
    if risk_amount <= 0.0:
        return Severity.NONE
    if risk_amount >= policy.critical_value:
        return Severity.CRITICAL
    if risk_amount >= policy.high_value:
        return Severity.HIGH
    if risk_amount >= policy.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def assess_entry(entry: Entry, policy: Policy) -> EntryAssessment:
    """Work out what is wrong with one entry."""
    invoice_value = _invoice_cif(entry) * policy.exchange_rate
    declared_value = _declared_cif(entry) * policy.exchange_rate
    adjusted_gap = invoice_value - declared_value

    if invoice_value > 0.0:
        value_gap_ratio = adjusted_gap / invoice_value
    else:
        value_gap_ratio = 0.0

    duty_assessed = _duty_on(entry.charges, policy)
    duty_at_declared_codes = _duty_at_declared_codes(entry, policy)
    duty_paid = duty_at_declared_codes
    duty_shortfall = max(0.0, duty_assessed - duty_paid)

    tariff_mismatch = _tariff_mismatch(entry)
    quantity_gap = _quantity_gap(entry)
    quantity_value_gap = _quantity_value_gap(entry, policy)
    quantity_mismatch = _quantity_mismatch(entry, policy)

    # An entry is late when it was not lodged by the date it was due.
    # An entry that was lodged on time is not late, however long the
    # due date is in the past.
    overdue = False
    days_overdue = 0
    if entry.due_on is not None:
        if not entry.lodged:
            if entry.due_on < policy.as_at:
                overdue = True
                days_overdue = (policy.as_at - entry.due_on).days
        elif entry.lodged_on is not None and entry.lodged_on > entry.due_on:
            overdue = True
            days_overdue = (entry.lodged_on - entry.due_on).days

    if abs(value_gap_ratio) <= policy.value_tolerance:
        discrepancy = Discrepancy.NONE
    elif adjusted_gap > 0.0:
        discrepancy = Discrepancy.UNDER_DECLARED
    else:
        discrepancy = Discrepancy.OVER_DECLARED

    if discrepancy is Discrepancy.NONE and tariff_mismatch:
        discrepancy = Discrepancy.BASIS_MISMATCH
    elif discrepancy is Discrepancy.NONE and quantity_mismatch:
        discrepancy = Discrepancy.QUANTITY_MISMATCH

    penalty = duty_shortfall * policy.penalty_rate

    if discrepancy is Discrepancy.NONE:
        if overdue:
            discrepancy = Discrepancy.LATE
            remedy_cost = policy.daily_cost * max(0, days_overdue)
            if entry.lodged:
                resolution = Resolution.LATE_LODGEMENT
            else:
                resolution = Resolution.LODGE_THE_ENTRY
        else:
            resolution = Resolution.CORRECTED
            remedy_cost = 0.0
    elif discrepancy is Discrepancy.OVER_DECLARED:
        resolution = Resolution.REASSESS
        remedy_cost = policy.amendment_cost
    elif discrepancy is Discrepancy.BASIS_MISMATCH:
        resolution = Resolution.REQUEST_AMENDMENT
        remedy_cost = policy.amendment_cost
    elif discrepancy is Discrepancy.QUANTITY_MISMATCH:
        resolution = Resolution.REQUEST_AMENDMENT
        remedy_cost = policy.amendment_cost
    elif entry.accepted:
        resolution = Resolution.REQUEST_AMENDMENT
        remedy_cost = policy.amendment_cost
    else:
        resolution = Resolution.AMEND_THE_ENTRY
        remedy_cost = policy.amendment_cost

    if (
        overdue
        and resolution is not Resolution.CORRECTED
        and resolution is not Resolution.LODGE_THE_ENTRY
    ):
        remedy_cost += policy.daily_cost * max(0, days_overdue)

    assessment = EntryAssessment(
        entry=entry,
        invoice_value=invoice_value,
        declared_value=declared_value,
        value_gap=adjusted_gap,
        value_gap_ratio=value_gap_ratio,
        duty_assessed=duty_assessed,
        duty_paid=duty_paid,
        duty_shortfall=duty_shortfall,
        penalty=penalty,
        remedy_cost=remedy_cost,
        discrepancy=discrepancy,
        resolution=resolution,
        severity=Severity.NONE,
        tariff_mismatch=tariff_mismatch,
        overdue=overdue,
        days_overdue=days_overdue,
        adjusted_gap=adjusted_gap,
        quantity_gap=quantity_gap,
        quantity_value_gap=quantity_value_gap,
        duty_at_declared_codes=duty_at_declared_codes,
    )
    return replace(
        assessment, severity=_severity_for(assessment.risk_amount, policy)
    )


def assess(entries: tuple[Entry, ...], policy: Policy) -> tuple[EntryAssessment, ...]:
    """Work out what is wrong with every entry in the book."""
    return tuple(assess_entry(entry, policy) for entry in entries)


def entries_needing_action(
    assessments: tuple[EntryAssessment, ...],
) -> list[EntryAssessment]:
    """The entries that are not right."""
    return [a for a in assessments if a.discrepancy is not Discrepancy.NONE]


def total_duty_shortfall(assessments: tuple[EntryAssessment, ...]) -> float:
    """The duty that was not paid, across the book."""
    return sum(a.duty_shortfall for a in assessments)


def total_penalty(assessments: tuple[EntryAssessment, ...]) -> float:
    """The penalties, across the book."""
    return sum(a.penalty for a in assessments)


def total_recoverable(assessments: tuple[EntryAssessment, ...]) -> float:
    """The duty that was overpaid and can be claimed back."""
    return sum(a.recoverable for a in assessments)


def total_value_over_declared(assessments: tuple[EntryAssessment, ...]) -> float:
    """The value over-declared across the book."""
    return sum(a.value_over_declared for a in assessments)


def total_remedy_cost(assessments: tuple[EntryAssessment, ...]) -> float:
    """What it costs to put the book right."""
    return sum(a.remedy_cost for a in assessments)


def worst_severity(assessments: tuple[EntryAssessment, ...]) -> Severity:
    """The worst thing in the book that the business has to do about.

    It is taken over the entries needing action. An entry that is correct
    says nothing about how urgent the book is.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    action = entries_needing_action(assessments)
    if not action:
        return Severity.NONE
    return min((a.severity for a in action), key=order.get)
