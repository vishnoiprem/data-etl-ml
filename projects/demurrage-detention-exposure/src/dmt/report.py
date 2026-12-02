"""What the reader is shown.

The report is prose first and figures second. A reader has to be able
to act on it without doing arithmetic, and a reader who wants to check
the arithmetic has to be able to find it.
"""

from __future__ import annotations

from dmt.engine import (
    charges_still_running,
    charges_to_contest,
    double_counted_days,
    total_billed,
    total_correct,
    total_overcharge,
    total_still_running,
    total_undercharge,
    total_worth_contesting,
    worst_severity,
)
from dmt.model import (
    ChargeAssessment,
    ChargeKind,
    Container,
    ContainerType,
    Party,
    Policy,
    Resolution,
    Severity,
    Tariff,
    TariffTable,
)


def _money(amount: float) -> str:
    """An amount, with two decimals."""
    return f"{amount:,.2f}"


def _days(count: int) -> str:
    """A number of days, in the right number of words.

    One day is one day. Everything else is days. A report that says
    "1 days" reads like it was written by a machine, and a report that
    reads like a machine is a report nobody trusts.
    """
    return f"{count} day" if count == 1 else f"{count} days"


def _are(count: int) -> str:
    """The verb that agrees with a number of days.

    One day is chargeable. Two days are chargeable. Zero days are
    chargeable. The plural of zero is still plural, so this is not the
    same as the noun.
    """
    return "is" if count == 1 else "are"


def _container_text(container_type: ContainerType) -> str:
    """The container type, in words."""
    if container_type is ContainerType.DRY_20:
        return "a 20 foot dry box"
    if container_type is ContainerType.DRY_40:
        return "a 40 foot dry box"
    if container_type is ContainerType.REEFER_20:
        return "a 20 foot reefer"
    if container_type is ContainerType.REEFER_40:
        return "a 40 foot reefer"
    if container_type is ContainerType.TANK_20:
        return "a 20 foot tank"
    return "a 40 foot open top"


def _party_text(party: Party) -> str:
    """The party the charge is for the account of."""
    if party is Party.SHIPPER:
        return "the shipper"
    if party is Party.CONSIGNEE:
        return "the consignee"
    return "the carrier"


def _kind_text(kind: ChargeKind) -> str:
    """The charge, in words."""
    if kind is ChargeKind.DEMURRAGE:
        return "demurrage"
    return "detention"


def _severity_text(severity: Severity) -> str:
    """The band, in words."""
    if severity is Severity.CRITICAL:
        return "critical"
    if severity is Severity.HIGH:
        return "high"
    if severity is Severity.MEDIUM:
        return "medium"
    if severity is Severity.LOW:
        return "low"
    return "none"


def _resolution_text(resolution: Resolution) -> str:
    """What to do, in a phrase."""
    if resolution is Resolution.NOTHING_TO_DO:
        return "Nothing to do"
    if resolution is Resolution.PAY_IT:
        return "Pay it"
    if resolution is Resolution.CONTEST_IT:
        return "Contest it"
    if resolution is Resolution.GET_THE_CONTAINER_OUT:
        return "Get the container out"
    if resolution is Resolution.RENEGOTIATE:
        return "Renegotiate"
    if resolution is Resolution.DO_NOT_PAY:
        return "Do not pay"
    return resolution.value


def _tariff_text(tariff: Tariff) -> str:
    """The tariff, in words."""
    parts = []
    for band in tariff.bands:
        if band.from_day == 1:
            parts.append(f"{_money(band.per_day)} a day")
        else:
            parts.append(f"{_money(band.per_day)} a day from day {band.from_day}")
    steps = ", then ".join(parts)
    if tariff.cap is not None:
        steps += f", up to {_money(tariff.cap)}"
    return steps


def _instruction(assessment: ChargeAssessment) -> str:
    """The instruction, in words a reader can act on."""
    resolution = assessment.resolution
    if resolution is Resolution.GET_THE_CONTAINER_OUT:
        if assessment.worth_contesting:
            # Two things have to be done, and saying only one of them
            # loses money. Getting the container out stops the charge
            # growing; contesting the overcharge recovers what has
            # already been billed. Neither action does the other's job.
            return (
                f"Get the container out, and contest the "
                f"{_money(assessment.overcharge)} already billed. The "
                f"charge is still running, and getting the container out "
                f"stops it growing but does not recover what has been "
                f"billed"
            )
        return (
            "Get the container out. The charge is still running, and every "
            "day it runs costs more than the day before"
        )
    if resolution is Resolution.CONTEST_IT:
        return (
            f"Contest it. The carrier has billed {_money(assessment.overcharge)} "
            f"more than the tariff allows"
        )
    if resolution is Resolution.DO_NOT_PAY:
        return "Do not pay this one"
    if resolution is Resolution.NOTHING_TO_DO:
        return "There is nothing to do on this one"
    if assessment.wrong_days_billed:
        # The money is right but the days are not. Saying "the charge
        # is right" would contradict the line above it, and the next
        # bill built on these days will not be right.
        return (
            "Pay it, but query the days. The money is right, and the "
            "carrier has billed more days than the tariff allows, so "
            "the next bill will not be"
        )
    return "Pay it. The charge is right"


