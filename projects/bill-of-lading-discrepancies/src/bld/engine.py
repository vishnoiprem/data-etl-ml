"""What the tool works out.

One rule ties the whole thing together: a difference between two
documents is not a discrepancy until the rules have been applied to
it. The rules are not uniform. A quantity three per cent over is
perfectly acceptable when the invoice says the same thing and is a
discrepancy when it does not. The number of packages is never
tolerated at all. A bill dated later than the invoice is a
discrepancy and a bill dated earlier is not.

Tools that apply one rule to every field get most of these wrong, and
the difference matters: a discrepancy that holds the cargo is a
different kind of problem from one that only costs a fee.
"""

from __future__ import annotations

from datetime import date, datetime

from bld.model import (
    Discrepancy,
    DiscrepancyAssessment,
    DocumentKind,
    Effect,
    FieldKind,
    Policy,
    Resolution,
    Rules,
    Severity,
    Shipment,
    Value,
)

#: The number words a bill of lading uses.
NUMBER_WORDS: dict[str, float] = {
    "zero": 0.0,
    "one": 1.0,
    "two": 2.0,
    "three": 3.0,
    "four": 4.0,
    "five": 5.0,
    "six": 6.0,
    "seven": 7.0,
    "eight": 8.0,
    "nine": 9.0,
    "ten": 10.0,
    "eleven": 11.0,
    "twelve": 12.0,
    "thirteen": 13.0,
    "fourteen": 14.0,
    "fifteen": 15.0,
    "sixteen": 16.0,
    "seventeen": 17.0,
    "eighteen": 18.0,
    "nineteen": 19.0,
    "twenty": 20.0,
    "thirty": 30.0,
    "forty": 40.0,
    "fifty": 50.0,
    "sixty": 60.0,
    "seventy": 70.0,
    "eighty": 80.0,
    "ninety": 90.0,
    "hundred": 100.0,
    "thousand": 1000.0,
}

#: The multipliers that make a number word composite.
MULTIPLIERS: dict[str, float] = {
    "hundred": 100.0,
    "thousand": 1000.0,
}


def _text(value: Value | None) -> str:
    """What a value says, in a form that can be compared."""
    if value is None or not value.present:
        return ""
    return " ".join(value.value.split()).lower()


def _same(left: str, right: str) -> bool:
    """Whether two statements say the same thing.

    Case and spacing do not count. Everything else does: "two hundred
    cartons" and "200 cartons" are different statements, and the
    checking bank does not read them as the same.
    """
    if left == right:
        return True
    return left.replace(",", "").replace(" ", "") == right.replace(",", "").replace(
        " ", ""
    )


def _first_number(text: str) -> float | None:
    """The first number in a statement, if it carries one.

    A bill of lading says "500 cartons", not "500", and "18.600 kg",
    not "18600". A parser that insists on the whole statement being a
    number reads none of them, and then no tolerance ever applies and
    every quantity difference becomes a discrepancy that holds the
    cargo.

    The number may be written in figures or in words, with or without
    thousands separators, and it may be followed by a unit, which is
    not part of the number.
    """
    if not text:
        return None

    # Figures first: a run of digits, with thousands separators. The
    # separator is a comma in the English form and a full stop in the
    # European one, so "18.600 kg" is eighteen thousand six hundred and
    # not eighteen point six. A single separator with three digits
    # after it is a thousands separator; anything else is a decimal
    # point.
    digits = ""
    seen_digit = False
    for char in text:
        if char.isdigit():
            digits += char
            seen_digit = True
        elif char in ",." and seen_digit and digits:
            digits += char
        else:
            if seen_digit:
                break
    if seen_digit:
        cleaned = digits
        separator = ""
        for char in cleaned:
            if char in ",.":
                separator = char
                break
        if separator:
            head, _, tail = cleaned.partition(separator)
            if len(tail) == 3 and tail.isdigit() and head.isdigit():
                # A thousands separator.
                cleaned = head + tail
            elif separator == ",":
                cleaned = head + "." + tail
            else:
                cleaned = cleaned
        if cleaned.endswith("."):
            cleaned = cleaned[:-1]
        if cleaned and not cleaned.startswith(".") and cleaned.isdigit():
            try:
                return float(cleaned)
            except ValueError:
                pass
        elif cleaned and cleaned.count(".") == 1:
            head, _, tail = cleaned.partition(".")
            if head.isdigit() and tail.isdigit() and len(tail) != 3:
                try:
                    return float(cleaned)
                except ValueError:
                    pass

    # Then words: "twelve pallets", "two hundred cartons", "three
    # hundred and twenty bales".
    return _words_number(text)


