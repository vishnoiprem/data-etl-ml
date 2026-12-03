"""The judgement.

Which change orders are safe to approve, which are not, what each one is
worth, and what the business should do about each of them.

The money on a change order comes from four places, and it is worth
being clear about which is which before the code starts, because most
of the defects in this file come from mixing them up.

**The recoverable money** is money the owner has paid, or is about to
pay, that it need not have. It is the excess markup, the duplicated
scope, the part of a negotiated rate that breaks the contract's
ceiling, and the share of a saving that was not passed back. Nothing
else is recoverable.

**Recoverability turns on authorisation.** A recovery is money the
owner can still get back, and the owner can only get money back off a
change it could have paid for in the first place. A change nobody
authorised in writing is not one the contract pays for, so the owner
was never going to pay the excess on it and there is nothing to get
back -- however much the parties happen to be disputing it. A dispute
about the price of a change the owner *did* authorise is a different
thing entirely: that is a genuine argument about money, and the money
on the change is recoverable.

**The money that must not be paid** is money on a change order that
cannot be paid as a change order at all, because nobody authorised it
in writing, or because it was raised after the contract was complete.
It is not recoverable: the owner has not paid it and must not, so
there is nothing to get back. It is a different number and it never
adds to the recoverable one.

**The money already paid** on a change order that has been paid is not
owed and not recoverable. It is behind the business. Charging a
recovered amount on it would be money from the same change order
counted twice, once as a recovery and once as still owed.

**The amount at stake** is the recoverable money plus the money that
must not be paid. Both are money that moves, and they mean the same
thing on every change order, so the severity can be cut on them and a
reader can compare two change orders by them.

The other thing worth being clear about is that the money findings --
excess markup, duplicated scope, a rate above the contract's, and a
saving kept back -- are different ways of over-charging for the *same
line of work*. A line that is both a duplicate and over-marked is not
two problems worth the sum of both; it is one line that is priced too
high. So the recoverable money for a line is the **largest** of them,
not the sum. Adding them up would count the same money twice.
"""

from __future__ import annotations

from cho.model import (
    Book,
    ChangeAssessment,
    ChangeLine,
    ChangeOrder,
    CoStatus,
    Contract,
    ContractLine,
    Finding,
    FindingKind,
    Payability,
    Policy,
    Severity,
    Verdict,
)

#: The severities, worst first.
_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.NONE: 4,
}

#: Words that say nothing about which piece of work is meant. They are
#: dropped before two descriptions are compared, so that "the slab to
#: the lobby" and "slab to lobby" are the same piece of work.
_STOP_WORDS = {
    "the",
    "a",
    "an",
    "of",
    "to",
    "and",
    "for",
    "in",
    "on",
    "at",
    "by",
    "with",
    "additional",
    "extra",
    "works",
    "work",
    "item",
}

