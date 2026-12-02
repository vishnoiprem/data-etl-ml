# Loan Affordability

Decide whether a borrower can service a loan — and show the reasoning.

## The problem this solves

A lender has an application and a policy. The application says what the
borrower earns, what they already pay, what they spend, what they have
saved. The policy says how much debt service is too much, how long a
term may be, how much deposit is required.

Between the two sits a decision, and a declined borrower is entitled to
know why. Most affordability calculators give you a number. This gives
you the number, the rule that produced it, the reasoning behind the
rule, and — when the answer is no — the specific steps that would
change it.

```
  Product        : mortgage
  Requested      : 250,000
  Term           : 240 months
  Rate           : 4.10%
  Policy         : Standard lending policy

--------------------------------------------------------------------------
  THE NUMBERS
--------------------------------------------------------------------------
  Gross annual income                80,400
  Net annual income                  62,400
  Credited income (monthly)           5,098
  Existing debt service                   0
  Disposable income                   4,764
  New monthly payment                 1,528
  Payment if rates +2.0pp               1,806

  Debt to income                       0.0%
  Total debt to income                30.0%
  Loan to income                       4.09
  Repayment to income                 30.0%
  Savings cover                       124.6 months

--------------------------------------------------------------------------
  HOW THE INCOME WAS COUNTED
--------------------------------------------------------------------------
  Teaching payroll         net     3,150  x 1.00  =     3,150 credited
                           salaried, very_stable, 7.0 yrs in role
  Partner payroll          net     2,050  x 0.95  =     1,948 credited
                           salaried, stable, 4.0 yrs in role

--------------------------------------------------------------------------
```

## What it does

**Credits the income, not the payslip.** A salaried job with a stable
history is counted in full. A commission-only salesperson is counted
at half. Somebody who has been contracting for three weeks is counted
at nothing, because a month of contract work is not a salary. The
report shows every stream, what share of it was credited, and why.

**Applies product-aware limits.** A mortgage is measured against the
property and judged to a mortgage ceiling. A personal loan is measured
against the income and judged to a personal loan ceiling. Applying one
set of limits to everything rejected ordinary house purchases and
approved business loans that should never have been written.

**Honours the lender's own limit.** The product ceilings are caps, and
they can only tighten what the lender will do. A lender who writes 30%
into their policy gets 30% on every product, mortgages included. The
one place a product may be judged to a looser ratio is a mortgage,
because the property stands behind the debt, and that is a setting on
the policy rather than a special case buried in the maths.

**Holds an unsecured loan to a tighter band.** A secured loan can be
recovered from the asset. An unsecured loan cannot, so it is judged to
a share of the product's band.

**Stresses the rate.** Every loan is re-costed with the rate moved
against the lender by the policy's stress amount. A loan that only
works if rates hold says so.

**Explains itself.** Every rule produces a pass, a warning or a
failure, with a sentence of reasoning written for a human. A decline
lists the steps that would change the answer, with the arithmetic.

## The rules

| Rule | What it checks | Severity |
|---|---|---|
| `TERM` | The term fits the product's limit | blocking |
| `INCOME_COVER` | The loan is not more than N times credited income | blocking |
| `DTI` | Total debt service fits the ceiling the lender and the product agree on | blocking |
| `LTI` | The loan fits the income band (not a mortgage) | blocking above the ceiling, warning below the floor |
| `LTV` | The mortgage fits the property (a mortgage only) | blocking |
| `SAVINGS` | The deposit covers the required months | blocking |
| `STRESS` | The loan still works if the rate moves against the lender | blocking |
| `REPAYMENT` | This loan alone does not eat the income | blocking |
| `SECURITY` | The debt service fits the secured or unsecured band | blocking |
| `CREDIT_CARD` | Card repayments are not eating the income | warning |
| `TERM_DEBT` | A short term does not sit on top of heavy debt | warning |
| `DEPENDENTS` | There is enough left after the essentials | warning |
| `CREDIT_HISTORY` | No settled debts are unexplained | warning |

The verdict is one of three. **Approve** means every blocking rule
passed and the application is under the referral line. **Refer** means
something needs a human — a warning fired, or the debt to income is
above the referral line. **Decline** means a blocking rule failed.

