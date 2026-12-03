# import-entry-value-accuracy

Checks a book of import entries against the invoices behind them, and says
which entries were declared wrong, what duty was not paid, what the penalty
will be, and what the business can claim back.

Import entry value accuracy is the control most importers are audited on.
An entry declares what a shipment is worth; customs assesses duty on the
declared value. Declare too low and the duty was never paid, with a penalty
on top and interest on the money. Declare too high and the business has
tied up cash at the border that it does not owe, and may be paying duty on
goods that carry none.

The tool reads the book, compares each entry with its invoice, and produces
one page that answers: what is wrong, how much is at risk, and what to do
about each entry.

## What it does

- Puts **both sides of every comparison on the same valuation basis**. A FOB
  invoice and a CIF declaration differ by freight and insurance; comparing
  them as if they were the same figure makes every difference look like a
  misdeclaration.
- Works out the **duty that should have been paid** at the tariff code on the
  invoice, and the **duty that was actually paid** at the code that was
  declared. When the two codes differ, that difference is the whole of it.
- Reports a **quantity that does not match the invoice**, even when the
  declared total comes out the same. The entry does not describe the goods
  that were invoiced, and that is what a misdeclaration is.
- Separates **duty not paid** from **value over-declared**. The first is
  money owed to the border and carries a penalty. The second is cash tied up
  at the border that can only be claimed back where the goods carry duty.
- Notices **entries that were lodged late**, and entries that were never
  lodged at all, and says what the delay has cost.
- Says **what to do about each entry**: amend it, ask for an amendment, ask
  for a reassessment, or lodge it.

## The checks

| Check | What it catches |
|---|---|
| Value gap | The declared value does not match the invoice, within tolerance |
| Basis | The invoice and the entry are on different valuation bases |
| Tariff code | The entry was declared under a different code to the invoice |
| Quantity | The declared quantity does not match the invoice |
| Over-declaration | The entry was declared above the invoice, tying up cash |
| Lodgement | The entry was lodged late, or was never lodged |
| Acceptance | The entry is already accepted, so it cannot be amended |

## What the tool decides

**The basis comes first.** A CIF value is the goods plus freight plus
insurance. An invoice already on a CIF basis carries its freight and
insurance inside the line prices, so it is not grossed up again. An entry
that is not on a CIF basis has the invoice's freight and insurance added to
it. Both sides are converted the same way, because putting one side on a
basis and not the other is how a comparison ends up nonsense.

**The duty is assessed at the code that was declared.** The duty customs
actually charged is the duty on the declared value at the rate of the tariff
line that was declared, not the rate on the invoice. So the tool reports two
figures for every entry: the duty that should have been paid, and the duty
that was paid.

**Duty falls on the value of the goods.** A gap in freight or insurance
attracts no duty, because duty is charged on the goods themselves. So an
entry whose value gap is freight shows a declared-value gap with no duty
behind it — which is still a wrong declared value, and still worth amending,
but is not unpaid duty.

**The severity is cut on the money at risk**, not on the size of the
shipment. A large shipment declared correctly is not a problem. A small
shipment declared at a third of its value is.

## The output

```
IMPORT ENTRY VALUE ACCURACY

  10 import entries
  3 of them were declared correctly
  7 of them need something done about them
  the worst of them is high
  891,500.00 of value came in across the book, on a cif basis
  825,000.00 of value was declared
  11,100.00 of duty was declared short
  1,110.00 is the penalty that goes with it
  0.00 of duty was overpaid and can be claimed back
  18,000.00 of value was declared above what the invoices say
  2,105.00 is what it costs to put the 7 entries right

WHAT NEEDS ATTENTION
  the figures are the money at risk on each entry
  IMP-003  18,000.00  high  reassess the entry  over_declared
  IMP-002  10,560.00  high  amend the entry  under_declared
  IMP-008  6,300.00  high  request an amendment  quantity_mismatch
  IMP-007  4,500.00  medium  amend the entry  under_declared
  IMP-004  1,500.00  medium  request an amendment  basis_mismatch
  IMP-006  495.00  low  lodge the entry  late
  IMP-010  360.00  low  late lodgement  late

WHAT TO DO
  IMP-003
    The entry for IMP-003 was declared at 90,000.00 against an invoice of 72,000.00, so it was declared too high. No duty can be claimed back, because the goods carry no duty, but 18,000.00 of value was overstated and that is cash the business has tied up at the border that it does not owe. Ask for a reassessment so the entry comes down to what the invoice says.
  IMP-002
    The entry for IMP-002 was declared at 40,000.00 against an invoice of 120,000.00, which is 80,000.00 short. The duty that should have been paid is 14,400.00 and 4,800.00 was paid, so 9,600.00 of duty was not. Amend the entry before it is accepted: once it is accepted the duty and the penalty of 960.00 both have to be sought as an amendment.
  IMP-008
    The entry for IMP-008 declares a quantity that does not match the invoice, by 100 units. The declared total may come to the same figure, but the entry does not describe the goods that were invoiced, and that is what a misdeclaration is. The goods the entry left out are worth 6,300.00 with the duty on them. Ask customs to amend the quantity on the entry to match the invoice.
  IMP-007
    The entry for IMP-007 was declared at 90,000.00 against an invoice of 94,500.00, which is 4,500.00 short. The duty came out the same, because duty falls on the value of the goods and the gap is elsewhere in the entry, so there is no duty unpaid on this one. The declared value is still wrong on its face, and a wrong declared value is what gets an entry queried, so amend the entry before it is accepted.
  IMP-004
    The entry for IMP-004 was declared under a different tariff code to the one on the invoice, so the duty was assessed on the wrong rate: 0.00 was assessed where 1,500.00 should have been. The value itself was right. Ask customs to amend the entry so the code matches the goods.
  IMP-006
    The entry for IMP-006 was due on 2026-03-20 and has not been lodged, 11 days after it was due. The declaration itself is right, but the goods are being held without a declaration, which is what the storage charges and the interest on the duty accrue against. Lodge it now: 495.00 of cost has run up so far.
  IMP-010
    The entry for IMP-010 was due on 2026-03-25 and was lodged on 2026-03-29, 4 days late. The declaration itself is right, so there is nothing to amend, but the delay is what the storage charges and the interest on the duty accrue against: 360.00 has run up. Check what the late lodgement cost and claim it back if it was not charged correctly.

WHAT CAN BE CLAIMED BACK
  nothing: no entry was over-declared on a line that carries duty

WHAT THE RESOLUTIONS MEAN
  corrected              the entry was declared correctly
  amend_the_entry        the entry can still be amended
  request_amendment      the entry is accepted and needs an amendment
  reassess               the entry was declared too high
  lodge_the_entry        the entry is late and has not been lodged
  late_lodgement         the entry was lodged late

WHAT THE SEVERITIES MEAN
  critical     a lot of duty was not paid
  high         a meaningful amount of duty was not paid
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing here is wrong
```

