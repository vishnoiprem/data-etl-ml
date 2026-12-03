"""The judgement: what each export is worth drawing back.

The engine answers one question per export: *is there duty that was
paid and can be got back?* Answering it needs five decisions, kept
separate because each has its own failure mode.

**1. Is there an import to draw back against?** A drawback claim names
the import whose duty is being refunded. Without one there is nothing
to claim, and a rate applied to nothing is still nothing.

**2. Was any duty paid on it?** An import that was relieved of duty
at the border carries no duty to draw back. That is a different fact
from having no import at all, and the page says which.

**3. Is the claim in time?** The window runs from the date the goods
left. A claim filed after the deadline is worth nothing, however
large the duty was, and it is said plainly rather than left as a
quiet zero.

**4. Is there enough duty left on the import to support this claim?**
The duty on an import can only be drawn back once. Two exports that
each claim the whole of the same import do not have twice the money:
the second one is claiming money that the first one has already
claimed. The tool says so and caps the claim, because a business that
files both will have the whole claim refused rather than just the
excess.

**5. Is it worth chasing?** The business's own threshold decides this,
and only this. It never decides whether duty was paid or whether a
claim exists.

The money is bounded twice, and both bounds matter:

- by the duty **actually paid** on the import. A business that was
  relieved of duty at the border has not paid it, and cannot draw it
  back. Using the rate instead of the bill over-promises by however
  much was relieved.
- by the **share** that went into this export. An import of a hundred
  units of which forty were exported supports a claim on forty units.

The scheme's own rate is applied after both bounds, not before: the
unused merchandise scheme refunds most of the duty rather than all of
it, and applying that to a figure that has not been bounded yet
over-promises in the wrong direction.
"""

from __future__ import annotations

from datetime import date, timedelta

from ddr.model import (
    SEVERITY_ORDER,
    Claim,
    DrawbackBasis,
    Export,
    Import,
    Policy,
    Recovery,
    Severity,
    Status,
)


#: The statuses that describe duty the business can go and get.
RECOVERABLE_STATUSES = (
    Status.RECOVERABLE,
    Status.RECOVERABLE_CLAIMED,
    Status.APPEALABLE,
    Status.APPEALABLE_APPEALED,
)

#: The statuses that describe duty already claimed. It is in flight, so
#: it is not money still to be won.
IN_FLIGHT_STATUSES = (Status.RECOVERABLE_CLAIMED, Status.APPEALABLE_APPEALED)


def _refund_rate_for(export: Export, policy: Policy) -> float:
    """The rate the scheme refunds at.

    The basis decides the rate, and the rate comes from the policy
    because the policy is where the business's own assumptions live.
    """
    if export.basis is DrawbackBasis.UNUSED_MERCHANDISE:
        return policy.unused_merchandise_rate
    return policy.manufacturing_rate


def _claim_deadline(export: Export, policy: Policy) -> date | None:
    """The last day a claim can be filed.

    The window runs from the date the goods left. Without an export
    date there is no window to run, so the claim cannot be late.
    """
    if export.exported_on is None:
        return None
    return export.exported_on + timedelta(days=policy.claim_window_days)


def _within_window(
    export: Export,
    claim: Claim | None,
    policy: Policy,
    today: date | None,
) -> bool:
    """Whether a claim can still be made, or was made in time.

    Two different questions, and both matter:

    - if a claim **was** filed, was it filed in time? A claim filed
      after the window closed will not be entertained.
    - if no claim **has** been filed, can one still be made? An export
      whose window has closed is money the business can no longer get,
      and telling it to file a claim would send it to work one that
      will be refused.

    Without a date to judge against there is no window to run, so the
    claim is treated as open. The shipment is real and the reader is
    better served by a number to check than by silence.
    """
    deadline = _claim_deadline(export, policy)
    if deadline is None:
        return True
    if claim is not None and claim.filed_on is not None:
        return claim.filed_on <= deadline
    if today is None:
        return True
    return today <= deadline


