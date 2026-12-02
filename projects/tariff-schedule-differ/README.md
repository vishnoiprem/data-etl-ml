# Tariff Schedule Differ

What changed between two tariff schedules, and what the change is worth.

A tariff schedule is a list of lines. Every line carries a rate, and
every so often one of them moves: a rate goes up, an anti-dumping duty
goes on, a line is put on the restricted list, a line disappears
entirely. The schedule itself is public. What is not public is what
those changes mean for the business that has to pay them.

The tool takes two schedules and a book of trade and says two things:
**what changed**, and **what the change costs**. It does not say "rates
have increased". It says which line, how much money, on how much
trade, and what to do about it.

Importers, freight forwarders and trade compliance teams use it to
price the effect of a schedule revision before it lands, and to find
the lines that are worth arguing about.

## The idea

A schedule diff tells you what changed. Only the trade tells you what
it is worth, and the two have to be kept apart, because a rate that
went up on a line you do not import is not a rate that went up for
you.

The tool turns on seven judgements, and each of them is a rule that is
easy to get wrong:

1. **A change in the schedule is not a change in the money** until you
   know what the business imports under that line. A rate change on an
   unused line is worth nothing, and the report says so rather than
   calling it a saving.
2. **A rate change and a measure change are different things.** An
   additional measure is charged *on top of* the rate, so a line whose
   rate came down can still cost more. The demo's cotton t-shirts go
   from 12% to 10% -- and cost 30,000 more, because an 8% anti-dumping
   measure went on at the same time.
3. **A preferential rate only applies to shipments that qualify** for
   it. A change to it is worth nothing on trade that does not qualify,
   and the report says the line moved but the money did not.
4. **A line that has been removed is not a saving.** It is a block:
   nothing can be imported under it any more. A removed line is not in
   the list of things that cost money -- it is in the list of things
   that stop you importing.
5. **A line that is new is not a cost.** Nothing was imported under it
   before, so there is no old duty to compare against. It only opens a
   door.
6. **A restriction comes before the rate**, because a restricted line
   is a block whatever the rate does, and **a measure comes before the
   rate**, because the measure is the bigger change. When both the
   rate and the measure moved, the reason says both.
7. **The totals have to reconcile.** The duty before the change and the
   duty after it differ by the cost, because they cover the same lines
   as the cost does. A blocked line is in neither total, because it is
   not a cost.

## The output

```
THE SCHEDULES
  9 lines before
  10 lines after
  9 lines of trade
  4,645,000.00 of trade in total

  6 lines changed
  43,000.00 of the changes cost money and 0.00 of them save money, a net 43,000.00 more to pay
  duty before the change 60,000.00, after it 103,000.00, which is 43,000.00 more
  the change reaches 945,000.00 of trade, which is 20.3% of the book -- the other 79.7% is not touched at all

WHAT COSTS MONEY
  43,000.00 more to pay:
  6109.10 -> 30,000.00
  4202.92 -> 13,000.00

WHAT SAVES MONEY
  none

WHAT IS BLOCKED
  0901.21 - 140,000.00 of trade under 0901.21 cannot be imported at all, because the line has been removed
  9306.30 - 45,000.00 of trade under 9306.30 now needs a licence to be imported

WHAT TO DO
  0901.21 - find another line for the 140,000.00 of trade under it -- it cannot be imported at all
  9306.30 - get a licence for the 45,000.00 of trade under it, or stop importing it
  6109.10 - the duty on 500,000.00 of trade goes up by 30,000.00 -- re-price it or find a way round it
  4202.92 - the duty on 260,000.00 of trade goes up by 13,000.00 -- re-price it or find a way round it
```

Read that output carefully. The headline says **43,000.00 more to pay**.
Three of the four changes matter, and they are not the same kind of
thing:

- **6109.10 (cotton t-shirts) costs 30,000.00.** The rate *came down*
  from 12% to 10%, and it still costs more, because an 8% additional
  measure went on top of it. The effective rate rose from 12% to 18%.
  This is the case the tool exists for: a schedule revision that reads
  like good news in the news release and is not.
- **4202.92 (travel bags) costs 13,000.00.** The preferential rate
  went from 0% to 5%, and this business's shipments qualify for it, so
  they now pay 5% more than they did.
- **0901.21 (roasted coffee) is blocked.** 140,000.00 of trade cannot be
  imported at all -- the line has been removed from the schedule. It is
  not a saving and it is not a cost; it is a line that has gone.
