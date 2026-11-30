"""The reports: which suppliers are costing money, and where."""

from __future__ import annotations

from decimal import Decimal

from .model import Scorecard, SupplierBook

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


def render_summary(b: SupplierBook) -> str:
    """The headline numbers, and the verdict."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE SUPPLIER SCORECARD")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Suppliers':<38}{len(b.scores):>14}")
    lines.append(f"  {'Below the target score':<38}{len(b.underperforming):>14}")
    lines.append(f"  {'Worth replacing':<38}{len(b.to_replace):>14}")
    lines.append("")
    lines.append(f"  {'Total spend':<38}{_money(b.total_spend):>14}")
    lines.append(
        f"  {'Cost of the failures':<38}"
        f"{_money(b.total_cost_of_poor_performance):>14}"
    )
    lines.append(
        f"  {'Paid above the market':<38}{_money(b.total_price_gap):>14}"
    )
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(b), indent="    ", width=WIDTH))
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(b: SupplierBook) -> str:
    """What the book is worth, in a sentence."""
    if not b.scores:
        return "There are no suppliers to score."

    costliest = b.ranked_by_cost[0]
    dearest = max(b.scores, key=lambda s: s.price_gap)

    parts = []

    if costliest.total_cost > 0:
        parts.append(
            f"{costliest.supplier} is costing the most, at "
            f"{_money(costliest.total_cost)}"
        )
    else:
        parts.append("Nothing is failing")

    if b.total_price_gap > 0:
        parts.append(
            f"{dearest.supplier} is {_money(dearest.price_gap)} over the "
            f"market, which is a different problem"
        )

    return (
        f"{'. '.join(parts)}. Across the book, the failures are costing "
        f"{_money(b.total_cost_of_poor_performance)} a year, and "
        f"{_money(b.total_price_gap)} is being paid above the market."
    )


def render_ranking(b: SupplierBook) -> str:
    """The suppliers, scored, with what their performance is costing."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE SCORECARD")
    lines.append("=" * WIDTH)
    lines.append("")

    if not b.scores:
        lines.append("  There are no suppliers to score.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append("  BY WHAT THEIR FAILURES ARE COSTING")
    lines.append("-" * (WIDTH - 2))
    lines.append(
        "  " + f"{_cell('SUPPLIER', 22)}{_cell('DELIVERY', 9)}"
        f"{_cell('QUALITY', 8)}{_cell('PRICE', 7)}{_cell('RESPONSE', 8)}"
        f"{'OVERALL':>9}{'FAILURES':>13}"
    )
    lines.append("  " + "-" * (WIDTH - 2))

    for card in b.ranked_by_cost:
        lines.append(
            "  " + f"{_cell(card.supplier, 22)}"
            f"{_cell(f'{card.delivery:.1f}', 9)}"
            f"{_cell(f'{card.quality:.1f}', 8)}"
            f"{_cell(f'{card.price:.1f}', 7)}"
            f"{_cell(f'{card.responsiveness:.1f}', 8)}"
            f"{card.overall:>9.1f}{_money(card.total_cost):>13}"
        )

    lines.append("")
    lines.append("  " + "-" * (WIDTH - 2))
    lines.append(
        f"  {'COST OF THE FAILURES':<52}"
        f"{_money(b.total_cost_of_poor_performance):>14}"
    )
    lines.append("")
    lines.append(
        f"  {'PAID ABOVE THE MARKET':<52}{_money(b.total_price_gap):>14}"
    )
    lines.append("")
    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_problems(b: SupplierBook) -> str:
    """The suppliers that need something done about them."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append("  THE ONES THAT NEED SOMETHING DONE")
    lines.append("=" * WIDTH)
    lines.append("")

    problems = [
        s for s in b.ranked_by_cost if s.verdict != "keep" and s.is_actionable
    ]
    too_small = [
        s
        for s in b.ranked_by_cost
        if s.verdict != "keep" and not s.is_actionable
    ]

    if not problems:
        lines.append("  Nothing to do. Every supplier worth the time is performing.")
        lines.append("")
    else:
        for card in problems:
            lines.extend(_one(card))

    if too_small:
        names = ", ".join(s.supplier for s in too_small)
        lines.append(
            f"  {names} {'is' if len(too_small) == 1 else 'are'} also a problem, "
            f"but the spend is too small to be worth a meeting."
        )
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def _one(card: Scorecard) -> list[str]:
    """One supplier, and the reasons."""
    lines: list[str] = []
    lines.append(f"    {card.supplier} - {card.category}")
    lines.append(
        f"      spend {_money(card.annual_spend)}, "
        f"score {card.overall:.1f}, failures costing {_money(card.total_cost)}"
    )
    for reason in card.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="      ", width=WIDTH))
    lines.append(f"      -> {card.verdict}")
    lines.append("")
    return lines


def render_detail(card: Scorecard) -> str:
    """One supplier in full."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  {card.supplier}")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append(f"  {card.category}")
    lines.append("")

    lines.append("  THE FOUR SCORES")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Delivery':<38}{card.delivery:>14.1f}")
    lines.append(f"  {'Quality':<38}{card.quality:>14.1f}")
    lines.append(f"  {'Price':<38}{card.price:>14.1f}")
    lines.append(f"  {'Responsiveness':<38}{card.responsiveness:>14.1f}")
    lines.append(f"  {'Overall':<38}{card.overall:>14.1f}")
    lines.append("")

    lines.append("  WHAT IT IS COSTING")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Spend':<38}{_money(card.annual_spend):>14}")
    lines.append(f"  {'Cost of being late':<38}{_money(card.delay_cost):>14}")
    lines.append(f"  {'Cost of the wrong goods':<38}{_money(card.defect_cost):>14}")
    lines.append(f"  {'Total cost of the failures':<38}{_money(card.total_cost):>14}")
    lines.append("")
    lines.append(f"  {'Paid above the market':<38}{_money(card.price_gap):>14}")
    lines.append("")

    lines.append("  WHAT TO DO")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {card.verdict}")
    lines.append("")
    for reason in card.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="    ", width=WIDTH))
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"