def _status_for(
    export: Export,
    claim: Claim | None,
    policy: Policy,
    today: date | None,
) -> Status:
    """Where the export stands.

    The order matters. An export with no import to draw back against is
    ``NO_SOURCE_IMPORT`` whatever else is true of it, because there is
    nothing to claim and saying otherwise would send the business to
    file a claim on goods that never had any duty in them.
    """
    if export.source_import is None:
        # There is no import to draw back against, so there is no
        # claim. Not an error: some exports use domestic inputs.
        return Status.NO_SOURCE_IMPORT

    if export.source_import.duty_paid <= 0.0:
        # The import carried no duty. There is nothing to draw back,
        # and saying "recoverable" would put a claim on the page for
        # money that does not exist.
        return Status.NO_DUTY_PAID

    if not _within_window(export, claim, policy, today):
        # The claim was filed after the window closed. The authority
        # will not entertain it, however large the duty was.
        return Status.EXPIRED

    if claim is None:
        # The goods were exported and the duty can be claimed back.
        return Status.RECOVERABLE

    if claim.allowed:
        # The money is already back.
        return Status.RECOVERED

    if claim.allowed is None:
        # A claim was filed and the authority has not decided it yet.
        # The money is in flight: it is not in the bank, and it is not
        # money still to be won either, because the claim is already
        # made.
        return Status.RECOVERABLE_CLAIMED

    if claim.appealed:
        return Status.APPEALABLE_APPEALED

    # A claim was filed and refused. It can be appealed.
    return Status.APPEALABLE


def _duty_claimed_for(export: Export) -> float:
    """The duty being asked for, before the scheme's rate.

    This is the duty actually paid on the import, times the share of
    the import that went into this export. It is bounded twice, and
    both bounds matter:

    - by the duty **paid**. A business that was relieved of duty at
      the border has not paid it and cannot draw it back. Using the
      rate instead of the bill over-promises by whatever was relieved.
    - by the **share**. An import of a hundred units of which forty
      were exported supports a claim on forty units.

    The share is also capped at the whole import. A share above one
    would let an export draw back more duty than was ever paid on the
    import it names.
    """
    source = export.source_import
    if source is None:
        return 0.0

    share = min(1.0, max(0.0, export.share_used))
    return max(0.0, source.duty_paid) * share


def _duty_allowed_for(export: Export, duty_claimed: float, remaining: float) -> tuple[float, float]:
    """The duty that may be asked for, and the excess that may not.

    The duty on an import can only be drawn back once. Two exports
    that each claim the whole of the same import do not have twice
    the money between them: the second one is claiming money the
    first has already claimed.

    The duty is treated as a pool, and each export takes from it in
    the order the exports appear. The first claim on an import takes
    what it asks for; a later claim finds less left, and what it
    cannot have is reported as an over-claim rather than quietly
    dropped.

    Dropping it quietly would be worse than the double count, because
    the business would file a claim that did not add up and would have
    the whole of it refused rather than just the excess.
    """
    if duty_claimed <= 0.0:
        return 0.0, 0.0
    allowed = min(duty_claimed, max(0.0, remaining))
    return allowed, duty_claimed - allowed


def _duty_recoverable_for(export: Export, duty_allowed: float, policy: Policy) -> float:
    """The duty that comes back after the scheme's rate.

    The unused merchandise scheme refunds most of the duty rather than
    all of it. The retention is the authority's rule, so it is applied
    here and not folded into the bound above, where it would be
    invisible.
    """
    return max(0.0, duty_allowed) * _refund_rate_for(export, policy)


def _net_recovery_for(duty_recoverable: float, policy: Policy) -> float:
    """What the business can actually bank.

    Two things come between the duty that comes back and the money: the
    cost of the work of claiming it, and the share of claims that are
    allowed. A recovery that costs more than it returns is not a
    recovery, and neither is one that is unlikely to be allowed.
    """
    if duty_recoverable <= 0.0:
        return 0.0
    net = (duty_recoverable - policy.recovery_cost) * policy.recovery_rate
    return max(0.0, net)