def _words_number(text: str) -> float | None:
    """A number written in words, if the statement carries one."""
    tokens = [
        token
        for token in "".join(char if char.isalnum() else " " for char in text).split()
        if token
    ]
    if not tokens:
        return None

    total = 0.0
    current = 0.0
    found = False
    for token in tokens:
        lowered = token.lower()
        if lowered == "and":
            # "three hundred and twenty". The "and" carries no
            # value; it just sits between the two halves.
            if found:
                continue
            break
        if lowered not in NUMBER_WORDS:
            # The first word that is not a number ends the number. The
            # rest is the unit or the description.
            break
        found = True
        value = NUMBER_WORDS[lowered]
        if lowered in MULTIPLIERS:
            if current == 0.0:
                current = 1.0
            total += current * value
            current = 0.0
        else:
            current += value
    if not found:
        return None
    return total + current


def _within_tolerance(
    left: float | None,
    right: float | None,
    pct: float | None,
) -> bool:
    """Whether two numbers are close enough to each other.

    A tolerance of five per cent means the difference may be up to five
    per cent of the larger of the two, so that a tolerance stated in
    one direction covers both.
    """
    if pct is None:
        return False
    if left is None or right is None:
        return False
    biggest = max(abs(left), abs(right))
    if biggest == 0.0:
        return True
    difference = abs(left - right)
    return (difference / biggest) * 100.0 <= pct


def _corresponds(bill: str, other: str) -> bool:
    """Whether the description on the bill corresponds with the invoice.

    Correspondence is not identity. "10 pallets of cotton drill,
    5000 metres" contains "cotton drill"; that is enough. But
    "general cargo" does not correspond with a specific description,
    because it says nothing.
    """
    if _same(bill, other):
        return True
    if not bill or not other:
        return False
    words = {w for w in bill.replace(",", " ").split() if len(w) > 3}
    if not words:
        return False
    other_words = set(other.replace(",", " ").split())
    # Every substantial word in the bill's description has to appear
    # in the other document. A bill that adds a description the
    # invoice does not carry is stating more than the invoice does.
    return words.issubset(other_words)


def _date_from(value: str) -> date | None:
    """A date out of a statement, if there is one."""
    if not value:
        return None
    cleaned = value.strip()
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def _effect_for(field: FieldKind, is_discrepancy: bool) -> Effect:
    """What the difference does to the cargo.

    The effects are not the same for every field. A wrong date of
    shipment stops the bank paying. A wrong port of discharge stops
    the cargo. A wrong description of the goods, if it is general where
    the invoice is specific, stops the cargo as well, because the
    customs authority will not release cargo it cannot identify.
    """
    if not is_discrepancy:
        return Effect.NOT_A_DISCREPANCY

    if field is FieldKind.DATE_OF_SHIPMENT:
        # The bank will not pay against a bill that says the goods
        # sailed later than the invoice does.
        return Effect.HOLD_PAYMENT

    if field is FieldKind.QUANTITY:
        # A quantity that does not agree with the invoice is what
        # customs checks, and it stops the release.
        return Effect.HOLD

    if field is FieldKind.PACKAGES:
        # The terminal counts the packages. If the count does not
        # agree, the container does not open cleanly.
        return Effect.HOLD

    if field is FieldKind.WEIGHT:
        # Weight is what the crane and the check weigh machine use.
        return Effect.HOLD

    if field is FieldKind.DESCRIPTION:
        # A general description where the invoice is specific is the
        # classic hold: the cargo cannot be identified.
        return Effect.HOLD

    if field is FieldKind.PARTIES:
        # The parties are who the cargo is consigned to. A wrong
        # consignee is not a paperwork error.
        return Effect.HOLD

    if field is FieldKind.PORT_OF_LOADING:
        return Effect.HOLD

    if field is FieldKind.PORT_OF_DISCHARGE:
        # A wrong discharge port sends the cargo to the wrong place.
        return Effect.HOLD

    if field is FieldKind.INCOTERM:
        # A wrong Incoterm decides who pays for what. It does not
        # stop the cargo, but it decides the bill.
        return Effect.CORRECT

    # The freight terms are who pays and when. It does not stop
    # anything; it decides who settles up.
    return Effect.CORRECT