def render_charge(assessment: ChargeAssessment) -> str:
    """One line on the bill, told about once."""
    charge = assessment.charge
    container = charge.container
    lines: list[str] = []

    lines.append(
        f"{container.reference}  {_kind_text(charge.kind)} for "
        f"{_money(charge.billed_amount)}, from {charge.from_day.isoformat()} "
        f"to {charge.to_day.isoformat()}"
    )
    lines.append(f"    {container.note}")
    lines.append(
        f"    It is {_container_text(container.container_type)}, and the "
        f"charge is for the account of {_party_text(container.liable_party)}."
    )

    lines.append(
        f"    The tariff allows {assessment.tariff.free_days} free days, "
        f"then {_tariff_text(assessment.tariff)}."
    )

    lines.append(
        f"    The carrier has billed {_days(assessment.billed_days)}. "
        f"{_days(assessment.chargeable_days)} {_are(assessment.chargeable_days)} "
        f"actually chargeable, so the charge should be "
        f"{_money(assessment.correct_amount)}."
    )

    if assessment.overcharge > 0.0:
        lines.append(
            f"    That is {_money(assessment.overcharge)} too much."
        )
    elif assessment.overcharge < 0.0:
        lines.append(
            f"    The carrier has billed {_money(-assessment.overcharge)} less "
            f"than the tariff allows."
        )
    else:
        # The money is right. That is a separate question from whether
        # the days are right, and a bill can get the money right and
        # the days wrong -- the carrier can bill more days than the
        # tariff allows and still arrive at the right figure. Saying
        # "the charge is right" and leaving it there would tell the
        # reader that the days are right too, which is not what the
        # tool knows.
        if assessment.wrong_days_billed:
            lines.append(
                f"    The money is right, but the days are not. The carrier "
                f"has billed {_days(assessment.billed_days)} when the "
                f"tariff allows only {_days(assessment.chargeable_days)}, "
                f"and the two happen to come to the same figure."
            )
        else:
            lines.append("    The charge is right.")

    if assessment.charge_back_expired:
        lines.append(
            f"    The bill runs past the {assessment.policy.charge_back_days} "
            f"days the business allows for charging this back, so it cannot "
            f"be charged to {_party_text(container.liable_party)}."
        )

    if assessment.still_running:
        # Three figures, and they are not the same figure: what the
        # carrier has billed so far, what the tariff allows so far, and
        # what the next day will cost. Saying only "it has cost X" is
        # ambiguous about which of them X is, and on a charge where the
        # carrier has billed inside the free time the difference is the
        # whole point.
        lines.append(
            f"    The container has not gone back, so the charge is still "
            f"running. The carrier has billed {_money(assessment.billed_amount)} "
            f"so far, of which the tariff allows "
            f"{_money(assessment.correct_amount)}. The next day will cost "
            f"{_money(assessment.next_day_cost)}, and another week would "
            f"cost {_money(assessment.weekly_exposure)} more, because the "
            f"tariff escalates the longer it runs."
        )

    lines.append(
        f"    {_instruction(assessment)}."
    )

    lines.append("")
    lines.append(f"    reference         {container.reference}")
    lines.append(f"    charge            {_kind_text(charge.kind)}")
    lines.append(f"    container         {_container_text(container.container_type)}")
    lines.append(f"    liable party      {_party_text(container.liable_party)}")
    lines.append(f"    free days         {assessment.tariff.free_days}")
    lines.append(f"    billed days       {assessment.billed_days}")
    lines.append(f"    chargeable days   {assessment.chargeable_days}")
    lines.append(f"    billed amount     {_money(assessment.billed_amount)}")
    lines.append(f"    correct amount    {_money(assessment.correct_amount)}")
    lines.append(f"    overcharge        {_money(assessment.overcharge)}")
    lines.append(f"    charge back ended {'yes' if assessment.charge_back_expired else 'no'}")
    lines.append(f"    still running     {'yes' if assessment.still_running else 'no'}")
    lines.append(f"    running amount    {_money(assessment.running_amount)}")
    lines.append(f"    next day cost     {_money(assessment.next_day_cost)}")
    lines.append(f"    weekly exposure   {_money(assessment.weekly_exposure)}")
    lines.append(f"    severity          {_severity_text(assessment.severity)}")
    lines.append(f"    resolution        {_resolution_text(assessment.resolution)}")
    return "\n".join(lines)