def _severity_for(status: Status, net_recovery: float, policy: Policy) -> Severity:
    """How much it matters.

    Severity is about the money that can actually be recovered, not
    about the gross figure. A duty of eight thousand that costs seven
    thousand to chase is worth less than a duty of one thousand that
    costs nothing, and the page should say so.

    The bands are the policy's own. They are not built out of the
    minimum recovery value by multiplication, because that would mean
    that raising the threshold for the small cases also raised the bar
    for the worst ones.
    """
    if status not in RECOVERABLE_STATUSES:
        return Severity.NONE
    if net_recovery <= 0.0:
        return Severity.NONE
    if net_recovery >= policy.critical_recovery_value > 0.0:
        return Severity.CRITICAL
    if net_recovery >= policy.high_recovery_value > 0.0:
        return Severity.HIGH
    if net_recovery >= policy.medium_recovery_value > 0.0:
        return Severity.MEDIUM
    return Severity.LOW


def _worth_acting(status: Status, net_recovery: float, policy: Policy) -> bool:
    """Whether this claim is worth the work of chasing.

    The policy's threshold decides this, and only this. It never
    decides whether duty was paid or whether a claim exists -- a claim
    can be worth money that is too small to be worth claiming, and the
    two facts are separate.
    """
    if status not in RECOVERABLE_STATUSES:
        return False
    if net_recovery <= 0.0:
        return False
    return net_recovery >= policy.minimum_recovery_value


def _reason_for(
    export: Export,
    claim: Claim | None,
    status: Status,
    policy: Policy,
) -> str:
    """Why it is what it is, in a sentence.

    The reason describes **this** export's figures, not the typical
    one. The share that went into the export and the duty that was
    paid on the import are what the money turns on, and a reader
    checking the claim will check them.
    """
    source = export.source_import

    if source is None:
        return (
            "This export does not name an import, so there is no duty to draw back "
            "against."
        )

    if status is Status.NO_DUTY_PAID:
        return (
            f"No duty was paid on the import of {source.description}, so there is "
            "nothing to draw back."
        )

    if status is Status.EXPIRED:
        deadline = _claim_deadline(export, policy)
        if claim is not None and claim.filed_on is not None and deadline is not None:
            return (
                f"The claim was filed on {claim.filed_on.isoformat()}, after the window "
                f"closed on {deadline.isoformat()}, so the duty cannot be drawn back."
            )
        if deadline is not None:
            return (
                f"The window for claiming this drawback closed on "
                f"{deadline.isoformat()} and no claim was made, so the duty "
                "cannot be drawn back."
            )
        return (
            "The window for claiming this drawback has closed, so the duty cannot be "
            "drawn back."
        )

    if status is Status.RECOVERED:
        return (
            "The drawback was claimed and allowed. The duty has been refunded and "
            "there is nothing to get back."
        )

    if status is Status.APPEALABLE:
        reason = claim.refusal_reason if claim is not None else ""
        base = "The drawback was claimed and refused, so it can be appealed."
        if reason:
            return f"{base} The refusal was: {reason}"
        return base

    if status is Status.APPEALABLE_APPEALED:
        return (
            "The drawback was claimed and refused. The refusal has been appealed and "
            "the appeal is in flight."
        )

    if status is Status.RECOVERABLE_CLAIMED:
        return (
            "The goods were exported and the duty can be drawn back. A claim has been "
            "filed and is in flight."
        )

    return (
        f"The goods were exported and the duty paid on the import was "
        f"{source.duty_paid:,.2f}. "
        f"{_share_sentence(export)}"
    )


def _share_sentence(export: Export) -> str:
    """What share of the import went into this export, in words.

    A claim is made on a quantity, and a reader checking it needs to
    know the quantity. Saying it plainly beats leaving it to be
    inferred from two numbers.
    """
    share = min(1.0, max(0.0, export.share_used))
    if share >= 1.0:
        return "The whole of the import went into this export."
    percent = share * 100.0
    return (
        f"{percent:.1f} per cent of the import went into this export, so the "
        "claim is made on that share of the duty."
    )


