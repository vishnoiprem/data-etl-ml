"""The judgement.

Which licences are over-provisioned, which are up for renewal, what
each option is worth, and when the business has to decide.

The rules in here are deliberately narrow. A rule that fires more
broadly than its subject is the defect that costs a business money in
the wrong place, so each one says what population it applies to.
"""

from __future__ import annotations

from datetime import date, timedelta

from tru.model import (
    Assignment,
    BillingBasis,
    Book,
    Contract,
    Finding,
    FindingKind,
    License,
    LicenseAssessment,
    Person,
    Policy,
    Severity,
    Usage,
    Verdict,
)

#: The months in a year, used to turn a term into years of money.
MONTHS_IN_YEAR = 12


def _seats(count: int) -> str:
    """A number of seats, with the word that goes with it.

    "1 seat" and "4 seats". A report that says "1 seats" looks like a
    machine wrote it, and a reader who is deciding whether to spend
    seven thousand pounds deserves better than that.
    """
    if count == 1:
        return "1 seat"
    return f"{count} seats"


def _term_years(license: License) -> float:
    """How long the licence runs, in years.

    A licence billed monthly is paid for a year even though the money
    goes out in twelve pieces, so the term cost is worked out on the
    term either way.
    """
    months = (license.term_end.year - license.term_start.year) * MONTHS_IN_YEAR
    months += license.term_end.month - license.term_start.month
    months += 1 if license.term_end.day >= license.term_start.day else 0
    return max(months / MONTHS_IN_YEAR, 1.0 / MONTHS_IN_YEAR)


def _billed_on(license: License) -> BillingBasis:
    """What the vendor bills this licence on.

    A true-up licence is billed for the seats the business actually
    used. Everything else is billed for the seats the business holds.
    """
    if license.is_true_up:
        return BillingBasis.USAGE
    return BillingBasis.SEATS


def _billed_seats(license: License, active_seats: int) -> int:
    """How many seats the vendor actually bills for.

    On a licence billed for the seats it holds, that is every licensed
    seat, used or not. On a true-up licence the vendor bills for the
    seats that were used, so a seat nobody opened is not billed for and
    is not on the invoice.

    This is the single place that decides the two kinds of licence
    apart. Everything that counts money -- the term cost, the waste,
    the saving from a cut -- goes through it, so a licence cannot be
    read one way in one figure and another way in another.
    """
    if _billed_on(license) is BillingBasis.USAGE:
        return max(0, active_seats)
    return license.licensed_seats


def _term_cost(license: License, active_seats: int) -> float:
    """What the licence costs over its whole term.

    A licence billed for its seats costs the price of every seat it
    holds. A true-up licence costs the price of the seats that were
    used. Reading both the same way would put the cost of a hundred
    seats on a licence that only ever got an invoice for ten.
    """
    return (
        license.unit_price
        * _billed_seats(license, active_seats)
        * _term_years(license)
    )


def _is_leaver(person: Person | None) -> bool:
    """Whether this person has left the business.

    A person who has a leaving date has left, whatever their status
    field says. The directory's status field is the thing that drifts
    out of date; the leaving date is the fact.
    """
    if person is None:
        return False
    return person.left_the_company_on is not None


def _live_assignments(
    assignments: tuple[Assignment, ...],
    license_id: str,
    as_at: date,
) -> list[Assignment]:
    """The assignments on this licence that still hold.

    An assignment that was released has been given back, so it is not a
    seat the business is paying for now. An assignment made after the
    date the review is done as at is not in force yet either.
    """
    live: list[Assignment] = []
    for assignment in assignments:
        if assignment.license_id != license_id:
            continue
        if assignment.released_on is not None and assignment.released_on <= as_at:
            continue
        if assignment.assigned_on is not None and assignment.assigned_on > as_at:
            continue
        live.append(assignment)
    return live


def _assigned_seats(
    assignments: tuple[Assignment, ...],
    license_id: str,
    as_at: date,
) -> int:
    """Every seat assigned on this licence, whoever holds it.

    This includes seats held by teams and by people who have left. A
    team is not a person, so a team-held seat is not a leaver seat, but
    it is still a seat the business is paying for.
    """
    return sum(
        assignment.seats
        for assignment in _live_assignments(assignments, license_id, as_at)
    )


