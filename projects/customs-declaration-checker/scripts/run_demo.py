#!/usr/bin/env python3
"""Run the customs declaration checker over a set of entries.

The declarations below are chosen to exercise the rules that are easy
to get wrong: a preference claimed by goods that do not qualify for
one, an additional measure that the preference does not reduce, a
goods classified under the wrong line, a customs value that is too
low, a restricted line, and a value nobody has explained.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cdc import (  # noqa: E402
    Declaration,
    Origin,
    Policy,
    Preference,
    TariffLine,
    Valuation,
    ValuationBasis,
    book,
)
from cdc.report import render_report  # noqa: E402

POLICY = Policy(
    material_amount=500.0,
    recovery_rate=0.50,
    value_tolerance=0.05,
)

#: The tariff lines the declarations are made against.
PHONES = TariffLine(
    code="8517.62",
    description="telephones for cellular networks",
    rate=0.00,
    preferential_rate=0.00,
)
PHONES_WRONG = TariffLine(
    code="8517.13",
    description="smartphones",
    rate=0.00,
)
LAPTOPS = TariffLine(
    code="8471.30",
    description="portable computers",
    rate=0.00,
    preferential_rate=0.00,
)
TEXTILES = TariffLine(
    code="5208.32",
    description="cotton garments",
    rate=0.12,
    preferential_rate=0.00,
)
STEEL = TariffLine(
    code="7208.39",
    description="flat rolled iron or steel",
    rate=0.06,
    preferential_rate=0.00,
    additional_measure=0.25,
)
RESTRICTED = TariffLine(
    code="9306.30",
    description="cartridge ammunition",
    rate=0.00,
    restricted=True,
)
WINE = TariffLine(
    code="2204.21",
    description="wine in containers of two litres or less",
    rate=0.05,
    preferential_rate=0.00,
)
MACHINERY = TariffLine(
    code="8479.89",
    description="machinery with individual functions",
    rate=0.025,
    preferential_rate=0.00,
)

DECLARATIONS = (
    # A claim that is worth making: the goods were declared under a
    # line that carries 12% when they belong under one that carries
    # none.
    Declaration(
        reference="CD-2001",
        description="mobile phones, 2,000 units",
        declared_line=TEXTILES,
        correct_line=PHONES_WRONG,
        origin=Origin(country="vietnam"),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=120_000.0,
            correct_value=120_000.0,
        ),
        duty_paid=14_400.0,
    ),
    # A preferential rate claimed by goods that do not qualify for
    # one. The whole difference is at risk.
    Declaration(
        reference="CD-2002",
        description="cotton garments, 4,000 units",
        declared_line=TEXTILES,
        origin=Origin(country="india", qualifies=False),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=85_000.0,
            correct_value=85_000.0,
        ),
        preference=Preference.GSP,
        duty_paid=0.0,
    ),
    # An additional measure that the preferential rate does not
    # reduce. The goods qualify for the preference, but the measure
    # is charged on top of it.
    Declaration(
        reference="CD-2003",
        description="flat rolled steel, 200 tonnes",
        declared_line=STEEL,
        origin=Origin(country="turkey", qualifies=True),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=240_000.0,
            correct_value=240_000.0,
        ),
        preference=Preference.FTA,
        duty_paid=74_400.0,
    ),
    # A customs value that is too low. There is no money back -- there
    # is a liability.
    Declaration(
        reference="CD-2004",
        description="portable computers, 500 units",
        declared_line=LAPTOPS,
        origin=Origin(country="taiwan"),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=200_000.0,
            correct_value=260_000.0,
        ),
        duty_paid=0.0,
    ),
    # A restricted line: the goods cannot be imported at all without
    # a licence, whatever the rate.
    Declaration(
        reference="CD-2005",
        description="cartridge ammunition, 500 boxes",
        declared_line=RESTRICTED,
        origin=Origin(country="united kingdom"),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=45_000.0,
            correct_value=45_000.0,
        ),
        duty_paid=0.0,
    ),
    # A value nobody has explained. Nothing can be checked.
    Declaration(
        reference="CD-2006",
        description="wine, 12,000 bottles",
        declared_line=WINE,
        origin=Origin(country="france"),
        valuation=Valuation(
            basis=ValuationBasis.UNKNOWN,
            customs_value=96_000.0,
        ),
        duty_paid=4_800.0,
    ),
    # A small over-payment. It is reported, but it is not worth a
    # claim.
    Declaration(
        reference="CD-2007",
        description="machinery parts, 40 crates",
        declared_line=MACHINERY,
        origin=Origin(country="germany"),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=60_000.0,
            correct_value=60_000.0,
        ),
        duty_paid=1_650.0,
    ),
    # A declaration that is right.
    Declaration(
        reference="CD-2008",
        description="portable computers, 120 units",
        declared_line=LAPTOPS,
        origin=Origin(country="taiwan"),
        valuation=Valuation(
            basis=ValuationBasis.TRANSACTION_VALUE,
            customs_value=48_000.0,
            correct_value=48_000.0,
        ),
        duty_paid=0.0,
    ),
)


def main() -> int:
    """Print the whole book."""
    the_book = book(DECLARATIONS, POLICY)
    print(render_report(the_book))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
