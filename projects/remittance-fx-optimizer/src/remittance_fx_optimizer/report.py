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
                lines.append(f"  - {note}")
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
    lines.append(f"  Rate spread                 {chosen.route.fx_spread:.2%}")
    lines.append(
        f"  Recipient receives          {_money(chosen.receive_amount, payment.receive_currency)} "
        f"{payment.receive_currency}"
    )
    lines.append(f"  Arrives                     {chosen.arrival_date.isoformat()}")
    lines.append(f"  Needed by                   {payment.required_by.isoformat()}")
    lines.append(f"  Delivery                    {chosen.delivery_speed.label}")
    lines.append("")

    lines += _section("THE ROUTES THAT WERE NOT CHOSEN")
    if result.alternatives:
        lines.append(
            f"  {'ROUTE':<32}{'FEE':>10}{'SPREAD':>9}   RECIPIENT GETS"
        )
        for other in result.alternatives:
            lines.append(
                f"  {other.route.name:<32}{other.fee:>10,.2f}"
                f"{other.route.fx_spread:>9.2%}   "
                f"{_money(other.receive_amount, payment.receive_currency)}"
            )
    else:
        lines.append("  There was only one usable route.")

    if result.rejected:
        lines.append("")
        lines.append("  Rejected:")
        for rejected in result.rejected:
            lines.append(f"    {rejected.route.name}: {rejected.disqualification}")

    lines += _section("NOTES")
    if result.notes:
        for note in result.notes:
            lines.append(f"  - {note}")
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
        f"  {'ID':<14}{'AMOUNT':>14}  {'ROUTE':<30}{'FEE':>10}  {'ARRIVES':<12}"
    )
    lines.append(f"  {_rule()[:74]}")
    for result in results:
        payment = result.payment
        if result.chosen is None:
            lines.append(
                f"  {payment.payment_id:<14}{payment.amount:>14,.2f}  "
                f"{'NO ROUTE':<30}{'-':>10}  {'-':<12}"
            )
        else:
            lines.append(
                f"  {payment.payment_id:<14}{payment.amount:>14,.2f}  "
                f"{result.chosen.route.name:<30}{result.chosen.fee:>10,.2f}  "
                f"{result.chosen.arrival_date.isoformat():<12}"
            )
    lines.append("")

    total = sum(r.chosen.fee for r in results if r.chosen is not None)
    unrouted = sum(1 for r in results if r.chosen is None)
    lines.append(f"  Total fees charged           {total:,.2f}")
    lines.append(f"  Payments without a route     {unrouted}")
    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)
