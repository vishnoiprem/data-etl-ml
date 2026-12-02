# landed-cost-duty-calculator

What a shipment really costs, and whether the quote adds up.

A buyer is quoted a landed cost: one number for the goods, the freight,
the duty, the insurance and the handling. It is a claim, and this tool
checks it against the arithmetic -- and then says what the difference
is worth.

## The problem

Landed costs go wrong in ways that are invisible until somebody adds
the numbers up:

- duty is charged on the **value of the goods**, and a tool that
  charges it on the landed cost is charging duty on duty;
- a **de minimis** means no duty at all below a threshold, and a tool
  that ignores it charges duty on a shipment that pays none;
- **freight is a cost of the shipment**, not of each unit, and a tool
  that adds it per unit overstates the cost of every unit;
- a quote that is **below** the parts does not add up either, and a
  business that treats it as a saving is relying on a number nobody
  checked;
- and a **freight rate** nobody else in the book is paying is worth a
  question, even when the quote adds up exactly.

## What it does

For each shipment it works out the landed cost from the parts, compares
it with the quote, and says what to do:

| verdict | what it means |
| --- | --- |
| `accept` | the quote adds up, and paying it is the right thing to do |
| `challenge` | the quote is worth challenging, and the money is worth having back |
| `challenge_small` | the quote does not add up, but the difference is too small to argue over |
| `underquoted` | the quote is below the parts, and something is missing from it |
| `underquoted_small` | the quote is below the parts, but only just |
| `review` | the quote adds up, but the rate is out of step with the rest of the book |
| `none` | there is nothing to judge, because nothing has been quoted |

## The rules

1. **Duty is charged on the goods value.** Freight and insurance are
   not part of the dutiable value.
2. **A de minimis means no duty at all.** The threshold is inclusive:
   a shipment worth exactly the threshold is still under it.
3. **Freight is a cost of the shipment.** It is added once, not once
   per unit.
4. **The goods value is converted** into the currency of the shipment
   before duty is worked out. The freight is not, because it is
   already in that currency.
5. **A quote above the parts is a challenge**, and the money the
   business expects back is its share of the gap.
6. **A challenge the business will not make is not a challenge.** The
   material amount decides, and a gap below it is reported but not
   escalated.
7. **A quote below the parts does not add up either.** It is reported
   as underquoted, not as a favour -- there is no money to claim, only
   a quote somebody has to explain.
8. **The book's freight rate is the median**, not the mean, so one
   enormous shipment cannot drag the rate towards itself and hide.
9. **A rate is compared against the book on every shipment that has
   one**, not only on the ones whose verdict happens to be `review`. A
   finding that is worked out and never printed is not a finding.
10. **The reason never contradicts the verdict** it is printed under.
11. **Every figure in the summary reconciles.** The gross over-quote
    splits into the part worth challenging and the part too small to
    argue over, and the expected-back figure is a share of the first,
    not an addition to it.
12. **A headline and the list under it cover the same shipments.** Add
    the list and compare it with the headline: they agree.

## The output

```
THE SHIPMENTS
  12 shipments
  76,038.72 of landed cost in all
  3,570.72 of that is duty (4.7% of the landed cost)

  1,255.00 more was quoted than the parts come to
  1,135.00 of that is on shipments worth challenging
  120.00 of that is on shipments whose gap is too small to argue over
  794.50 of the 1,135.00 is expected back, at a 70.0% recovery rate
  3,898.72 of quotes are below the parts, and need explaining
  3,466.00 of that is far enough below to ask about
  432.72 of that is too small to chase

WORTH CHALLENGING
  794.50 would be claimed by:
  LC-2403 - laptops, 30kg -> 794.50

WORTH ASKING ABOUT
  the quotes worth asking about: 3,466.00 in total:
  LC-2405 - wine, 60kg -> 750.00 below the parts
  LC-2407 - oak flooring, 400kg -> 450.00 below the parts
  LC-2411 - industrial valves, 90kg -> 1,930.00 below the parts
  LC-2412 - canned tomatoes, 500kg -> 336.00 below the parts

WHAT THE VERDICTS MEAN
  accept            the quote adds up, and paying it is the right thing to do
  challenge         the quote is worth challenging, and the money is worth having back
  challenge_small   the quote does not add up, but the difference is too small to argue over
  underquoted       the quote is below the parts, and something is missing from it
  underquoted_small the quote is below the parts, but only just
  review            the quote adds up, but the rate is out of step with the rest of the book
  none              there is nothing to judge, because nothing has been quoted
```

One shipment, in full:

```
THE SHIPMENT  LC-2401
  steel brackets, 40kg
  from CN, steel brackets, duty at 5.0%
  100 units

THE LANDED COST, PART BY PART
  the goods                    4,000.00
  freight                        350.00
  duty                           200.00
  insurance                       40.00
  handling                        90.00
  the parts come to            4,680.00

THE QUOTE
  quoted                       4,800.00
  more than the parts            120.00

VERDICT      challenge_small
WHY  the quote is 120.00 more than the parts of the shipment come to, which is less than the 250.00 it is worth arguing over

WHAT IT CAN GET BACK
  120.00 more than the parts, but it is too small to argue over, so it is not in the book's expected-back figure

WHAT TO LOOK AT
  the freight rate here is 8.8%, and the rest of the book is at 11.4%
  that is more than the 15% tolerance, so it is out of step

WHAT TO DO
  note the 120.00 difference, but it is not worth a credit note on its own
```

A shipment under the de minimis. The header says the rate *and* that
no duty is charged, because a reader who sees only the rate will think
the tool has made a mistake:

```
THE SHIPMENT  LC-2410
  sample watches, under the de minimis
  from HK, watches, duty at 8.0% but no duty is charged: the goods are under the 400.00 de minimis
  4 units

THE LANDED COST, PART BY PART
  the goods                      380.00
  freight                         45.00
  the parts come to              425.00

THE QUOTE
  quoted                         425.00
  difference                       0.00

VERDICT      review
WHY  the quote is exactly what the parts of the shipment come to, 425.00, but the freight rate is out of step with the rest of the book

WHAT IT CAN GET BACK
  nothing, because there is nothing to claim

WHAT TO LOOK AT
  the freight rate here is 11.8%, and the rest of the book is at 10.0%
  that is more than the 15% tolerance, so it is out of step

WHAT TO DO
  ask why this shipment's freight rate is out of step with the rest of the book
```

## Running it

```
python3 scripts/run_demo.py
```

## The tests

```
python3 -m pytest
```

There are also two checks that the tool cannot pass by accident:

- `python3 check_lcc_regressions.py` breaks the code on purpose, one
  defect at a time, and checks the test suite goes red. Every rule
  above has a revert that puts the old behaviour back.
- `python3 check_lcc_readme.py` checks that every block of output in
  this README is something the demo actually prints, character for
  character.