def _action_for(
    export: Export,
    claim: Claim | None,
    status: Status,
    duty_claimed: float,
    duty_allowed: float,
    over_claimed: float,
    duty_recoverable: float,
    net_recovery: float,
    worth_acting: bool,
) -> str:
    """What to do about it."""
    if status is Status.NO_SOURCE_IMPORT:
        return "Nothing to do. There is no duty to draw back."
    if status is Status.NO_DUTY_PAID:
        return (
            "Nothing to do. No duty was paid on the import, so there is nothing "
            "to draw back."
        )
    if status is Status.RECOVERED:
        return "Nothing to do. Keep the claim on file in case the refund is checked."
    if status is Status.EXPIRED:
        if claim is not None and claim.filed_on is not None:
            return (
                "Nothing to do. The claim was filed too late, and the duty "
                "cannot be drawn back."
            )
        return (
            "Nothing to do. The window for claiming this drawback has closed, "
            "and no claim was made in time."
        )
    if status is Status.APPEALABLE:
        return (
            "Appeal the refusal of the drawback claim, and gather the import and "
            "export evidence the appeal will ask for."
        )
    if status is Status.APPEALABLE_APPEALED:
        return (
            f"Chase the appeal already made. Set aside {net_recovery:,.2f} if it is "
            "allowed."
        )
    if status is Status.RECOVERABLE_CLAIMED:
        return (
            f"Chase the claim already filed. Set aside {net_recovery:,.2f} if it is "
            "allowed."
        )

    parts: list[str] = []
    if over_claimed > 0.0:
        parts.append(
            f"Do not claim the {over_claimed:,.2f} of this export's duty: the "
            "import it draws on does not have that much duty left, and filing a "
            "claim that "
            "does not add up risks the whole of it being refused. "
        )
    if not worth_acting:
        parts.append(
            f"The duty that comes back is {duty_recoverable:,.2f}, but that is below "
            "the threshold for the work of claiming it, so it is not worth chasing."
        )
        return " ".join(parts)

    basis = (
        "unused merchandise"
        if export.basis is DrawbackBasis.UNUSED_MERCHANDISE
        else "manufacturing"
    )
    parts.append(
        f"File the {basis} drawback claim and set aside {net_recovery:,.2f} if it is "
        f"allowed. The duty being claimed is {duty_allowed:,.2f}."
    )
    return " ".join(parts)


def _recovery_for(
    export: Export,
    claim: Claim | None,
    policy: Policy,
    status: Status,
    duty_allowed: float,
    over_claimed: float,
) -> Recovery:
    """Work out where one export stands.

    The status is worked out by the caller, because the duty on an
    import has to be allocated between the exports that draw on it, and
    that allocation depends on which of them can still make a claim.
    """
    source = export.source_import

    duty_paid = source.duty_paid if source is not None else 0.0
    refund_rate = _refund_rate_for(export, policy)

    duty_claimed = _duty_claimed_for(export)
    duty_recoverable = _duty_recoverable_for(export, duty_allowed, policy)
    net_recovery = _net_recovery_for(duty_recoverable, policy)

    if status is Status.EXPIRED:
        # The claim was filed too late, so the authority will not
        # entertain it. The duty was real and the figure is worth
        # knowing, but no money comes of it: the business is not going
        # to get it back, and a recovery figure that says otherwise
        # sends it to work a claim that cannot succeed.
        net_recovery = 0.0

    severity = _severity_for(status, net_recovery, policy)
    worth_acting = _worth_acting(status, net_recovery, policy)

    return Recovery(
        export=export,
        status=status,
        severity=severity,
        duty_paid=duty_paid,
        duty_claimed=duty_claimed,
        duty_allowed=duty_allowed,
        over_claimed=over_claimed,
        duty_recoverable=duty_recoverable,
        net_recovery=net_recovery,
        worth_acting=worth_acting,
        submitted=claim is not None,
        refund_rate=refund_rate,
        reason_text=_reason_for(export, claim, status, policy),
        action_text=_action_for(
            export,
            claim,
            status,
            duty_claimed,
            duty_allowed,
            over_claimed,
            duty_recoverable,
            net_recovery,
            worth_acting,
        ),
    )


