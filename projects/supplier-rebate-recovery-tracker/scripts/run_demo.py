#!/usr/bin/env python3
"""The worked example.

Eight periods of spending with eight suppliers, and what each one is
worth.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rbt import (  # noqa: E402
    Agreement,
    Band,
    Period,
    Policy,
    book,
    render_report,
)

POLICY = Policy(
    material_amount=1_000.0,
    collection_rate=0.90,
    chase_rate=0.80,
)

#: Steel. A volume rebate on everything the business buys. It reached
#: the tier three months ago, nobody claimed it, and the window is
#: still open. This is the money the tool exists to find.
STEEL = Agreement(
    supplier="steelworks",
    bands=(
        Band(threshold=100_000.0, rate=0.02, name="silver"),
        Band(threshold=250_000.0, rate=0.035, name="gold"),
        Band(threshold=500_000.0, rate=0.05, name="platinum"),
    ),
)

#: Packaging. A different shape of agreement: the rebate is on the
#: volume of *units*, and only part of the spend qualifies. The freight
#: is the supplier's problem, not the business's, so it must not count
#: towards the tier.
PACKAGING = Agreement(
    supplier="packline",
    bands=(
        Band(threshold=50_000.0, rate=0.015, name="standard"),
        Band(threshold=120_000.0, rate=0.03, name="premium"),
    ),
    qualifying_share=0.75,
)

#: Freight. A flat rate on everything, no tiers at all. It will never
#: reach a tier, because there is no tier to reach.
FREIGHT = Agreement(
    supplier="roadline",
    bands=(),
)

#: Chemicals. Two tiers, and the business is close to the second one.
#: Whether spending a little more is worth it is the question.
CHEMICALS = Agreement(
    supplier="chemco",
    bands=(
        Band(threshold=80_000.0, rate=0.02, name="standard"),
        Band(threshold=100_000.0, rate=0.05, name="preferred"),
    ),
)

#: Electronics. A big rebate, and the window closed last month. The
#: money is gone. The lesson is that it will happen again.
ELECTRONICS = Agreement(
    supplier="voltparts",
    bands=(
        Band(threshold=200_000.0, rate=0.04, name="partner"),
    ),
)

#: Office supplies. A tiny rebate, well inside the window. It is not
#: worth an email.
OFFICE = Agreement(
    supplier="stationers",
    bands=(
        Band(threshold=5_000.0, rate=0.01, name="standard"),
    ),
)

#: Textiles. A tier reached with plenty of time left and a big rebate.
#: The straightforward case.
TEXTILES = Agreement(
    supplier="loomworks",
    bands=(
        Band(threshold=150_000.0, rate=0.025, name="preferred"),
    ),
)

#: Timber. Nothing earned, and no higher tier: the agreement's top
#: band is below where the business already is, so there is nothing to
#: chase and nothing to claim.
TIMBER = Agreement(
    supplier="pinegrove",
    bands=(
        Band(threshold=20_000.0, rate=0.01, name="standard"),
    ),
)

#: Bearings. The business is a little under the preferred tier, and the
#: rate step is big enough that spending a little more pays for
#: itself. This is the case the tool exists for: money that is not
#: being earned because nobody noticed how close the tier was.
BEARINGS = Agreement(
    supplier="bearingco",
    bands=(
        Band(threshold=40_000.0, rate=0.01, name="standard"),
        Band(threshold=46_000.0, rate=0.08, name="preferred"),
    ),
)

BOOK = book(
    (
        (Period("Q1", spend=260_000.0, days_to_claim=41), STEEL),
        (Period("Q2", spend=118_000.0, days_to_claim=12), PACKAGING),
        (Period("Q3", spend=64_000.0, days_to_claim=90), FREIGHT),
        (Period("Q1", spend=94_000.0, days_to_claim=55), CHEMICALS),
        (Period("Q4", spend=215_000.0, days_to_claim=-23), ELECTRONICS),
        (Period("Q4", spend=6_400.0, days_to_claim=20), OFFICE),
        (Period("Q2", spend=163_000.0, days_to_claim=8), TEXTILES),
        (Period("Q3", spend=31_000.0, days_to_claim=75), TIMBER),
        (Period("Q2", spend=44_000.0, days_to_claim=33), BEARINGS),
    ),
    POLICY,
)


def main() -> int:
    print(render_report(BOOK))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
