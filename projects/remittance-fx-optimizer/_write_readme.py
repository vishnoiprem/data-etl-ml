#!/usr/bin/env python3
"""Write the README, with every output block taken from the demo.

The README is generated rather than written by hand so that it cannot
drift from what the tool actually prints. Every block of report
output below is lifted out of the demo's own stdout, character for
character, and `check_fx_readme.py` checks the result.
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

    The demo delimits its blocks with a row of equals signs. A block
    is a rule, a title, a rule, then its content, and the content
    runs until the rule that closes the page.

    The page-closing rule is a row of equals signs that is followed
    by a blank line or by the end of the output, rather than by
    another title. A rule that is followed by a title opens the next
    page.
    """
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if line.strip() == header.strip():
            start = index
            break
    if start is None:
        raise SystemExit(f"the demo does not print {header!r}")

    # Walk back to the rule above the header. The rule that closes
    # the header's own title is one line further up, so the search
    # starts *after* it.
    top = start
    while top > 0 and set(lines[top - 1].strip()) != {"="}:
        top -= 1
    if top > 0 and set(lines[top - 1].strip()) == {"="}:
        top -= 1

    # The block runs to the rule that closes the page: a row of
    # equals signs followed by a blank line or the end of the
    # output. A rule followed by a title opens the next page.
    end = len(lines)
    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped and set(stripped) == {"="}:
            following = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if not following:
                end = index + 1
                break

    block = lines[top:end]
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(block)


def payment_block(output: str, payment_id: str) -> str:
    """The whole quote for one payment.

    A payment's block runs from the rule that opens its title down to
    the rule that closes the page.
    """
    lines = output.splitlines()
    start = None
    for index, line in enumerate(lines):
        if payment_id in line and line.strip().startswith("REM-"):
            start = index
            break
    if start is None:
        raise SystemExit(f"the demo does not print {payment_id!r}")

    # Walk back to the rule that opens the title.
    top = start
    while top > 0 and not lines[top].strip().startswith("REMITTANCE ROUTE"):
        top -= 1
    if top > 0:
        top -= 1

    # The block runs to the rule that opens the *next* page. A page
    # is a rule, a title, a rule, then its content. The next page's
    # opening rule is one followed by a title line rather than by
    # another rule, so that is where this one ends.
    end = len(lines)
    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped and set(stripped) == {"="}:
            following = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if following and set(following) != {"="}:
                end = index
                break

    block = lines[top:end]
    while block and not block[-1].strip():
        block.pop()
    return "\n".join(block)