def _resolution_for(field: FieldKind, effect: Effect) -> Resolution:
    """What has to be done about the difference.

    Who has to fix it depends on whose document is wrong. The carrier
    can amend its own bill; the shipper has to amend its own invoice.
    """
    if effect is Effect.NOT_A_DISCREPANCY:
        return Resolution.NOTHING_TO_DO

    if effect is Effect.HOLD_PAYMENT:
        # The bank is the one holding the payment. It has to be told.
        return Resolution.DISCLOSE_TO_THE_BANK

    if field in (FieldKind.DATE_OF_SHIPMENT, FieldKind.INCOTERM, FieldKind.FREIGHT_TERMS):
        # These are the carrier's to fix. The bill is the carrier's
        # document.
        return Resolution.ASK_THE_CARRIER_TO_AMEND

    if field in (FieldKind.DESCRIPTION, FieldKind.QUANTITY, FieldKind.WEIGHT):
        # The goods are the shipper's, and so is the invoice that
        # describes them. The bill follows the invoice.
        return Resolution.ASK_THE_SHIPPER_TO_AMEND

    # The number of packages and the parties can be on either
    # document, and the ports are the carrier's.
    return Resolution.ASK_THE_CARRIER_TO_AMEND


def _severity_for(amount: float, rules: Rules) -> Severity:
    """The band, cut on the consequences."""
    if amount <= 0.0:
        return Severity.NONE
    if amount >= rules.critical_value:
        return Severity.CRITICAL
    if amount >= rules.high_value:
        return Severity.HIGH
    if amount >= rules.medium_value:
        return Severity.MEDIUM
    return Severity.LOW


def _tolerance_available(
    shipment: Shipment,
    field: FieldKind,
) -> bool:
    """Whether the tolerance on this field is available at all.

    The quantity and weight tolerances are conditional. They are
    available only when the invoice states the same quantity or weight
    as the other document, so that the two tolerances are the same
    tolerance. When the invoice and the packing list disagree with
    each other there is no single tolerance to apply, and none is
    available.

    The number of packages is never tolerated, whatever the other
    documents say.
    """
    if field is FieldKind.PACKAGES:
        return False

    invoice = shipment.values(DocumentKind.COMMERCIAL_INVOICE, field)
    packing = shipment.values(DocumentKind.PACKING_LIST, field)
    if invoice is None or packing is None:
        # Without both there is nothing to correspond, so the
        # conditional tolerance cannot be established.
        return False
    return _same(_text(invoice), _text(packing))


