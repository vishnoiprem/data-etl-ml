"""What the reader sees.

The report answers four questions for each period of spending with a
supplier:

1. **What the business earned** -- the tier it reached and the rebate
   on the spend that qualified.
2. **Whether it can still be claimed** -- and if it cannot, why not.
3. **What the business is owed** -- after the share the business
   believes it will actually collect.
4. **Whether it is worth spending more to reach the next tier.**
"""

from __future__ import annotations

from .model import (
    Book,
    PeriodVerdict,
    Policy,
    Tier,
    Verdict,
)

LINE = "=" * 74


def money(amount: float) -> str:
    """A sum of money, with thousands separators."""
    return f"{amount:,.2f}"


def render_period(verdict: PeriodVerdict) -> list[str]:
    """One period of spending with a supplier, rendered."""
    period = verdict.period
    agreement = verdict.agreement
    policy = verdict.policy

    lines = [
        LINE,
        f"{agreement.supplier} - {period.label}",
        f"  VERDICT      {verdict.verdict.value.upper()}",
        f"  WHY          {verdict.reason_text}",
        "",
        f"  THE SPEND",
        f"    {money(period.spend)} with {agreement.supplier}",
        f"    {money(verdict.qualifying_spend)} of it qualifies"
        f" ({agreement.qualifying_share * 100:g}%)",
    ]

    lines.append("")
    lines.append("  THE TIER")
    if verdict.reached_band is not None:
        name = verdict.reached_band.name or "a tier"
        lines.append(
            f"    reached                     {name}"
            f" at {money(verdict.reached_band.threshold)}"
        )
        lines.append(
            f"    the rebate                  {verdict.reached_band.rate * 100:g}%"
            f" of the qualifying spend"
        )
    else:
        lines.append("    reached                     no tier")
    lines.append(f"    it earned                   {money(verdict.earned)}")

    lines.append("")
    lines.append("  WHAT IT CAN STILL CLAIM")
    if verdict.tier is Tier.LAPSED:
        # The difference is not shown, because there is not one that
        # means anything. Showing it and then saying "but it cannot be
        # claimed" underneath puts a number in the reader's head and
        # then takes it away, and the number is the part that sticks.
        lines.append(
            f"    it cannot be claimed         the window closed"
            f" {abs(period.days_to_claim)} days ago"
        )
    elif verdict.reached_band is None:
        lines.append(
            f"    it cannot be claimed         no tier was reached, so there"
            f" is nothing to claim"
        )
    else:
        lines.append(
            f"    there are {period.days_to_claim} days left to claim it"
        )
        lines.append(
            f"    it would collect             {money(verdict.recoverable)}"
            f" at a {policy.collection_rate * 100:g}% collection rate"
        )

    lines.append("")
    lines.append("  IS IT WORTH SPENDING MORE")
    if verdict.chase_spend is None:
        lines.append(
            f"    there is no higher tier, so there is nothing to chase"
        )
    else:
        lines.append(
            f"    spending more                {money(verdict.chase_spend)}"
            f" of spend"
        )
        if verdict.chase_worth is not None and verdict.chase_worth > 0:
            lines.append(
                f"    and it would be worth         {money(verdict.chase_worth)}"
                f" at a {policy.chase_rate * 100:g}% chase rate"
            )
        else:
            lines.append(
                f"    and it would be worth         nothing -- it costs more"
                f" than it earns"
            )
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append(f"    {verdict.reason_text}")
    if verdict.verdict is Verdict.CLAIM:
        lines.append(
            f"    so claim {money(verdict.recoverable)} from"
            f" {agreement.supplier} before the window closes"
        )
    elif verdict.verdict is Verdict.RENEGOTIATE:
        lines.append(
            f"    so the money is gone, but ask {agreement.supplier} to make"
            f" the next period's claim easier"
        )
    elif verdict.verdict is Verdict.CHASE:
        lines.append(
            f"    so spend {money(verdict.chase_spend)} more to reach the tier,"
            f" and it is worth {money(verdict.chase_worth)}"
        )
    elif verdict.verdict is Verdict.MINOR:
        lines.append(
            f"    so it is not worth claiming on its own, but it is worth"
            f" claiming with the other small claims"
        )
    else:
        lines.append(
            f"    so there is nothing to do about {period.label} with"
            f" {agreement.supplier}"
        )

    return lines


def render_book(book: Book) -> str:
    """The whole book."""
    lines: list[str] = [
        LINE,
        "  THE PERIODS",
        LINE,
        "",
    ]

    if not book.verdicts:
        lines.append("  no periods")
        return "\n".join(lines)

    lines.append(f"  {len(book.verdicts)} periods")
    lines.append(
        f"  {money(book.total_earned)} of rebates earned in all"
    )
    lines.append(
        f"  {money(book.total_recoverable)} can still be claimed"
    )
    lines.append(
        f"  {money(book.worth_claiming_total)} of that is worth claiming,"
        f" and the rest is too small to be worth the email"
    )
    lines.append(
        f"  {money(book.total_lapsed)} was earned and then lost to a closed window"
    )
    lines.append(
        f"  {money(book.total_uncollected)} of the rest will not be collected,"
        f" at the business's own collection rate"
    )

    worth = book.worth_claiming
    if worth:
        lines.append(f"  {money(book.worth_claiming_total)} would be claimed by:")
        for verdict in worth:
            lines.append(
                f"    {verdict.agreement.supplier} - {verdict.period.label}"
                f" -> {money(verdict.recoverable)}"
            )
    lines.append("")

    lines.append(LINE)
    lines.append("  EVERY PERIOD")
    lines.append(LINE)
    lines.append("")
    for verdict in book.verdicts:
        lines.append(f"    {verdict.agreement.supplier} - {verdict.period.label}")
        lines.append(
            f"      {verdict.verdict.value.upper()} - {verdict.reason_text}"
        )
        lines.append(
            f"      spent {money(verdict.period.spend)},"
            f" {money(verdict.qualifying_spend)} of it qualifies,"
            f" earned {money(verdict.earned)},"
            f" can claim {money(verdict.recoverable)}"
        )
    lines.append("")

    lines.append(LINE)
    lines.append("  WHAT THE VERDICTS MEAN")
    lines.append(LINE)
    lines.append("")
    lines.append("  claim          there is money owed and it can still be claimed")
    lines.append("  minor          there is money owed, but it is too small to chase")
    lines.append("  renegotiate    the money is gone, and it will happen again")
    lines.append("  chase          spending more to reach the next tier is worth it")
    lines.append("  monitor        nothing to do")

    return "\n".join(lines)


def render_report(book: Book) -> str:
    """The whole book, with every period spelled out."""
    parts = [render_book(book)]
    for verdict in book.verdicts:
        parts.append("\n".join(render_period(verdict)))
    return "\n\n".join(parts)
