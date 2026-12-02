"""What the reader sees.

The report is where the tool meets a person. A quota is a set of
numbers, and a set of numbers on its own tells nobody anything. So
the report says what is left, what is expected, and what happens if
the business keeps going.

Five rules run through everything here:

- the three numbers in a quota -- the **limit**, what **everybody**
  has used and what **this business** has used -- are always shown
  apart, because conflating them is how a spreadsheet tells a business
  it has room when it has none;
- a figure that is an **expectation** is never introduced as a fact.
  The quota expected to be used is not the quota used;
- every figure says **where it is counted**, so a reader knows which
  total to add it to;
- a quota that **blocks** trade is never filed under the same heading
  as one that **costs** money, because they are different problems;
  and
- every finding the tool works out is **shown somewhere**. A quota
  compared against the business's own history and then never printed
  is not a finding.
"""

from __future__ import annotations

from .model import (
    Book,
    QuotaKind,
    QuotaLine,
    QuotaVerdict,
    Severity,
    Status,
)

#: What each status means, in the reader's terms.
STATUS_MEANINGS: tuple[tuple[Status, str], ...] = (
    (
        Status.BREACHED,
        "the business has already used more than the quota allows",
    ),
    (
        Status.EXHAUSTED,
        "there is nothing left to draw on",
    ),
    (
        Status.TIGHT,
        "almost nothing is left, and the forecast does not fit",
    ),
    (
        Status.WATCH,
        "the forecast does not fit, or there is not enough time to react",
    ),
    (
        Status.CLEAR,
        "there is room and the forecast fits inside it",
    ),
)

#: What each severity means, in the reader's terms.
SEVERITY_MEANINGS: tuple[tuple[Severity, str], ...] = (
    (
        Severity.CRITICAL,
        "trade is stopped, or is about to be",
    ),
    (
        Severity.HIGH,
        "trade is going to be stopped unless something changes",
    ),
    (
        Severity.MEDIUM,
        "worth watching",
    ),
    (
        Severity.LOW,
        "worth knowing, not worth acting on",
    ),
    (
        Severity.NONE,
        "nothing here is wrong",
    ),
)

#: What each kind of quota means, in the reader's terms.
KIND_MEANINGS: tuple[tuple[QuotaKind, str], ...] = (
    (
        QuotaKind.ABSOLUTE,
        "a hard cap: nothing more can be imported under it at all",
    ),
    (
        QuotaKind.TARIFF_RATE,
        "a cap on the preferential rate: goods over it can still come"
        " in, but at the ordinary rate",
    ),
    (
        QuotaKind.COUNTRY,
        "a cap on what can be imported from one country into the others",
    ),
    (
        QuotaKind.ANTIDUMPING,
        "a cap on what can come in at the duty-free rate",
    ),
)


def money(amount: float) -> str:
    """A money amount, the way a business writes it."""
    return f"{amount:,.2f}"


def _quantity(amount: float) -> str:
    """A quantity of things, the way a business writes it."""
    return f"{amount:,.2f}"


def _rate(rate: float) -> str:
    """A share, at a precision a person can use."""
    return f"{rate * 100:.1f}%"


def render_verdict(verdict: QuotaVerdict) -> list[str]:
    """One quota, as the reader sees it."""
    quota = verdict.quota
    line = verdict.line
    lines: list[str] = []

    lines.append(f"  {quota.quota_id}  {quota.description}")
    lines.append(f"    {verdict.reason_text}")
    lines.append(f"    {'status':<26} {verdict.status.value}")
    lines.append(f"    {'severity':<26} {verdict.severity.value}")

    # The three numbers, kept apart. This is the heart of the tool.
    lines.append(
        f"    {'the quota allows':<26}"
        f" {_quantity(quota.limit):>16} {quota.measure.value}"
    )
    lines.append(
        f"    {'other importers have used':<26}"
        f" {_quantity(quota.used_by_all):>16} {quota.measure.value}"
    )
    lines.append(
        f"    {'this business has used':<26}"
        f" {_quantity(line.consumed):>16} {quota.measure.value}"
    )
    # What is left for this business. There are three cases and they
    # are genuinely different facts, so they are shown differently.
    if verdict.overdrawn:
        # The business has gone over the cap on its own. That is its
        # own deficit and it has to be shown as such, and there is
        # nothing left for it besides.
        lines.append(
            f"    {'over the cap by':<26}"
            f" {_quantity(verdict.overdrawn):>16} {quota.measure.value}"
        )
    elif verdict.headroom > 0:
        lines.append(
            f"    {'left for this business':<26}"
            f" {_quantity(verdict.headroom):>16} {quota.measure.value}"
        )
    else:
        # The quota has gone, but not because this business went over
        # it. Saying "left for this business: -610" would blame the
        # business for the other importers' use of the quota.
        lines.append(
            f"    {'left for this business':<26}"
            f" {'the quota has gone':>16}"
        )
    if verdict.oversubscribed:
        # The quota as a whole is over-drawn. Saying so is what keeps
        # the reader from adding the two draws up and wondering where
        # the excess went.
        lines.append(
            f"    {'the quota is over by':<26}"
            f" {_quantity(verdict.oversubscribed):>16} {quota.measure.value}"
            f"  (the other importers and this business together)"
        )

    if verdict.expected:
        lines.append(
            f"    {'expected to use':<26}"
            f" {_quantity(verdict.expected):>16} {quota.measure.value}"
            f"  (expected, not yet used)"
        )
    if verdict.shortfall:
        lines.append(
            f"    {'will not fit':<26}"
            f" {_quantity(verdict.shortfall):>16} {quota.measure.value}"
        )

    lines.append(f"    {'days left in the period':<26} {line.days_left:>16}")
    if line.daily_burn:
        lines.append(
            f"    {'using per day':<26}"
            f" {_quantity(line.daily_burn):>16} {quota.measure.value}"
        )
    if verdict.days_of_headroom_left:
        lines.append(
            f"    {'headroom lasts':<26}"
            f" {verdict.days_of_headroom_left:>14,.0f} days"
        )

    if line.note:
        lines.append(f"    {line.note}")

    lines.append(f"    WHAT TO DO  {verdict.action_text}")

    return lines


