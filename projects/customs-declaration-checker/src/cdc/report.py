"""What the reader sees.

The report is where the tool meets a person. A customs declaration
is a set of numbers, and a set of numbers on its own tells nobody
anything. So the report shows each declaration against what it
should have been, and says which ones are worth a claim and which
ones are worth a worry.

Five rules run through everything here:

- every figure in the summary **reconciles**, because a reader who
  adds them up has to land on the number above them;
- a headline and the list underneath it cover the **same
  declarations**;
- a figure that is an **expectation** is never introduced as a
  fact. The money the business expects back is not the money the
  authority over-charged, and a summary that adds the two together
  is lying twice;
- every figure says **where it is counted**, so that a reader knows
  which total to add it to; and
- every finding the tool works out is **shown somewhere**. A rate
  compared against the book and then never printed is not a finding.
"""

from __future__ import annotations

from .engine import Book, book as make_book
from .model import (
    Declaration,
    DeclarationVerdict,
    Policy,
    Preference,
    ValuationBasis,
    Verdict,
)

#: What each verdict means, in the reader's terms.
VERDICT_MEANINGS: tuple[tuple[Verdict, str], ...] = (
    (
        Verdict.ACCEPT,
        "the declaration is right: the right classification, the right"
        " value, and the right duty paid",
    ),
    (
        Verdict.OVERPAID,
        "more duty was paid than the shipment owes, and the money is worth"
        " having back",
    ),
    (
        Verdict.OVERPAID_SMALL,
        "more duty was paid than the shipment owes, but the difference is"
        " too small to claim",
    ),
    (
        Verdict.UNDERPAID,
        "less duty was paid than the shipment owes, so there is a liability"
        " to settle",
    ),
    (
        Verdict.UNDERPAID_SMALL,
        "less duty was paid than the shipment owes, but the difference is"
        " too small to amend the declaration over",
    ),
    (
        Verdict.MISCLASSIFIED,
        "the goods are not in the tariff line they belong in, so nothing"
        " about the arithmetic can be trusted",
    ),
    (
        Verdict.PREFERENCE_WRONG,
        "a preferential rate was claimed that the goods do not qualify for",
    ),
    (
        Verdict.VALUE_WRONG,
        "the customs value is not the value the rules say it should be",
    ),
    (
        Verdict.REVIEW,
        "nothing is wrong that can be named, but the declaration is worth a"
        " second look",
    ),
)

#: How each way of valuing a shipment is named.
BASIS_NAMES: dict[ValuationBasis, str] = {
    ValuationBasis.TRANSACTION_VALUE: "transaction value",
    ValuationBasis.COMPUTED_VALUE: "computed value",
    ValuationBasis.FALLBACK: "fallback",
    ValuationBasis.UNKNOWN: "not stated",
}

#: How each preferential treatment is named.
PREFERENCE_NAMES: dict[Preference, str] = {
    Preference.NONE: "none",
    Preference.FTA: "a free trade agreement",
    Preference.GSP: "a generalised scheme of preferences",
    Preference.DVA: "a developing country agreement",
    Preference.UNKNOWN: "not stated",
}