## A borderline case

The debt to income is 32.1%, under the 36% ceiling, but over the 30%
referral line. Everything passes and the application still goes to a
credit officer. The report says so rather than reporting it as a
straight approval.

```
  THE RULES
--------------------------------------------------------------------------
  [PASS] Term length
         Requested term is 48 months. The longest term for a personal loan is 120 months.
  [PASS] Income multiple
         Requested 15,000 against credited income of 28,500 a year (0.5x). Policy allows up to 8.0 times credited income.
  [PASS] Debt to income
         Existing debt service plus this loan is 32.1% of credited income. The ceiling is 36.0%. It is above the 30.0% referral line, so it goes to a credit officer rather than straight through.
  [PASS] Loan to income
         The loan is 0.53 times credited annual income. Policy allows between 0.10 and 0.80 times.
  [PASS] Savings buffer
         Savings of 3,200 cover 2.6 months of essential costs (1,215 a month). Policy requires at least 1.0 month (1,215).
  [PASS] Rate stress test
         If the rate rises 2.0 percentage points the payment goes from 402 to 417 a month (+15). Total debt service would be 32.7% of credited income against a 36.0% ceiling.
  [PASS] Repayment to income
         This loan's payment is 16.9% of credited income. The ceiling for a personal loan is 36.0%.
  [PASS] Security and risk band
         This is an unsecured loan, so the lender has no asset to fall back on and the debt service is held to 32.4% of credited income.
  [PASS] Credit card exposure
         Card repayments are 120 a month, 5.1% of credited income.
  [PASS] Term and existing debt
         The term and the existing commitments do not conflict.
  [PASS] Dependents
         No dependents declared.
  [PASS] Credit history
         No settled debts on file.

--------------------------------------------------------------------------
```

## A decline with several reasons

A commission-only contractor with a car loan, two cards and a student
loan. Four blocking rules fail and one warning fires, and each one says
what would have to change.

```
  THE RULES
--------------------------------------------------------------------------
  [PASS] Term length
         Requested term is 60 months. The longest term for a personal loan is 120 months.
  [PASS] Income multiple
         Requested 20,000 against credited income of 27,450 a year (0.7x). Policy allows up to 8.0 times credited income.
  [FAIL] Debt to income
         Existing debt service plus this loan is 60.5% of credited income. The ceiling is 36.0%. Bring the total down, either by repaying existing debt or by borrowing less.
  [PASS] Loan to income
         The loan is 0.73 times credited annual income. Policy allows between 0.10 and 0.80 times.
  [FAIL] Savings buffer
         Savings of 1,800 cover 0.9 months of essential costs (1,980 a month). Policy requires at least 1.0 month (1,980). A deposit of about 180 would meet the requirement.
  [FAIL] Rate stress test
         If the rate rises 2.0 percentage points the payment goes from 475 to 496 a month (+21). Total debt service would be 61.5% of credited income against a 36.0% ceiling. The loan only works if rates hold. A shorter term or a smaller amount would leave room for the increase.
  [PASS] Repayment to income
         This loan's payment is 20.8% of credited income. The ceiling for a personal loan is 36.0%.
  [FAIL] Security and risk band
         This is an unsecured loan, so the lender has no asset to fall back on and the debt service is held to 32.4% of credited income. The application is at 60.5%, which is above the 32.4% limit for an unsecured loan.
  [PASS] Credit card exposure
         Card repayments are 310 a month, 13.6% of credited income.
  [PASS] Term and existing debt
         The term and the existing commitments do not conflict.
  [WARN] Dependents
         2 dependent(s) declared. Essential costs take 86.6% of credited income before any loan payment. There is not enough left over for the loan. Reduce the essentials or the request.
  [PASS] Credit history
         No settled debts on file.

--------------------------------------------------------------------------
```

## Using it

