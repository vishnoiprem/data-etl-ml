# Invoice to Payment Reconciliation

Every merchant bills people and waits for the money. Most of it
arrives. Some of it arrives short, some of it arrives late, some of it
arrives twice, and some of it arrives with nothing on the payment to
say what it was for.

The work of finding that money is not hard on its own. It is hard
because it has to be done every month, for every customer, and because
getting it wrong in either direction costs something: a merchant who
chases a customer for money that has already been paid loses the
customer, and a merchant who assumes money has arrived when it has
not discovers it at the worst possible moment.

This tool matches a merchant's sales invoices against the payments
that arrived, and reports what does not line up.

## What it does

- **Matches the payments to the invoices.** Where the customer quoted
  the invoice reference, the reference pairs them. Where they did
  not, the amount does, and where several invoices have the same
  amount, the one that was due soonest is the one that was paid.
- **Finds the money that is wrong.** A payment that falls short and a
  payment that comes to more than was owed are findings.
- **Finds the money that is late.** A late payment is not a finding:
  the money arrived in full, and what is wrong is when it came. It is
  reported on its own, because a customer who always pays late is a
  customer the merchant has to plan around.
- **Finds the money that matches nothing.** A payment with no invoice
  behind it is money the merchant is holding and cannot explain.
- **Writes off what is too old to chase.** An invoice past the
  write-off window has been given up on deliberately, and it is
  reported as written off rather than as something still owed.
- **Says what to chase, and for how much.** The chase list carries the
  amount owed, which for a short payment is the shortfall.

## The rules it follows

**A reference is a claim on one invoice, and it holds that claim.** A
payment that quotes a reference takes the invoice it names. A payment
without a reference can only be matched on the amount, and it must not
take an invoice that a referenced payment has named. The other way
round, an unreferenced payment takes the invoice and the referenced
one is left stranded, which is not what the customer meant.

**Where two invoices have the same amount, the one due soonest is
paid.** A customer with two invoices for the same figure pays the
older one first. Matching on the wrong one makes the report say an
invoice is unpaid when it is not.

**A penny is inside the tolerance.** Chasing a penny has no
credibility left for the cases that matter.

**The below-minimum, the write-off and the chase list are different
things.** An invoice past the write-off window is not outstanding,
because saying it is still owed would mean the number never goes down
and the merchant stops believing it.

## Install and run

```bash
pip install -r requirements.txt
make test
make demo
```

The demo builds a quarter of a wholesaler's books: thirty-three
invoices across ten customers, and thirty-two payments, with one of
every finding in them.

## The demo output

### The money in

```text
THE MONEY IN
```

### What is still owed

```text
WHAT IS STILL OWED
```

### Where the money is wrong

```text
WHERE THE MONEY IS WRONG
```

### Who paid late

```text
WHO PAID LATE
```

### Money that does not match an invoice

```text
MONEY THAT DOES NOT MATCH AN INVOICE
```

### What to chase

```text
WHAT TO CHASE
```

## Reading the result

The number to act on is the **10,300.00 still outstanding**,
and the report says which invoices make it up. The 2,150.00
overpaid and the 5,200.00 that matches no invoice at all
are reported apart, because they are different problems: one customer
has paid too much for a particular invoice, and some money has come
in that the merchant cannot explain.

The chase list is the working list. It carries what is owed on each
invoice, not the invoice total, so a customer who paid most of a
bill is chased for the shortfall rather than for money they have
already sent.

## Layout

```
src/invrec/
  model.py    the invoice, the payment, the policy and the result
  engine.py   the matching, and what to chase
  report.py   the six reports
scripts/
  run_demo.py the scenario and the demo
tests/
  69 tests across the model, the engine and the reports
```

## Tests

```bash
make test
```

The suite pins down each rule of the pairing, because a payment
matched to the wrong invoice produces a report that says a customer
has not paid when they have. It also checks the shape of the reports:
no trailing whitespace, every line ending in a newline, money written
with separators and two decimals, and a long customer name that
cannot run into the column beside it.

Every defect found while building this was reverted one at a time and
the suite was run against it, to check the tests could actually fail on
the broken code. A test that cannot fail is not guarding anything.
