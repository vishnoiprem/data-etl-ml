# Supplier Performance Scorecard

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
  THE SUPPLIER SCORECARD
==============================================================================

  THE NUMBERS
----------------------------------------------------------------------------
  Suppliers                                          8
  Below the target score                             5
  Serious, needs escalating                          1
  Worth replacing                                    0

    Also serious, but the business depends on them, so they are managed rather
    than replaced: Marchmont Contracts.

  Total spend                               982,200.00
  Cost of the failures                       15,574.50
  Paid above the market                     112,400.00

  THE VERDICT
----------------------------------------------------------------------------
    Redfern Hardware is costing the most, at 7,890.00. Redfern Hardware is
    88,000.00 over the market, which is a different problem. Across the book,
    the failures are costing 15,574.50 a year, and 112,400.00 is being paid
    above the market.
```

```
  THE SCORECARD
==============================================================================

  BY WHAT THEIR FAILURES ARE COSTING
----------------------------------------------------------------------------
  SUPPLIER              DELIVERY QUALITY PRICE  RESP        FAILURES  VERDICT
  ----------------------------------------------------------------------------
  Redfern Hardware      57.5     100.0   70.3   74.0        7,890.00  escalate
  Marchmont Contracts   54.0     100.0   95.7   88.0        3,900.00  manage!
  Pelham Textiles       92.5     75.0    80.0   92.0        3,654.00  review
  Kestrel Freight       55.0     100.0   100.0  70.0          130.50  unknown
  Brightwater Packaging 100.0    100.0   94.4   81.0            0.00  unknown
  Corrigan Engineering  100.0    100.0   94.2   90.0            0.00  keep
  Harbour Metals        100.0    100.0   98.7   62.0            0.00  manage
  Whitlock Fixings      100.0    100.0   95.1   95.0            0.00  keep

  ----------------------------------------------------------------------------
  COST OF THE FAILURES                                     15,574.50

  PAID ABOVE THE MARKET                                   112,400.00
```

The ranking is by **what the failures are costing**, not by score. A supplier
scoring badly on two thousand pounds of spend is not where the money is.
The verdict is on the same row, so the reader does not have to work down to
the list below to find out what has been decided.

```
  THE ONES THAT NEED SOMETHING DONE
==============================================================================

    Redfern Hardware - timber and sheet goods
      spend 384,000.00, score 75.5, failures costing 7,890.00
      - 4 of 4 orders arrived late
      - it costs 88,000.00 more than the market price of 296,000.00
      - it is hard to get hold of, scoring 74.0
      - the delivery score of 57.5 is below the 60 the policy treats as
      serious
      -> escalate

    Marchmont Contracts - delivery and haulage
      spend 192,000.00, score 84.4, failures costing 3,900.00
      - 5 of 5 orders arrived late
      - it costs 8,000.00 more than the market price of 184,000.00
      - the business depends on this supplier
      - the delivery score of 54.0 is below the 60 the policy treats as
      serious
      -> manage urgently

    Harbour Metals - steel stockholding
      spend 152,000.00, score 90.2, failures costing 0.00
      - it costs 2,000.00 more than the market price of 150,000.00
      - it is hard to get hold of, scoring 62.0
      - the business depends on this supplier
      -> manage

    Pelham Textiles - protective clothing
      spend 14,400.00, score 84.9, failures costing 3,654.00
      - 1 of 4 orders was wrong
      - it costs 2,400.00 more than the market price of 12,000.00
      -> review

    Brightwater Packaging - packaging film
      spend 38,000.00, score 93.8, failures costing 0.00
      - it costs 2,000.00 more than the market price of 36,000.00
      - there are only 2 orders on record, and 3 are needed for the score to
      mean anything
      -> not enough history

  Kestrel Freight is also a problem, but the spend is too small to be worth a
  meeting.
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
  Redfern Hardware
==============================================================================

  timber and sheet goods

  THE FOUR SCORES
----------------------------------------------------------------------------
  Delivery                                        57.5
  Quality                                        100.0
  Price                                           70.3
  Responsiveness                                  74.0
  Overall                                         75.5

  WHAT IT IS COSTING
----------------------------------------------------------------------------
  Spend                                     384,000.00
  Cost of being late                          7,890.00
  Cost of the wrong goods                         0.00
  Total cost of the failures                  7,890.00

  Paid above the market                      88,000.00

  WHAT TO DO
----------------------------------------------------------------------------
  escalate

    - 4 of 4 orders arrived late
    - it costs 88,000.00 more than the market price of 296,000.00
    - it is hard to get hold of, scoring 74.0
    - the delivery score of 57.5 is below the 60 the policy treats as serious

  THE THRESHOLDS THIS WAS JUDGED AGAINST
----------------------------------------------------------------------------
  Under this, it is a problem                     80.0
  Under this, it is serious                       60.0
  Under this, it is worth replacing               50.0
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
