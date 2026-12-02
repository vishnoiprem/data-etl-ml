# Customs Bond Adequacy

A bonded warehouse, a free trade zone or a duty deferral store holds goods
on which duty has not yet been paid. The deferral is secured by a surety
bond. The bond covers the duty on the goods **actually on hand** — so as
stock moves and new goods arrive, the bond drifts out of cover without
anyone noticing. When it does, the whole deferral is in question, not just
the part that falls short.

This tool reads the book of facilities, says which ones are properly
covered, which are not, what it costs to put the ones that are not right,
and — the side most audits never look at — **what the business is paying
every year for bond it does not need.**

## What it does

For each facility it works out:

- the duty on the goods on hand, and the bond that has to stand behind it
- the two shortfalls, which are **not the same figure**:
  - *duty uncovered* — the part of the duty the bond does not stand behind
  - *cover shortfall* — the part of the face (duty plus margin) the bond is short of
- whether the bond is in force, expired, or inside its renewal notice
- what it costs to put the facility right, and what it costs a year to keep
  a bond larger than the business needs

It then adds the book up: how much duty is deferred, how much of it is
standing uncovered, how much is at risk behind the facilities that need
action, and how much a year is being wasted on cover that does nothing.

## The checks

| check | what it catches |
|---|---|
| bond in force | a bond that has expired leaves the **whole** duty uncovered, not just the part it falls short of |
| duty uncovered | the bond does not stand behind the duty on the stock |
| cover shortfall | the bond stands behind the duty but not the margin the business keeps for arriving goods |
| renewal notice | the bond expires inside the notice period and must be put in hand now |
| over-bonded | the bond is far above the face it has to stand at, and the surety is charging for the difference |
| cost to remedy | the surety's charge on the increase, the scaled administration, and the cost of paying the duty instead |

Two figures that are easy to confuse, and that this tool keeps apart:

- the **duty uncovered** is money standing behind a problem
- the **cover shortfall** is what has to be asked of the surety to put it right

They differ whenever a bond covers the duty but not the margin, which is
the common case: the duty is safe, and the business still owes the surety
a top-up.

## What the tool decides

Each facility gets one of five verdicts:

| resolution | what it means |
|---|---|
| `covered` | the bond stands behind the duty on the stock |
| `increase_the_bond` | the bond does not stand behind the duty |
| `top_up_the_bond` | the bond stands behind the duty, but not the margin |
| `pay_the_duty` | there is no bond behind the deferral |
| `renew_the_bond` | the bond expires inside the renewal notice |

The severity is banded on **the money actually at risk**, not on the duty on
hand and not on the size of the shortfall. A facility that has lost only its
margin is not as serious as one whose duty is standing uncovered, even
though the second has a smaller stock value.

## The output

Run the demo to see the whole report:

```
python3 scripts/run_demo.py
```

The book at the top of the page:

```
CUSTOMS BOND ADEQUACY

  8 bonded facilities
  2 of them are covered by their bond
  6 of them need something done about them
  the worst of them is critical
  872,650.00 of duty is deferred across the book
  771,650.00 of that duty is behind the 6 facilities that need something done
  422,750.00 of duty is standing uncovered by a bond that has fallen short or run out
  900.00 of duty is on facilities with no bond behind it at all
  484,150.00 is what the bonds fall short of the face they have to stand at
  19,779.50 is what it costs to put the 6 facilities right
  8,544.00 a year is what the book pays for cover it does not need, on 4 of the 8 facilities
```

The list of what needs attention, worst first:

```
WHAT NEEDS ATTENTION
  the figures are the money at risk on each facility
  FTZ-007  600,000.00  critical  increase the bond  foreign_trade_zone
  BW-008  100,000.00  medium  renew the bond  bonded_warehouse
  FTZ-005  13,000.00  low  renew the bond  foreign_trade_zone
  BW-004  2,750.00  low  pay the duty  bonded_warehouse
  DD-006  900.00  low  pay the duty  duty_deferral
  FTZ-002  500.00  low  top up the bond  foreign_trade_zone
```

What to do about each of them:

```
WHAT TO DO
  FTZ-007
    The bond on Wodonga South Foreign Trade Zone stands at 180,000.00 against a duty of 600,000.00, so it does not stand behind the whole duty on the stock. A bond is one promise about the whole facility: any of the duty standing uncovered puts the whole deferral in question. Ask the surety for 480,000.00 more.
  BW-008
    The bond on Laverton North Bonded Warehouse expires on 2026-04-20, which is inside the renewal notice period. Get the renewal under way before the bond runs out, or the deferral has nothing behind it.
  FTZ-005
    The bond on Tullamarine Foreign Trade Zone expires on 2026-05-20, which is inside the renewal notice period. Get the renewal under way before the bond runs out, and write it at 14,300.00 rather than 300,000.00: the goods on hand only need the smaller bond, and renewing the larger one pays the surety's charge on cover that does nothing.
  BW-004
    The bond on Albion Street Bonded Warehouse expired on 2026-03-15, so there is nothing behind the deferral. Pay the duty on the stock on hand and take the goods out of the bonded warehouse, or get a bond in place.
  DD-006
    There is no bond in force on Dandenong Duty Deferral Store, so there is nothing behind the deferral. Pay the duty on the stock on hand and take the goods out of the duty deferral, or get a bond in place.
  FTZ-002
    The bond on Wodonga Free Trade Zone stands behind the whole duty on the stock, so nothing is at risk. It is 500.00 short of the face it has to stand at, which is the margin the business keeps on top for the goods that arrive before the next review. Ask the surety for the difference.
```

