"""What the reader sees.

The report is prose first and figures second. A reader who is told
"3 discrepancies" and nothing else cannot act; a reader who is told
"the bill says the goods sailed on the 14th, the invoice says the
12th, and the bank will not pay until the carrier amends the bill"
can.

So every line says what is wrong, what it costs, and who has to fix
it, and the figures follow.
"""

from __future__ import annotations

from bld.engine import (
    blocking_payment,
    differences_that_are_not_discrepancies,
    holding_discrepancies,
    real_discrepancies,
    total_at_stake,
    total_to_amend,
    worst_severity,
)
from bld.model import (
    DiscrepancyAssessment,
    DocumentKind,
    Effect,
    FieldKind,
    Policy,
    Resolution,
    Rules,
    Severity,
    Shipment,
)


def _money(amount: float) -> str:
    """A sum of money, in the way the reader expects to see it."""
    return f"{amount:,.2f}"


def _count(count: int, singular: str, plural: str) -> str:
    """A number with the word that goes with it.

    "1 discrepancy" and "4 discrepancies". Getting this wrong makes
    the report look like a machine wrote it, and a reader who distrusts
    the prose distrusts the figures.
    """
    return f"{count} {singular if count == 1 else plural}"


def _of_them(count: int) -> str:
    """How many of the discrepancies a sentence is about."""
    return f"{count} of them"


def _document(kind: DocumentKind) -> str:
    """The name of a document, as the reader knows it."""
    if kind is DocumentKind.BILL_OF_LADING:
        return "the bill of lading"
    if kind is DocumentKind.HOUSE_BILL:
        return "the house bill"
    if kind is DocumentKind.COMMERCIAL_INVOICE:
        return "the commercial invoice"
    return "the packing list"


def _field(field: FieldKind) -> str:
    """The name of a fact, as the reader knows it."""
    if field is FieldKind.DESCRIPTION:
        return "the description of the goods"
    if field is FieldKind.QUANTITY:
        return "the quantity"
    if field is FieldKind.PACKAGES:
        return "the number of packages"
    if field is FieldKind.WEIGHT:
        return "the weight"
    if field is FieldKind.DATE_OF_SHIPMENT:
        return "the date of shipment"
    if field is FieldKind.PARTIES:
        return "the parties"
    if field is FieldKind.INCOTERM:
        return "the terms of sale"
    if field is FieldKind.PORT_OF_LOADING:
        return "the port of loading"
    if field is FieldKind.PORT_OF_DISCHARGE:
        return "the port of discharge"
    return "the freight terms"


def _effect_text(effect: Effect) -> str:
    """What a difference does to the cargo, in plain words."""
    if effect is Effect.HOLD:
        return "The cargo is held until the paper is fixed."
    if effect is Effect.HOLD_PAYMENT:
        return "The bank will not pay until the paper is fixed."
    if effect is Effect.CORRECT:
        return "The paper has to be corrected, but nothing stops."
    return "The difference is inside a tolerance, so it is not a discrepancy."


def _instruction(assessment: DiscrepancyAssessment) -> str:
    """What the reader should do about one difference."""
    resolution = assessment.resolution
    if resolution is Resolution.NOTHING_TO_DO:
        return "Nothing to do. The difference is acceptable under the rules."
    if resolution is Resolution.DISCLOSE_TO_THE_BANK:
        return (
            "Tell the bank. The bank is holding the payment and will not "
            "release it while this stands, and the carrier has to amend "
            "its own bill first."
        )
    if resolution is Resolution.ASK_THE_CARRIER_TO_AMEND:
        return (
            "Ask the carrier to amend the bill. The bill of lading is the "
            "carrier's own document, so the carrier can correct it."
        )
    if resolution is Resolution.ASK_THE_SHIPPER_TO_AMEND:
        return (
            "Ask the shipper to amend the invoice. The commercial invoice "
            "is the shipper's own document, and the bill follows it."
        )
    return "Accept it and proceed."


def _severity_text(severity: Severity) -> str:
    """A band, in plain words."""
    if severity is Severity.CRITICAL:
        return "critical"
    if severity is Severity.HIGH:
        return "high"
    if severity is Severity.MEDIUM:
        return "medium"
    if severity is Severity.LOW:
        return "low"
    return "none"


def _assessed_line(assessment: DiscrepancyAssessment) -> str:
    """One difference, on one line, with the two values."""
    return (
        f"    {_field(assessment.discrepancy.field)}  "
        f"{assessment.discrepancy.bill_value}  vs  "
        f"{assessment.discrepancy.other_value}"
    )


