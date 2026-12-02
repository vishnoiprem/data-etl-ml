# import-quota-tracker

An import quota is a hard number. A duty rate is a price; a quota is a
quantity, and once it is used the goods cannot come in at all under it.
A business that tracks its quota badly discovers this at the border,
when a container is already on the water.

This tool takes the numbers a customs broker can get hold of -- what
the quota allows, what the other importers have drawn against it, what
this business has drawn, what it expects to draw -- and says where each
quota stands, what is left, and what to do about it.

It is a reporting tool, not a filing tool. It does not talk to any
customs system and it does not change any quota. It reads a set of
quota lines and prints a report.

## The rules it works by

Seven rules run through the whole thing. They are the ones that are easy
to get wrong, and each one is the answer to a question that has already
cost somebody money.

**1. A quota has three numbers in it, and they are not the same number.**
The limit is what the quota allows over the period. The other importers'
use is what everybody else has drawn against it -- *not* this business's
own use. This business's use is the third number. A tool that runs them
together cannot tell a business that is over the cap from one that is
competing with everybody else for what is left, so the report shows all
three, apart, every time.

**2. The forecast is measured against the headroom, not against the
limit.** What is left for this business is what the other importers
have not taken, less what this business has already drawn. The
forecast is compared with that number, not with the quota's limit and
not with what is left for everybody.

**3. The burn rate is measured against the days elapsed, not the days
in the period.** A business that used 60% of a quota in the first month
of a twelve-month period is on a much faster pace than one that used 60%
over the whole period. Measuring the burn against the whole period is
how a report tells a business it is clear three days before the quota
runs out.

**4. A quota that stops the goods and a quota that costs money are
filed apart.** An absolute quota that is used up means the goods cannot
be imported. A tariff-rate quota that is used up means they can still be
imported, at the ordinary rate. Those are different problems with
different answers, and a report that files them together sends a
reader looking for another supplier when all they need is a different
tariff line.

**5. Quantities in different measures are never added together.** A
tonne and a dollar do not make a quantity. The shortfall is reported per
measure, and the reader is told which measure each figure is in.

**6. A forecast is never introduced as a fact.** The expected draw is
labelled as an expectation wherever it appears, and the shortfall is
what does not fit *inside* it.

**7. A quota that has been used up by everybody else is not this
business's fault, and the report says so.** When the other importers
have taken the quota, the business's own negative headroom is a
number that would blame it for the crowd's use. The report says the
quota has gone, and shows the two draws side by side so the reader can
add them up.

## What it prints

The demo runs six quotas: two that stop trade, one that only costs
money, two that are tight, and one with room to spare.

