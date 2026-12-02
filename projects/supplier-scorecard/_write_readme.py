#!/usr/bin/env python3
"""Write the README, with every output block taken from the demo.

The README is generated rather than written by hand so that it cannot
drift from what the tool actually prints. Every block of report
output below is lifted out of the demo's own stdout, character for
character, and `check_suppliers_readme.py` checks the result.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def demo_output() -> str:
    completed = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise SystemExit(completed.stdout + completed.stderr)
    return completed.stdout


def section(output: str, header: str) -> str:
    """The block of output that starts with a header.

    A report is a title, a rule, and then the body. The body runs
    until the next rule of equals signs, which is the title of the
    next report.

    The rule immediately *below* the title is part of the report and
    must not end the block, so the search for the end starts after
    the title and skips the rule that follows it.
    """
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == header.strip():
            start = index
            break
    if start is None:
        raise SystemExit(f"the demo does not print {header!r}")

    # Walk forward to the next rule of equals signs. The rule that
    # closes the title is the one immediately below it, and that one
    # is part of the report, so the search starts after it.
    end = len(lines)
    for index in range(start + 2, len(lines)):
        stripped = lines[index].strip()
        if stripped and set(stripped) == {"="}:
            end = index
            break

    block = lines[start:end]
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(block)


def result_for(output: str, supplier: str) -> str:
    """The whole detail page for one supplier."""
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == supplier and lines[index + 1].startswith("="):
            start = index
            break
    if start is None:
        raise SystemExit(f"the demo does not show {supplier}")

    end = len(lines)
    for index in range(start + 3, len(lines)):
        if lines[index].startswith("====") and index > start + 3:
            end = index
            break
    return "\n".join(lines[start:end]).rstrip()


def main() -> int:
    output = demo_output()

    summary = section(output, "  THE SUPPLIER SCORECARD")
    scorecard = section(output, "  THE SCORECARD")
    problems = section(output, "  THE ONES THAT NEED SOMETHING DONE")
    detail = result_for(output, "Redfern Hardware")

    readme = f"""# Supplier Performance Scorecard

Every business buys from suppliers, and every business keeps score on them
somewhere — usually in somebody's head, or in a spreadsheet nobody trusts.
The result is that the same conversation happens every year: which suppliers
are good, which are a problem, and what do we do about the ones that are.

The trouble is that the question has more than one answer, and a single score
cannot hold all of it. A supplier can deliver perfectly, get everything
right, be difficult to get hold of, and charge ten percent over the market.
Those are four different things, and they do not move together.

So this project scores every supplier on **four separate things**:

- **Delivery** — did it arrive, and when
- **Quality** — did it arrive right
- **Price** — is it competitive
- **Responsiveness** — can it be reached when something goes wrong

And then it works out the two things that actually decide what to do:

- **what the failures are costing** — money, in real numbers
- **what to do about it** — keep, review, escalate, manage, replace, or don't
  know yet

## The four scores are not averaged into one

This is the part that is easy to get wrong.

A supplier that delivers late every single time and is otherwise excellent
has a **good average** and a **delivery problem**. If the verdict is decided
by the average, that supplier gets a passing grade and stays. So the verdict
is decided by the **weakest of the four parts**, not the average.

The average is still reported, because people ask for one number. It is just
not the number that decides anything.

## There are four answers, not three

A supplier's weakest score falls somewhere on a scale, and the policy says
what each part of the scale means.

| Weakest score | Verdict | What it means |
|---|---|---|
| at or above the target | **keep** | performing, leave it alone |
| below the target | **review** | a part of it is below target — worth a conversation |
| below the critical score | **escalate** | it is more than a conversation — put it in front of somebody who can decide |
| below the replace score | **replace** | worth looking for another one |

The middle band is the one that used to be missing, and it is the one that
costs money.

A supplier scoring 55 and one scoring 79 used to get the **same** answer:
"review". Which is the same as saying that a supplier which is failing and a
supplier which is nearly fine both need somebody to go and have a chat. The
critical score is where that stops being enough.

## The policy decides, and every threshold is read

Three thresholds, all read from the policy, and they have to be in order:

| Setting | What it decides |
|---|---|
| `target_score` | below this, a part of it is a problem |
| `critical_score` | below this, a part of it is serious |
| `replace_below` | below this, a supplier is worth replacing |

A policy whose thresholds run the wrong way round describes a band that
cannot exist, so it is rejected when it is built.

## A supplier the business depends on is never replaced

A critical supplier — one the business cannot do without — is managed rather
than replaced. That much is obvious.

But "managed" is not the same as "not serious". A critical supplier that is
bad enough to be replaced is still the worst thing in the book, and saying
"manage" about it hides that. It gets **manage urgently** instead, so the
reader can tell a supplier that needs a phone call from one that needs a
decision.

## The price gap is not a performance failure

Also easy to get wrong, and this is the one that hides real money.