def money(amount: float) -> str:
    """A money amount, the way a business writes it.

    Two decimal places, always, and a thousands separator.
    """
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A share, at a precision a person can use.

    One decimal place, because a share is not a measurement.
    """
    return f"{rate * 100:.1f}%"


def _applicable_rate(verdict: DeclarationVerdict) -> float:
    """The rate that applied to the declaration, all of it.

    The preferential rate when the goods qualify for the preference
    and the line has one, the ordinary rate otherwise -- plus the
    additional measure, which is charged on top of the rate and is
    not reduced by a preference.

    The rate has to be the whole rate. A line with a 0% preferential
    rate and a 25% additional measure is charged at 25%, and showing
    only the 0% makes the duty owed look like it came from nowhere.
    """
    line = verdict.correct_line or verdict.declaration.declared_line
    if verdict.preference_invalid:
        base = line.rate
    else:
        claimed = verdict.declaration.preference not in (Preference.NONE, Preference.UNKNOWN)
        if (
            claimed
            and verdict.declaration.origin.qualifies
            and line.preferential_rate is not None
        ):
            base = line.preferential_rate
        else:
            base = line.rate
    return base + line.additional_measure


def _declared_rate(declaration: Declaration) -> float | None:
    """The rate the declaration was actually made at.

    It is None when the declaration's own line is the line the goods
    belong under, because then the two rates are the same and there
    is nothing to say.
    """
    line = declaration.declared_line
    if declaration.preference in (Preference.NONE, Preference.UNKNOWN):
        return line.rate + line.additional_measure
    if declaration.origin.qualifies and line.preferential_rate is not None:
        return line.preferential_rate + line.additional_measure
    return line.rate + line.additional_measure


def render_declaration(verdict: DeclarationVerdict) -> list[str]:
    """One declaration, as the reader sees it."""
    declaration = verdict.declaration
    lines: list[str] = []

    lines.append(f"  {declaration.reference}  {declaration.description}")
    lines.append(f"    {'declared under':<22} {declaration.declared_line.code}")
    lines.append(f"    {'the line covers':<22} {declaration.declared_line.description}")
    lines.append(f"    {'from':<22} {declaration.origin.country}")
    lines.append(
        f"    {'preference claimed':<22}"
        f" {PREFERENCE_NAMES[declaration.preference]}"
    )
    lines.append(
        f"    {'valued on':<22} {BASIS_NAMES[declaration.valuation.basis]}"
    )
    lines.append(
        f"    {'customs value':<22}"
        f" {money(declaration.valuation.customs_value):>14}"
    )

    if verdict.correct_value is not None and (
        verdict.correct_value != declaration.valuation.customs_value
    ):
        lines.append(
            f"    {'the rules say':<22} {money(verdict.correct_value):>14}"
        )

    lines.append(f"    {'duty rate':<22} {_rate(_applicable_rate(verdict)):>14}")
    declared_rate = _declared_rate(declaration)
    if declared_rate is not None and declared_rate != _applicable_rate(verdict):
        # The declaration was made under a line that carries a
        # different rate. Showing only the correct rate makes the
        # duty paid look like it came from nowhere.
        lines.append(
            f"    {'declared at':<22} {_rate(declared_rate):>14}"
            f" on {declaration.declared_line.code}"
        )
    lines.append(f"    {'duty owed':<22} {money(verdict.duty_owed):>14}")
    lines.append(f"    {'duty paid':<22} {money(declaration.duty_paid):>14}")

    if verdict.difference > 0:
        lines.append(
            f"    {'paid over':<22} {money(verdict.difference):>14}"
        )
    elif verdict.difference < 0:
        lines.append(
            f"    {'paid short by':<22} {money(abs(verdict.difference)):>14}"
        )

    lines.append(f"    VERDICT      {verdict.verdict.value}")
    lines.append(f"    WHY  {verdict.reason_text}")

    lines.extend(_measure_lines(verdict))
    return lines


def _measure_lines(verdict: DeclarationVerdict) -> list[str]:
    """What the tariff line carries on top of the ordinary rate.

    An additional measure is charged on top of the rate and is not
    reduced by a preference, so it has to be said.
    """
    line = verdict.correct_line
    if line is None or line.additional_measure <= 0:
        return []
    return [
        f"    the line carries an additional measure of"
        f" {_rate(line.additional_measure)} on top of the rate, which a"
        f" preference does not reduce"
    ]


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE DECLARATIONS")
    lines.append(f"  {len(book.verdicts)} declarations")
    lines.append(f"  {money(book.total_billed)} of duty was paid")
    lines.append(f"  {money(book.total_owed)} should have been paid")
    lines.append("")

    lines.extend(_difference_lines(book))
    lines.append("")
    lines.extend(_misclassified_lines(book))
    lines.extend(_preference_lines(book))
    lines.append("")

    lines.append("WORTH CLAIMING")
    worth = book.worth_claiming
    if not worth:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_recoverable)} would be claimed by:")
        for verdict in worth:
            lines.append(
                f"  {verdict.declaration.reference}"
                f" - {verdict.declaration.origin.country}"
                f" -> {money(verdict.recoverable)}"
            )
    lines.append("")

    lines.append("WORTH AMENDING")
    amend = book.worth_amending
    if not amend:
        lines.append("  none")
    else:
        lines.append(f"  {money(book.total_exposure)} of duty is at stake on them:")
        for verdict in amend:
            if verdict.exposure > 0:
                amount = f"{money(verdict.exposure)} at stake"
            elif verdict.restricted:
                amount = "no duty at stake, but it cannot be imported without a licence"
            else:
                amount = "no duty at stake, but the declaration is still wrong"
            lines.append(
                f"  {verdict.declaration.reference}"
                f" - {verdict.declaration.origin.country}"
                f" -> {amount}"
                f" ({verdict.verdict.value})"
            )
    lines.append("")

    lines.append("WHAT THE VERDICTS MEAN")
    for verdict, meaning in VERDICT_MEANINGS:
        lines.append(f"  {verdict.value:<18} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _difference_lines(book: Book) -> list[str]:
    """The money that was paid against the money that was owed.

    The figures have to reconcile, because a reader who adds them up
    must land on the number above them. The gross is the whole
    difference; the two shares split it by whether the business will
    act on it; and the expected-back figure is a share of the first,
    not an addition to it.
    """
    lines: list[str] = []
    over = book.total_overpaid
    under = book.total_underpaid

    if over <= 0 and under <= 0:
        lines.append("  every declaration paid exactly what it owed")
        return lines

    if over > 0:
        lines.append(f"  {money(over)} more duty was paid than was owed")
    if under > 0:
        lines.append(
            f"  {money(under)} less duty was paid than was owed on the"
            f" declarations that were simply underpaid"
        )

    if book.total_claimed > 0:
        names = ", ".join(book.claimed_references)
        lines.append(
            f"  {money(book.total_claimed)} of the over-payment is on"
            f" declarations worth claiming -- {names}"
        )
    lines.append(
        f"  {money(book.total_recoverable)} of the"
        f" {money(book.total_claimed)} is expected back, at a"
        f" {_rate(book.policy.recovery_rate)} recovery rate"
    )

    # The over-payment has to be fully accounted for. A reader who
    # adds the parts has to land on the whole.
    if over > 0:
        elsewhere = book.overpaid_elsewhere
        if elsewhere > 0:
            lines.append(
                f"  the other {money(elsewhere)} of the over-payment is on"
                f" declarations that are being amended rather than claimed on"
            )
    return lines


def _misclassified_lines(book: Book) -> list[str]:
    """The declarations whose classification is wrong."""
    lines: list[str] = []
    if book.total_misclassified <= 0:
        return lines
    lines.append(
        f"  {money(book.total_misclassified)} of duty was paid on goods that"
        f" were classified under the wrong line, so none of it can be relied on"
    )
    return lines


def _preference_lines(book: Book) -> list[str]:
    """The declarations that claimed a preference they do not have."""
    lines: list[str] = []
    if book.total_preference_at_risk <= 0:
        return lines
    lines.append(
        f"  and {money(book.total_preference_at_risk)} is at risk on"
        f" declarations that claimed a preference the goods do not qualify"
        f" for -- that money is at risk, not recoverable"
    )
    return lines


def render_declarations(book: Book) -> str:
    """Every declaration in full."""
    parts = []
    for verdict in book.verdicts:
        lines = [f"THE DECLARATION  {verdict.declaration.reference}"]
        lines.extend(render_declaration(verdict))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every declaration."""
    return "\n\n".join([render_book(book), render_declarations(book)])


def run(declarations: tuple[Declaration, ...], policy: Policy) -> Book:
    """Analyse a set of declarations and return the book."""
    return make_book(declarations, policy)