def assess_discrepancy(
    discrepancy: Discrepancy,
    rules: Rules,
    policy: Policy,
    tolerance_available: bool = True,
) -> DiscrepancyAssessment:
    """Work out what one difference is really worth."""
    field = discrepancy.field
    bill = discrepancy.bill_value.strip()
    other = discrepancy.other_value.strip()

    is_discrepancy = True
    note = ""

    if field is FieldKind.QUANTITY:
        bill_number = _first_number(bill)
        other_number = _first_number(other)
        if rules.quantity_tolerance_pct is None:
            note = "no quantity tolerance is available"
        elif not tolerance_available:
            note = (
                "the invoice quantity and the packing list quantity do "
                "not agree, so the quantity tolerance is not available"
            )
        elif _within_tolerance(
            bill_number, other_number, rules.quantity_tolerance_pct
        ):
            is_discrepancy = False
            note = "inside the quantity tolerance"
        else:
            note = (
                "outside the quantity tolerance of "
                f"{rules.quantity_tolerance_pct:g} per cent"
            )

    elif field is FieldKind.WEIGHT:
        bill_number = _first_number(bill)
        other_number = _first_number(other)
        if rules.weight_tolerance_pct is None:
            note = "no weight tolerance is available"
        elif not tolerance_available:
            note = (
                "the invoice weight and the packing list weight do not "
                "agree, so the weight tolerance is not available"
            )
        elif _within_tolerance(
            bill_number, other_number, rules.weight_tolerance_pct
        ):
            is_discrepancy = False
            note = "inside the weight tolerance"
        else:
            note = (
                "outside the weight tolerance of "
                f"{rules.weight_tolerance_pct:g} per cent"
            )

    elif field is FieldKind.PACKAGES:
        # The number of packages is never tolerated. The terminal
        # counts them, and the count is what the container is released
        # against, so the count cannot be approximate.
        #
        # The rule that says packages are never tolerated is not a
        # setting that can be turned on. A rule that could be turned
        # on would be a trap: a caller who sets it would get packages
        # tolerated and would not find out until the cargo was held.
        if _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the number of packages agrees"
        else:
            note = "the number of packages is never tolerated"

    elif field is FieldKind.DATE_OF_SHIPMENT:
        bill_date = _date_from(bill)
        other_date = _date_from(other)
        if bill_date is None or other_date is None:
            note = "one of the dates could not be read"
        elif not rules.later_date_is_discrepancy:
            is_discrepancy = False
            note = "the rules do not treat a later date as a discrepancy"
        elif bill_date > other_date:
            note = (
                "the bill says the goods sailed later than the other "
                "document"
            )
        else:
            # A bill dated earlier than the invoice is not a
            # discrepancy. The bank pays against the earlier date.
            is_discrepancy = False
            note = "the bill is dated no later than the other document"

    elif field is FieldKind.DESCRIPTION:
        if rules.description_must_correspond:
            if _corresponds(bill.lower(), other.lower()):
                is_discrepancy = False
                note = "the description corresponds"
            else:
                note = "the description does not correspond"
        elif _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the descriptions agree"
        else:
            note = "the descriptions do not agree"

    elif field is FieldKind.PARTIES:
        if _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the parties agree"
        else:
            note = "the parties do not agree"

    elif field is FieldKind.INCOTERM:
        bill_terms = bill.split()
        other_terms = other.split()
        if not bill_terms:
            is_discrepancy = False
            note = "the bill names no terms of sale"
        elif not rules.incoterm_must_be_named:
            # The named place is not required, so only the term
            # itself is compared. "FOB" against "FOB Shanghai" is the
            # same term of sale; the place is extra.
            if bill_terms[0].upper() == other_terms[0].upper():
                is_discrepancy = False
                note = "the terms of sale agree"
            else:
                note = "the terms of sale do not agree"
        elif len(bill_terms) >= 2 and len(other_terms) >= 2:
            if bill_terms[0].upper() == other_terms[0].upper() and (
                bill_terms[1].lower() == other_terms[1].lower()
            ):
                is_discrepancy = False
                note = "the terms of sale and the named place agree"
            else:
                note = "the terms of sale or the named place do not agree"
        else:
            note = "the terms of sale are not named with a place"

    elif field in (FieldKind.PORT_OF_LOADING, FieldKind.PORT_OF_DISCHARGE):
        if _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the ports agree"
        else:
            note = "the ports do not agree"

    elif field is FieldKind.FREIGHT_TERMS:
        if _same(bill.lower(), other.lower()):
            is_discrepancy = False
            note = "the freight terms agree"
        else:
            note = "the freight terms do not agree"

    effect = _effect_for(field, is_discrepancy)
    resolution = _resolution_for(field, effect)
    money = amount_at_stake(effect, policy, rules)
    severity = _severity_for(money, rules)

    if effect is Effect.NOT_A_DISCREPANCY:
        days_to_cure = 0
    elif policy.shipment_has_sailed:
        # The goods are at sea. The clock starts when they arrive, not
        # now, so the days left are the ones after the sailing.
        days_to_cure = rules.cure_days_after_sailing
    else:
        days_to_cure = rules.cure_days

    return DiscrepancyAssessment(
        discrepancy=discrepancy,
        rules=rules,
        is_discrepancy=is_discrepancy,
        effect=effect,
        resolution=resolution,
        severity=severity,
        amount_at_stake=money,
        days_to_cure=days_to_cure,
        note=note,
    )


