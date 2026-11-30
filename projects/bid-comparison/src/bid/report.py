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
    lines.append(f"  {_money(best.unit_cost)} a unit, delivered and paid for")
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
        gaps.append("it arrives sooner")
    if best.scores.get("payment terms", 0) > cheapest.scores.get("payment terms", 0):
        gaps.append("the payment terms are better")
    if best.scores.get("reliability", 0) > cheapest.scores.get("reliability", 0):
        gaps.append("the supplier is more reliable")
    if best.scores.get("quality", 0) > cheapest.scores.get("quality", 0):
        gaps.append("the quality is better")
    if not gaps:
        return "it scores no better on anything else either."
    if len(gaps) == 1:
        return f"{gaps[0]}."
    return f"{', '.join(gaps[:-1])} and {gaps[-1]}."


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

    for label in ("price", "lead time", "payment terms", "quality", "reliability"):
        score = best.scores.get(label)
        if score is None:
            continue
        lines.append(f"    {label:<18}{score:>6.1f} out of 100")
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
        "  " + f"{_cell('SUPPLIER', 24)}{'UNIT':>12}{'TOTAL':>14}{'FINANCE':>12}{'LANDED':>14}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for quote in comparison.ranked:
        mark = " *" if quote.is_incumbent else ""
        lines.append(
            "  " + f"{_cell(quote.supplier + mark, 24)}"
            f"{_money(quote.unit_cost):>12}{_money(quote.total_cost):>14}"
            f"{_money(quote.financing_cost):>12}{_money(quote.total_landed_cost):>14}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append("    * the supplier currently in use")
    lines.append("")
    lines.append("  Every figure above is for the same quantity, delivered,")
    lines.append("  tax included, and paid for on the same day.")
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
        ("price", "PRICE", policy.price_weight),
        ("lead time", "LEAD", policy.lead_time_weight),
        ("payment terms", "TERMS", policy.payment_terms_weight),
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
    lines.append("    PRICE  the landed cost against the cheapest quote")
    lines.append("    LEAD   the days to arrive against the target")
    lines.append("    TERMS  the days to pay against the target")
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
