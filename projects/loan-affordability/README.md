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
==========================================================================
  LOAN AFFORDABILITY ASSESSMENT -- APP-005
==========================================================================

  Product        : mortgage
  Requested      : 265,000
  Term           : 240 months
  Rate           : 4.10%
  Policy         : Standard lending policy

--------------------------------------------------------------------------
  THE NUMBERS
--------------------------------------------------------------------------
  Gross annual income                80,400
  Net annual income                  62,400
  Credited income (monthly)           5,098
  Existing debt service                 210
  Disposable income                   4,554
  New monthly payment                 1,620
  Payment if rates +2.0pp             1,914

  Debt to income                       4.1%
  Total debt to income                35.9%
  Loan to income                       4.33
  Repayment to income                31.8%
  Savings cover                      124.6 months

--------------------------------------------------------------------------
  THE RULES
--------------------------------------------------------------------------
  [PASS] Term length
         Requested term is 240 months. The longest term for a mortgage loan is 300 months.
  [PASS] Income multiple
         Requested 265,000 against credited income of 61,170 a year (4.3x). Policy allows up to 8.0 times credited income.
  [PASS] Debt to income
         Existing debt service plus this loan is 35.9% of credited income. The ceiling is 45.0%. It is above the 30.0% referral line, so it goes to a credit officer rather than straight through.
  [PASS] Loan to value
         Requesting 265,000 against a property valued at 295,000 is 89.8% loan to value. The ceiling is 95%.
  ...
--------------------------------------------------------------------------
  DECISION: REFERRED TO CREDIT
--------------------------------------------------------------------------
  Maximum affordable amount: 280,250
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
| `DTI` | Total debt service fits the product's ceiling | blocking |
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
    debts=(Debt("Car finance", 420, 9_800, rate=0.089, months_remaining=26),),
    expenses=(Expense("Childcare", 620, is_essential=True),),
    monthly_rent_or_mortgage=1_150,
    savings=9_500,
    dependents=1,
    product=ProductType.PERSONAL,
    requested_amount=20_000,
    term_months=60,
    annual_rate=0.149,
)

result = assess(application, Policy())
print(result.verdict)             # Verdict.APPROVE
print(result.max_affordable_amount)  # 35040.0
print(render(result, application))
```

To see what would change the answer:

```python
from loan_affordability import what_would_change_the_answer

for step in what_would_change_the_answer(application):
    print("-", step)
```

## Changing the policy

Every limit is a policy decision, not a law of nature, so they live on
one object and can be changed without touching the maths.

```python
policy = Policy(
    name="Conservative lending",
    max_dti=0.30,
    max_lti=0.60,
    min_savings_months=3.0,
    rate_stress_bps=300.0,
    max_income_multiple=6.0,
)
result = assess(application, policy)
```

The product ceilings live in `calculate.PRODUCT_DTI_CEILINGS`.

## Layout

```
src/loan_affordability/
  model.py      the data model: incomes, debts, expenses, the policy
  calculate.py  the arithmetic: payments, credited income, the ratios
  pipeline.py   the rules, and the verdict
  report.py     turning the decision into something a human reads
```

`calculate` does the maths and knows nothing about decisions.
`pipeline` asks the questions and knows nothing about formatting.
`report` formats and knows nothing about the rules.

## Running it

```bash
make test    # the test suite
make demo    # five scenarios, end to end
make lint    # ruff
```

The demo runs five applicants: a pensioner, a contractor who gets
declined, a couple with a mortgage they cannot carry alongside the
existing one, a first-time buyer who is referred, and a salaried
applicant who lands just over the stress line.

## Tests

144 tests covering the payment arithmetic, the income crediting, every
rule, the verdict logic, the model validation and the report.

Several of them exist because the code was wrong and the tests caught
it. The ones worth knowing about:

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