And what the business is paying for bond it does not need:

```
WHAT IS BEING OVERPAID FOR
  BW-008
    The bond on Laverton North Bonded Warehouse stands at 150,000.00 against a duty of 100,000.00. It only has to stand at 110,000.00. The difference is paying the surety's charge on 40,000.00 of cover that is not needed: 600.00 a year for nothing. The bond is up for renewal on 2026-04-20, so write the renewal at 110,000.00 and the 600.00 a year stops.
  FTZ-005
    The bond on Tullamarine Foreign Trade Zone stands at 300,000.00 against a duty of 13,000.00. It only has to stand at 14,300.00. The difference is paying the surety's charge on 285,700.00 of cover that is not needed: 4,285.50 a year for nothing. The bond is up for renewal on 2026-05-20, so write the renewal at 14,300.00 and the 4,285.50 a year stops.
  BW-001
    The bond on Melbourne Road Bonded Warehouse stands at 250,000.00 against a duty of 11,000.00. It only has to stand at 12,100.00. The difference is paying the surety's charge on 237,900.00 of cover that is not needed: 3,568.50 a year for nothing.
  DD-003
    The bond on Altona Duty Deferral Store stands at 105,000.00 against a duty of 90,000.00. It only has to stand at 99,000.00. The difference is paying the surety's charge on 6,000.00 of cover that is not needed: 90.00 a year for nothing. The excess is small, so it is worth knowing about rather than worth chasing the surety over: the bond is not far above what it has to be, and the stock moves.
```

## What the resolutions mean

```
WHAT THE RESOLUTIONS MEAN
  covered                the bond stands behind the duty on the stock
  increase_the_bond      the bond does not stand behind the duty
  top_up_the_bond        the bond stands behind the duty, but not the margin
  pay_the_duty           there is no bond behind the deferral
  renew_the_bond         the bond expires inside the renewal notice
```

## What the severities mean

```
WHAT THE SEVERITIES MEAN
  critical     a lot of duty is behind this facility
  high         a meaningful amount of duty is behind it
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

## The facilities

Every facility gets a block, with both shortfalls side by side so the
reader can see which one is driving the verdict:

```
THE FACILITIES

  FTZ-007
    name            Wodonga South Foreign Trade Zone
    scheme          foreign trade zone
    stock value     12,000,000.00
    duty on hand    600,000.00
    units on hand   800
    bond            180,000.00
    bond expires    2027-09-30
    bond type       continuous bond
    bond required   660,000.00
    duty uncovered  420,000.00
    cover shortfall 480,000.00
    excess bond     0.00
    duty at stake   600,000.00
    bond cost       2,700.00
    wasted cost     0.00
    to put it right 10,700.00
    verdict         increase the bond
```

## Running it

```
python3 -m pytest          # the tests
python3 scripts/run_demo.py   # the report
python3 check_cbd_regressions.py   # every defect is guarded by a test
python3 check_cbd_readme.py       # this README quotes the demo's own output
```

## The defects this was built to fix

Every one of these was found by reading the demo's output, and every one is
guarded by a test that fails when the defect is put back:

1. an expired bond was treated as if it still covered the stock
2. a bond that had run out was still being paid for
3. a bond that covered the duty was said not to cover the stock
4. the two shortfalls were the same figure
5. the severity was cut on the duty on hand, not on the money at risk
6. the worst severity was taken over the whole book
7. the renewal charged the surety's charge a second time
8. a bond that was short was reported as a renewal
9. a small top-up was charged the full administration
10. the duty was counted as a cost of paying it
11. the margin was added only to the part that was short
12. the bond was charged for the part that was never needed
13. the wasted bond cost was not the charge on the excess
14. the shortfall total counted facilities that never had a bond
15. the over-bonded list left out the small excesses
16. the figure beside a facility was the cost of putting it right
17. the renewal of an oversized bond was not sized down
18. the report did not say what the figures in the list were
19. the headline did not separate the uncovered from the unbonded
20. the headline said nothing about the bond the business does not need
21. the action text for a short bond said the bond did not cover the stock
22. a facility that never had a bond was told its bond had expired

## Layout

```
customs-bond-adequacy/
├── src/cbd/
│   ├── model.py      # the inputs and the policy
│   ├── engine.py     # the judgement
│   └── report.py     # what the reader sees
├── scripts/run_demo.py
├── tests/
│   ├── test_cbd_engine.py
│   └── test_cbd_report.py
├── check_cbd_regressions.py
├── check_cbd_readme.py
└── README.md
```