def _held_by_leavers(
    assignments: tuple[Assignment, ...],
    license_id: str,
    book: Book,
    as_at: date,
) -> tuple[int, list[str]]:
    """The seats held by people who have left, and who holds them.

    This rule applies to **people only**. A team is not a person and a
    team has no leaving date, so a seat held by a team is never counted
    here. Counting teams as leavers would wipe out every shared
    licence on the book.
    """
    seats = 0
    holders: list[str] = []
    for assignment in _live_assignments(assignments, license_id, as_at):
        if assignment.is_team:
            continue
        person = book.person_for(assignment.holder)
        if not _is_leaver(person):
            continue
        seats += assignment.seats
        holders.append(assignment.holder)
    return seats, holders


def _held_by_current_staff(
    assignments: tuple[Assignment, ...],
    license_id: str,
    book: Book,
    as_at: date,
) -> int:
    """The seats held by people who are still in the business.

    A seat held by a team is not counted here either, because a team
    is not a member of staff. The team's seats are counted separately
    as assigned seats.
    """
    seats = 0
    for assignment in _live_assignments(assignments, license_id, as_at):
        if assignment.is_team:
            continue
        person = book.person_for(assignment.holder)
        if _is_leaver(person):
            continue
        seats += assignment.seats
    return seats


def _usage_for(usage: tuple[Usage, ...], license_id: str) -> Usage | None:
    """The usage record for this licence, where the book has one.

    A licence with no usage record is not a licence nobody uses. It is
    a licence nobody has measured, and the two must not be confused.
    """
    for record in usage:
        if record.license_id == license_id:
            return record
    return None


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a licence is worth worrying about.

    The band is cut on the **money the business can save**, which is
    the same figure the row prints. Banding on a usage rate would be
    the wrong thing to do: a rate is a fraction by construction, so a
    licence that is 90% unused is a bigger problem than one that is
    40% unused, but a band cut on the rate would call the first one
    "low" and the second one "high" and would be measuring how
    careless the business has been rather than how much money is in
    it.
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


def _notice_deadline(
    license: License,
    contract: Contract | None,
) -> date | None:
    """The date the business has to tell the vendor it is not renewing.

    The deadline is counted back from the **end of the term**, because
    the notice is what stops the term rolling on. Counting it from the
    start of the term would give a date a year early, and the business
    would think it had a decision to make when it did not.

    A contract with no notice period has no deadline. There is nothing
    to miss, so the tool does not invent one.
    """
    if contract is None or contract.renewal_notice_days is None:
        return None
    return license.term_end - timedelta(days=contract.renewal_notice_days)


def _up_for_renewal(license: License, as_at: date, policy: Policy) -> bool:
    """Whether the business has to decide about this licence now.

    A licence is up for renewal when its term ends within the
    renewal window. The window is how far ahead the business works:
    the notice deadline is the last day it can act, so a licence
    whose notice falls inside the window has to be decided now.

    A licence whose term runs on past the window is **not** a decision
    to make now. Its over-provisioning is still worth knowing, but
    that is a different finding and it is reported as one. Merging the
    two would tell the business to act today about a licence it cannot
    act on today.
    """
    window_end = as_at + timedelta(days=policy.renewal_window_days)
    return license.term_end <= window_end


def _waste_seats(
    license: License,
    record: Usage | None,
    leaver_seats: int,
    policy: Policy,
) -> int:
    """The seats the business pays for and nobody is using.

    This is the money. It is counted on the **billed** seats, because
    that is what the business is billed for and that is what the
    renewal will be quoted for. A licence for sixty seats where thirty
    people use it has thirty seats the business is paying for and
    nobody is sitting in, whether or not anybody was ever assigned to
    them.

    On a true-up licence the billed seats are the seats that were
    actually used, so there is no waste of that kind to count. The
    vendor only ever sent an invoice for the seats that were in use,
    and giving up an idle seat does not reduce a penny of it. The
    waste on a true-up licence is therefore zero, and the tool says so
    rather than printing a saving the business will never receive.

    Zero where the licence is not one the business is going to chase.
    The business sets the share of the licensed seats that has to be in
    use for a licence to count as underused, and a licence above that
    share is not a licence with money in it: one spare seat on a
    well-used tool is not worth the renewal conversation, and claiming
    it is would put every untidy licence on the report and teach the
    reader to ignore the list.

    A seat held by somebody who has left is waste whatever the share
    says, because nobody can use it and the business cannot give it to
    anybody else without the vendor's say-so. That is the one case
    where a licence above the share still carries money.

    A leaver's seat on a true-up licence is not waste either, and for
    the same reason as the idle seats: the leaver never logged in, so
    the vendor never billed for that seat. The seat is untidy, and the
    business should still tidy it, but there is no money in it.
    """
    if _billed_on(license) is BillingBasis.USAGE:
        # The vendor bills for what is used, so an unused seat is not
        # billed for and cannot be saved.
        return 0
    if record is None or license.licensed_seats <= 0:
        # Nobody has measured it, so the tool does not know how many
        # seats are needed and does not claim any money.
        return 0
    if record.active_seats <= 0:
        # Nobody uses it at all. The whole licence is waste.
        return license.licensed_seats
    if record.active_seats / license.licensed_seats >= policy.underuse_ratio:
        return leaver_seats
    return license.licensed_seats - record.active_seats