def render_book(book: Book) -> str:
    """The whole book, as the reader sees it."""
    lines: list[str] = []

    lines.append("THE QUOTAS")
    lines.append(f"  {len(book.lines)} quotas")
    lines.append(f"  {book.as_of.isoformat()}")
    lines.append("")

    lines.extend(_headline_lines(book))
    lines.append("")

    lines.extend(_problem_lines(book))
    lines.append("")

    lines.extend(_blocking_lines(book))
    lines.append("")

    lines.extend(_action_lines(book))
    lines.append("")

    lines.append("WHAT THE STATUSES MEAN")
    for status, meaning in STATUS_MEANINGS:
        lines.append(f"  {status.value:<20} {meaning}")
    lines.append("")

    lines.append("WHAT THE SEVERITIES MEAN")
    for severity, meaning in SEVERITY_MEANINGS:
        lines.append(f"  {severity.value:<20} {meaning}")
    lines.append("")

    lines.append("WHAT THE KINDS OF QUOTA MEAN")
    for kind, meaning in KIND_MEANINGS:
        lines.append(f"  {kind.value:<20} {meaning}")
    lines.append("")

    return "\n".join(lines)


def _headline_lines(book: Book) -> list[str]:
    """The headline figures.

    The figures have to reconcile. The count of quotas that are a
    problem, the count that block trade, and the total shortfall all
    cover the same quotas, and the reader has to be able to add them
    up.
    """
    lines: list[str] = []

    if not book.verdicts:
        lines.append("  there are no quotas to look at")
        return lines

    problems = book.problems
    blocking = book.blocking
    costing = book.costing

    lines.append(f"  {len(book.verdicts)} quotas, {len(problems)} of them worth acting on")
    if blocking:
        lines.append(f"  {len(blocking)} of them stop trade outright")
    else:
        lines.append("  none of them stop trade outright")
    if costing:
        lines.append(
            f"  {len(costing)} of them cost money instead, because the goods"
            f" over the cap are charged at the ordinary rate"
        )

    # The shortfall is stated per measure. A total across quotas in
    # different measures is not a quantity: tonnes and dollars do not
    # add up to anything a reader can use.
    for measure, total in sorted(
        book.shortfall_by_measure.items(), key=lambda kv: kv[0].value
    ):
        lines.append(
            f"  {total:,.2f} {measure.value} of the expected trade does not fit"
            f" inside the quotas"
        )

    lines.append(
        f"  the worst of them is {book.worst_severity.value}"
    )
    return lines


def _problem_lines(book: Book) -> list[str]:
    """The quotas worth telling someone about."""
    lines: list[str] = []
    lines.append("WHAT NEEDS ATTENTION")

    problems = book.problems
    if not problems:
        lines.append("  none")
        return lines

    for verdict in problems:
        lines.append(f"  {verdict.quota.quota_id} - {verdict.reason_text}")
    return lines


def _blocking_lines(book: Book) -> list[str]:
    """The quotas that stop the goods.

    A quota that is used up is not always a stop. A tariff-rate quota
    that is used up means the goods over the cap are charged at the
    ordinary rate, which is money rather than a stop, and the two are
    listed apart so a reader does not go looking for another source
    when all they need is a different tariff line.
    """
    lines: list[str] = []
    lines.append("WHAT STOPS TRADE")

    blocking = book.blocking
    if not blocking:
        lines.append("  none")
    else:
        for verdict in blocking:
            lines.append(f"  {verdict.quota.quota_id} - {verdict.reason_text}")

    lines.append("")
    lines.append("WHAT COSTS MONEY")

    costing = book.costing
    if not costing:
        lines.append("  none")
    else:
        for verdict in costing:
            lines.append(f"  {verdict.quota.quota_id} - {verdict.reason_text}")
    return lines


def _action_lines(book: Book) -> list[str]:
    """What to do about each quota."""
    lines: list[str] = []
    lines.append("WHAT TO DO")

    if not book.problems:
        lines.append("  nothing here is worth acting on")
        return lines

    for verdict in book.problems:
        lines.append(f"  {verdict.quota.quota_id} - {verdict.action_text}")
    return lines


def render_verdicts(book: Book) -> str:
    """Every quota in full."""
    parts = []
    for verdict in book.verdicts:
        lines = [f"THE QUOTA  {verdict.quota.quota_id}"]
        lines.extend(render_verdict(verdict))
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def render_report(book: Book) -> str:
    """The whole book, in full: the summary and every quota."""
    return "\n\n".join([render_book(book), render_verdicts(book)])
