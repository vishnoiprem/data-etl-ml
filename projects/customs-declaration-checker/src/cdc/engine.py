"""The judgement: whether a customs declaration is right, and what
the difference is worth.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *checked* rather than assumed:

- the **duty rate that applies** depends on the tariff line, on
  whether the goods qualify for a preference, and on whether the line
  carries an additional measure. A tool that applies one rate to
  every shipment will get the ones with preferences wrong;
- an **additional measure is not reduced by a preference**. It is
  charged on top of the preferential rate, and treating it as part of
  the rate understates the duty;
- the **preferential rate only applies if the goods qualify**. A
  declaration that claims a preference it does not have is not
  overpaying by a little -- the whole difference is at risk;
- the **customs value is the value the rules say**, not the invoice
  price, and a value that is too low is a liability rather than a
  saving; and
- a **declaration that adds up is not the same as one that is
  right**, so the classification is checked before the money.
"""

from __future__ import annotations

from .model import (
    Book,
    Declaration,
    DeclarationVerdict,
    Policy,
    Preference,
    TariffLine,
    ValuationBasis,
    Verdict,
)


def _rate_for(
    line: TariffLine,
    preference: Preference,
    qualifies: bool,
) -> tuple[float, bool]:
    """The rate that applies to a shipment, and whether the
    preference is valid.

    The preferential rate applies only when the declaration claimed a
    preference *and* the goods qualify for it. When the declaration
    claimed a preference and the goods do not qualify, the ordinary
    rate applies and the preference is invalid -- which is a finding
    in its own right.
    """
    claimed = preference not in (Preference.NONE, Preference.UNKNOWN)

    if not claimed:
        return line.rate, False

    if preference is Preference.UNKNOWN:
        # Nobody has said which preference was claimed, so the tool
        # cannot say whether it was valid. It is not wrong yet.
        return line.rate, False

    if not qualifies:
        return line.rate, True

    if line.preferential_rate is None:
        # The line has no preferential rate at all, so claiming one
        # is claiming something that does not exist.
        return line.rate, True

    return line.preferential_rate, False


def _duty_for(
    line: TariffLine,
    value: float,
    rate: float,
) -> float:
    """What the duty is on a shipment.

    The additional measure is charged on the value *on top of* the
    rate, and it is not reduced by a preferential rate.
    """
    return value * (rate + line.additional_measure)


def _exposure_for(
    declaration: Declaration,
    correct_line: TariffLine,
    correct_value: float,
    rate: float,
    duty_owed: float,
    difference: float,
    preference_invalid: bool,
    restricted: bool,
    policy: Policy,
) -> float:
    """What the authority can ask for on this declaration.

    Three cases, and they are not the same thing:

    - the declaration was **underpaid**: the authority asks for the
      difference, and the difference is the exposure;
    - the classification or the value is **wrong**: the duty the
      declaration paid is not the duty it owes, but the difference
      may be zero -- a 0% line charged 0% is still wrong if the
      goods are not in that line. What the authority would assess if
      it got the classification or the value right is the exposure;
    - a **preference claimed and not qualified for**: the whole
      difference between the preferential rate and the ordinary rate
      is at risk, which is the exposure.

    A declaration that is simply overpaid has no exposure. That
    money is a claim, not a risk.
    """
    declared = declaration.declared_line
    wrong_line = correct_line.code != declared.code
    wrong_value = (
        declaration.valuation.correct_value is not None
        and abs(correct_value - declaration.valuation.customs_value)
        > declaration.valuation.customs_value * policy.value_tolerance
    )

    if wrong_line:
        # The goods are in the wrong line. The authority will assess
        # the duty on the line they belong under, which is what
        # `duty_owed` is. But the money already paid was assessed on
        # the *wrong* line, and that money is what can be asked for
        # again. So the exposure is the greater of the two: what the
        # authority will assess, and what has already been paid on
        # the wrong basis.
        return max(duty_owed, declaration.duty_paid)

    if wrong_value or restricted:
        # The authority will assess the duty on the right value,
        # which is what `duty_owed` is.
        return duty_owed

    if preference_invalid:
        # The tool already worked the duty out at the *ordinary*
        # rate, because the preference is not valid. That duty is
        # what the authority will ask for, and it is at risk because
        # the declaration paid the preferential rate instead.
        return duty_owed

    if difference < 0:
        return abs(difference)

    return 0.0