def _cut_seats(license: License, waste_seats: int) -> int:
    """The seats the business would keep if it cut to what it needs.

    The seats kept are the ones the business is actually using. The
    waste is the rest: the seats held by people who have left, and the
    seats nobody opens.

    The leaver seats are not subtracted a second time from the active
    count: a person who has left cannot log in, so their seat is
    already outside the active count. Subtracting it again would take
    the saving off twice and tell the business to keep fewer seats
    than it needs.
    """
    return max(0, license.licensed_seats - waste_seats)


def _ramp_saving(
    license: License,
    cut_seats: int,
    contract: Contract | None,
) -> float | None:
    """What ramping down would save, where the vendor offers a ramp.

    A ramp is the vendor agreeing to let the seat count come down over
    a period rather than all at once. The business keeps paying for the
    seats it is giving up for the first half of the ramp, so the saving
    is **half** what cutting the same seats outright would save.

    Comparing the two options on the same licence and the same seats is
    the whole point of the figure. A ramp that saved the same as a cut
    would not be worth reading about, and a ramp scored against a
    different licence's seats would be comparing two different things.

    A ramp is about a commitment to a seat count, so it is worth
    nothing on a licence billed on usage: there is no fixed seat
    commitment to bring down. The tool says so rather than printing a
    figure that could never arrive.

    Where the vendor does not offer a ramp there is no such figure, and
    the tool does not print one.
    """
    if contract is None or not contract.offers_ramp:
        return None
    if _billed_on(license) is BillingBasis.USAGE:
        # There is no seat commitment to ramp down from.
        return 0.0
    seats_given_up = license.licensed_seats - cut_seats
    if seats_given_up <= 0:
        return 0.0
    year = _term_years(license)
    return seats_given_up * license.unit_price * year / 2.0


def _discount_saving(
    license: License,
    cut_seats: int,
    contract: Contract | None,
    active_seats: int = 0,
) -> float | None:
    """What committing early would save, where the contract offers one.

    A discount that is not in the contract is money that does not
    exist. Where the contract says nothing about committing early,
    there is no saving to count and no figure to print.

    The discount is on the seats the business is going to be billed
    for. On an ordinary licence that is the seats it keeps. On a
    true-up licence that is the seats it actually uses, because the
    vendor only invoices for those, so a discount taken on a hundred
    seats the business never opens is not worth a hundred seats'
    worth of anything.
    """
    if contract is None:
        return None
    discount = contract.early_commitment_discount
    if discount is None or discount <= 0.0:
        return None
    if _billed_on(license) is BillingBasis.USAGE:
        seats_kept = max(0, active_seats)
    else:
        seats_kept = min(cut_seats, license.licensed_seats)
    year = _term_years(license)
    return seats_kept * license.unit_price * year * discount


def _saving_from_cut(
    license: License,
    cut_seats: int,
    active_seats: int,
) -> float:
    """What giving up the unneeded seats would save over the term.

    The saving is worked out on the seats the business is **billed**
    for, not on the seats it is licensed for, because those are the
    ones an invoice can come down by.

    On an ordinary licence the billed seats are the licensed seats, so
    the seats given up are the licensed seats minus the ones it will
    keep, and each of them saves its price for the term.

    On a true-up licence the billed seats are the seats that were
    actually used, and every one of them is still needed, so there is
    no billed seat to give up and the saving is zero. This is not a
    rounding or a small number: it is the truth about the licence. The
    vendor only ever sent an invoice for the seats in use, and giving
    up an idle seat does not reduce that invoice by a penny.

    The rule lives in one place so that the two kinds of licence can
    never be read one way in the term cost and another way in the
    saving.
    """
    billed = _billed_seats(license, active_seats)
    if billed <= 0:
        return 0.0
    seats_given_up = billed - min(cut_seats, billed)
    if seats_given_up <= 0:
        return 0.0
    return seats_given_up * license.unit_price * _term_years(license)


