# Customs Declaration Checker

Whether a customs declaration is right, and what the difference is worth.

A customs declaration is a claim: *this shipment is worth this much, it
comes from this place, it is this kind of thing, so it owes this much
duty.* Customs authorities check the claim against rules the shipper is
expected to know and frequently does not.

The tool takes a set of declarations and says two things: **which ones
are worth money back**, and **which ones are worth settling before the
authority finds them**. It does not tell you to "review your
compliance". It tells you which declaration, how much, and why.

Importers, freight forwarders and trade compliance teams use it to find
the money they are owed and the exposure they are carrying, before
someone else finds it.

## The idea

A declaration that adds up is not the same as a declaration that is
**right**. A shipment can be dutiable at 0% and be charged at 5% without
anything failing to add up, and that is where the money goes.

The tool turns on four judgements:

- the **rate that applies** depends on the tariff line, on whether the
  goods qualify for a preference, and on whether the line carries an
  additional measure;
- an **additional measure is not reduced by a preference** -- it is
  charged on top of the preferential rate;
- a **preference claimed and not qualified for** is not a small
  overpayment -- the whole difference is at risk, and it is a liability,
  not a claim;
- the **customs value is the value the rules say**, not the invoice
  price, and a value that is too low is a liability rather than a
  saving.

And one rule about the reporting, which matters as much as the
arithmetic: **a claim and a liability are never added together**, and a
figure that is an expectation is never introduced as a fact.

## What it looks at

Each declaration carries:

| field | what it is |
|---|---|
| `reference` | the declaration's own reference |
| `declared_line` | the tariff line the goods were declared under |
| `correct_line` | the line they belong under, if anyone has checked |
| `origin` | the country, and whether the goods qualify for a preference |
| `valuation` | the basis, the customs value used, and the value the rules say |
| `duty_paid` | what was actually paid |
| `preference` | the preferential treatment claimed, if any |

The `Policy` holds what the business has told the tool and the tariff
schedule cannot: how much an over-payment has to be worth before it is
worth reclaiming, what share of it the business expects to get back,
how close two values have to be before the difference is noise, and how
much of the declared value the authority's attention is worth avoiding.

## What it says

```
THE DECLARATIONS
  8 declarations
  95,250.00 of duty was paid
  76,500.00 should have been paid

  28,950.00 more duty was paid than was owed
  10,200.00 less duty was paid than was owed on the declarations that were simply underpaid
  14,400.00 of the over-payment is on declarations worth claiming -- CD-2003
  7,200.00 of the 14,400.00 is expected back, at a 50.0% recovery rate
  the other 14,550.00 of the over-payment is on declarations that are being amended rather than claimed on

  14,400.00 of duty was paid on goods that were classified under the wrong line, so none of it can be relied on
  and 10,200.00 is at risk on declarations that claimed a preference the goods do not qualify for -- that money is at risk, not recoverable

WORTH CLAIMING
  7,200.00 would be claimed by:
  CD-2003 - turkey -> 7,200.00

WORTH AMENDING
  24,600.00 of duty is at stake on them:
  CD-2001 - vietnam -> 14,400.00 at stake (misclassified)
  CD-2002 - india -> 10,200.00 at stake (preference_wrong)
  CD-2004 - taiwan -> no duty at stake, but the declaration is still wrong (value_wrong)
  CD-2005 - united kingdom -> no duty at stake, but it cannot be imported without a licence (misclassified)
```

## One declaration

```
THE DECLARATION  CD-2001
  CD-2001  mobile phones, 2,000 units
    declared under         5208.32
    the line covers        cotton garments
    from                   vietnam
    preference claimed     none
    valued on              transaction value
    customs value              120,000.00
    duty rate                        0.0%
    declared at                     12.0% on 5208.32
    duty owed                        0.00
    duty paid                   14,400.00
    paid over                   14,400.00
    VERDICT      misclassified
    WHY  the goods are declared under 5208.32, which is not the line they belong under -- they are 8517.13, smartphones -- and 14,400.00 of duty was paid on it
```

The goods were declared as cotton garments at 12% and paid 14,400 on
that basis. They are smartphones, which carry no duty. The line is
wrong, so the arithmetic cannot be trusted, and the 14,400 is at risk
of being asked for again.

## The interesting one

```
THE DECLARATION  CD-2003
  CD-2003  flat rolled steel, 200 tonnes
    declared under         7208.39
    the line covers        flat rolled iron or steel
    from                   turkey
    preference claimed     a free trade agreement
    valued on              transaction value
    customs value              240,000.00
    duty rate                       25.0%
    duty owed                   60,000.00
    duty paid                   74,400.00
    paid over                   14,400.00
    VERDICT      overpaid
    WHY  the declaration paid 14,400.00 more than the 60,000.00 the shipment owes, and it is worth claiming
    the line carries an additional measure of 25.0% on top of the rate, which a preference does not reduce
```

The goods qualify for the preferential rate, so the ordinary 6% does
not apply. But the line carries an additional measure of 25%, and a
preference does not reduce an additional measure -- so the rate that
actually applied was 25%, not 0%, and the declaration overpaid by
14,400.

A tool that applies the preferential rate and stops would say this
declaration owes nothing, and would miss the money entirely.

## The verdicts

