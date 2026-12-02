"""The judgement: what the true-up is worth, and whether to chase it.

The obvious implementation of a true-up is: count the seats, take the
difference, multiply by the overage rate, send it. It is short and it
is wrong in six ways that each cost money on their own.

**One. The count is not the truth, and the confidence in it is part of
the bill.** A seat count from a login log counts every human who ever
clicked a link, including one who logged in once and never came back.
A count from an activity log counts only people who did something
billable. Billing on the number without looking at where it came from
means billing on a number nobody would defend if the customer
challenged it.

**Two. The grace seats are a hedge, not a discount.** The grace exists
because the count is uncertain. Applying it after the overage has been
priced is the same as applying it before, so that part is easy; the
hard part is that the grace must not be applied twice -- once to the
count and once to the money.

**Three. The overage is not free money, and the churn it causes is not
free either.** A customer who is billed for a 400% overage does not
quietly pay it and carry on; they leave, and they take the *whole*
contract value with them. The overage has to be compared against the
discount that keeping a churning customer would cost, not against
nothing.

**Four. The overage rate is a multiplier, not an addition.** A rate of
1.5 means the overage seat costs one and a half times the committed
seat price. Adding the multiplier instead of multiplying by it makes
every overage seat cost two and a half times the price, which is how a
true-up becomes a dispute.

**Five. A true-up that is outside the window is not a true-up.** The
customer has a right to know what they are being billed for and when.
A bill that arrives after the window has closed is not revenue, it is
a complaint, and the business usually ends up owing the customer the
money anyway.

**Six. A flat licence has no overage, however many seats are used.** A
customer on a flat fee bought the product, not the seats. Billing them
for seats is billing for something they did not agree to buy, and it
is the single most expensive way to lose a customer who is paying
happily.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from .model import (
    CENT,
    Account,
    BillingBasis,
    Policy,
    PriceBand,
    TrueUpKind,
    Usage,
    UsageSource,
)

#: A count from a login log counts everyone who ever signed in, and
#: most of them are not billable users. The proportion of a login count
#: that is a billable user is the *activity ratio*.
LOGIN_ACTIVITY_RATIO = Decimal("0.55")

#: A customer-reported count is usually the customer being careful
#: about their own money, which makes it better than a login count and
#: not as good as an activity count.
REPORTED_DISCOUNT = Decimal("0.90")

#: An estimated count is the weakest of the four, and it is the one
#: most likely to be an overestimate.
ESTIMATED_DISCOUNT = Decimal("0.80")


def _money(amount: Decimal) -> Decimal:
    """Round an amount to the cent, away from zero.

    A rate multiplied by a count gives a number with an unbounded tail.
    That is not money, and carrying it into a share calculation
    compounds the error rather than rounding it.
    """
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _dollars(amount: Decimal) -> str:
    """An amount of money, for a sentence."""
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


def _percent(fraction: Decimal) -> str:
    """A fraction as a percentage, for a sentence."""
    return f"{fraction * 100:.1f}%"


@dataclass(frozen=True)
class SeatAnalysis:
    """What the count really says.

    Attributes:
        raw_seats: The count as it came in.
        adjusted_seats: The count after the source is taken into
            account.
        source: Where the count came from.
        confidence: How much the adjusted count can be trusted.
        discount: The proportion the source discount took off.
        peak_seats: The highest number of seats in use at the same
            time, if it was counted.
        reasons: Why the count is what it is.
    """

    raw_seats: int
    adjusted_seats: int
    source: UsageSource
    confidence: Decimal
    discount: Decimal = Decimal("0")
    peak_seats: int = 0
    reasons: list[str] = field(default_factory=list)

    @property
    def discount_seats(self) -> int:
        """The seats the source took off."""
        return self.raw_seats - self.adjusted_seats


@dataclass(frozen=True)
class OverageLine:
    """One line of the true-up.

    Attributes:
        description: What the line is.
        seats: How many seats it is for.
        rate: What a seat costs.
        amount: What the line is worth.
    """

    description: str
    seats: int
    rate: Decimal
    amount: Decimal


@dataclass(frozen=True)
class TrueUpPosition:
    """The true-up on one account.

    Attributes:
        account: The account it is for.
        analysis: What the count really says.
        committed_seats: The seats they committed to.
        billable_seats: The seats that can be billed for.
        grace_seats: The grace that was applied.
        overage_seats: The seats above the commitment.
        lines: The lines of the true-up.
        gross_overage: What the overage is worth before any decision.
        payable: What the customer is actually asked for.
        churn_discount: What the customer is worth if they leave.
        net_value: The overage less the churn it causes.
        within_window: Whether the true-up can still be invoiced.
        days_to_close: How many days are left in the window.
        action: What should happen.
        reasons: Why the position is what it is.
    """

    account: Account
    analysis: SeatAnalysis
    committed_seats: int
    billable_seats: int
    grace_seats: int
    overage_seats: int
    lines: tuple[OverageLine, ...] = ()
    gross_overage: Decimal = Decimal("0")
    payable: Decimal = Decimal("0")
    churn_discount: Decimal = Decimal("0")
    net_value: Decimal = Decimal("0")
    within_window: bool = True
    days_to_close: int = 0
    action: str = "invoice"
    reasons: list[str] = field(default_factory=list)

    @property
    def overage_share(self) -> Decimal:
        """The overage as a share of the contract value."""
        value = self.account.commitment.term_value
        if value <= 0:
            return Decimal("0")
        return self.gross_overage / value


@dataclass(frozen=True)
class PortfolioPosition:
    """The whole book, for one period.

    Attributes:
        positions: One position per account.
        total_payable: What the business is asking for.
        total_absorbed: What the business is absorbing on purpose,
            because chasing it is worth less than it costs.
        total_written_off: What the business cannot bill at all,
            because the window closed or the count is not good enough.
        total_gross: What every overage on the book is worth before
            any decision is taken on it.
        total_churn_discount: The revenue at risk across the book.
        total_net_value: What the business ends up with, counting only
            the overages it is actually going to bill.
        reasons: Why the position is what it is.
    """

    positions: tuple[TrueUpPosition, ...] = ()
    total_payable: Decimal = Decimal("0")
    total_absorbed: Decimal = Decimal("0")
    total_written_off: Decimal = Decimal("0")
    total_gross: Decimal = Decimal("0")
    total_churn_discount: Decimal = Decimal("0")
    total_net_value: Decimal = Decimal("0")
    reasons: list[str] = field(default_factory=list)


def _days_since(period_end: str, as_of: str) -> int:
    """How many days ago the period ended.

    The window is the customer's right to know what they are being
    billed for, so it runs from the end of the period they were
    billed for. If the day the decision is made is not known, the
    window is treated as still open, because a bill that is wrongly
    assumed to be late is worse than a bill that is wrongly assumed
    to be on time.
    """
    if not period_end or not as_of:
        return 0
    try:
        end = date.fromisoformat(period_end)
        today = date.fromisoformat(as_of)
    except ValueError:
        return 0
    return (today - end).days


def analyse_usage(usage: Usage, policy: Policy) -> SeatAnalysis:
    """Work out what the seat count really says.

    A count is a measurement, and a measurement has a source and a
    confidence. The count that comes out of a login log counts
    everybody who ever signed in, which is more people than are
    actually using the product. The count that comes from the
    customer's own system is usually the customer being careful about
    their own money, which makes it better than a login count.
    """
    discount = Decimal("0")
    reasons: list[str] = []

    if usage.source == UsageSource.LOGIN:
        discount = 1 - LOGIN_ACTIVITY_RATIO
        reasons.append(
            "the count is a login count, which includes people who signed "
            f"in once and never came back, so {_percent(discount)} is taken "
            f"off before anything is billed"
        )
    elif usage.source == UsageSource.ESTIMATED:
        discount = 1 - ESTIMATED_DISCOUNT
        reasons.append(
            "the count is an estimate rather than a measurement, so "
            f"{_percent(discount)} is taken off before anything is billed"
        )
    elif usage.source == UsageSource.CUSTOMER_REPORTED:
        discount = 1 - REPORTED_DISCOUNT
        reasons.append(
            "the count came from the customer, which is better than a login "
            f"count but not a measurement either, so {_percent(discount)} is "
            f"taken off before anything is billed"
        )
    else:
        reasons.append(
            "the count is an activity count, which is what the product is "
            "actually used for, so nothing is taken off"
        )

    adjusted = int(
        (Decimal(usage.active_seats) * (1 - discount)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP
        )
    )

    # A customer who reports a lower number than the telemetry has
    # already told the business that the count is wrong. Billing on the
    # telemetry anyway means sending a bill that starts the dispute
    # before the customer has had a chance to open one, and a true-up
    # that comes with a disputed count attached is a true-up that gets
    # written off.
    if usage.reported_seats is not None and usage.reported_seats < adjusted:
        reasons.append(
            f"the customer reports {usage.reported_seats} seats and the "
            f"telemetry says {usage.active_seats}, and the lower number is "
            f"used"
        )
        adjusted = usage.reported_seats
    elif usage.reported_seats is not None and usage.reported_seats != usage.active_seats:
        reasons.append(
            f"the customer reports {usage.reported_seats} seats against "
            f"{usage.active_seats} in the telemetry, and the higher "
            f"customer number is not used to bill"
        )

    return SeatAnalysis(
        raw_seats=usage.active_seats,
        adjusted_seats=adjusted,
        source=usage.source,
        confidence=usage.confidence,
        discount=discount,
        peak_seats=usage.peak_seats,
        reasons=reasons,
    )


def _seat_rate(account: Account, seats: int) -> Decimal:
    """What a seat costs, for a banded licence.

    A banded licence charges each band at its own rate: the first
    hundred seats at one price, the next hundred at a higher one. The
    rate that applies to a seat is the rate of the band it falls in,
    and the *whole* band is charged at that rate -- not just the seats
    above the previous band. A band is a price for a range, not a
    marginal rate like a tax bracket.
    """
    if not account.price_bands:
        return account.commitment.price_per_seat
    for band in account.price_bands:
        if seats <= band.upto:
            return band.price_per_seat
    return account.price_bands[-1].price_per_seat


def _banded_amount(
    account: Account,
    seats: int,
    first_seat: int = 1,
) -> tuple[Decimal, list[OverageLine]]:
    """The cost of a number of seats on a banded licence.

    A band is an *absolute* range on the licence: a band with
    ``upto=200`` covers licence seats 1 to 200, and it covers them at
    that band's rate whichever seats the customer bought. The overage
    starts at licence seat ``first_seat`` and each of its seats falls
    in the band its own licence number falls in.

    The obvious implementation treats the bands as if they started
    where the overage starts, and then charges the overage seats at
    the rates of the *first* bands -- which is how a customer who has
    outgrown their contract gets billed the cheap rate on the seats
    that made them outgrow it, or gets billed nothing at all when the
    bands have already been walked past.

    The lines are numbered against the licence, so a line reads
    "seats 151-200" and the customer can see it is the seat range that
    sits in that band.
    """
    if seats <= 0:
        return Decimal("0"), []

    lines: list[OverageLine] = []
    total = Decimal("0")
    lower = first_seat - 1
    remaining = seats
    for band in account.price_bands:
        if remaining <= 0:
            break
        band_lower = _band_lower(account, band)
        if lower < band_lower:
            lower = band_lower
        upper = min(band.upto, lower + remaining)
        count = upper - lower
        if count <= 0:
            continue
        amount = _money(Decimal(count) * band.price_per_seat)
        lines.append(
            OverageLine(
                description=f"seats {lower + 1}-{upper}",
                seats=count,
                rate=band.price_per_seat,
                amount=amount,
            )
        )
        total += amount
        remaining -= count
        lower = upper
    return _money(total), lines


def _band_lower(account: Account, band: PriceBand) -> int:
    """The bottom of a band, in licence seats.

    A band runs from the bottom of the previous band to its own top,
    so the first band starts at seat 1 and every other band starts
    where the one before it ended.
    """
    lower = 0
    for other in account.price_bands:
        if other.upto >= band.upto:
            break
        lower = other.upto
    return lower


def _overage_lines(
    account: Account,
    overage_seats: int,
    policy: Policy,
    first_seat: int = 1,
) -> tuple[Decimal, list[OverageLine]]:
    """What the overage seats are worth.

    The overage rate is a multiplier on the committed seat price. A
    multiplier of 1.5 means the overage seat costs one and a half
    times the price, and *not* two and a half times -- adding the
    multiplier instead of multiplying by it is the classic mistake,
    and it turns every true-up into a dispute.
    """
    if overage_seats <= 0:
        return Decimal("0"), []

    if account.billing_basis == BillingBasis.FLAT:
        return Decimal("0"), []

    if account.billing_basis == BillingBasis.BANDED:
        amount, lines = _banded_amount(account, overage_seats, first_seat)
        return amount, lines

    rate = _money(
        account.commitment.price_per_seat * policy.overage_multiplier
    )
    amount = _money(Decimal(overage_seats) * rate)
    return amount, [
        OverageLine(
            description=f"overage seats",
            seats=overage_seats,
            rate=rate,
            amount=amount,
        )
    ]


def _renewal_value(account: Account, seats: int = 0) -> Decimal:
    """What the account is worth if it renews.

    A true-up is billed at the *end* of a term, against seats the
    customer used *during* that term. The term they are being billed
    for is already paid for; they are not going to walk away from money
    they have already handed over. What the true-up puts at risk is the
    *renewal* -- the next term they might have signed.

    This is the quantity the churn discount has to be measured
    against. Measuring it against the term the customer has already
    paid for compares a bill for the last year against money that is
    already in the bank, and makes every overage look safe to bill
    and every account look worth absorbing.

    The renewal is valued at the seats the customer is *now* using,
    not the seats they committed to. A customer who has outgrown
    their contract renews at the bigger number, so the value the
    overage puts at risk is the value of the bigger contract -- which
    is exactly the value a customer who leaves takes with them. A
    renewal valued at the old, smaller commitment would say that a
    customer who has doubled their usage is worth no more than one
    who has not grown at all, which is backwards.
    """
    commitment = account.commitment
    months = Decimal(12) / Decimal(commitment.term_months)
    if commitment.term_value > 0:
        base = commitment.term_value
    else:
        base = (
            Decimal(commitment.seats)
            * commitment.price_per_seat
            * Decimal(commitment.term_months)
        )
    if seats > commitment.seats and commitment.seats > 0:
        # The extra seats are renewed too, at the committed price.
        extra = Decimal(seats - commitment.seats) * commitment.price_per_seat
        base += extra * Decimal(commitment.term_months)
    return _money(base * months)


def _churn_discount(
    account: Account,
    gross_overage: Decimal,
    policy: Policy,
    seats: int = 0,
) -> Decimal:
    """What the overage costs the business in churn it causes.

    Three things have to be right here, and each of them is wrong in
    the obvious implementation.

    **The churn at risk is the renewal**, not the paid term -- see
    ``_renewal_value``.

    **Only the churn the overage *causes* counts.** A customer who
    was going to leave anyway leaves whether they are billed $200 or
    $2,000, so the churn discount is scaled by how big the overage is
    against the contract value.

    **The scale is the square of the share, not the share itself.**
    If the churn caused were simply the share of the contract the
    overage represents, then the churn discount would be *exactly
    proportional* to the overage, the net value would always be the
    overage times a constant, and the rule "absorb it when the churn
    is worse than the overage" could never fire -- it would be
    arithmetic, not a judgement.

    Squaring says that a bill which is a small part of the contract
    is a small surprise, and a bill which is a large part of it is a
    large one. A $2,250 true-up on a $360,000 enterprise contract
    really does not put that renewal at risk, and the tool saying so
    is the tool being right rather than the tool being cautious. A
    $22,500 bill on a $60,000 contract is a different conversation,
    and there the churn is larger than the bill and the overage is
    absorbed.
    """
    renewal = _renewal_value(account, seats)
    if renewal <= 0:
        return Decimal("0")

    share = overage_share(account, gross_overage)
    if share >= 1:
        # The overage is the whole contract value, so every customer
        # who sees the bill leaves.
        caused = Decimal("1")
    else:
        caused = share * share

    base = _money(renewal * account.churn_probability * caused)
    return _money(base * policy.discount_multiplier)


def judge_account(
    account: Account,
    usage: Usage,
    policy: Policy,
    as_of: str = "",
) -> TrueUpPosition:
    """Work out the true-up on one account.

    ``as_of`` is the day the decision is being made, as an ISO date.
    The true-up window is measured from the *usage period's* end, not
    from the account's start: every account's period ends on its own
    date, so one account's window can close while another's is still
    open, and a portfolio where they all share one clock is a
    portfolio where the window is not really checked.
    """
    reasons: list[str] = []

    analysis = analyse_usage(usage, policy)
    reasons.extend(analysis.reasons)

    commitment = account.commitment

    # The grace is a hedge against the count being wrong, so it comes
    # off the count before anything is priced. Applying it to the
    # money afterwards would be the same arithmetic, and applying it
    # to both would take it off twice.
    grace = min(commitment.grace_seats, analysis.adjusted_seats)
    billable_seats = analysis.adjusted_seats - grace
    if grace > 0:
        reasons.append(
            f"{grace} seats are covered by the grace, which is the hedge "
            f"against the count being wrong, and it comes off the count "
            f"before anything is priced"
        )

    overage_seats = max(billable_seats - commitment.seats, 0)

    gross_overage, lines = _overage_lines(
        account, overage_seats, policy, commitment.seats + 1
    )

    # A flat licence has no overage at all.
    if account.billing_basis == BillingBasis.FLAT and overage_seats > 0:
        reasons.append(
            f"the customer is on a flat licence, which they bought as a "
            f"product and not as a number of seats, so the "
            f"{overage_seats} seats they used are not billable"
        )

    churn = _churn_discount(
        account, gross_overage, policy, analysis.adjusted_seats
    )
    net_value = _money(gross_overage - churn)

    # The window. A true-up that cannot be invoiced is not revenue.
    window = commitment.true_up_window_days
    days_to_close = window - _days_since(usage.period_end, as_of)
    within_window = days_to_close >= 0
    if not within_window:
        reasons.append(
            f"the true-up window closed {abs(days_to_close)} days ago, so "
            f"this is not revenue and it is not a bill"
        )

    # The decision. The overage is compared against what the customer
    # is worth, and against the policy's limits.
    if account.billing_basis == BillingBasis.FLAT:
        action = "none"
        payable = Decimal("0")
    elif not within_window:
        action = "write-off"
        payable = Decimal("0")
    elif usage.confidence < policy.max_confidence:
        action = "verify"
        payable = Decimal("0")
        reasons.append(
            f"the count is only {_percent(usage.confidence)} confident, "
            f"under the {_percent(policy.max_confidence)} the business "
            f"needs before it will bill on it, so the count is verified "
            f"first"
        )
    elif overage_seats <= 0:
        action = "none"
        payable = Decimal("0")
        if billable_seats < commitment.seats:
            reasons.append(
                f"the customer used {billable_seats} seats against a "
                f"{commitment.seats} seat commitment, so there is no "
                f"overage and nothing to bill"
            )
        else:
            reasons.append(
                f"the customer used {billable_seats} seats against a "
                f"{commitment.seats} seat commitment, so there is nothing "
                f"to bill"
            )
    elif gross_overage < policy.minimum_churn_worth:
        action = "absorb"
        payable = Decimal("0")
        reasons.append(
            f"the overage of {_dollars(gross_overage)} is under the "
            f"{_dollars(policy.minimum_churn_worth)} the business thinks "
            f"is worth the conversation, so it is absorbed"
        )
    elif net_value <= 0:
        action = "absorb"
        payable = Decimal("0")
        reasons.append(
            f"the overage of {_dollars(gross_overage)} is worth no more than "
            f"the {_dollars(churn)} the customer is worth if they leave, "
            f"so billing it makes the business no better off"
        )
    elif overage_share(account, gross_overage) > policy.max_overage_share:
        action = "renegotiate"
        payable = Decimal("0")
        reasons.append(
            f"the overage is {_percent(overage_share(account, gross_overage))} "
            f"of the contract value, past the "
            f"{_percent(policy.max_overage_share)} the business will carry, "
            f"so the term is renegotiated rather than billed"
        )
    elif gross_overage >= policy.dispute_threshold:
        action = "escalate"
        payable = gross_overage
        reasons.append(
            f"the overage of {_dollars(gross_overage)} is over the "
            f"{_dollars(policy.dispute_threshold)} that can be sent as a "
            f"letter, so it goes to a person"
        )
    else:
        action = "invoice"
        payable = gross_overage

    if action == "invoice":
        reasons.append(
            f"the overage of {_dollars(gross_overage)} is worth "
            f"{_dollars(net_value)} after the churn it risks, so it is "
            f"billed"
        )
    elif action == "renegotiate":
        reasons.append(
            f"the customer is growing faster than the contract, which is a "
            f"good problem and is fixed by a new term rather than a bill"
        )

    return TrueUpPosition(
        account=account,
        analysis=analysis,
        committed_seats=commitment.seats,
        billable_seats=billable_seats,
        grace_seats=grace,
        overage_seats=overage_seats,
        lines=tuple(lines),
        gross_overage=_money(gross_overage),
        payable=_money(payable),
        churn_discount=_money(churn),
        net_value=_money(net_value),
        within_window=within_window,
        days_to_close=days_to_close,
        action=action,
        reasons=reasons,
    )


def overage_share(account: Account, gross_overage: Decimal) -> Decimal:
    """The overage as a share of the contract value.

    The contract value is the whole term, and the overage is a one-off
    at the end of it. Measuring the one-off against the whole term
    makes the share look smaller every time the term is longer, which
    is backwards: a three-year term with a big overage is exactly the
    account that needs renegotiating.
    """
    value = account.commitment.term_value
    if value <= 0:
        return Decimal("0")
    return gross_overage / value


def judge_portfolio(
    accounts: list[Account],
    usages: dict[str, Usage],
    policy: Policy,
    as_of: str = "",
) -> PortfolioPosition:
    """Work out the true-up across the whole book."""
    positions: list[TrueUpPosition] = []
    for account in accounts:
        usage = usages.get(account.account_id)
        if usage is None:
            continue
        positions.append(
            judge_account(account, usage, policy, as_of)
        )

    total_payable = sum((p.payable for p in positions), Decimal("0"))
    total_gross = sum((p.gross_overage for p in positions), Decimal("0"))
    total_absorbed = sum(
        (p.gross_overage for p in positions if p.action == "absorb"),
        Decimal("0"),
    )
    total_written_off = sum(
        (p.gross_overage for p in positions if p.action in ("write-off", "verify")),
        Decimal("0"),
    )
    # The churn discount is only money that is actually at risk on the
    # overages the business is going to bill. A churn discount on an
    # overage that is being absorbed, or written off, is a number that
    # is never weighed against anything, and putting it in the total
    # makes the book look riskier than it is.
    total_churn = sum(
        (p.churn_discount for p in positions if p.action == "invoice"),
        Decimal("0"),
    )
    # The net value counts only the overages that are going to be
    # billed. Adding up the net value of an overage that is written
    # off reports money the business is never going to see.
    total_net = sum(
        (p.net_value for p in positions if p.action in ("invoice", "escalate")),
        Decimal("0"),
    )

    reasons: list[str] = []
    if total_absorbed > 0:
        reasons.append(
            f"{_dollars(total_absorbed)} of overage is being absorbed rather "
            f"than billed, because chasing it is worth less than it costs"
        )
    if total_written_off > 0:
        reasons.append(
            f"{_dollars(total_written_off)} of overage cannot be billed at "
            f"all, because the window has closed or the count is not good "
            f"enough to bill on"
        )
    if total_churn > 0:
        reasons.append(
            f"{_dollars(total_churn)} of revenue is at risk across the book "
            f"if the overages are billed the wrong way"
        )
    escalations = [p for p in positions if p.action == "escalate"]
    if escalations:
        reasons.append(
            f"{len(escalations)} account(s) need a person rather than a "
            f"letter: "
            + ", ".join(p.account.name for p in escalations)
        )
    renegotiations = [p for p in positions if p.action == "renegotiate"]
    if renegotiations:
        reasons.append(
            f"{len(renegotiations)} account(s) have outgrown their "
            f"contract and need a new term: "
            + ", ".join(p.account.name for p in renegotiations)
        )
    verifies = [p for p in positions if p.action == "verify"]
    if verifies:
        reasons.append(
            f"{len(verifies)} account(s) have to have their seat count "
            f"verified before anything is billed: "
            + ", ".join(p.account.name for p in verifies)
        )

    return PortfolioPosition(
        positions=tuple(positions),
        total_payable=_money(total_payable),
        total_absorbed=_money(total_absorbed),
        total_written_off=_money(total_written_off),
        total_gross=_money(total_gross),
        total_churn_discount=_money(total_churn),
        total_net_value=_money(total_net),
        reasons=reasons,
    )