- **9306.30 (cartridge ammunition) is blocked.** 45,000.00 of trade now
  needs a licence to be imported.

And the headline says the change reaches **20.3% of the book**. The
other 79.7% -- the smartphones, the steel, the wine, the computers --
is not touched at all. That figure is the difference between a schedule
revision and a business problem.

## The changes, one at a time

Each change gets its own block, with the rate, the preference and the
measure movement stated separately, and the money shown before and
after:

```
THE CHANGE  6109.10
  6109.10  cotton t-shirts, knitted
    6109.10 now carries an additional measure of 8%, which a preference does not reduce -- and the rate itself has come down from 12% to 10%
    rate moved by          -2.0 points
    measure moved by       8.0 points
    trade under the line       500,000.00 over 180 shipments
    duty before                 60,000.00
    duty after                  90,000.00
    the change                  30,000.00
    IMPACT      costs_money
    WHY  the change costs 30,000.00 on 500,000.00 of trade under 6109.10
```

Note the reason line: it says **both** that the measure went on and
that the rate came down. A reason that mentioned only the measure would
have left the reader thinking the line got dearer for no reason --
which is true, but not a reason.

Lines that did not change are shown, but briefly. "Not in the list of
changes" and "not in the schedule" are different things, and a reader
has to be able to tell them apart:

```
THE CHANGE  2204.21
  2204.21  wine in bottles
    has not changed, and 180,000.00 of trade is on it
```

## Using it

```python
from tsd import Policy, Schedule, ScheduleLine, TradeLine, diff
from tsd.report import render_report

old = Schedule(
    effective_from="2026-01-01",
    lines=(
        ScheduleLine(code="6109.10", description="cotton t-shirts", rate=0.12),
    ),
)
new = Schedule(
    effective_from="2026-07-01",
    lines=(
        ScheduleLine(
            code="6109.10",
            description="cotton t-shirts",
            rate=0.10,
            additional_measure=0.08,
        ),
    ),
)
trade = (
    TradeLine(code="6109.10", description="cotton t-shirts", value=500_000.0, shipments=180),
)

book = diff(old, new, trade, Policy(material_amount=100.0))
print(book.total_cost)          # 30000.0
print(render_report(book))
```

The four inputs are the facts, and only the facts:

| input | what it is |
|---|---|
| `Schedule` | one version of the tariff: a set of `ScheduleLine`s |
| `ScheduleLine` | a code, a rate, and optionally a preferential rate, an additional measure and a restriction |
| `TradeLine` | what the business imports under one code: how much, how often, and whether it qualifies for a preference |
| `Policy` | what the business has told the tool: the amount below which a change is not worth mentioning |

## What it does not do

- It does not read the schedule for you. The schedules are facts you
  supply, from wherever you get them.
- It does not decide whether you qualify for a preference. It takes
  `qualifies=True` or `False` per line and applies the preferential
  rate only where it applies.
- It does not forecast. The money it reports is the money that changed
  under the new schedule, on the trade you gave it.
- It does not check the declarations themselves. It compares two
  schedules; whether the declarations you filed match them is a
  different tool.

## Running it

```bash
python3 -m pytest -q        # the tests
python3 scripts/run_demo.py # the report above
python3 check_tsd_regressions.py  # break the code on purpose, check the tests notice
python3 check_tsd_readme.py       # check this README quotes the demo's own output
```

The regression checker is the interesting one. It puts each of the
nineteen defects back into the source, one at a time, and insists the
test suite fails. A test that cannot fail on the broken code is not
guarding anything, and this project is not finished until every one of
them does.

## The layout

```
projects/tariff-schedule-differ/
├── src/tsd/
│   ├── model.py     # the inputs and the policy -- facts only
│   ├── engine.py    # the judgement: what changed and what it is worth
│   └── report.py    # what the reader sees
├── tests/
│   ├── test_tsd_engine.py
│   └── test_tsd_report.py
├── scripts/run_demo.py
├── check_tsd_regressions.py
└── check_tsd_readme.py
```

The split is deliberate. `model.py` holds facts about tariff schedules
and books of trade. `engine.py` holds the judgement. `report.py` holds
the reading. The judgements in `engine.py` are the ones that are easy to
get wrong, and each of them has a test that fails when it is broken.