def analyse(
    declaration: Declaration,
    policy: Policy,
) -> DeclarationVerdict:
    """Work out whether one declaration is right."""
    correct_line = declaration.correct_line or declaration.declared_line

    rate, preference_invalid = _rate_for(
        correct_line,
        declaration.preference,
        declaration.origin.qualifies,
    )

    correct_value = declaration.valuation.correct_value
    if correct_value is None:
        correct_value = declaration.valuation.customs_value

    duty_owed = _duty_for(correct_line, correct_value, rate)

    difference = declaration.duty_paid - duty_owed

    recoverable = 0.0
    if difference > 0:
        recoverable = difference * policy.recovery_rate

    restricted = correct_line.restricted

    exposure = _exposure_for(
        declaration,
        correct_line,
        correct_value,
        rate,
        duty_owed,
        difference,
        preference_invalid,
        restricted,
        policy,
    )

    reason_text = _reason_text(
        declaration,
        correct_line,
        correct_value,
        rate,
        duty_owed,
        difference,
        recoverable,
        preference_invalid,
        restricted,
        policy,
    )

    return DeclarationVerdict(
        declaration=declaration,
        policy=policy,
        correct_line=correct_line,
        correct_value=correct_value,
        duty_owed=duty_owed,
        difference=difference,
        recoverable=recoverable,
        preference_invalid=preference_invalid,
        restricted=restricted,
        reason_text=reason_text,
        exposure=exposure,
    )


def _reason_text(
    declaration: Declaration,
    correct_line: TariffLine,
    correct_value: float,
    rate: float,
    duty_owed: float,
    difference: float,
    recoverable: float,
    preference_invalid: bool,
    restricted: bool,
    policy: Policy,
) -> str:
    """Why the verdict is what it is, in a sentence.

    The order here is the order the verdict uses, so the sentence and
    the verdict cannot disagree. A reason that contradicts the
    verdict it is printed under is worse than no reason at all.
    """
    declared = declaration.declared_line

    if declaration.valuation.basis is ValuationBasis.UNKNOWN:
        return (
            f"nobody has said how the {declaration.valuation.customs_value:,.2f}"
            f" customs value was worked out, so the duty cannot be checked"
        )

    if restricted:
        return (
            f"{correct_line.code} is on the restricted list, so this"
            f" shipment cannot be imported without a licence"
        )

    if correct_line.code != declared.code:
        return (
            f"the goods are declared under {declared.code}, which is not the"
            f" line they belong under -- they are {correct_line.code},"
            f" {correct_line.description} -- and {declaration.duty_paid:,.2f}"
            f" of duty was paid on it"
        )

    if preference_invalid:
        return (
            f"the declaration claimed a preferential rate for"
            f" {declaration.origin.country}, which does not qualify for one,"
            f" so the whole difference is at risk"
        )

    if declaration.valuation.correct_value is not None:
        gap = abs(correct_value - declaration.valuation.customs_value)
        if gap > 0:
            limit = declaration.valuation.customs_value * policy.value_tolerance
            if gap > limit:
                if abs(difference) == 0:
                    # The value is wrong but the duty is the same
                    # either way -- a 0% line. Saying "the duty is
                    # 0.00 short" tells the reader nothing, so say
                    # what is actually wrong.
                    return (
                        f"the customs value is {declaration.valuation.customs_value:,.2f}"
                        f" but the rules say it should be {correct_value:,.2f}, so it"
                        f" was valued on the wrong number -- the duty is the same"
                        f" either way at {rate * 100:g}%, but the declaration has to"
                        f" be amended before the value is used again"
                    )
                if correct_value > declaration.valuation.customs_value:
                    return (
                        f"the customs value is {declaration.valuation.customs_value:,.2f}"
                        f" but the rules say it should be {correct_value:,.2f}, so the"
                        f" duty was charged on the wrong number and is"
                        f" {abs(difference):,.2f} short"
                    )
                return (
                    f"the customs value is {declaration.valuation.customs_value:,.2f}"
                    f" but the rules say it should be {correct_value:,.2f}, so the"
                    f" duty was charged on the wrong number and is"
                    f" {abs(difference):,.2f} too much"
                )

    if difference > 0:
        if recoverable >= policy.material_amount:
            return (
                f"the declaration paid {difference:,.2f} more than the"
                f" {duty_owed:,.2f} the shipment owes, and it is worth claiming"
            )
        return (
            f"the declaration paid {difference:,.2f} more than the"
            f" {duty_owed:,.2f} the shipment owes, which is less than the"
            f" {policy.material_amount:,.2f} it is worth claiming over"
        )

    if difference < 0:
        if abs(difference) >= policy.material_amount:
            return (
                f"the declaration paid {abs(difference):,.2f} less than the"
                f" {duty_owed:,.2f} the shipment owes, so there is a liability"
                f" to settle"
            )
        return (
            f"the declaration paid {abs(difference):,.2f} less than the"
            f" {duty_owed:,.2f} the shipment owes, which is too small to amend"
            f" the declaration over"
        )

    return (
        f"the declaration paid exactly the {duty_owed:,.2f} the shipment owes"
        f" at the {rate * 100:g}% rate"
    )


def book(
    declarations: tuple[Declaration, ...],
    policy: Policy,
) -> Book:
    """Analyse every declaration and return the book."""
    verdicts = tuple(analyse(d, policy) for d in declarations)
    return Book(verdicts=verdicts, policy=policy)
