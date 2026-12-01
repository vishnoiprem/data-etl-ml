# Supplier rebate & volume-tier recovery tracker

**What the business has earned from a supplier, and whether it can still have it.**

A volume rebate is easy to earn and easy to forget. The spend goes in,
the tier is reached, and the rebate comes back later as a credit note
or a payment -- if anybody claims it, and if the window has not closed.
The failure is not dramatic. It is a spreadsheet of supplier terms that
nobody reads, and a rebate that expired while nobody was looking.

This tool takes what the business actually spent, what each supplier
actually promised, and how long is left to claim, and says three
things:

- **what was earned**, and on what share of the spend;
- **whether it can still be claimed** -- and if it cannot, why not;
- **whether it is worth spending a little more to reach the next tier**.

The tool is deliberately conservative. It will not report a rebate as
recoverable once the window has closed, and it will not tell the reader
to chase fifty-seven pounds. Both of those were defects in an earlier
version of this tool, and both are now pinned by tests.

## The worked example

Nine periods of spending with nine suppliers:

```bash
python3 scripts/run_demo.py
```

```
  THE PERIODS
==========================================================================

  9 periods
  25,796.50 of rebates earned in all
  15,476.85 can still be claimed
  14,744.25 of that is worth claiming, and the rest is too small to be worth the email
  8,600.00 was earned and then lost to a closed window
  1,719.65 of the rest will not be collected, at the business's own collection rate
  14,744.25 would be claimed by:
    steelworks - Q1 -> 8,190.00
    loomworks - Q2 -> 3,667.50
    chemco - Q1 -> 1,692.00
    packline - Q2 -> 1,194.75

==========================================================================
```

Every period, in full:

```
steelworks - Q1
  VERDICT      CLAIM
  WHY          the business earned 9,100.00 and has not claimed it, and there are 41 days left to claim it

  THE SPEND
    260,000.00 with steelworks
    260,000.00 of it qualifies (100%)

  THE TIER
    reached                     gold at 250,000.00
    the rebate                  3.5% of the qualifying spend
    it earned                   9,100.00

  WHAT IT CAN STILL CLAIM
    there are 41 days left to claim it
    it would collect             8,190.00 at a 90% collection rate

  IS IT WORTH SPENDING MORE
    spending more                240,000.00 of spend
    and it would be worth         nothing -- it costs more than it earns

  WHAT TO DO
    the business earned 9,100.00 and has not claimed it, and there are 41 days left to claim it
    so claim 8,190.00 from steelworks before the window closes

==========================================================================
```

## What it says

| verdict | what it means |
|---|---|
| `claim` | there is money owed and it can still be claimed |
| `minor` | there is money owed, but it is too small to chase |
| `renegotiate` | the money is gone, and it will happen again |
| `chase` | spending more to reach the next tier is worth it |
| `monitor` | nothing to do |

## The rules it applies

1. **Only the qualifying spend counts.** Spend the supplier pays no
   rebate on -- freight, tooling, one-off charges -- contributes
   nothing, to neither the tier nor the money. Counting it would
   inflate both in the same direction: the business would be told it
   had reached a band it had not reached, and that the money was bigger
   than it is.

2. **The highest band reached is the one that applies.** The bands do
   not have to be given in order, and a band at the same threshold as
   another is not a choice: the highest rate wins.

3. **The rebate is on the qualifying spend, at the band's rate.** A
   period that reaches no band earns nothing.

4. **A rebate whose window has closed is not recoverable.** It is money
   the business has already lost. A tool that reports it as recoverable
   sends somebody to chase something that cannot be chased.

5. **A closed window is a lapsed rebate, and a lapsed rebate is worth
   renegotiating.** The money is gone, but the same thing will happen
   again next period unless the agreement changes.

6. **The business will not get the whole rebate.** The collection rate
   is the business's own view of how much it will really be paid:
   suppliers pay late, pay less than they owe, and refuse without a
   fight. The recoverable figure is what is expected, not what was
   earned.

7. **A rebate too small to chase is not a claim.** Below the material
   amount, the verdict is `minor` -- not `claim`, and not `monitor`.
   There is money owed, and there is something to do, and on its own it
   is not worth the email.

8. **The chase is netted against the rebate already earned.** Reaching
   the next band earns the new rate on all the qualifying spend, but
   the business would have had the lower rate anyway. Claiming the
   whole new rebate would claim money it already had.

9. **The chase spend is total spend, not qualifying spend.** The gap
   to the next band is a gap in qualifying spend, and the business only
   gets part of its spend to count, so it has to spend more than the
   gap to close it.

10. **The chase is checked before the small claim.** A period with
    both a small existing claim and a worthwhile chase must report the
    chase, or the chase is hidden behind the claim.

11. **The reason text and the verdict cannot disagree.** The reason is
    worked out in the same order the verdict uses.

12. **The summary's two loss figures are disjoint.** The money lost to
    a closed window and the money the business expects not to collect
    on open claims are different things, and a reader who adds the two
    summary lines together has to get the total loss.

13. **Percentages are shown at the value they have.** A rate of 3.5% is
    shown as 3.5%, not as 4%. A rate rounded to a different rate is a
    rate the reader will negotiate against.

## Using it

```python
from rbt import Agreement, Band, Period, Policy, analyse, book

STEEL = Agreement(
    supplier="steelworks",
    bands=(
        Band(threshold=100_000.0, rate=0.02, name="silver"),
        Band(threshold=250_000.0, rate=0.035, name="gold"),
    ),
    qualifying_share=0.75,
)

POLICY = Policy(
    material_amount=1_000.0,   # below this a claim is not worth the email
    collection_rate=0.90,       # what the business expects to be paid
    chase_rate=0.80,            # what a rebate is worth when chasing it
)

verdict = analyse(
    Period(label="Q1", spend=260_000.0, days_to_claim=41),
    STEEL,
    POLICY,
)

print(verdict.verdict.value)   # claim
print(verdict.reason_text)     # why
```

`book()` takes a whole tuple of `(period, agreement)` pairs and returns
the totals:

```python
b = book(((period, agreement),), POLICY)
print(b.total_recoverable)      # what can still be claimed
print(b.worth_claiming)         # the ones worth chasing
print(b.total_lapsed)           # lost to a closed window
print(b.total_uncollected)      # expected not to be collected, on open claims
```

## The checks

```bash
make check
```

- `python3 -m pytest` -- the suite, every rule of the engine and the
  report pinned.
- `python3 check_rbt_regressions.py` -- breaks the code on purpose, one
  defect at a time, and checks the suite goes red. **All fourteen of
  them are guarded.** A revert that passes silently is a gap in the
  tests, not a victory.
- `python3 check_rbt_readme.py` -- checks every block of output in this
  README is what the demo actually prints, character for character.

## The layout

```
src/rbt/
├── model.py    the inputs and the policy -- the facts about the business
├── engine.py   the judgement -- what was earned, and what can still be had
├── report.py   what the reader sees
└── __init__.py
```

The split is deliberate. `model.py` holds only facts: what the supplier
promised, what was spent, how long is left, and what the business says
it is realistic about. `engine.py` holds only judgements. `report.py`
holds only presentation. A number that is presented as a finding and
then disowned somewhere else in the same document is the defect this
project was written to avoid.