def _findings_for(
    license: License,
    book: Book,
    as_at: date,
    policy: Policy,
) -> tuple[Finding, ...]:
    """Everything wrong with this licence."""
    findings: list[Finding] = []
    unit = license.unit_price
    year = _term_years(license)
    billed_on = _billed_on(license)
    billed_seats = _billed_seats(
        license, _usage_for(book.usage, license.license_id).active_seats
        if _usage_for(book.usage, license.license_id) is not None
        else 0
    )

    leaver_seats, leaver_holders = _held_by_leavers(
        book.assignments, license.license_id, book, as_at
    )
    assigned_seats = _assigned_seats(book.assignments, license.license_id, as_at)
    record = _usage_for(book.usage, license.license_id)

    if leaver_seats:
        names = ", ".join(sorted(set(leaver_holders)))
        if billed_on is BillingBasis.USAGE:
            # On a true-up licence nobody can use those seats, so the
            # vendor never billed for them and there is no money in
            # them. The seats are still untidy and the business should
            # still give them back, so the finding stays -- but it
            # carries no figure, because there is no figure to carry.
            reason = (
                f"{leaver_seats} of the "
                f"{_seats(license.licensed_seats)} on "
                f"{license.product} "
                f"{'is' if leaver_seats == 1 else 'are'} held by people "
                f"who have left the business ({names}). This licence is "
                f"billed on the seats it actually uses, so those seats "
                f"were never invoiced and there is no money in them."
            )
            action = (
                f"Give back the {_seats(leaver_seats)} held by leavers "
                f"before the renewal so the licence record is tidy."
            )
            amount = None
        else:
            reason = (
                f"{leaver_seats} of the "
                f"{_seats(license.licensed_seats)} on "
                f"{license.product} "
                f"{'is' if leaver_seats == 1 else 'are'} held by people "
                f"who have left the business ({names}). Nobody can use "
                f"those seats, but the licence is billed for all of them."
            )
            action = (
                f"Give back the {_seats(leaver_seats)} held by leavers "
                f"before the renewal, and ask the vendor to invoice "
                f"for {_seats(license.licensed_seats - leaver_seats)}."
            )
            amount = leaver_seats * unit * year
        findings.append(
            Finding(
                kind=FindingKind.SEAT_HELD_BY_LEAVER,
                reason_text=reason,
                action_text=action,
                seats=leaver_seats,
                amount=amount,
            )
        )

    # The unused-seats finding is about the seats that are paid for and
    # nobody opens. When nobody used the product at all, the finding
    # below says it better and with more force, and saying it twice
    # would double the money on the book for one problem.
    #
    # The waste is split between the two findings rather than counted
    # by both. The seats held by leavers are already spoken for by the
    # leaver finding, so the unused finding takes what is left. The
    # two findings together therefore add up to the money the licence
    # is wasting, and neither of them claims a seat twice.
    waste = _waste_seats(license, record, leaver_seats, policy)
    unused = max(0, waste - leaver_seats)
    if unused and record is not None and record.active_seats > 0:
        # The two numbers in the sentence have to add up to the seats
        # this finding claims, because the reader is going to add them
        # up. The seats held by leavers are not in this finding --
        # they are in the leaver finding -- so they come off the
        # assigned seats before the split is made.
        assigned_unused = max(
            0, assigned_seats - leaver_seats - record.active_seats
        )
        never_assigned = max(0, license.licensed_seats - assigned_seats)
        # The finding is the smaller of the two when the numbers do
        # not fit exactly, so the sentence never promises more seats
        # than the finding carries.
        assigned_unused = min(assigned_unused, unused)
        never_assigned = min(never_assigned, unused - assigned_unused)
        if assigned_unused:
            where = (
                f"{assigned_unused} of them are assigned to people who are "
                f"still here but who did not use the product at all in "
                f"{record.period}"
            )
            if never_assigned:
                where += (
                    f", and {never_assigned} were never assigned to anybody"
                )
        else:
            where = "None of them is assigned to anybody at all"
        if never_assigned:
            action = (
                f"Release the {_seats(assigned_unused)} nobody used, do not "
                f"renew the {_seats(never_assigned)} that were never "
                f"assigned, and reduce the renewal to the "
                f"{_seats(record.active_seats)} that were actually in use."
            )
        else:
            action = (
                f"Release the {_seats(unused)} nobody used and reduce "
                f"the renewal to the {_seats(record.active_seats)} "
                f"that were actually in use."
            )
        findings.append(
            Finding(
                kind=FindingKind.SEAT_ASSIGNED_BUT_UNUSED,
                reason_text=(
                    f"{unused} of the {_seats(license.licensed_seats)} on "
                    f"{license.product} are paid for and nobody opens them. "
                    f"{where}. The product logs show "
                    f"{record.active_seats} active seats."
                ),
                action_text=action,
                seats=unused,
                amount=unused * unit * year,
            )
        )

    if record is not None and record.active_seats == 0:
        if billed_on is BillingBasis.USAGE:
            # A true-up licence nobody uses costs nothing, because
            # nothing was used to bill for. There is no money in it to
            # save, and the tool must not print a figure for money that
            # is not being paid.
            reason = (
                f"Nobody used {license.product} at all in "
                f"{record.period}. This licence is billed on the seats it "
                f"actually uses, so it costs the business nothing this "
                f"term."
            )
            action = (
                f"Close {license.product} at the renewal unless someone "
                f"can say who it is for."
            )
            amount = None
        else:
            # The seats held by leavers have already been claimed by
            # the leaver finding above, and claiming them a second
            # time here would put the same money on the book twice.
            # The two findings between them have to add up to the
            # saving the business can actually get, so the leaver
            # seats are left out of this one.
            unused_seats = max(0, license.licensed_seats - leaver_seats)
            reason = (
                f"Nobody used {license.product} at all in "
                f"{record.period}. The licence is still being paid for "
                f"across all {_seats(license.licensed_seats)}."
            )
            if leaver_seats:
                reason += (
                    f" {_seats(leaver_seats)} of those "
                    f"{'is' if leaver_seats == 1 else 'are'} held by "
                    f"people who have left, and that money is counted "
                    f"there."
                )
            action = (
                f"Cancel {license.product} at the renewal unless "
                f"someone can say who it is for."
            )
            amount = unused_seats * unit * year
        findings.append(
            Finding(
                kind=FindingKind.NO_ACTIVE_USERS,
                reason_text=reason,
                action_text=action,
                seats=(
                    license.licensed_seats
                    if billed_on is BillingBasis.USAGE
                    else max(0, license.licensed_seats - leaver_seats)
                ),
                amount=amount,
            )
        )

    # A licence is billed on a peak when the peak period used a big
    # share of the seats the business is licensed for. The business
    # sets the share it is willing to pay for on a peak. A peak that
    # used a handful of seats is not a peak worth arguing about.
    if (
        record is not None
        and record.is_peak
        and record.active_seats > 0
        and license.licensed_seats > 0
        and record.active_seats / license.licensed_seats > policy.peak_ratio
    ):
        findings.append(
            Finding(
                kind=FindingKind.PEAK_BILLED,
                reason_text=(
                    f"The {record.active_seats} active seats on "
                    f"{license.product} were measured in a peak period. "
                    f"The licence is billed for {license.licensed_seats} "
                    f"seats, so the business may be paying for a peak it "
                    f"does not have every month."
                ),
                action_text=(
                    f"Ask the vendor how {license.product} is billed in a "
                    f"normal month, and negotiate on the number of seats "
                    f"actually used."
                ),
                seats=0,
                amount=None,
            )
        )

    return tuple(findings)


