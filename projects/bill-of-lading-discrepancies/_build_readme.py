#!/usr/bin/env python3
"""Build the README from the demo's own output.

The README quotes the tool's output. Typing that output by hand is how
it comes to be wrong, so it is pasted instead: this script runs the
demo and puts the result between the prose.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
README = PROJECT / "README.md"

HEAD = """# Bill of lading discrepancies

The bill of lading, the commercial invoice and the packing list all
say the same facts about a shipment. When they do not agree, the cargo
does not clear: the bank refuses to pay, or the terminal holds the
container until somebody fixes the paper.

This tool reads the documents and says which differences are
discrepancies, what each one does, and who has to fix it.

## What it does

You give it the documents of a shipment, the rules the checking bank
applies, and the policy the business runs on. It gives back:

- **which differences are discrepancies** and which are not
- **what each discrepancy does** -- holds the cargo, stops the payment,
  or only has to be corrected
- **who has to fix it** -- the carrier, the shipper, or the bank
- **how much money is at stake**, and how long there is to put it right

## The rules it applies

**A difference is not a discrepancy until the rules have been applied
to it.** The rules are not the same for every field, and a tool that
applies one rule to every field gets most of them wrong.

**A quantity can differ by a tolerance, but only when the invoice and
the other document agree with each other.** The quantity on the bill
may be up to five per cent out from the quantity on the invoice --
but only if the invoice quantity and the packing list quantity are
the same, so that the two tolerances are the same tolerance. When the
invoice and the packing list disagree with each other there is no
tolerance available at all.

**A weight can differ by a tolerance, on the same terms.**

**The number of packages is never tolerated.** The terminal counts the
packages, and the count is what the container is released against, so
the count cannot be approximate. There is no setting that turns this
tolerance on.

**A bill dated later than the invoice is a discrepancy. A bill dated
earlier is not.** The bank pays against the earlier date, so an
earlier date on the bill is not a discrepancy at all.

**The description must correspond with the invoice, not match it word
for word.** A bill that says "general cargo" where the invoice is
specific does not correspond, and the customs authority will not
release cargo it cannot identify.

**The terms of sale have to be named, with a place.** "FOB Busan" and
"CIF Oakland" are different terms, and they decide who pays for what.

## What the tool decides

| the question | the answer |
|---|---|
| Is this difference a discrepancy? | only after the rules for that field have been applied |
| What does it do? | holds the cargo, stops the payment, or only has to be corrected |
| Who has to fix it? | the carrier, the shipper, or the bank |
| How much is at stake? | the value of the goods, once, however many discrepancies there are |
| How long is there? | the cure days, from the arrival if the goods have sailed |

Two things the tool refuses to do:

- It will not call a difference inside a tolerance a discrepancy. It
  shows these differences separately, so that the reader can see the
  rules were applied rather than overlooked.
- It will not count the value of the goods twice. Several discrepancies
  holding the same cargo do not hold twice as much money.

## The output

"""

TAIL = """
## What the resolutions mean

**Ask the carrier to amend.** The bill of lading is the carrier's own
document, so the carrier can correct it. This is the usual answer for
a wrong date, a wrong port, or freight terms that do not agree.

**Ask the shipper to amend.** The invoice is the shipper's own
document. A description of the goods, a quantity, or a weight that
does not agree is fixed by the shipper correcting the invoice, and the
bill follows it.

**Tell the bank.** The bank is holding the payment and will not
release it while a discrepancy stands. A discrepancy that stops the
payment has to be disclosed, not corrected quietly and hoped for.

**Accept and proceed.** The difference is real but small enough that
fixing it costs more than it saves.

**Nothing to do.** The difference is inside a tolerance, or the rules
say it is acceptable. It is not a discrepancy.

## What the severities mean

The severity is cut on the money that can still be saved.

**critical.** More than the critical value is at stake. These have to
be worked first.

**high.** More than the high value is at stake.

**medium.** More than the medium value is at stake.

**low.** Some money is at stake. It is worth having, and it is not
worth urgent work.

**none.** Nothing is at stake.

## Running it

```
python3 scripts/run_demo.py
```

## Using it

```python
from datetime import date

from bld import (
    DocumentKind, FieldKind, Policy, Rules, Shipment, Value,
    assess, render_report,
)

rules = Rules(
    quantity_tolerance_pct=5.0,
    weight_tolerance_pct=5.0,
    later_date_is_discrepancy=True,
    description_must_correspond=True,
    incoterm_must_be_named=True,
    examination_days=5,
    cure_days=7,
    critical_value=100_000.0,
    high_value=50_000.0,
    medium_value=10_000.0,
    amendment_cost=250.0,
)

policy = Policy(
    as_at=date(2026, 4, 15),
    rules=rules,
    shipment_has_sailed=False,
    cargo_value=185_000.0,
)

shipment = Shipment(
    reference="OOLU-3341877",
    master_bill=(
        Value(
            kind=DocumentKind.BILL_OF_LADING,
            field=FieldKind.PACKAGES,
            value="400 bales",
        ),
    ),
    house_bill=(),
    invoice=(
        Value(
            kind=DocumentKind.COMMERCIAL_INVOICE,
            field=FieldKind.PACKAGES,
            value="380 bales",
        ),
    ),
    packing_list=(
        Value(
            kind=DocumentKind.PACKING_LIST,
            field=FieldKind.PACKAGES,
            value="380 bales",
        ),
    ),
)

assessments = assess(shipment, policy)
print(render_report(assessments, policy, shipment, policy.rules))
```

## Checks

```
make check
```

- `make test` runs the tests.
- `make regressions` breaks each rule on purpose and checks that a test
  notices. A test that cannot fail on the broken code is not guarding
  anything.
- `make readme` checks that this file quotes the tool's own output,
  character for character.
"""


def main() -> int:
    """Write the README."""
    result = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=PROJECT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print("the demo failed")
        print(result.stdout)
        print(result.stderr)
        return 1

    output = result.stdout.rstrip("\n")
    README.write_text(f"{HEAD}```\n{output}\n```\n{TAIL}")
    print("the README is written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