```
THE QUOTAS
  6 quotas
  2026-06-30

  6 quotas, 5 of them worth acting on
  4 of them stop trade outright
  1 of them cost money instead, because the goods over the cap are charged at the ordinary rate
  1,200.00 units of the expected trade does not fit inside the quotas
  350,000.00 value of the expected trade does not fit inside the quotas
  the worst of them is critical

WHAT NEEDS ATTENTION
  Q-1002 - the business has drawn 150.00 units more than the quota of 1,200.00 units allows, so it is already over the cap
  Q-1005 - the quota of 800.00 units has been used up: the other importers have drawn 800.00 units and this business 610.00 units, so there is nothing left to draw on
  Q-1004 - only 100,000.00 value is left for this business and the forecast is 450,000.00 value, so 350,000.00 value of it cannot be imported
  Q-1001 - only 1,400.00 units is left for this business and the forecast is 2,600.00 units, so 1,200.00 units of it cannot be imported
  Q-1003 - the preferential rate is no longer available: 800.00 units was left after the other importers had drawn 4,200.00 units, and this business has drawn 900.00 units, so anything over the cap is charged at the ordinary rate

WHAT STOPS TRADE
  Q-1002 - the business has drawn 150.00 units more than the quota of 1,200.00 units allows, so it is already over the cap
  Q-1005 - the quota of 800.00 units has been used up: the other importers have drawn 800.00 units and this business 610.00 units, so there is nothing left to draw on
  Q-1004 - only 100,000.00 value is left for this business and the forecast is 450,000.00 value, so 350,000.00 value of it cannot be imported
  Q-1001 - only 1,400.00 units is left for this business and the forecast is 2,600.00 units, so 1,200.00 units of it cannot be imported

WHAT COSTS MONEY
  Q-1003 - the preferential rate is no longer available: 800.00 units was left after the other importers had drawn 4,200.00 units, and this business has drawn 900.00 units, so anything over the cap is charged at the ordinary rate

WHAT TO DO
  Q-1002 - find a way to release the goods already over the cap, or cover the shortfall from another source -- the quota does not allow any more
  Q-1005 - the quota is closed -- find another source, another tariff line, or another origin, because these goods cannot be imported until the period resets
  Q-1004 - book the space now, and find another source for the 350,000.00 value that does not fit -- only 100,000.00 value is left for this business
  Q-1001 - book the space now, and find another source for the 1,200.00 units that does not fit -- only 1,400.00 units is left for this business
  Q-1003 - the preferential rate is no longer available -- the goods can still come in, but at the ordinary rate

WHAT THE STATUSES MEAN
  breached             the business has already used more than the quota allows
  exhausted            there is nothing left to draw on
  tight                almost nothing is left, and the forecast does not fit
  watch                the forecast does not fit, or there is not enough time to react
  clear                there is room and the forecast fits inside it

WHAT THE SEVERITIES MEAN
  critical             trade is stopped, or is about to be
  high                 trade is going to be stopped unless something changes
  medium               worth watching
  low                  worth knowing, not worth acting on
  none                 nothing here is wrong

WHAT THE KINDS OF QUOTA MEAN
  absolute             a hard cap: nothing more can be imported under it at all
  tariff_rate          a cap on the preferential rate: goods over it can still come in, but at the ordinary rate
  country              a cap on what can be imported from one country into the others
  antidumping          a cap on what can come in at the duty-free rate
```

And then each quota in full:

```
THE QUOTA  Q-1002
  Q-1002  certain steel butt weld fittings
    the business has drawn 150.00 units more than the quota of 1,200.00 units allows, so it is already over the cap
    status                     breached
    severity                   critical
    the quota allows                   1,200.00 units
    other importers have used            900.00 units
    this business has used             1,350.00 units
    over the cap by                      150.00 units
    the quota is over by               1,050.00 units  (the other importers and this business together)
    expected to use                      400.00 units  (expected, not yet used)
    days left in the period                 185
    using per day                          7.46 units
    the fittings we build frames with
    WHAT TO DO  find a way to release the goods already over the cap, or cover the shortfall from another source -- the quota does not allow any more

THE QUOTA  Q-1005
  Q-1005  out-of-quota beef, first quarter
    the quota of 800.00 units has been used up: the other importers have drawn 800.00 units and this business 610.00 units, so there is nothing left to draw on
    status                     exhausted
    severity                   critical
    the quota allows                     800.00 units
    other importers have used            800.00 units
    this business has used               610.00 units
    left for this business     the quota has gone
    the quota is over by                 610.00 units  (the other importers and this business together)
    expected to use                      200.00 units  (expected, not yet used)
    days left in the period                   0
    using per day                          3.37 units
    first-quarter beef programme
    WHAT TO DO  the quota is closed -- find another source, another tariff line, or another origin, because these goods cannot be imported until the period resets

THE QUOTA  Q-1004
  Q-1004  textile garments under the GSP quota
    only 100,000.00 value is left for this business and the forecast is 450,000.00 value, so 350,000.00 value of it cannot be imported
    status                     tight
    severity                   high
    the quota allows               2,000,000.00 value
    other importers have used      1,500,000.00 value
    this business has used           400,000.00 value
    left for this business           100,000.00 value
    expected to use                  450,000.00 value  (expected, not yet used)
    will not fit                     350,000.00 value
    days left in the period                 185
    using per day                      2,209.94 value
    headroom lasts                         45 days
    t-shirts from Hanoi
    WHAT TO DO  book the space now, and find another source for the 350,000.00 value that does not fit -- only 100,000.00 value is left for this business

THE QUOTA  Q-1001
  Q-1001  frozen concentrated orange juice
    only 1,400.00 units is left for this business and the forecast is 2,600.00 units, so 1,200.00 units of it cannot be imported
    status                     tight
    severity                   high
    the quota allows                  10,000.00 units
    other importers have used          6,400.00 units
    this business has used             2,200.00 units
    left for this business             1,400.00 units
    expected to use                    2,600.00 units  (expected, not yet used)
    will not fit                       1,200.00 units
    days left in the period                 185
    using per day                         12.15 units
    headroom lasts                        115 days
    our orange juice programme
    WHAT TO DO  book the space now, and find another source for the 1,200.00 units that does not fit -- only 1,400.00 units is left for this business

THE QUOTA  Q-1003
  Q-1003  Thai Hom Mali rice at the preferential rate
    the preferential rate is no longer available: 800.00 units was left after the other importers had drawn 4,200.00 units, and this business has drawn 900.00 units, so anything over the cap is charged at the ordinary rate
    status                     exhausted
    severity                   high
    the quota allows                   5,000.00 units
    other importers have used          4,200.00 units
    this business has used               900.00 units
    left for this business     the quota has gone
    the quota is over by                 100.00 units  (the other importers and this business together)
    expected to use                    1,200.00 units  (expected, not yet used)
    days left in the period                 185
    using per day                          4.97 units
    our Thai rice line
    WHAT TO DO  the preferential rate is no longer available -- the goods can still come in, but at the ordinary rate

THE QUOTA  Q-1006
  Q-1006  New Zealand apples
    15,800.00 units is left for this business and the forecast of 2,000.00 units fits inside it
    status                     clear
    severity                   none
    the quota allows                  20,000.00 units
    other importers have used          3,000.00 units
    this business has used             1,200.00 units
    left for this business            15,800.00 units
    expected to use                    2,000.00 units  (expected, not yet used)
    days left in the period                 185
    using per day                          6.63 units
    headroom lasts                      2,383 days
    the apple juice base
    WHAT TO DO  nothing to do
```

## Using it

```python
from datetime import date

from qta import Forecast, Policy, Quota, QuotaKind, QuotaLine, assess

quota = Quota(
    quota_id="Q-1001",
    description="frozen concentrated orange juice",
    tariff_code="2009.12",
    origin_country="Brazil",
    kind=QuotaKind.ABSOLUTE,
    limit=10_000.0,
    used_by_all=6_400.0,
    period_start=date(2026, 1, 1),
    period_end=date(2026, 12, 31),
)

line = QuotaLine(
    quota=quota,
    consumed=2_200.0,
    forecast=Forecast(quota_id="Q-1001", quantity=2_600.0),
    as_of=date(2026, 6, 30),
)

book = assess((line,), Policy(watch_threshold=0.80, tight_threshold=0.95, notice_days=30))
print(book.verdicts[0].reason_text)
```

`used_by_all` is what the **other importers** have drawn. The business's
own use goes in `QuotaLine.consumed`, and the tool keeps the two apart.

## The policy

Three settings, all of them things a business chooses rather than
things the quota decides:

| setting | what it means |
|---|---|
| `watch_threshold` | the share of the headroom below which the quota is worth watching |
| `tight_threshold` | the share of the headroom below which the quota is tight |
| `notice_days` | how long the business needs to find another source |

## Running it

```
make demo        # the report above
make test        # the test suite
make regressions # prove every defect is guarded by a test
make readme      # prove the README quotes the demo's own output
```

`make regressions` is the interesting one. It puts each of the
twenty-nine defects this tool was built to avoid back into the source,
runs the suite, and insists that the suite **fails**. A test that
cannot fail on the broken code is not guarding anything, and the build
is not finished until every one of them does.