def _duplicate_partner(
    license: License,
    book: Book,
    active_by_license: dict[str, int],
) -> License | None:
    """Another licence that covers the same job, where both are in use.

    A duplicate is a flag, not a decision. The tool cannot know whether
    two teams genuinely need two tools, so it points at the pair and
    leaves the judgement to a person.
    """
    contract = book.contract_for(license.contract_id)
    if contract is None or not contract.job_function:
        return None
    for other in book.licenses:
        if other.license_id == license.license_id:
            continue
        if active_by_license.get(other.license_id, 0) <= 0:
            continue
        other_contract = book.contract_for(other.contract_id)
        if other_contract is None:
            continue
        if other_contract.job_function != contract.job_function:
            continue
        if other_contract.department != contract.department:
            continue
        return other
    return None


def _verdict_for(
    findings: tuple[Finding, ...],
    up_for_renewal: bool,
    contract: Contract | None,
    saving: float,
    license: License | None = None,
) -> Verdict:
    """What the business should do about this licence.

    A licence billed on what it uses is never **cut**. There is no
    fixed seat count to come down, and every seat the business gives
    up was a seat it was never invoiced for, so cutting it saves
    nothing. Telling the business to cut such a licence would send it
    to a vendor conversation that cannot save a penny, and the report
    would print a saving of zero next to the instruction to go and get
    it. Where such a licence has something untidy on it, the finding
    still says so and the action still tidies it up.
    """
    if not up_for_renewal:
        return Verdict.NOT_YET
    if not findings:
        return Verdict.RENEW

    kinds = {finding.kind for finding in findings}
    if license is not None and license.is_true_up:
        # A licence billed on what it uses cannot be cut. There is no
        # seat count to bring down and nothing to save by bringing one
        # down, so the business is told to renew it and the untidy
        # finding still says what to tidy up.
        if FindingKind.PEAK_BILLED in kinds:
            return Verdict.RENEGOTIATE
        return Verdict.RENEW
    if FindingKind.NO_ACTIVE_USERS in kinds:
        return Verdict.CUT
    if FindingKind.PEAK_BILLED in kinds:
        return Verdict.RENEGOTIATE
    if contract is not None and contract.offers_ramp and saving > 0.0:
        return Verdict.RAMP
    return Verdict.CUT