def _prose(assessment: DiscrepancyAssessment) -> str:
    """One difference, in a sentence the reader can act on."""
    against = _document(assessment.discrepancy.against)
    compared = _document(assessment.discrepancy.compared_with)
    return (
        f"    {against.capitalize()} says "
        f"{assessment.discrepancy.bill_value!r}, and {compared} says "
        f"{assessment.discrepancy.other_value!r}. "
        f"{_effect_text(assessment.effect)}"
    )


def render_report(
    assessments: tuple[DiscrepancyAssessment, ...],
    policy: Policy,
    shipment: Shipment | None = None,
    rules: Rules | None = None,
) -> str:
    """The report."""
    if rules is None:
        rules = policy.rules

    real = real_discrepancies(assessments)
    tolerable = differences_that_are_not_discrepancies(assessments)
    holding = holding_discrepancies(assessments)
    blocking = blocking_payment(assessments)
    to_amend = tuple(a for a in real if a.effect is Effect.CORRECT)
    at_stake = total_at_stake(assessments)
    amendment_cost = total_to_amend(assessments)
    severity = worst_severity(assessments)

    lines: list[str] = []

    lines.append("THE BILL OF LADING DISCREPANCIES")
    lines.append("=" * 72)
    lines.append("")

    if shipment is not None:
        lines.append(f"Shipment {shipment.reference}")
        if policy.shipment_has_sailed:
            lines.append("The goods have sailed. The days to cure are counted")
            lines.append("from the arrival, not from today.")
        lines.append("")

    # ---------------------------------------------------------------
    # The summary.
    # ---------------------------------------------------------------
    lines.append("WHAT THE DOCUMENTS SAY")
    lines.append("-" * 72)
    if real:
        lines.append(
            f"{_count(len(real), 'discrepancy', 'discrepancies')} found. "
            f"The worst of them is {_severity_text(severity)}."
        )
    else:
        lines.append("No discrepancies. The documents agree.")
    lines.append("")

    if holding:
        lines.append(
            f"{_of_them(len(holding))} "
            f"{'holds' if len(holding) == 1 else 'hold'} the cargo, worth "
            f"{_money(at_stake)}."
        )
    if blocking:
        lines.append(
            f"{_of_them(len(blocking))} "
            f"{'stops' if len(blocking) == 1 else 'stop'} the bank paying."
        )
    if to_amend:
        lines.append(
            f"{_of_them(len(to_amend))} only "
            f"{'has' if len(to_amend) == 1 else 'have'} to be corrected, at a "
            f"cost of {_money(amendment_cost)}."
        )
    if real:
        lines.append("")
        # The days quoted here are the days the discrepancies actually
        # have, not the days the rules allow for a shipment that has not
        # sailed. A shipment that is at sea has a different clock, and
        # the summary has to say so.
        cure = max(a.days_to_cure for a in real)
        lines.append(
            f"The bank has {_days(rules.examination_days)} to examine the "
            f"documents, and the discrepancies have to be put right within "
            f"{_days(cure)}."
        )
    lines.append("")

    # ---------------------------------------------------------------
    # What holds the cargo.
    # ---------------------------------------------------------------
    if holding:
        lines.append("WHAT HOLDS THE CARGO")
        lines.append("-" * 72)
        for assessment in holding:
            lines.append(_assessed_line(assessment))
            lines.append(_prose(assessment))
            lines.append(f"    {_instruction(assessment)}")
            lines.append("")
        lines.append(
            "The value of the goods is counted once. Several discrepancies "
            "holding the same cargo do not hold twice as much money."
        )
        lines.append("")

    # ---------------------------------------------------------------
    # What stops the payment.
    # ---------------------------------------------------------------
    if blocking:
        lines.append("WHAT STOPS THE BANK PAYING")
        lines.append("-" * 72)
        for assessment in blocking:
            lines.append(_assessed_line(assessment))
            lines.append(_prose(assessment))
            lines.append(f"    {_instruction(assessment)}")
            lines.append("")
        lines.append(
            "A discrepancy that stops the payment is not a discrepancy to be "
            "quietly fixed. It has to be told to the bank."
        )
        lines.append("")

    # ---------------------------------------------------------------
    # What only has to be corrected.
    # ---------------------------------------------------------------
    if to_amend:
        lines.append("WHAT ONLY HAS TO BE CORRECTED")
        lines.append("-" * 72)
        for assessment in to_amend:
            lines.append(_assessed_line(assessment))
            lines.append(_prose(assessment))
            lines.append(f"    {_instruction(assessment)}")
            lines.append("")
        lines.append(
            f"Correcting all of them costs {_money(amendment_cost)}. Nothing "
            f"stops while that is done."
        )
        lines.append("")

    # ---------------------------------------------------------------
    # The differences that are not discrepancies.
    # ---------------------------------------------------------------
    if tolerable:
        lines.append("DIFFERENCES THAT ARE NOT DISCREPANCIES")
        lines.append("-" * 72)
        for assessment in tolerable:
            lines.append(_assessed_line(assessment))
            lines.append(f"    {assessment.note.capitalize()}.")
            lines.append("")
        lines.append(
            "These are shown so that the reader knows the rules were applied, "
            "not overlooked."
        )
        lines.append("")

    # ---------------------------------------------------------------
    # Every discrepancy, with its facts.
    # ---------------------------------------------------------------
    if real:
        lines.append("THE DISCREPANCIES")
        lines.append("-" * 72)
        for assessment in real:
            discrepancy = assessment.discrepancy
            lines.append(f"  {_field(discrepancy.field)}")
            # The document names are padded to the same width so that
            # the two values line up. A fact block whose columns do not
            # line up is read as a fact block that does not add up.
            against = _document(discrepancy.against)
            compared = _document(discrepancy.compared_with)
            width = max(len(against), len(compared))
            lines.append(f"    {against:<{width}}   {discrepancy.bill_value}")
            lines.append(f"    {compared:<{width}}   {discrepancy.other_value}")
            lines.append(f"    why it matters   {_effect_text(assessment.effect)}")
            lines.append(f"    what to do       {_instruction(assessment)}")
            lines.append(f"    why              {assessment.note.capitalize()}")
            lines.append(f"    severity         {_severity_text(assessment.severity)}")
            lines.append(f"    money at stake   {_money(assessment.amount_at_stake)}")
            lines.append(f"    days to cure     {assessment.days_to_cure}")
            lines.append("")
        lines.append("")

    # ---------------------------------------------------------------
    # The two glossaries.
    # ---------------------------------------------------------------
    lines.append("WHAT THE RESOLUTIONS MEAN")
    lines.append("-" * 72)
    lines.append("  Ask the carrier to amend.")
    lines.append("    The bill of lading is the carrier's own document, so the")
    lines.append("    carrier can correct it. This is the usual answer for a wrong")
    lines.append("    date, a wrong port, or freight terms that do not agree.")
    lines.append("")
    lines.append("  Ask the shipper to amend.")
    lines.append("    The invoice is the shipper's own document. A description of")
    lines.append("    the goods, a quantity, or a weight that does not agree is")
    lines.append("    fixed by the shipper correcting the invoice, and the bill")
    lines.append("    follows it.")
    lines.append("")
    lines.append("  Tell the bank.")
    lines.append("    The bank is holding the payment and will not release it")
    lines.append("    while a discrepancy stands. A discrepancy that stops the")
    lines.append("    payment has to be disclosed, not corrected quietly and")
    lines.append("    hoped for.")
    lines.append("")
    lines.append("  Accept and proceed.")
    lines.append("    The difference is real but small enough that fixing it costs")
    lines.append("    more than it saves.")
    lines.append("")
    lines.append("  Nothing to do.")
    lines.append("    The difference is inside a tolerance, or the rules say it is")
    lines.append("    acceptable. It is not a discrepancy.")
    lines.append("")

    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("-" * 72)
    lines.append("  critical")
    lines.append(f"    More than {_money(rules.critical_value)} is at stake. These have")
    lines.append("    to be worked first.")
    lines.append("")
    lines.append("  high")
    lines.append(f"    More than {_money(rules.high_value)} is at stake.")
    lines.append("")
    lines.append("  medium")
    lines.append(f"    More than {_money(rules.medium_value)} is at stake.")
    lines.append("")
    lines.append("  low")
    lines.append("    Some money is at stake. It is worth having, and it is not")
    lines.append("    worth urgent work.")
    lines.append("")
    lines.append("  none")
    lines.append("    Nothing is at stake.")
    lines.append("")

    return "\n".join(lines)


def _days(count: int) -> str:
    """A number of days, in the right number of words."""
    return f"{count} day" if count == 1 else f"{count} days"