| verdict | what it means |
|---|---|
| `accept` | the right classification, the right value, and the right duty paid |
| `overpaid` | more duty was paid than the shipment owes, and the money is worth having back |
| `overpaid_small` | more was paid, but the difference is too small to claim |
| `underpaid` | less was paid than the shipment owes, so there is a liability to settle |
| `underpaid_small` | less was paid, but the difference is too small to amend over |
| `misclassified` | the goods are not in the line they belong in, so nothing about the arithmetic can be trusted |
| `preference_wrong` | a preferential rate was claimed that the goods do not qualify for |
| `value_wrong` | the customs value is not the value the rules say it should be |
| `review` | nothing is wrong that can be named, but the declaration is worth a second look |

## The money, and which money it is

There are three different figures and the report keeps them apart:

- **the over-payment** -- what was paid above what was owed. It is the
  gross figure, and it is not what the business will get back.
- **the money worth claiming** -- the over-payment on the declarations
  the tool says to claim on. The headline names the declarations it
  covers, and the list underneath adds up to it.
- **the money at stake** -- what the authority can ask for if it
  assesses a declaration properly. This is not the same as the duty
  *difference*: a declaration on a 0% line whose classification is
  wrong owes nothing in duty, but the duty that was paid on the wrong
  line is still at risk.

A claim is money coming back. A liability is money going out. The tool
never adds them together, and never introduces an expectation as
though it were a fact.

## The rules it keeps

1. **The rate that applies depends on the line, the preference, and
   whether the goods qualify for it.** The preferential rate applies
   only when a preference was claimed *and* the goods qualify for it.

2. **An additional measure is not reduced by a preference.** It is
   charged on top of the preferential rate. Treating it as part of the
   rate understates the duty.

3. **A preference claimed and not qualified for is a liability, not a
   claim.** The authority asks for the difference; the business does
   not get it back. It is filed under the declarations to settle.

4. **A declaration that adds up is not the same as one that is right.**
   The classification is checked before the money, because until the
   goods are in the right line nothing else can be worked out.

5. **The customs value is the value the rules say.** A gap wider than
   the policy's tolerance is a finding in its own right, and it is not
   the same as having underpaid.

6. **The rate shown is the whole rate.** A line with a 0% preferential
   rate and a 25% additional measure is charged at 25%, and showing
   only the 0% makes the duty owed look like it came from nowhere.

7. **The rate the declaration was made at is shown too**, when it
   differs from the rate that applies. Otherwise a reader sees a duty
   rate of 0% next to a duty paid of 14,400 and no way to know why.

8. **Every figure in the summary reconciles.** A reader who adds the
   parts lands on the whole: the claimed money plus the rest of the
   over-payment is the over-payment.

9. **A headline and the list under it cover the same declarations.**
   The headline names them.

10. **Every finding the tool works out is shown somewhere.** A rate
    compared against the schedule and then never printed is not a
    finding.

11. **The money at stake is not the duty difference.** A wrong
    classification on a 0% line carries no duty, but the money paid on
    the wrong line is still at risk.

12. **A declaration with nothing at stake says so plainly**, rather
    than showing a bare 0.00 that reads as "nothing to do" when the
    declaration is still wrong.

13. **Every verdict in the legend can actually happen.** A verdict no
    declaration can get is not a verdict, it is decoration.

14. **The reason matches the verdict.** A reason that contradicts the
    verdict printed over it is worse than no reason at all.

15. **A reason says the money.** "The goods are in the wrong line" on
    its own leaves the reader to work out that 14,400 was paid.

16. **A figure that is an expectation is never introduced as a fact.**
    The money the business expects back is not the money the authority
    over-charged.

17. **Every figure says where it is counted**, so a reader knows which
    total to add it to.

18. **The misclassified money is not part of the over-payment split.**
    It measures duty paid on the wrong line, which is a different
    thing from what a claim gets back.

19. **The preference at risk is the money that can be asked for**, not
    the duty that was paid. A declaration that claimed a preference it
    does not qualify for usually paid *less* than it owed.

20. **A value that is wrong is not lumped in with "less duty was
    paid".** The duty was wrong because the value it was charged on was
    wrong.

## Using it

```python
from cdc import Declaration, Origin, Policy, Preference, TariffLine, Valuation
from cdc import ValuationBasis, analyse, book

TEXTILES = TariffLine(
    code="5208.32",
    description="cotton garments",
    rate=0.12,
    preferential_rate=0.00,
)

declaration = Declaration(
    reference="CD-2001",
    description="mobile phones, 2,000 units",
    declared_line=TEXTILES,
    correct_line=TariffLine(
        code="8517.13",
        description="smartphones",
        rate=0.00,
    ),
    origin=Origin(country="vietnam"),
    valuation=Valuation(
        basis=ValuationBasis.TRANSACTION_VALUE,
        customs_value=120_000.0,
        correct_value=120_000.0,
    ),
    duty_paid=14_400.0,
)

the_book = book([declaration], Policy())
for verdict in the_book.verdicts:
    print(verdict.declaration.reference, verdict.verdict.value, verdict.exposure)
```

## Running it

```bash
python3 -m pytest              # the tests
python3 scripts/run_demo.py    # the demo
python3 check_cdc_regressions.py  # break the code on purpose and check the tests notice
python3 check_cdc_readme.py   # check this README quotes the demo's own output
```

`check_cdc_regressions.py` reverts each of the nineteen defects the
tool was built to fix, one at a time, and checks that the test suite
fails every time. A test that cannot fail on the broken code is not
guarding anything.