def assess_license(license: License, book: Book) -> LicenseAssessment:
    """Work out what is wrong with one licence and what to do."""
    policy = book.policy
    as_at = policy.as_at if policy.as_at is not None else date.today()
    contract = book.contract_for(license.contract_id)

    leaver_seats, _ = _held_by_leavers(
        book.assignments, license.license_id, book, as_at
    )
    current_seats = _held_by_current_staff(
        book.assignments, license.license_id, book, as_at
    )
    record = _usage_for(book.usage, license.license_id)
    active_seats = record.active_seats if record is not None else 0

    findings = _findings_for(license, book, as_at, policy)

    up_for_renewal = _up_for_renewal(license, as_at, policy)
    notice_deadline = _notice_deadline(license, contract)
    days_to_deadline = (
        (notice_deadline - as_at).days if notice_deadline is not None else None
    )

    waste_seats = _waste_seats(license, record, leaver_seats, policy)
    cut_seats = _cut_seats(license, waste_seats)
    term_cost = _term_cost(license, active_seats)
    saving_from_cut = _saving_from_cut(license, cut_seats, active_seats)

    saving_from_ramp = _ramp_saving(license, cut_seats, contract)
    saving_from_discount = _discount_saving(license, cut_seats, contract, active_seats)

    saving = max(saving_from_cut, saving_from_ramp or 0.0)
    verdict = _verdict_for(
        findings,
        up_for_renewal,
        contract,
        saving,
        license,
    )

    return LicenseAssessment(
        license=license,
        findings=findings,
        verdict=verdict,
        licensed_seats=license.licensed_seats,
        held_by_current_staff=current_seats,
        held_by_leavers=leaver_seats,
        active_seats=active_seats,
        term_cost=term_cost,
        saving_from_cut=saving_from_cut,
        saving_from_ramp=saving_from_ramp,
        saving_from_discount=saving_from_discount,
        notice_deadline=notice_deadline,
        days_to_deadline=days_to_deadline,
        up_for_renewal=up_for_renewal,
        severity=_severity_for(saving, policy),
        billed_on=_billed_on(license),
    )