#: The money findings. A line can trip more than one of them, and they
#: are alternative measures of the same over-charge, so only the
#: largest is counted.
_MONEY_FINDINGS = (
    FindingKind.EXCESS_MARKUP,
    FindingKind.DUPLICATE_SCOPE,
    FindingKind.ABOVE_CONTRACT_RATE,
    FindingKind.ABOVE_CEILING,
    FindingKind.SAVING_NOT_SHARED,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _rate(value: float) -> str:
    """A rate, as a percentage."""
    return f"{value * 100:.1f}%"


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a change order is worth worrying about.

    The band is cut on the **money at stake**, which is the recoverable
    money plus the money that must not be paid. This is worth being
    explicit about, because the markup rate looks like the more obvious
    thing to band on and it is the wrong one.

    A markup rate is a small percentage of the change by construction
    -- ten per cent of a change is ten per cent of the change, whether
    the change is five thousand or five hundred thousand. Band on the
    rate and every change order on the book comes out in the same band
    and the band is measuring the contract's markup schedule rather
    than the size of the problem. A five per cent markup on a large
    change is a lot of money; a fifty per cent markup on a small one is
    not.

    What matters is how much money is in trouble, so that is what the
    band is cut on.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _line_cost(line: ChangeLine) -> float:
    """What a line of work costs before any markup."""
    return line.quantity * line.unit_rate


def _scope_key(text: str) -> str:
    """A scope description reduced to its significant words.

    Two descriptions that name the same work produce the same key, so
    that a change order can be matched against the contract's lines
    even where the wording is not identical. The words come out in
    alphabetical order, so the order they were written in does not
    matter.
    """
    cleaned = "".join(
        ch.lower() if ch.isalnum() else " " for ch in text
    ).split()
    kept = [word for word in cleaned if word not in _STOP_WORDS]
    return " ".join(sorted(kept))


def _contract_line_for(
    contract: Contract,
    description: str,
) -> ContractLine | None:
    """The contract line a change line asks for again, if there is one.

    The match is on the significant words of the two descriptions, and
    it is an **exact** match on them. That is deliberate. A looser
    match -- one that says "if the shared words are the whole of the
    shorter description" -- would treat "balustrade to stair core
    fixings replacement" as the same work as "balustrade to stair
    core", and those are not the same work: the first is new material
    against the same balustrade, and the second is the balustrade
    itself. A tool that cannot tell those apart will call every
    variation on a contract item a duplicate and the owner will stop
    believing it.
    """
    wanted = _scope_key(description)
    if not wanted:
        return None
    for contract_line in contract.lines:
        if _scope_key(contract_line.scope_item) == wanted:
            return contract_line
    return None


def _excess_markup_finding(
    contract: Contract,
    line: ChangeLine,
) -> Finding | None:
    """The markup on one line that the contract does not allow.

    The excess is the part the owner can recover, and it is worked out
    as the difference between the rate applied and the rate allowed,
    applied to the cost base. It is not the whole markup: the whole
    markup includes the part the contract does allow, and reporting
    that as recoverable overstates the recovery by exactly the allowed
    portion.

    The rate the contract allows is the rate for **this line's
    category**. A contract with a lower labour markup and a higher
    equipment markup has to be read that way, and a tool that applies
    one rate to every category is telling the owner something the
    contract does not say.
    """
    allowed = contract.markup_for(line.category)
    base = _line_cost(line)

    if allowed is None:
        # The contract says nothing about markups on this category, so
        # any markup on it is outside the contract altogether. The
        # whole of it is the excess, because none of it was allowed.
        excess = base * line.markup_applied
        if excess <= 0.0:
            return None
        return Finding(
            kind=FindingKind.EXCESS_MARKUP,
            reason_text=(
                f"The line for {line.description} is {line.category.name} "
                f"work, and the contract does not allow a markup on "
                f"{line.category.name} at all. The markup applied to it "
                f"is {_rate(line.markup_applied)}, which is "
                f"{_money(excess)} on top of {_money(base)} of work."
            ),
            action_text=(
                f"Approve the work at {_money(base)} with no markup on "
                f"it. The whole {_money(excess)} of markup is outside "
                f"the contract and can be taken off."
            ),
            amount=excess,
            subject_amount=base,
        )

    if line.markup_applied <= allowed:
        return None

    excess = base * (line.markup_applied - allowed)
    return Finding(
        kind=FindingKind.EXCESS_MARKUP,
        reason_text=(
            f"The line for {line.description} is {line.category.name} "
            f"work and carries a markup of {_rate(line.markup_applied)}. "
            f"The contract allows {_rate(allowed)} on "
            f"{line.category.name}, so the markup is {_money(excess)} "
            f"above what the contract allows, on {_money(base)} of work."
        ),
        action_text=(
            f"Approve the work at {_money(base)} plus the {_rate(allowed)} "
            f"the contract allows. {_money(excess)} of the markup can be "
            f"taken off."
        ),
        amount=excess,
        subject_amount=base,
    )


def _duplicate_scope_finding(
    contract: Contract,
    line: ChangeLine,
) -> Finding | None:
    """A line of work the contract already pays for.

    The original scope is the yardstick. Where a change order asks for
    the same work the contract already pays for, at the contract's own
    rate or below, the owner is being asked to pay twice for the same
    work.

    A line priced *above* the contract's rate is not a duplicate: the
    owner is not paying twice for the work, it is paying more for it.
    That is a different finding with a different number, and calling
    it a duplicate as well would count the same money twice.
    """
    contract_line = _contract_line_for(contract, line.description)
    if contract_line is None:
        return None

    base = _line_cost(line)
    contract_cost = contract_line.quantity * contract_line.unit_rate
    # What the owner pays on this change for the same work, so that a
    # line priced under the contract's rate is compared like for like.
    priced = base * (1.0 + line.markup_applied)
    if line.unit_rate > contract_line.unit_rate:
        # The owner is paying *more* for the work than the contract
        # did. That is not paying twice for it: it is a rate increase
        # on work the contract already covers, and it is a different
        # finding with a different number. Calling it a duplicate as
        # well would count the same money twice.
        return None
    if priced < contract_cost:
        # The owner is paying less on the change than the contract
        # charged for the same work. That is a saving, and it is not a
        # duplication: the owner is not paying twice. Calling it a
        # duplicate would put a recovery on the book where there is
        # none, and would take the eye off the saving.
        return None

    # What the owner would pay again for work it has already paid
    # for. Where the change covers more of the work than the contract
    # did, only the part the contract covered is the duplicate; the
    # rest is new work and is not.
    duplicate = min(priced, contract_cost) if contract_cost > 0.0 else priced
    if duplicate <= 0.0:
        return None
    return Finding(
        kind=FindingKind.DUPLICATE_SCOPE,
        reason_text=(
            f"The contract already pays for {contract_line.scope_item} at "
            f"{_money(contract_line.unit_rate)} per {contract_line.unit}, "
            f"and this change order asks for {line.description} again. "
            f"The owner would be paying for the same work twice, "
            f"{_money(duplicate)} of it."
        ),
        action_text=(
            f"Strike {line.description} out of this change order, or "
            f"price it at only what it adds to the work the contract "
            f"already covers."
        ),
        amount=duplicate,
        subject_amount=base,
    )


def _above_contract_rate_finding(
    contract: Contract,
    line: ChangeLine,
    policy: Policy,
) -> Finding | None:
    """A line priced materially above the contract's own unit rate.

    A change priced a little above the contract's rate is not worth an
    argument. What matters is the size of the difference in money,
    which is what the materiality threshold is cut on. A threshold cut
    on the *rate* would say the same thing about every line on the
    book: a five per cent difference on a small line is nothing and
    the same five per cent on a large one is a great deal.

    This is the weaker of the two rate findings. Where the line
    breaches the ceiling the contract sets on a negotiated rate, that
    is the stronger statement and it is the one that is reported, so
    that the two are not counting the same money twice.
    """
    contract_line = _contract_line_for(contract, line.description)
    if contract_line is None:
        return None

    ceiling_rate = contract_line.unit_rate * policy.negotiated_rate_ceiling
    if line.unit_rate > ceiling_rate:
        # The ceiling has been breached. That is the finding, and it
        # carries the money.
        return None

    difference = (line.unit_rate - contract_line.unit_rate) * line.quantity
    if difference <= policy.rate_query_threshold:
        return None

    return Finding(
        kind=FindingKind.ABOVE_CONTRACT_RATE,
        reason_text=(
            f"The line for {line.description} is priced at "
            f"{_money(line.unit_rate)} per unit where the contract pays "
            f"{_money(contract_line.unit_rate)}. Over {line.quantity} "
            f"units that is {_money(difference)} more than the "
            f"contract's own rate."
        ),
        action_text=(
            f"Price the line at the contract's rate of "
            f"{_money(contract_line.unit_rate)} and ask the contractor to "
            f"justify the difference."
        ),
        amount=difference,
        subject_amount=_line_cost(line),
    )


def _above_ceiling_finding(
    contract: Contract,
    line: ChangeLine,
    policy: Policy,
) -> Finding | None:
    """A negotiated rate above the ceiling the contract allows.

    The contract says how high a rate may be negotiated to. Anything
    above that ceiling was not a negotiated rate at all: it is the
    contractor's own price, and the part above the ceiling is money
    the owner did not agree to pay.

    This is a hard limit rather than a question of materiality, so it
    fires however small the difference is.
    """
    contract_line = _contract_line_for(contract, line.description)
    if contract_line is None:
        return None

    ceiling_rate = contract_line.unit_rate * policy.negotiated_rate_ceiling
    if line.unit_rate <= ceiling_rate:
        return None

    excess = (line.unit_rate - ceiling_rate) * line.quantity
    if excess <= 0.0:
        return None

    return Finding(
        kind=FindingKind.ABOVE_CEILING,
        reason_text=(
            f"The line for {line.description} is negotiated at "
            f"{_money(line.unit_rate)} per unit. The contract says a "
            f"negotiated rate may not be more than "
            f"{_rate(policy.negotiated_rate_ceiling)} above the "
            f"contract's own rate of {_money(contract_line.unit_rate)}, "
            f"which is {_money(ceiling_rate)}. The part above that is "
            f"{_money(excess)}."
        ),
        action_text=(
            f"Price the line at no more than {_money(ceiling_rate)} per "
            f"unit, or get the owner's agreement to the higher rate in "
            f"writing before it is approved."
        ),
        amount=excess,
        subject_amount=_line_cost(line),
    )


def _saving_not_shared_finding(
    contract: Contract,
    line: ChangeLine,
) -> Finding | None:
    """A saving below the contract's rate that the owner did not get.

    Sometimes a change is cheaper than the contract's own rate, because
    a supplier has come in under it. The contract says the owner shares
    in that saving. If the change carries less markup than the contract
    allows, the whole of the saving has gone to the contractor and the
    owner has been left with nothing.

    The money the owner is due is the share of the saving that the
    contract's markup represents.
    """
    contract_line = _contract_line_for(contract, line.description)
    if contract_line is None:
        return None
    if line.unit_rate >= contract_line.unit_rate:
        return None

    allowed = contract.markup_for(line.category)
    if allowed is None:
        return None
    if line.markup_applied >= allowed:
        # The owner is carrying the contract's own markup, so the
        # saving has been shared. Nothing to recover.
        return None

    saving = (contract_line.unit_rate - line.unit_rate) * line.quantity
    share = saving * (allowed - line.markup_applied)
    if share <= 0.0:
        return None

    return Finding(
        kind=FindingKind.SAVING_NOT_SHARED,
        reason_text=(
            f"The line for {line.description} is priced at "
            f"{_money(line.unit_rate)} per unit where the contract pays "
            f"{_money(contract_line.unit_rate)}, a saving of "
            f"{_money(saving)}. The contract shares that saving with "
            f"the owner through the {_rate(allowed)} markup, but this "
            f"line carries only {_rate(line.markup_applied)}, so "
            f"{_money(share)} of the saving has been kept back."
        ),
        action_text=(
            f"Add the {_rate(allowed)} the contract allows to the "
            f"reduced rate, so the owner takes its share of the saving "
            f"of {_money(share)}."
        ),
        amount=share,
        subject_amount=_line_cost(line),
    )


def _line_findings(
    contract: Contract,
    change_order: ChangeOrder,
    policy: Policy,
) -> list[Finding]:
    """Everything wrong with the lines of a change order.

    The money findings are worked out line by line, because they are
    ways of over-charging for the same line of work. Where a line
    trips more than one of them, the recoverable money for that line
    is the **largest** of them, not their sum: they are alternative
    measures of the same over-charge, and adding them up would count
    the same money twice.
    """
    findings: list[Finding] = []
    for line in change_order.lines:
        money = [
            finding
            for finding in (
                _excess_markup_finding(contract, line),
                _duplicate_scope_finding(contract, line),
                _above_contract_rate_finding(contract, line, policy),
                _above_ceiling_finding(contract, line, policy),
                _saving_not_shared_finding(contract, line),
            )
            if finding is not None
        ]
        if not money:
            continue
        largest = max(money, key=lambda finding: finding.amount)
        for finding in money:
            if finding is largest:
                findings.append(finding)
            else:
                # The finding is still worth telling the reader about,
                # but it is not money on top of the largest one.
                findings.append(
                    Finding(
                        kind=finding.kind,
                        reason_text=finding.reason_text,
                        action_text=finding.action_text,
                        amount=0.0,
                        subject_amount=finding.subject_amount,
                    )
                )
    return findings


def _payability(
    contract: Contract,
    change_order: ChangeOrder,
    paid_amount: float,
) -> Payability:
    """Whether a change order can be paid at all.

    This is a question about paperwork and the calendar, not about
    price. It is asked before any of the money is worked out, because
    a change that cannot be paid has no recoverable money in it: the
    owner was never going to pay it, so there is nothing to get back.
    """
    if paid_amount > 0.0 or change_order.status is CoStatus.PAID:
        # It has been paid. Whatever is wrong with it, the money has
        # gone, and nothing about it is still owed.
        return Payability.ALREADY_PAID

    if (
        contract.completion_date is not None
        and change_order.submitted_on > contract.completion_date
    ):
        # The contract was finished before this was raised. That is
        # not a change order at all -- it is a claim for extra money,
        # and it has to be settled on that footing. This is asked
        # before the status is looked at, because a claim that the
        # parties happen to be disputing is still a claim and not a
        # change order.
        return Payability.A_CLAIM

    if change_order.status is CoStatus.DISPUTED:
        return Payability.DISPUTED

    if not change_order.is_authorised:
        if change_order.status is CoStatus.EXECUTED:
            # The work has been done and nobody authorised it. That is
            # not a change order the owner can be asked to pay for; it
            # is a claim by the contractor, and it is very likely to
            # be a dispute. It is handled as a dispute rather than as
            # a change awaiting authorisation, because the owner
            # cannot get authorisation now -- the work is done.
            #
            # It is worth being clear that this is a statement about
            # the paperwork and not about the money. The money on it
            # is decided by authorisation, further down, and a change
            # nobody authorised has no recoverable money on it however
            # the parties feel about it.
            return Payability.DISPUTED
        return Payability.NOT_PAYABLE

    return Payability.PAYABLE


def _change_order_value(change_order: ChangeOrder) -> float:
    """What a change order is worth as priced, where it can be.

    A change with lines uses those lines. A lump sum with no lines has
    its value from its quantity and rate. A change with neither has no
    priced value at all, and saying so is better than saying zero,
    which would look like a change that costs nothing.
    """
    if change_order.lines:
        total = 0.0
        for line in change_order.lines:
            total += _line_cost(line) * (1.0 + line.markup_applied)
        return total
    if (
        change_order.quantity is not None
        and change_order.unit_rate is not None
    ):
        return change_order.quantity * change_order.unit_rate
    return 0.0


def _not_payable_amount(
    change_order: ChangeOrder,
    payability: Payability,
) -> float:
    """The money on a change order that must not be paid.

    This is money the owner should not hand over. It is not money the
    owner has paid and can get back, and the two must not be added
    together or the same change order appears twice on the book.
    """
    if payability not in (Payability.NOT_PAYABLE, Payability.A_CLAIM):
        return 0.0
    return _change_order_value(change_order)


def _verdict_for(
    findings: tuple[Finding, ...],
    payability: Payability,
    is_authorised: bool,
) -> Verdict:
    """What the business should do about a change order.

    The order here matters. A change that cannot be paid at all is
    answered first, because there is no point working out what to do
    about its price when it is not going to be paid.

    The dispute is answered next, and it is answered differently
    depending on whether the owner ever authorised the change. A
    dispute about the price of a change the owner did authorise is a
    genuine argument about money, and the business can put it. A
    dispute about a change nobody authorised is not an argument about
    price at all: the contract does not pay for it, so it has to be
    settled as the contractor's claim for its cost.
    """
    if payability is Payability.A_CLAIM:
        return Verdict.SETTLE_AS_CLAIM
    if payability is Payability.NOT_PAYABLE:
        return Verdict.GET_AUTHORISATION
    if payability is Payability.ALREADY_PAID:
        # The money has gone. There is nothing left to approve and
        # nothing left to recover, so the verdict says so rather than
        # telling the reader to strike a markup off a change that has
        # already been settled.
        return Verdict.ALREADY_SETTLED
    if payability is Payability.DISPUTED:
        if is_authorised:
            # The owner authorised the change and the parties now
            # disagree about what it costs. That is an argument the
            # business can have about money, and the money on the
            # change is recoverable.
            return Verdict.CHALLENGE_DUPLICATION
        # Nobody authorised it. The contract does not pay for it, so
        # the contractor's claim for the work is what has to be
        # settled.
        return Verdict.SETTLE_AS_CLAIM

    kinds = {finding.kind for finding in findings}
    if FindingKind.DUPLICATE_SCOPE in kinds:
        return Verdict.CHALLENGE_DUPLICATION
    if FindingKind.EXCESS_MARKUP in kinds:
        return Verdict.REJECT_EXCESS_MARKUP
    if FindingKind.ABOVE_CEILING in kinds:
        return Verdict.APPROVE_AT_CONTRACT_RATE
    if FindingKind.ABOVE_CONTRACT_RATE in kinds:
        return Verdict.APPROVE_AT_CONTRACT_RATE
    if FindingKind.SAVING_NOT_SHARED in kinds:
        return Verdict.APPROVE_AT_CONTRACT_RATE
    if not findings:
        return Verdict.NO_ACTION
    return Verdict.APPROVE_AS_PRICED


def assess_change_order(
    contract: Contract,
    change_order: ChangeOrder,
    paid_amount: float,
    policy: Policy,
) -> ChangeAssessment:
    """Work out what is wrong with a change order and what to do."""
    if change_order.contract_id != contract.contract_id:
        # The change order names a different contract from the one it
        # is being read against. Everything this tool knows about a
        # contract -- its rates, its markup table, the scope it
        # already pays for -- belongs to *that* contract, so reading
        # this change order against it would produce findings about
        # work that has nothing to do with this contract. A duplicate
        # of ten thousand pounds against unrelated scope is a false
        # statement, and a false statement about money is the worst
        # kind this tool can make.
        #
        # So the change order is reported for what it is: a row
        # filed against the wrong contract. It is not priced, and it
        # carries no money, because none of the money on it can be
        # worked out from this contract.
        return ChangeAssessment(
            change_order=change_order,
            findings=(
                Finding(
                    kind=FindingKind.WRONG_CONTRACT,
                    reason_text=(
                        f"This change order names contract "
                        f"{change_order.contract_id}, but it is on a book "
                        f"for contract {contract.contract_id}. The rates, "
                        f"the markup and the scope of this contract say "
                        f"nothing about work raised on another one, so "
                        f"this change order has not been priced here."
                    ),
                    action_text=(
                        f"Put this change order on the right contract's "
                        f"book, or check whether the contract reference "
                        f"on it is wrong."
                    ),
                    amount=0.0,
                    subject_amount=0.0,
                ),
            ),
            payability=Payability.NOT_PAYABLE,
            verdict=Verdict.FILE_ON_THE_RIGHT_CONTRACT,
            recoverable=0.0,
            not_payable=0.0,
            contested=0.0,
            paid_amount=paid_amount,
            overpaid=0.0,
            severity=Severity.NONE,
        )

    payability = _payability(contract, change_order, paid_amount)

    findings: list[Finding] = []

    if payability is Payability.A_CLAIM:
        findings.append(
            Finding(
                kind=FindingKind.AFTER_COMPLETION,
                reason_text=(
                    f"The contract was completed on "
                    f"{contract.completion_date.isoformat()} and this was "
                    f"raised on {change_order.submitted_on.isoformat()}, "
                    f"after the work was finished. A change raised after "
                    f"completion is a claim for extra money rather than a "
                    f"change order, and the contract's change procedure "
                    f"does not cover it."
                ),
                action_text=(
                    f"Settle this as a claim, outside the change order "
                    f"procedure, and do not approve it as a change order."
                ),
                amount=_not_payable_amount(change_order, payability),
                subject_amount=_change_order_value(change_order),
            )
        )
    elif payability is Payability.NOT_PAYABLE:
        # Nothing is going to be paid on this change order, so there is
        # no over-charge to price. The only thing wrong with it is
        # that it has not been authorised, and the action is to get it
        # authorised or not pay it. Working out what the markup on it
        # should have been would put a figure on the book for money
        # that was never at risk.
        findings.append(
            Finding(
                kind=FindingKind.NOT_AUTHORISED,
                reason_text=(
                    f"Nobody has authorised this change in writing. The "
                    f"contract only pays for changes the owner has "
                    f"authorised, so this one is not payable as it stands. "
                    f"Nothing is being paid on it, so there is no money "
                    f"to recover from the way it is priced."
                ),
                action_text=(
                    f"Get the owner's written authorisation on this change "
                    f"order before any money moves, or do not pay it. Once "
                    f"it is authorised, check it against the contract's "
                    f"rates and markup before it is approved."
                ),
                amount=_not_payable_amount(change_order, payability),
                subject_amount=_change_order_value(change_order),
            )
        )
    else:
        if payability is Payability.DISPUTED and not change_order.is_authorised:
            findings.append(
                Finding(
                    kind=FindingKind.EXECUTED_UNAUTHORISED,
                    reason_text=(
                        f"The work on this change has already been done "
                        f"and nobody authorised it in writing. The owner "
                        f"cannot now approve it as a change order, because "
                        f"the contract's change procedure was not followed. "
                        f"This is the contractor's claim for its cost, not "
                        f"a payable change order."
                    ),
                    action_text=(
                        f"Treat this as a claim and settle it as one. Get "
                        f"the contractor's cost records and check them "
                        f"against the contract's rates before paying "
                        f"anything."
                    ),
                    amount=_change_order_value(change_order),
                    subject_amount=_change_order_value(change_order),
                )
            )
        if change_order.is_lump_sum:
            # A lump sum is a lump sum. There is no rate on it to
            # compare with the contract's rates and no markup to test
            # against the contract's markup, and treating one as
            # though it had a rate would invent a rate nobody wrote
            # down. The duplicate-scope check is the one that applies
            # to it, because that is about the work rather than the
            # price of it.
            findings.extend(_lump_sum_findings(contract, change_order))
        else:
            findings.extend(_line_findings(contract, change_order, policy))

    findings_tuple = tuple(findings)

    recoverable = 0.0
    not_payable = 0.0
    contested = 0.0
    overcharged = 0.0
    for finding in findings_tuple:
        if finding.kind in _MONEY_FINDINGS:
            # The money that can be recovered is only recoverable where
            # the change is one the owner could have paid for. That
            # turns on **authorisation**, not on whether the parties
            # happen to be disputing it: a dispute about the price of
            # a change the owner did authorise is a genuine argument
            # about money, and the money on it is recoverable. But a
            # change nobody authorised is not a change order at all --
            # the contract does not pay for it -- so the owner was
            # never going to pay the excess and there is nothing to
            # get back. A dispute is not a reason to treat an
            # unauthorised change as if it were a payable one.
            if payability is Payability.ALREADY_PAID:
                # The overcharge is real but the money has gone. It is
                # not a recovery -- a recovery is money the owner can
                # still get back -- but the owner should know that it
                # has already been paid.
                overcharged += finding.amount
            else:
                if change_order.is_authorised and payability in (
                    Payability.PAYABLE,
                    Payability.DISPUTED,
                ):
                    recoverable += finding.amount
        if finding.kind is FindingKind.NOT_AUTHORISED:
            not_payable += finding.amount
        if finding.kind is FindingKind.AFTER_COMPLETION:
            # A claim is not money that must not be paid. The owner may
            # well owe it, and it has to be settled either way, so it
            # is kept out of the withheld money and put on its own.
            contested += finding.amount
        if finding.kind is FindingKind.EXECUTED_UNAUTHORISED:
            # The work is done and nobody authorised it. It is the
            # contractor's claim for its cost, and it has to be
            # settled one way or the other, so it sits with the other
            # claims and not with the money the owner can recover.
            contested += finding.amount

    return ChangeAssessment(
        change_order=change_order,
        findings=findings_tuple,
        payability=payability,
        verdict=_verdict_for(
            findings_tuple, payability, change_order.is_authorised
        ),
        recoverable=recoverable,
        not_payable=not_payable,
        contested=contested,
        paid_amount=paid_amount,
        overpaid=overcharged,
        severity=_severity_for(
            recoverable + not_payable + contested, policy
        ),
    )


def _lump_sum_findings(
    contract: Contract,
    change_order: ChangeOrder,
) -> list[Finding]:
    """What is wrong with a lump sum change order.

    Only the duplicate-scope check applies. A lump sum carries no rate
    and no markup to test, so the price findings have nothing to work
    on, and the only thing that can be wrong with one is that it is
    paying for work the contract already covers.
    """
    findings: list[Finding] = []
    value = _change_order_value(change_order)
    contract_line = _contract_line_for(contract, change_order.description)
    if contract_line is None:
        return findings
    contract_cost = contract_line.quantity * contract_line.unit_rate
    if value < contract_cost:
        # The lump sum is less than the contract charged for the same
        # work. That is a saving, not a duplication, and there is
        # nothing for the owner to recover.
        return findings
    duplicate = min(value, contract_cost) if contract_cost > 0.0 else value
    if duplicate <= 0.0:
        return findings
    findings.append(
        Finding(
            kind=FindingKind.DUPLICATE_SCOPE,
            reason_text=(
                f"The contract already pays for {contract_line.scope_item} "
                f"at {_money(contract_line.unit_rate)} per "
                f"{contract_line.unit}, and this lump sum asks for "
                f"{change_order.description} again. The owner would be "
                f"paying for the same work twice, {_money(duplicate)} of "
                f"it."
            ),
            action_text=(
                f"Settle this lump sum at only what it adds to the work "
                f"the contract already covers, and do not pay the "
                f"duplicated part."
            ),
            amount=duplicate,
            subject_amount=value,
        )
    )
    return findings


def assess(book: Book) -> tuple[ChangeAssessment, ...]:
    """Work out what is wrong with every change order in the book.

    A change order raised after the review date has not been raised
    yet, so it is not on the book: there is nothing to judge and no
    money in question. The review is done as at a date, and a figure
    as at a date cannot include something that happens after it.
    """
    as_at = book.policy.as_at
    return tuple(
        assess_change_order(
            book.contract,
            change_order,
            book.payment_for(change_order.co_id),
            book.policy,
        )
        for change_order in book.change_orders
        if as_at is None or change_order.submitted_on <= as_at
    )


def total_recoverable(assessments: tuple[ChangeAssessment, ...]) -> float:
    """What the owner can recover across the book.

    This covers every change order on the book, and it says so in the
    report. It is the money that has been paid, or is about to be
    paid, that the owner need not pay: the excess markup, the
    duplicated scope and the rest.
    """
    return sum(assessment.recoverable for assessment in assessments)


def total_not_payable(assessments: tuple[ChangeAssessment, ...]) -> float:
    """What must not be paid across the book.

    This is money on changes that were never authorised. It is not
    money the owner has paid and can get back, so it is never added to
    the recoverable total.
    """
    return sum(assessment.not_payable for assessment in assessments)


def total_contested(assessments: tuple[ChangeAssessment, ...]) -> float:
    """The money that has to be settled as a claim across the book.

    This is money on changes raised after the contract was complete.
    The owner may well owe some or all of it, so it is neither a
    recovery nor money that must not be paid. It is shown on its own
    so that the reader is not told it is being withheld.
    """
    return sum(assessment.contested for assessment in assessments)


def total_at_stake(assessments: tuple[ChangeAssessment, ...]) -> float:
    """The money in question across the whole book.

    This is the recoverable money plus the money that must not be paid
    plus the money that has to be settled as a claim. All three are
    money that moves, and they are the same thing on every change
    order, so this is the figure the severity bands are cut on and the
    figure the reader weighs the book by.
    """
    return (
        total_recoverable(assessments)
        + total_not_payable(assessments)
        + total_contested(assessments)
    )


def total_overpaid(assessments: tuple[ChangeAssessment, ...]) -> float:
    """The overcharge on change orders that have already been paid.

    This is money that has been over-charged and already handed over.
    It is not recoverable -- a recovery is money the owner can still
    get back -- and it is not owed either. It is shown on its own so
    that a reader can see what has already gone, and it is never
    added to the recoverable total or the at-stake total.
    """
    return sum(assessment.overpaid for assessment in assessments)


def worst_severity(assessments: tuple[ChangeAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    if not assessments:
        return Severity.NONE
    return min(
        (assessment.severity for assessment in assessments),
        key=_SEVERITY_ORDER.get,
    )


def finding_counts(
    assessments: tuple[ChangeAssessment, ...],
) -> dict[FindingKind, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[FindingKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def payable_count(assessments: tuple[ChangeAssessment, ...]) -> int:
    """How many change orders on the book are payable."""
    return sum(
        1
        for assessment in assessments
        if assessment.payability is Payability.PAYABLE
    )


def clean_count(assessments: tuple[ChangeAssessment, ...]) -> int:
    """How many change orders on the book have nothing wrong with them."""
    return sum(1 for assessment in assessments if not assessment.findings)