A supplier who is ten percent over the market is **expensive**, not
**failing**. Those are different problems with different answers: one is
negotiated or switched, the other is managed. So the two are reported apart
throughout — the cost of the failures never includes the price gap, and the
price gap is never counted as a failure.

Add them together and the number is bigger, but it is not the number
anybody wants. It buries the failures under the price, and the failures are
the ones worth acting on.

## The actions a supplier can be in

| | |
|---|---|
| **keep** | performing, leave it alone |
| **review** | a part of it is below target — worth a conversation |
| **escalate** | a part of it is below the critical score — more than a conversation |
| **replace** | a part of it is below the replace score — worth looking for another one |
| **manage** | the business depends on it, so the answer is to work on it |
| **manage urgently** | the business depends on it, and it is failing badly |
| **not enough history** | too few orders to mean anything — watch it, don't judge it |

The order of those decisions matters. A supplier with almost no history is
not a bad supplier, it is an **unknown** one. And a supplier the business
depends on is a problem to be **managed**, never one to be replaced, because
replacing it is not on the table.

## What is counted, and what is not

| | |
|---|---|
| an order that arrives late | loses a tenth of the delivery score a day, after a one-day grace period |
| an order that arrives early | loses nothing, and gains nothing — the scale stops at 100 |
| the wrong goods | cost the order again, in full |
| lateness | costs the order value times the cost of delay times the days late |
| a supplier with no market price | is not punished for it — the price is not known to be wrong |
| a supplier under the spend threshold | is named, but not given a meeting |

The grace period is there because being a day late is not the same as being a
fortnight late, and a score that treats them the same is not worth having.

## The output

```
{summary}
```

```
{scorecard}
```

The ranking is by **what the failures are costing**, not by score. A supplier
scoring badly on two thousand pounds of spend is not where the money is.
The verdict is on the same row, so the reader does not have to work down to
the list below to find out what has been decided.

```
{problems}
```

The problems list is ordered by **how serious** the supplier is first, and by
cost second. A supplier that has to be escalated is a different piece of work
from one that needs a phone call, whatever it costs, and a supplier failing
badly on a small spend is not the urgent one.

Kestrel Freight is named, so the buyer knows it was not missed, but it does
not get an entry. A meeting with a supplier whose spend is under the
threshold is a wasted meeting.

## One supplier in full

```
{detail}
```

The thresholds are on the page, because a verdict the reader cannot check is
a verdict the reader has to take on trust.

## Running it

```
pip install -r requirements.txt

make test          # 96 tests
make demo          # the output above
make regressions   # break the code on purpose, check the tests notice
make readme        # check this README quotes the demo's own output
```

Or with plain pytest:

```
pytest -q
python scripts/run_demo.py
```

## How it is built

```
src/suppliers/
    model.py      the records, the policy, the scorecard and the book
    engine.py     the scoring, the costs, the verdict and the reasons
    report.py     the summary, the ranking, the problems list and the detail
    __init__.py   what the package exports
scripts/
    run_demo.py   eight suppliers, worked through
tests/
    test_suppliers_engine.py
    test_suppliers_report.py
```

Plain Python, `Decimal` for the money, and no dependencies beyond pytest.
The scoring is pure functions over plain dataclasses, so it is easy to test
and easy to put behind a real API.

## The tests, and what they are for

96 tests. They are not there to hit a number — they are there to catch the
mistakes that were actually made while building this.

Every defect found while building this project is listed in
`check_suppliers_regressions.py`. Each one is a real mistake, found by
running the thing and reading the output, and fixed in the source. The
regression script puts each defect back and checks that the suite fails. A
defect the suite still passes is not guarded by anything.

```
$ make regressions
38 of 38 defects are guarded by a test
```

Some of the defects it catches, so it is clear what the tests are for:

- **the price gap counted as a failure cost** — the failures were being
  reported as 103,290 instead of 15,574, because the money paid over the
  market was being added to the money lost to bad delivery
- **the verdict decided by the average** — a supplier that was late every
  time scored 84.4 and was kept, instead of being reviewed
- **the critical score never read** — the field was in the policy, in the
  demo and in the tests, and nothing read it, so there was no answer between
  "review" and "replace" and a supplier scoring 55 was told to have a chat
  with somebody
- **a critical supplier managed the same whatever the score** — one that was
  failing badly enough to replace said "manage", the same as one that was
  barely below target
- **a supplier under the spend threshold in the problems list** — it was
  given a full entry, and a meeting, for eight thousand pounds of spend
- **"1 orders" and "1 of 4 orders were wrong"** — grammar, in the reasons
  the buyer reads
- **the price gap only reported when the price score was bad** — a ten
  percent gap scored 90 and was silently dropped
- **the scorecard table was 81 characters wide** — it did not fit the page

## Licence

MIT.
"""

    (ROOT / "README.md").write_text(readme)
    print(f"wrote {len(readme.splitlines())} lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