```python
from loan_affordability import (
    Application, Debt, EmploymentType, Expense, Income,
    IncomeStability, Policy, ProductType, assess, render,
)

application = Application(
    applicant_id="APP-001",
    incomes=(
        Income(
            source="Engineering payroll",
            monthly_gross=5_200,
            monthly_net=3_650,
            employment=EmploymentType.SALARIED,
            stability=IncomeStability.VERY_STABLE,
            years_in_role=6,
        ),
    ),
    debts=(Debt("Existing mortgage", 1_640, 214_000),),
    expenses=(Expense("Council tax", 180, is_essential=True),),
    savings=34_000,
    product=ProductType.MORTGAGE,
    requested_amount=320_000,
    term_months=240,
    annual_rate=0.043,
    property_value=395_000,
)

result = assess(application, Policy())
print(render(result, application, Policy()))
```

## Changing the policy

Every limit is a policy decision, not a law of nature, so they live on
one object and can be changed without touching the maths.

```python
policy = Policy(
    name="Conservative lending",
    max_dti=0.30,
    max_mortgage_dti=0.40,
    max_lti=0.60,
    min_savings_months=3.0,
    rate_stress_bps=300.0,
    max_income_multiple=6.0,
    unsecured_share=0.85,
)
result = assess(application, policy)
```

`max_dti` is the limit for every product. `max_mortgage_dti` is the
limit for mortgages, and it is the one place a product may be judged
to a looser ratio. The product ceilings live in
`calculate.PRODUCT_DTI_CEILINGS`, and they are caps: they can only
tighten the lender's limit, never loosen it.

## Layout

```
src/loan_affordability/
  model.py      the data model: incomes, debts, expenses, the policy
  calculate.py  the arithmetic: payments, credited income, the ratios
  pipeline.py   the rules, and the verdict
  report.py     turning the decision into something a human reads
scripts/run_demo.py   five applicants, from approval to decline
```

## Tests

166 tests covering the payment arithmetic, the income crediting, every
rule, the verdict logic, the model validation and the report.

Several of them exist because the code was wrong and the tests caught
it. The ones worth knowing about:

- **The mortgage ignored the lender's own DTI limit.** The product
  ceiling was returned outright for a mortgage, so `policy.max_dti` was
  read by nothing at all for the product with the longest commitment
  and the most money at stake. A lender who wrote 30% into their
  policy was still approving mortgages at 45%.
- **The ceiling was only in one direction.** The fix could have made
  the product ceiling replace the lender's limit, which would have let
  a lender find their mortgages judged to 45% without their ever
  asking for it. A limit the lender cannot see is not a limit.
- **The repayment rule used a hardcoded 0.35** for every product, so a
  bridge with a 30% band was judged to a looser limit on its own
  repayment than on its total debt service, and a mortgage with a 45%
  band to a tighter one.
- **The security rule could never fail.** It measured the same ratio
  against the same ceiling as the debt-to-income rule, so it repeated
  the answer in different words and told the reader the lender had no
  asset to fall back on, as though it were a separate consideration.
- **The six-month track record was compared in years.** A contractor
  with eighteen months of history was credited at nothing, and every
  ratio collapsed to its zero-income sentinel.
- **The zero-income sentinel was 1.0**, which is exactly 100% and sat
  comfortably inside a 36% ceiling. An application with no credited
  income looked stretched rather than unbankable.
- **The income multiple was a floor when it should be a ceiling.** A
  borrower asking for less than their income allows was failed for
  being too small, while a mortgage at 4.2x income passed.
- **The loan to income ceiling was applied to mortgages**, which
  rejected ordinary house purchases and reported the maximum advance
  on a 320,000 purchase as 61,488.
- **The savings rule divided by the monthly essentials**, so a
  borrower with no essential costs got infinity and no savings passed.
- **Every debt looked settled**, because the default for
  `months_remaining` was 0 and the rule read that as "defaulted".
- **The affordable amount ignored a negative DTI headroom**, so a
  borrower whose existing mortgage used up the whole allowance was
  told they could borrow 38,400 more.

## How it is checked

```
python3 -m pytest              # the suite
python3 check_lr_regressions.py   # every defect is guarded by a test
python3 check_lr_readme.py       # every output block is what the demo prints
```

`check_lr_regressions.py` puts each of the 16 defects back into
the code and checks that the suite fails. A defect the suite still
passes is a defect nothing is guarding, and the fix is always to write
the missing test — never to weaken the assertion.

`check_lr_readme.py` checks that every block of report output quoted
above is what the demo actually prints, character for character.