def main() -> int:
    output = demo_output()

    queue = section(output, "REMITTANCE QUEUE")
    first = payment_block(output, "REM-001")
    unidentified = payment_block(output, "REM-008")

    readme = f"""# Remittance FX Optimizer

Work out which route a cross-border payment should take: what it costs,
when the money arrives, and whether it can be used at all.

A bank sending money across borders has several routes it can use, and
they are not interchangeable. A SWIFT transfer through a correspondent
bank is slow and expensive but works anywhere. A SEPA transfer is cheap
and fast but only inside the euro area. A local clearing system in the
destination country is cheap and fast but only works for that country
and only for local accounts.

## What it decides

- **Which route to use.** The cheapest route that can do the job wins.
  "Can do the job" means it can carry the amount, deliver it in the
  right currency, arrive by the right date, and pay the recipient in
  the way the recipient is being paid.
- **What the payment really costs.** Not the fee. The fee is what the
  bank charges; the spread is what the exchange rate costs, and it is
  charged in the amount the recipient receives rather than on any
  statement. On almost every route the spread is the larger part.
- **When the money arrives.** A deadline, not a ranking. A route that
  arrives on the 13th at a lower cost beats one that arrives on the
  12th at a higher cost; a route that arrives after the 14th is not an
  option at all, however cheap it is.
- **Whether a route can be used at all.** A closed corridor, a payout
  method that does not match, a route that cannot carry the amount, a
  route that is too slow, a route that does not settle on the day of
  the payment, and a same-day rail that has to credit a named account.

## The thing that decides everything

**A route with no fee is not free.** The spread is charged in the
amount the recipient receives, and it does not appear on a fee
schedule. A local rail that charges four pounds and takes 0.35% of
the rate costs thirty-four pounds, and a report that shows the fee
alone understates it by most of its size.

That is why the total cost is `fee + spread`, and why the routes are
ranked on the total cost and not on the fee. Scoring on the fee picks
the route that costs the customer more.

The spread is measured by converting what the recipient gets back into
the sending currency and comparing it with what was sent. The
difference is what the spread took.

## The output

The day's payments, and what they cost:

```
{queue}
```

## A quote

```
{first}
```

## The rules that are easy to get wrong

**A deadline is not a preference for speed.** Buying a same-day route
for a payment that can wait three days is spending the customer's
money on speed they did not ask for. The winner is the cheapest route
that meets the deadline, not the fastest one.

**An unidentified recipient rules out the same-day rails, not the
payment.** A same-day payout credits the recipient's account straight
away, which means it has to know which account. A rail that moves the
money as a document between two banks does not: the money arrives and
the payee is identified afterwards. So the payment still goes, on a
slower route.

```
{unidentified}
```

**The spread on the report is the spread that was charged.** The bank
takes a spread on the rate it quotes, and the route takes its own
margin on top of it. The customer pays both, so the number shown is
the sum of the two.

**A rejected route is still priced.** A rejection with no price on it
tells the customer nothing, so the routes that were passed over are
shown with what they would have cost and why they were passed over.

## The policy

The bank's own rules live in `RoutingPolicy`:

| Setting | What it decides |
| --- | --- |
| `max_fx_spread` | The widest exchange rate spread the bank will offer. |
| `max_fee` | The largest fee the bank will charge on a single payment. |
| `allow_late` | Whether a route that misses the required-by date can be used at all. |
| `min_payment` | The smallest amount the bank will send. |
| `max_payment` | The largest amount the bank will send on a single payment. |

The catalogue of routes and corridors lives in `routes.py`, not in the
engine. A different bank has a different one.

## Using it

```python
from remittance_fx_optimizer import RoutingPolicy, route_batch, render_result

results = route_batch(payments, ROUTES, CORRIDORS, fx_quotes, RoutingPolicy())
for result in results:
    print(render_result(result))
```

`route_payment()` returns a `RoutingResult` carrying the chosen route,
the alternatives that were not chosen, the routes that were rejected
and why, and the notes. `RoutingResult.cheapest` is the total cost of
the chosen route: the fee plus what the exchange rate took.

Two reports: `render_result` for one payment, and `render_queue` for
the day's payments. Each one fits a 78-column page.

## Running it

```
make test         # run the tests
make demo         # run the demo
make lint         # check the style
make regressions  # prove the tests guard the defects
make readme       # regenerate this README from the demo
```

## The tests

The suite is 98 tests, and every defect found while building this is
guarded by one of them. `check_fx_regressions.py` proves it: it breaks
the source in each of the ways it was broken while being built, and
checks that the suite catches every one.

A test that cannot fail on the broken code is not guarding anything,
so each of those reverts is checked to actually change the behaviour.
Several of the reverts passed silently the first time, because the
fixture did not isolate the rule it was meant to guard:

- the test for the choice of route passed with the routes scored on
  the fee again, because the wide-spread route was rejected by the
  policy's spread limit and so never reached the comparison;
- the tests for the report passed with the total cost replaced by the
  fee, because they asserted on the label rather than on the figure;
- the test for the spread on the report passed with the route's own
  margin shown instead of the sum, because every rate in the
  catalogue quotes a zero spread and so the two are the same number.

Each of those tests was rewritten to use cases where the two rules
disagree.
"""

    (ROOT / "README.md").write_text(readme)
    print(f"README.md written ({len(readme.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
