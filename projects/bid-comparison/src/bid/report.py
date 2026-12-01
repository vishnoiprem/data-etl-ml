"""The reports: what the buyer reads before signing.

Three reports: the recommendation and why, the quotes on a common
basis, and the scorecard that produced the ranking.
"""

from __future__ import annotations

from decimal import Decimal

from .model import BidComparison

WIDTH = 78


def _money(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width."""
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _wrapped(text: str, indent: str, width: int) -> list[str]:
    """A sentence broken across lines to fit the width of the page."""
    words = text.split()
    lines: list[str] = []
    current = indent

    for word in words:
        candidate = f"{current} {word}" if current.strip() else f"{current}{word}"
        if len(candidate) > width and current.strip():
            lines.append(current.rstrip())
            current = f"{indent}{word}"
        else:
            current = candidate

    if current.strip():
        lines.append(current.rstrip())

    return lines


def render_recommendation(comparison: BidComparison) -> str:
    """What to do, and what it is worth."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  WHICH SUPPLIER TO USE")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  As at {comparison.as_of.strftime('%d %b %Y')}")
    lines.append(f"  For {comparison.requirement.description}")
    lines.append("")

    best = comparison.best
    if best is None:
        lines.append("  There are no quotes to compare.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append("  THE RECOMMENDATION")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {best.supplier}")
    lines.append(f"  {_money(best.total_landed_cost)} for {best.requirement_label}")
    lines.append(f"  {_money(best.unit_cost)} a unit, delivered and tax included")
    lines.append(
        f"  Paid in {best.quote.payment_days} days, worth "
        f"{_money(best.financing_cost)}"
    )
    lines.append(f"  Score {best.total_score:.1f} out of 100")
    lines.append("")

    saving = comparison.saving
    incumbent = comparison.incumbent
    if incumbent is not None and best is not incumbent:
        lines.extend(
            _wrapped(
                f"That is {_money(saving)} less than {incumbent.supplier}, who is "
                f"in use now, on {_money(incumbent.total_landed_cost)}.",
                indent="    ",
                width=WIDTH,
            )
        )
    elif incumbent is not None:
        lines.append(
            f"    {incumbent.supplier} is already in use, and stays the best choice."
        )
    else:
        lines.append("    There is no supplier in use to compare against.")
    lines.append("")

    cheapest = comparison.cheapest
    if cheapest is not None and cheapest is not best:
        lines.extend(
            _wrapped(
                f"The lowest price on its own is {cheapest.supplier} at "
                f"{_money(cheapest.total_landed_cost)}. It is not the "
                f"recommendation, because {_why_not_cheapest(comparison, cheapest)}",
                indent="    ",
                width=WIDTH,
            )
        )
        lines.append("")

    lines.extend(_margin(comparison, best))
    lines.append("")

    lines.append("  WHY")
    lines.append("-" * (WIDTH - 2))
    for line in _why(comparison, best):
        lines.append(line)
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _margin(comparison: BidComparison, best) -> list[str]:
    """How far ahead the recommendation is, and what it is worth.

    A recommendation that wins by a hair is a different thing from one
    that wins clearly, and the buyer is entitled to know which it is.
    The margin is given in points and in money, because a buyer who
    is being asked to pay more has to be able to see what the extra
    money is buying.
    """
    ranked = comparison.ranked
    if len(ranked) < 2:
        return []

    second = ranked[1]
    points = best.total_score - second.total_score
    money = best.total_landed_cost - second.total_landed_cost

    if abs(money) < Decimal("0.01"):
        money_text = "the same money"
    elif money > 0:
        money_text = f"{_money(money)} more"
    else:
        money_text = f"{_money(-money)} less"

    lines = _wrapped(
        f"That is {points:.1f} points ahead of {second.supplier}, "
        f"who is on {_money(second.total_landed_cost)}, which is "
        f"{money_text}.",
        indent="    ",
        width=WIDTH,
    )

    if points < 5.0:
        lines.extend(
            _wrapped(
                "That is a narrow margin, and the weightings are what "
                "decide it. If the buyer puts more weight on price, "
                "the recommendation changes.",
                indent="      ",
                width=WIDTH,
            )
        )
    return lines


def _why_not_cheapest(comparison: BidComparison, cheapest) -> str:
    """The reason the cheapest price is not the recommendation."""
    best = comparison.best
    if best is None:
        return "the comparison is empty."
    gaps = []
    if best.scores.get("lead time", 0) > cheapest.scores.get("lead time", 0):
        gaps.append("arrives sooner")
    if best.scores.get("reliability", 0) > cheapest.scores.get("reliability", 0):
        gaps.append("is more reliable")
    if best.scores.get("quality", 0) > cheapest.scores.get("quality", 0):
        gaps.append("has better quality")
    # The payment terms are not a gap to be listed here, because they
    # are not a score. They are money, and the money is already in the
    # landed cost: if the recommendation has the better terms then it
    # is the cheaper purchase, and it would not be the case that the
    # cheapest price was not taken. Saying "the payment terms are
    # better" here would be saying that a quote which costs less was
    # not taken for costing less.
    #
    # The supplier is named at the front of the sentence rather than
    # left as a bare pronoun. The sentence this sits in has just named
    # the cheapest quote, so a pronoun reads as the cheapest one, and
    # the sentence ends up saying that the cheap quote arrives sooner
    # when it is the other way round.
    if not gaps:
        return f"{best.supplier} scores no better on anything else either."
    if len(gaps) == 1:
        return f"{best.supplier} {gaps[0]}."
    if len(gaps) == 2:
        return f"{best.supplier} {gaps[0]} and {gaps[1]}."
    return f"{best.supplier} {gaps[0]}, {gaps[1]} and {gaps[2]}."