def amount_at_stake(effect: Effect, policy: Policy, rules: Rules) -> float:
    """The money at stake in a difference.

    A difference that holds the cargo is worth the value of the goods,
    because that is what is stuck. A difference that only has to be
    corrected is worth the cost of the correction, because that is all
    it costs.
    """
    if effect is Effect.NOT_A_DISCREPANCY:
        return 0.0
    if effect is Effect.HOLD:
        return policy.cargo_value
    if effect is Effect.HOLD_PAYMENT:
        # The money is stuck, but the goods are not. It is worth the
        # value of the goods up to the amount of the payment, which
        # the tool does not know, so it is worth the value of the
        # goods.
        return policy.cargo_value
    return rules.amendment_cost


#: The comparisons the tool makes. The bill is checked against the
#: documents that have to agree with it, and the invoice and the
#: packing list are checked against each other, because the tolerance
#: rules depend on whether they correspond.
COMPARISONS: tuple[tuple[DocumentKind, DocumentKind], ...] = (
    (DocumentKind.BILL_OF_LADING, DocumentKind.COMMERCIAL_INVOICE),
    (DocumentKind.BILL_OF_LADING, DocumentKind.PACKING_LIST),
    (DocumentKind.HOUSE_BILL, DocumentKind.BILL_OF_LADING),
    (DocumentKind.HOUSE_BILL, DocumentKind.COMMERCIAL_INVOICE),
    (DocumentKind.COMMERCIAL_INVOICE, DocumentKind.PACKING_LIST),
)

#: The facts the tool compares.
FIELDS: tuple[FieldKind, ...] = (
    FieldKind.DESCRIPTION,
    FieldKind.QUANTITY,
    FieldKind.PACKAGES,
    FieldKind.WEIGHT,
    FieldKind.DATE_OF_SHIPMENT,
    FieldKind.PARTIES,
    FieldKind.INCOTERM,
    FieldKind.PORT_OF_LOADING,
    FieldKind.PORT_OF_DISCHARGE,
    FieldKind.FREIGHT_TERMS,
)


def find_discrepancies(shipment: Shipment) -> tuple[Discrepancy, ...]:
    """Every difference between the documents.

    This finds the differences. It does not decide whether they are
    discrepancies: that is the rules' job, and it happens in the
    assessment. Keeping the two apart is what lets the same difference
    be a discrepancy under one set of rules and not under another.

    A difference is reported once per pair of documents, and a
    difference between the bill and two documents that agree with each
    other is one difference, not two. A reader told "six
    discrepancies" when there are three will stop reading.
    """
    found: list[Discrepancy] = []

    for against, compared_with in COMPARISONS:
        if against is DocumentKind.HOUSE_BILL and not shipment.house_bill:
            # There is no house bill. Nothing to compare.
            continue
        for field in FIELDS:
            first = shipment.values(against, field)
            second = shipment.values(compared_with, field)
            if first is None or second is None:
                # One of the documents does not carry the fact at all.
                # That is a different matter, and it is not a
                # difference between two statements.
                continue
            if _same(first.value.strip().lower(), second.value.strip().lower()):
                # The two documents say the same thing. Not a
                # difference.
                continue
            found.append(
                Discrepancy(
                    field=field,
                    against=against,
                    compared_with=compared_with,
                    bill_value=first.value,
                    other_value=second.value,
                )
            )

    return tuple(_deduplicated(found))