def assess(book: Book) -> tuple[LicenseAssessment, ...]:
    """Work out what is wrong with every licence in the book."""
    active_by_license = {
        record.license_id: record.active_seats for record in book.usage
    }

    assessments: list[LicenseAssessment] = []
    for license in book.licenses:
        assessment = assess_license(license, book)
        findings = list(assessment.findings)

        partner = _duplicate_partner(license, book, active_by_license)
        if partner is not None:
            findings.append(
                Finding(
                    kind=FindingKind.POSSIBLE_DUPLICATE,
                    reason_text=(
                        f"{license.product} and {partner.product} do the "
                        f"same job in the same department, and both are "
                        f"still in use. The business is paying for both."
                    ),
                    action_text=(
                        f"Ask whether {license.product} and "
                        f"{partner.product} are both needed, and get a "
                        f"price for dropping one."
                    ),
                    seats=0,
                    amount=None,
                )
            )

        assessments.append(
            LicenseAssessment(
                license=assessment.license,
                findings=tuple(findings),
                verdict=assessment.verdict,
                licensed_seats=assessment.licensed_seats,
                held_by_current_staff=assessment.held_by_current_staff,
                held_by_leavers=assessment.held_by_leavers,
                active_seats=assessment.active_seats,
                term_cost=assessment.term_cost,
                saving_from_cut=assessment.saving_from_cut,
                saving_from_ramp=assessment.saving_from_ramp,
                saving_from_discount=assessment.saving_from_discount,
                notice_deadline=assessment.notice_deadline,
                days_to_deadline=assessment.days_to_deadline,
                up_for_renewal=assessment.up_for_renewal,
                severity=assessment.severity,
                billed_on=assessment.billed_on,
            )
        )
    return tuple(assessments)


def _decision_licenses(
    assessments: tuple[LicenseAssessment, ...],
) -> tuple[LicenseAssessment, ...]:
    """The licences the business actually has to decide about.

    A licence that is not up for renewal yet is not a decision to make
    now. Its over-provisioning is still worth knowing, but it is a
    different finding and it does not belong in the total of what a
    decision would save.
    """
    return tuple(
        assessment for assessment in assessments if assessment.up_for_renewal
    )


def total_saving(assessments: tuple[LicenseAssessment, ...]) -> float:
    """What the business would save if it acted on every decision.

    This covers only the licences that are up for renewal, because on
    the others there is no decision to take and no saving to take.
    """
    return sum(
        assessment.amount_at_stake for assessment in _decision_licenses(assessments)
    )


def decision_license_count(assessments: tuple[LicenseAssessment, ...]) -> int:
    """How many licences the saving covers."""
    return len(_decision_licenses(assessments))


def total_term_cost(assessments: tuple[LicenseAssessment, ...]) -> float:
    """What the whole book costs for the current term.

    This covers **every** licence on the book, not just the ones up
    for renewal, because the business is paying for all of them until
    their terms end. It is a different book from the saving, and the
    report says how many licences each figure covers.
    """
    return sum(assessment.term_cost for assessment in assessments)


def worst_severity(assessments: tuple[LicenseAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def finding_counts(assessments: tuple[LicenseAssessment, ...]) -> dict[FindingKind, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[FindingKind, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def verdict_counts(assessments: tuple[LicenseAssessment, ...]) -> dict[Verdict, int]:
    """How many licences carry each verdict."""
    counts: dict[Verdict, int] = {}
    for assessment in assessments:
        counts[assessment.verdict] = counts.get(assessment.verdict, 0) + 1
    return counts


def missed_deadlines(
    assessments: tuple[LicenseAssessment, ...],
    policy: Policy,
) -> tuple[LicenseAssessment, ...]:
    """The licences whose notice deadline has already gone by.

    The deadline is a real thing with a real cost: miss it and the
    vendor renews the licence for another year, and the discount that
    was on the table is gone.
    """
    as_at = policy.as_at if policy.as_at is not None else date.today()
    return tuple(
        assessment
        for assessment in assessments
        if assessment.up_for_renewal
        and assessment.notice_deadline is not None
        and assessment.notice_deadline <= as_at
    )


def closest_deadline(
    assessments: tuple[LicenseAssessment, ...],
) -> tuple[LicenseAssessment | None, int | None]:
    """The licence with the nearest notice deadline, and how near.

    The number of days is ``None`` where no licence on the book has a
    deadline, because there is then no nearest one.
    """
    best: LicenseAssessment | None = None
    best_days: int | None = None
    for assessment in assessments:
        if assessment.notice_deadline is None:
            continue
        if best is None:
            best = assessment
            best_days = (assessment.notice_deadline - assessment.license.term_end).days
            continue
        days = (assessment.notice_deadline - assessment.license.term_end).days
        if days < best_days:
            best = assessment
            best_days = days
    return best, best_days