def _why(comparison: BidComparison, best) -> list[str]:
    """The reasons, one per line."""
    lines: list[str] = []
    lines.append(
        f"    {best.supplier} scores {best.total_score:.1f} out of 100. "
        f"The next best is"
    )
    ranked = comparison.ranked
    if len(ranked) > 1:
        second = ranked[1]
        lines.append(
            f"    {second.supplier} at {second.total_score:.1f}."
        )
    else:
        lines.append("    the only quote.")
    lines.append("")

    for label in ("price", "lead time", "quality", "reliability"):
        score = best.scores.get(label)
        if score is None:
            continue
        lines.append(f"    {label:<18}{score:>6.1f} out of 100")
    lines.append("")
    lines.append(
        f"    payment terms   {best.quote.payment_days} days, "
        f"worth {_money(best.financing_cost)}"
    )
    lines.append("")

    if best.issues:
        lines.append("    Things to check before signing:")
        for issue in best.issues:
            lines.extend(_wrapped(f"- {issue}", indent="      ", width=WIDTH))
    else:
        lines.append("    Nothing flagged on this quote.")
    return lines


def render_comparison(comparison: BidComparison) -> str:
    """The quotes, all on the same basis."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE QUOTES ON THE SAME BASIS")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {comparison.requirement.description}")
    lines.append("")

    if not comparison.quotes:
        lines.append("  There are no quotes to compare.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append(
        "  " + f"{_cell('SUPPLIER', 22)}{'UNIT':>10}{'TOTAL':>13}"
        f"{'DAYS':>6}{'FINANCE':>12}{'LANDED':>13}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for quote in comparison.ranked:
        mark = " *" if quote.is_incumbent else ""
        lines.append(
            "  " + f"{_cell(quote.supplier + mark, 22)}"
            f"{_money(quote.unit_cost):>10}{_money(quote.total_cost):>13}"
            f"{quote.quote.payment_days:>6}"
            f"{_money(quote.financing_cost):>12}{_money(quote.total_landed_cost):>13}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append("    * the supplier currently in use")
    lines.append("")
    lines.append("  Every figure above is for the same quantity, delivered,")
    lines.append("  and tax included.")
    lines.append("")
    lines.append("  DAYS is when the supplier wants the money. FINANCE is")
    lines.append("  what those terms are worth: a negative figure means the")
    lines.append("  supplier is paying the buyer to wait, because the buyer")
    lines.append("  keeps the cash for longer. LANDED is TOTAL plus FINANCE,")
    lines.append("  and it is the figure to compare.")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_scorecard(comparison: BidComparison) -> str:
    """The scores, and the weights behind them.

    One row per supplier, one column per criterion. A scorecard laid
    out the other way round, with the suppliers across the top, runs
    out of page as soon as there are more than three of them, and the
    supplier names have to be cut off to fit. A scorecard you cannot
    read is no use for working out why one quote was chosen over
    another.
    """
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE SCORECARD")
    lines.append("=" * WIDTH)
    lines.append("")

    if not comparison.quotes:
        lines.append("  There are no quotes to compare.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    policy = comparison.policy
    weights = [
        ("price", "PRICE", policy.effective_price_weight),
        ("lead time", "LEAD", policy.lead_time_weight),
        ("quality", "QUAL", policy.quality_weight),
        ("reliability", "RELIA", policy.reliability_weight),
        ("sustainability", "SUST", policy.sustainability_weight),
    ]
    weights = [(label, short, weight) for label, short, weight in weights if weight > 0]

    lines.append(
        "  " + f"{_cell('SUPPLIER', 22)}" + "".join(f"{short:>7}" for _, short, _ in weights)
        + f"{'TOTAL':>8}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for quote in comparison.ranked:
        mark = " *" if quote.is_incumbent else ""
        row = "  " + f"{_cell(quote.supplier + mark, 22)}"
        for label, _, _ in weights:
            row += f"{quote.scores.get(label, 0.0):>7.1f}"
        row += f"{quote.total_score:>8.1f}"
        lines.append(row)

    lines.append("  " + "-" * (WIDTH - 2))
    weight_row = "  " + f"{_cell('WEIGHT', 22)}"
    for _, _, weight in weights:
        weight_row += f"{weight:>7.0f}"
    weight_row += f"{policy.total_weight():>8.0f}"
    lines.append(weight_row)

    lines.append("")
    lines.append("    PRICE  the landed cost against the cheapest quote,")
    lines.append("           payment terms included")
    lines.append("    LEAD   the days to arrive against the target")
    lines.append("    QUAL   the supplier's own quality score")
    lines.append("    RELIA  the supplier's own reliability score")
    lines.append("")
    lines.append("    * the supplier currently in use")
    lines.append("")
    lines.append("  The weightings are the buyer's own, and they are what")
    lines.append("  the recommendation is made on. Change them and the")
    lines.append("  recommendation may change with them.")
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"