The demo book carries ten entries, one of every case: IMP-001 declared
correctly, IMP-002 declared at a third of its value, IMP-003 declared too
high on a duty-free line, IMP-004 declared under the wrong tariff code,
IMP-005 already accepted, IMP-006 never lodged, IMP-007 lodged late and
declared short of its freight, IMP-008 with a quantity that does not match
the invoice, IMP-009 declared correctly, and IMP-010 lodged late.

Underneath, every entry has a block with the working, worst first:

```
THE ENTRIES

  IMP-003
    lodged          2026-03-10
    invoice basis   cif
    declared basis  cif
    invoice value   72,000.00
    declared value  90,000.00
    value gap       -18,000.00
    gap as a share  -0.2500
    quantity gap    0 units
    duty assessed   0.00
    duty at codes   0.00
    duty paid       0.00
    duty short      0.00
    penalty         0.00
    recoverable     0.00
    over declared   18,000.00
    to put it right 250.00
    tariff match    yes
    overdue         no
    verdict         reassess the entry

  IMP-002
    lodged          2026-03-10
    invoice basis   cif
    declared basis  cif
    invoice value   120,000.00
    declared value  40,000.00
    value gap       80,000.00
    gap as a share  0.6667
    quantity gap    0 units
    duty assessed   14,400.00
    duty at codes   4,800.00
    duty paid       4,800.00
    duty short      9,600.00
    penalty         960.00
    recoverable     0.00
    over declared   0.00
    to put it right 250.00
    tariff match    yes
    overdue         no
    verdict         amend the entry

  IMP-008
    lodged          2026-03-10
    invoice basis   cif
    declared basis  cif
    invoice value   60,000.00
    declared value  60,000.00
    value gap       0.00
    gap as a share  0.0000
    quantity gap    100 units
    duty assessed   3,000.00
    duty at codes   3,000.00
    duty paid       3,000.00
    duty short      0.00
    penalty         0.00
    recoverable     0.00
    over declared   0.00
    to put it right 250.00
    tariff match    yes
    overdue         no
    verdict         request an amendment
```

## What the resolutions mean

| Resolution | What it means |
|---|---|
| `corrected` | The entry was declared correctly |
| `amend_the_entry` | The entry has not been accepted, so it can still be amended |
| `request_amendment` | The entry is accepted, so an amendment has to be asked for |
| `reassess` | The entry was declared too high and has to come down |
| `lodge_the_entry` | The entry is late and has not been lodged |
| `late_lodgement` | The entry was lodged late |

## What the severities mean

| Severity | What it means |
|---|---|
| `critical` | A lot of duty was not paid |
| `high` | A meaningful amount of duty was not paid |
| `medium` | Worth working towards |
| `low` | Worth knowing, not worth the work |
| `none` | Nothing here is wrong |

## Running it

```bash
python3 -m pytest              # the tests
python3 scripts/run_demo.py    # the report
python3 check_euv_regressions.py  # prove the tests guard the defects
python3 check_euv_readme.py    # prove this README quotes the demo
```

## The policy

Everything the tool judges is set by a `Policy`, so the same book can be
assessed against different rules:

```python
Policy(
    as_at=date(2026, 3, 31),
    value_tolerance=0.02,        # a gap within 2% is not a gap
    quantity_tolerance=0.01,     # a quantity within 1% is not a gap
    critical_value=20_000.0,     # the bands, cut on the money at risk
    high_value=5_000.0,
    medium_value=1_000.0,
    penalty_rate=0.10,           # the penalty on duty not paid
    amendment_cost=250.0,        # what an amendment costs
    daily_cost=45.0,             # what a day of delay costs
    exchange_rate=1.0,           # to put foreign invoices on one basis
)
```

## How it is put together

```
src/euv/
├── model.py     # the inputs and the policy
├── engine.py    # the judgement
└── report.py    # what the reader sees
```

`model.py` holds what you feed in: the charges on an invoice, the lines as
they were declared, and the policy. `engine.py` works out what is wrong with
each entry. `report.py` turns that into the page.

Every defect found while building this is listed in
`check_euv_regressions.py` as a **revert**: a change that puts the defect
back. The checker applies each one to a copy of the source and requires that
a single named test actually **fails** on it. A revert that leaves the suite
passing is not a guarded defect, it is a test that does not notice.
