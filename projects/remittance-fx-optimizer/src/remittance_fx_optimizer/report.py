"""What the customer and the operator see.

Two reports. The first is the quote: which route, what it costs, when
it arrives and what the recipient gets. The second is the reason a
route was not chosen, for the payment that did not get a route.
"""

from __future__ import annotations

from .model import RoutingResult, decimal_places_for


WIDTH = 78


def _money(amount: float, currency: str) -> str:
    """An amount in the currency's own units.

    A yen or a dong has no minor unit. Printing 130,551,960.00 VND
    invents two decimal places that do not exist, and a customer who
    reconciles against the number wonders what the fraction of a dong
    is.
    """
    return f"{amount:,.{decimal_places_for(currency)}f}"


def _rule(char: str = "-") -> str:
    return char * WIDTH


def _cell(text: str, width: int) -> str:
    """A name in a fixed-width column.

    A route name that is too long for its column is cut with an
    ellipsis rather than pushed off the page. The reader can still
    see which route it was, and the full name is on the quote above.
    """
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _wrap(text: str, indent: str = "    ", width: int = WIDTH) -> list[str]:
    """A sentence that is too long for the page, broken across lines.

    A report is read on a page, and a line that runs off the right of
    it is a line the reader loses the end of. The reason a route was
    rejected is often a full sentence, and the sentences are the part
    that matters.

    The indent is the first line's indent. The lines that follow are
    lined up under the text, not under the bullet, so that a wrapped
    note reads as one sentence.
    """
    words = text.split()
    if not words:
        return []

    hanging = " " * len(indent)
    lines: list[str] = []
    current = indent + words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if len(candidate) > width:
            lines.append(current)
            current = f"{hanging}{word}"
        else:
            current = candidate
    lines.append(current)
    return lines


def _header(title: str, subtitle: str = "") -> list[str]:
    lines = ["=" * WIDTH, f"  {title}"]
    if subtitle:
        lines.append(f"  {subtitle}")
    lines.append("=" * WIDTH)
    return lines


def _section(title: str) -> list[str]:
    return ["", _rule(), f"  {title}", _rule()]


def render_result(result: RoutingResult) -> str:
    """The quote for one payment."""
    payment = result.payment
    lines = _header(
        "REMITTANCE ROUTE",
        f"{payment.payment_id} -- {payment.amount:,.2f} {payment.send_currency} "
        f"to {payment.recipient} in {payment.destination_country}",
    )

    lines += _section("THE RESULT")
    if result.chosen is None:
        lines.append("  Route                       NO ROUTE AVAILABLE")
        lines.append("")
        lines += _section("WHY NOT")
        if result.notes:
            for note in result.notes:
                lines += _wrap(note, indent="  - ")
        else:
            lines.append("  No usable route. The payment has to be handled manually.")
        lines.append("")
        lines.append(_rule("="))
        lines.append("")
        return "\n".join(lines)

    chosen = result.chosen
    lines.append(f"  Route                       {chosen.route.name}")
    lines.append(f"  Rail                        {chosen.route.rail.label}")
    lines.append(f"  Fee                         {chosen.fee:,.2f} {payment.send_currency}")
    lines.append(
        f"  Exchange rate               {chosen.fx_rate:,.4f} "
        f"({payment.send_currency}/{payment.receive_currency})"
    )
    lines.append(f"  Rate spread                 {chosen.fx_spread:.2%}")
    lines.append(
        f"  Recipient receives          {_money(chosen.receive_amount, payment.receive_currency)} "
        f"{payment.receive_currency}"
    )
    lines.append(f"  Arrives                     {chosen.arrival_date.isoformat()}")
    lines.append(f"  Needed by                   {payment.required_by.isoformat()}")
    lines.append(f"  Delivery                    {chosen.delivery_speed.label}")
    lines.append("")

    lines += _section("WHAT IT COSTS")
    lines.append(
        f"  Fee charged                 {chosen.fee:,.2f} {payment.send_currency}"
    )
    lines.append(
        f"  Cost of the exchange rate   {chosen.spread_cost:,.2f} {payment.send_currency}"
    )
    lines.append(
        f"  Total cost                  {chosen.total_cost:,.2f} {payment.send_currency}"
    )
    lines.append("")
    lines += _wrap(
        f"The exchange rate costs {chosen.spread_cost:,.2f} {payment.send_currency}, "
        "which is not charged on the statement. It comes out of what the recipient "
        f"receives, and it is {chosen.spread_cost / payment.amount:.2%} of the "
        "amount sent.",
        indent="  ",
    )
    lines.append("")

    lines += _section("THE ROUTES THAT WERE NOT CHOSEN")
    if result.alternatives:
        lines.append(
            f"  {'ROUTE':<28}{'FEE':>9}{'SPREAD':>8}{'TOTAL COST':>11}  RECIPIENT GETS"
        )
        for other in result.alternatives:
            lines.append(
                f"  {_cell(other.route.name, 28)}{other.fee:>9,.2f}"
                f"{other.fx_spread:>8.2%}{other.total_cost:>11,.2f}  "
                f"{_money(other.receive_amount, payment.receive_currency)}"
            )
    else:
        lines.append("  There was only one usable route.")

    if result.rejected:
        lines.append("")
        lines.append("  Rejected:")
        for rejected in result.rejected:
            lines += _wrap(
                f"{rejected.route.name}: {rejected.disqualification}", indent="    "
            )

    lines += _section("NOTES")
    if result.notes:
        for note in result.notes:
            lines += _wrap(note, indent="  - ")
    else:
        lines.append("  No notes.")

    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)


def render_queue(results: tuple[RoutingResult, ...]) -> str:
    """The day's payments, and what they cost."""
    lines = _header("REMITTANCE QUEUE", f"{len(results)} payments")

    lines.append(
        f"  {'ID':<9}{'AMOUNT':>11}  {'ROUTE':<25}{'FEE':>8}{'TOTAL':>9}  {'ARRIVES':<10}"
    )
    lines.append(f"  {_rule()[:76]}")
    for result in results:
        payment = result.payment
        if result.chosen is None:
            lines.append(
                f"  {payment.payment_id:<9}{payment.amount:>11,.2f}  "
                f"{'NO ROUTE':<25}{'-':>8}{'-':>9}  {'-':<10}"
            )
        else:
            lines.append(
                f"  {payment.payment_id:<9}{payment.amount:>11,.2f}  "
                f"{_cell(result.chosen.route.name, 25)}{result.chosen.fee:>8,.2f}"
                f"{result.chosen.total_cost:>9,.2f}  "
                f"{result.chosen.arrival_date.isoformat():<10}"
            )
    lines.append("")

    total_fees = sum(r.chosen.fee for r in results if r.chosen is not None)
    total_spread = sum(r.chosen.spread_cost for r in results if r.chosen is not None)
    total_cost = sum(r.chosen.total_cost for r in results if r.chosen is not None)
    unrouted = sum(1 for r in results if r.chosen is None)
    lines.append(f"  Total fees charged           {total_fees:,.2f}")
    lines.append(f"  Cost of the exchange rates   {total_spread:,.2f}")
    lines.append(f"  Total cost to the customers  {total_cost:,.2f}")
    lines.append(f"  Payments without a route     {unrouted}")
    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)