def assess(
    exports: tuple[Export, ...],
    policy: Policy,
    claims: dict[str, Claim] | None = None,
) -> tuple[Recovery, ...]:
    """Work out where every export stands.

    The claims are keyed by export id, because a claim names the
    export it was made on. The order of the returned recoveries is the
    order of the exports, so a reader can match a row on the page to a
    row in the file.
    """
    claims = claims or {}
    today = policy.as_at

    # What is left of each import's duty, as the exports are worked
    # through in order.
    remaining: dict[int, float] = {}

    # First pass: where each export stands, before the duty on the
    # imports is allocated between them.
    statuses = [
        _status_for(export, claims.get(export.export_id), policy, today)
        for export in exports
    ]

    # The duty is allocated in two passes. The exports that can still
    # make a claim are served first, in the order they were given, and
    # only then does an export whose window has closed take what is
    # left. A closed window therefore never takes duty from a live
    # claim: the live claim is the one that can still be made, and it
    # has first call on the money.
    allocations: dict[int, tuple[float, float]] = {}

    def draw(index: int, status: Status) -> tuple[float, float]:
        """Take this export's share of its import's duty, if any is left."""
        export = exports[index]
        source = export.source_import
        if source is None or status is Status.NO_DUTY_PAID:
            return 0.0, 0.0
        key = id(source)
        if key not in remaining:
            remaining[key] = max(0.0, source.duty_paid)
        duty_claimed = _duty_claimed_for(export)
        duty_allowed, over_claimed = _duty_allowed_for(
            export, duty_claimed, remaining[key]
        )
        remaining[key] = max(0.0, remaining[key] - duty_allowed)
        return duty_allowed, over_claimed

    for index, status in enumerate(statuses):
        if status is not Status.EXPIRED:
            allocations[index] = draw(index, status)

    for index, status in enumerate(statuses):
        if status is Status.EXPIRED:
            allocations[index] = draw(index, status)

    recoveries: list[Recovery] = []

    for index, (export, status) in enumerate(zip(exports, statuses)):
        duty_allowed, over_claimed = allocations[index]
        recoveries.append(
            _recovery_for(
                export,
                claims.get(export.export_id),
                policy,
                status,
                duty_allowed,
                over_claimed,
            )
        )

    return tuple(recoveries)


def total_recoverable(recoveries: tuple[Recovery, ...]) -> float:
    """The money the business can bank across the book.

    Only money that is still to be won. A claim already filed is in
    flight, and counting it here would tell the business to expect it
    twice.
    """
    return sum(
        recovery.net_recovery
        for recovery in recoveries
        if recovery.worth_acting and recovery.status not in IN_FLIGHT_STATUSES
    )


def total_in_flight(recoveries: tuple[Recovery, ...]) -> float:
    """The money that has been claimed and is being chased."""
    return sum(
        recovery.net_recovery
        for recovery in recoveries
        if recovery.status in IN_FLIGHT_STATUSES
    )


def total_claimed(recoveries: tuple[Recovery, ...]) -> float:
    """The duty that has been claimed across the book.

    This is the money the business has actually asked for: a claim
    that was filed and is being chased, or one that was refused and
    can be appealed. A duty that could be claimed but has not been
    claimed is not in this figure, because nothing has been asked for
    it yet.
    """
    return sum(
        recovery.duty_allowed
        for recovery in recoveries
        if recovery.status in (
            Status.RECOVERED,
            *IN_FLIGHT_STATUSES,
            Status.APPEALABLE,
        )
    )


def total_over_claimed(recoveries: tuple[Recovery, ...]) -> float:
    """The duty that has been claimed twice across the book.

    This is a claim the authority will not allow, and it is reported
    separately so that a liability is never hidden behind a recovery
    figure.
    """
    return sum(recovery.over_claimed for recovery in recoveries)


def worst_severity(recoveries: tuple[Recovery, ...]) -> Severity:
    """The worst severity in the book."""
    if not recoveries:
        return Severity.NONE
    return min(
        (recovery.severity for recovery in recoveries),
        key=lambda severity: SEVERITY_ORDER[severity],
    )