def _deduplicated(found: list[Discrepancy]) -> list[Discrepancy]:
    """One entry per difference, not one per pair of documents.

    The bill says 400 bales and both the invoice and the packing list
    say 380. That is one difference in the number of packages, and it
    has to be reported once. Reporting it twice doubles the count of
    discrepancies and doubles the money at stake.
    """
    kept: list[Discrepancy] = []
    seen: set[tuple[FieldKind, str, str]] = set()
    for difference in found:
        key = (difference.field, difference.bill_value.strip().lower(),
               difference.other_value.strip().lower())
        if key in seen:
            continue
        seen.add(key)
        kept.append(difference)
    return kept


def assess(
    shipment: Shipment,
    policy: Policy,
) -> tuple[DiscrepancyAssessment, ...]:
    """Work out every difference in the shipment."""
    rules = policy.rules
    return tuple(
        assess_discrepancy(
            d,
            rules,
            policy,
            tolerance_available=_tolerance_available(shipment, d.field),
        )
        for d in find_discrepancies(shipment)
    )


def real_discrepancies(
    assessments: tuple[DiscrepancyAssessment, ...],
) -> tuple[DiscrepancyAssessment, ...]:
    """The differences that are discrepancies.

    The ones that are inside a tolerance, or that the rules say are
    acceptable, are not discrepancies. They are differences, and the
    report has to keep them apart from the rest, because a reader who
    is told "you have nine discrepancies" when there are two will stop
    reading.
    """
    return tuple(a for a in assessments if a.is_discrepancy)


def differences_that_are_not_discrepancies(
    assessments: tuple[DiscrepancyAssessment, ...],
) -> tuple[DiscrepancyAssessment, ...]:
    """The differences the rules say are acceptable.

    These are shown, but shown as what they are. A quantity three per
    cent over, with a matching invoice, is worth telling the reader
    about -- it is how the reader knows the tolerance was applied
    rather than overlooked -- but it is not a discrepancy.
    """
    return tuple(a for a in assessments if not a.is_discrepancy)


def holding_discrepancies(
    assessments: tuple[DiscrepancyAssessment, ...],
) -> tuple[DiscrepancyAssessment, ...]:
    """The discrepancies that stop the cargo moving."""
    return tuple(a for a in assessments if a.holds_the_cargo)


def blocking_payment(
    assessments: tuple[DiscrepancyAssessment, ...],
) -> tuple[DiscrepancyAssessment, ...]:
    """The discrepancies that stop the money moving."""
    return tuple(a for a in assessments if a.blocks_payment)


def total_at_stake(assessments: tuple[DiscrepancyAssessment, ...]) -> float:
    """The money at stake.

    The value of the goods held up, counted once. Two discrepancies
    that both hold the same cargo do not hold twice as much money, and
    a total that says otherwise sends the reader looking for a second
    pile of goods that is not there.
    """
    holding = holding_discrepancies(assessments)
    blocking = blocking_payment(assessments)
    if holding or blocking:
        return max(a.amount_at_stake for a in holding + blocking)
    return sum(a.amount_at_stake for a in assessments)


def total_to_amend(assessments: tuple[DiscrepancyAssessment, ...]) -> float:
    """The cost of putting the discrepancies right."""
    return sum(
        a.amount_at_stake
        for a in assessments
        if a.is_discrepancy and a.effect is Effect.CORRECT
    )


def worst_severity(assessments: tuple[DiscrepancyAssessment, ...]) -> Severity:
    """The worst band in the shipment."""
    order = [
        Severity.NONE,
        Severity.LOW,
        Severity.MEDIUM,
        Severity.HIGH,
        Severity.CRITICAL,
    ]
    real = real_discrepancies(assessments)
    if not real:
        return Severity.NONE
    return max((a.severity for a in real), key=order.index)