_RESOLUTION_MEANINGS = """WHAT THE RESOLUTIONS MEAN

  Get the container out
      The charge is still running. The container has not gone back, so
      every day it stays costs more than the day before. This outranks
      everything else on the bill. Where the charge is also overbilled,
      both things have to be done: getting the container out stops the
      charge growing, and contesting recovers what has already been
      billed. Neither action does the other's job.

  Contest it
      The carrier has billed more than the tariff allows, and the money
      is big enough to be worth arguing about.

  Pay it
      The charge is right, or the difference is too small to be worth
      the cost of arguing about it.

  Do not pay
      The charge cannot arise under the tariff.

  Nothing to do
      The charge is settled, or it does not apply to this business."""

_SEVERITY_MEANINGS = """WHAT THE SEVERITIES MEAN

The severity is cut on the money that can still be saved. A charge that
is still running is worth its next day's rate as well, because that is
what is at stake in getting the container moved.

  critical
      More than the critical value is at stake. These have to be worked
      first.

  high
      More than the high value is at stake.

  medium
      More than the medium value is at stake.

  low
      Some money is at stake. It is worth having, and it is not worth
      urgent work.

  none
      Nothing is at stake."""


def render_report(
    assessments: tuple[ChargeAssessment, ...],
    policy: Policy,
    tariffs: TariffTable,
) -> str:
    """The whole book."""
    lines: list[str] = []
    billed = total_billed(assessments)
    correct = total_correct(assessments)
    overcharge = total_overcharge(assessments)
    undercharge = total_undercharge(assessments)
    contestable = total_worth_contesting(assessments)
    running = total_still_running(assessments)
    worst = worst_severity(assessments)
    doubled = double_counted_days(assessments)
    to_contest = charges_to_contest(assessments)
    still_running = charges_still_running(assessments)

    lines.append("THE BOOK OF DEMURRAGE AND DETENTION CHARGES")
    lines.append(f"Read as at {policy.as_at.isoformat()}")
    lines.append("")

    lines.append(
        f"The carrier has billed {_money(billed)}. The tariff allows "
        f"{_money(correct)}, so {_money(overcharge)} has been billed over. "
        f"{_money(contestable)} of that is worth contesting. "
        f"{_money(running)} more is about to be charged, because a "
        f"container that has not gone back keeps costing money."
    )
    if undercharge > 0.0:
        lines.append(
            f"The carrier has also under-billed {_money(undercharge)}. The "
            f"bill is wrong in both directions."
        )
    lines.append("")

    lines.append("WHAT THE BOOK LOOKS LIKE")
    lines.append(f"    charges on the bill  {len(assessments)}")
    lines.append(f"    billed               {_money(billed)}")
    lines.append(f"    should be            {_money(correct)}")
    lines.append(f"    billed over          {_money(overcharge)}")
    lines.append(f"    billed under         {_money(undercharge)}")
    lines.append(f"    worth contesting     {_money(contestable)}")
    lines.append(f"    still running        {_money(running)}")
    lines.append(f"    wrong days billed    {len(doubled)}")
    lines.append(f"    worst severity       {_severity_text(worst)}")
    lines.append("")

    if still_running:
        lines.append("WHAT IS STILL RUNNING")
        for a in still_running:
            lines.append(
                f"    {a.charge.container.reference}  "
                f"{_money(a.weekly_exposure)} more if it runs a week  "
                f"{_kind_text(a.charge.kind)}  "
                f"({_money(a.next_day_cost)} a day from tomorrow)"
            )
        lines.append("")

    if to_contest:
        lines.append("WHAT TO CONTEST")
        for a in to_contest:
            lines.append(
                f"    {a.charge.container.reference}  "
                f"{_money(a.overcharge)} over  "
                f"{_kind_text(a.charge.kind)}"
            )
        lines.append("")

    if doubled:
        lines.append("WHAT IS BILLED FOR THE WRONG DAYS")
        for a in doubled:
            lines.append(
                f"    {a.charge.container.reference}  "
                f"{_kind_text(a.charge.kind)}  "
                f"{a.billed_days} days billed, "
                f"{a.chargeable_days} chargeable"
            )
        lines.append("")

    lines.append("THE CHARGES")
    for a in assessments:
        lines.append(render_charge(a))
        lines.append("")

    lines.append(_RESOLUTION_MEANINGS)
    lines.append("")
    lines.append(_SEVERITY_MEANINGS)

    return "\n".join(lines)
