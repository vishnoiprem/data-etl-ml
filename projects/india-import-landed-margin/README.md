# india-import-landed-margin

**What a first import order into India really costs, and what it earns back.**

The money in an import order is not the unit price. It is the unit price
plus the freight plus the duty. The freight is charged on the space the
goods take up rather than on what they weigh. The duty is charged on the
CIF rather than on the landed cost. The IGST is credited back rather
than paid. Get any of those three wrong and the product you thought was
the best one available is not.

This tool takes a supplier offer, a freight lane, a duty line and a
selling price, and gives back what one unit costs, what one unit earns,
whether to order, and — if there is a cheaper way to bring the same goods
in — which way that is.

It comes with two products that were actually researched, with a source
on every number.

---

## What it does

| Step | What happens |
|---|---|
| Chargeable weight | `max(actual, L×W×H×units ÷ 6000)` — the shipment is billed on the greater of what it weighs and what it takes up |
| Freight | air: `$ per kg`, floored at the carrier's minimum chargeable weight. sea LCL: `$ per CBM` **plus** the fixed charges a sea shipment always carries (DO, CHA, documentation) |
| CIF | goods + freight. **This is the duty base.** |
| Duty | BCD on the CIF, SWS as a share of the BCD (not of the CIF), AIDC on the CIF |
| Landed cost | unit price + freight per unit + duty per unit. **The IGST is not in it** — it is creditable, so it is cash flow and not cost |
| Revenue | selling price less the marketplace's fee, which is a share of the selling price |
| Verdict | `order it` / `do not order it`, with the reasons listed, against a margin bar and a cash ceiling |

Every one of those is a place where the obvious implementation is wrong.
Each one has a test that fails when the mistake comes back.

## What the tool decides

The tool answers four questions, in this order:

1. **Does it work at this order size?** Margin over the selling price, after the platform fee.
2. **What is the smallest order that works?** The break-even quantity, searched for and then narrowed to the smallest one that actually clears the bar.
3. **Is there a cheaper way to bring it in?** Air against sea LCL, computed on the same plan.
4. **What should you do?** The verdict, with every blocker that fired, in plain words.

And it answers the question that is really being asked:

> *Is this product worth importing from Vietnam or China into India?*

## The output

```
==========================================================================
WHAT A FIRST IMPORT ORDER INTO INDIA REALLY COSTS
==========================================================================

  rates quoted as at 2026-12-06

  lymphatic contour face brush
    from              CN, CN-IN by air
    order             100 units (the supplier's minimum is 20)
    unit price        $0.50
    price ladder      moq 20+ @ $1.20  standard 50+ @ $0.55  bulk 100+ @ $0.50

  WHAT IT COSTS TO BRING IT IN
    chargeable weight 5.30 kg (the shipment is billed on this, not on what it weighs)
    freight           $279.00 for the shipment, $2.79 a unit
    customs duty      $0.72 a unit on HS 9603 90 00
    landed cost       $4.01 a unit (the permanent cost)
    igst              $0.72 a unit (creditable, so it is cash flow and not cost)
    cash for the order $401.38 after the igst is claimed back

  WHAT IT EARNS BACK
    selling price     $2.04 (amazon_in)
    platform fee      $0.45 a unit
    you keep          $1.59 a unit
    profit            $-2.42 a unit (-118.8%)

  THE UNCERTAINTY IN THE DUTY
    the rate is contested: 0% or 20% basic customs duty
    on this order that is $0.00 to $72.38 of duty, a spread of $72.38

  THE VERDICT
    DO NOT ORDER IT
    margin -118.8% is under the 25% bar

  THE OTHER WAY IN
    CN-IN      by sea_lcl  landed $5.26 a unit, profit $-3.67 a unit, margin -179.9%

  NOTE  the brush outweighs its own box: 53 g of goods in a 9.5 x 9.2 x 2.7 cm gift box, so the shipment is billed on the 5.30 kg of goods and not on the 3.93 kg of boxes

  THE TWO THINGS THAT ARE EASY TO GET WRONG
    actual weight      5.300 kg
    volumetric weight  3.933 kg
    charged on         5.300 kg (the greater of the two)
    the goods outweigh the boxes, so the shipment is billed on what is inside them
    igst                 counted as a cost? no -- it is creditable against output gst, so it is kept out of the landed cost

  bamboo pet slicker brush
    from              CN, CN-IN by air
    order             100 units (the supplier's minimum is 10)
    unit price        $2.14
    price ladder      moq 10+ @ $2.33  standard 100+ @ $2.14  bulk 5000+ @ $1.90

  WHAT IT COSTS TO BRING IT IN
    chargeable weight 10.00 kg (the shipment is billed on this, not on what it weighs)
    freight           $279.00 for the shipment, $2.79 a unit
    customs duty      $1.08 a unit on HS 9603 90 00
    landed cost       $6.01 a unit (the permanent cost)
    igst              $1.08 a unit (creditable, so it is cash flow and not cost)
    cash for the order $601.46 after the igst is claimed back

  WHAT IT EARNS BACK
    selling price     $1.67 (amazon_in)
    platform fee      $0.25 a unit
    you keep          $1.42 a unit
    profit            $-4.60 a unit (-275.2%)

  THE UNCERTAINTY IN THE DUTY
    the rate is contested: 0% or 20% basic customs duty
    on this order that is $0.00 to $108.46 of duty, a spread of $108.46

  THE VERDICT
    DO NOT ORDER IT
    margin -275.2% is under the 25% bar

  THE OTHER WAY IN
    CN-IN      by sea_lcl  landed $7.27 a unit, profit $-5.85 a unit, margin -350.5%

  NOTE  Amazon Basics and Depets already sell this in India, so the price is set by Amazon's own house brand

  THE TWO THINGS THAT ARE EASY TO GET WRONG
    actual weight      10.000 kg
    volumetric weight  6.593 kg
    charged on         10.000 kg (the greater of the two)
    the goods outweigh the boxes, so the shipment is billed on what is inside them
    igst                 counted as a cost? no -- it is creditable against output gst, so it is kept out of the landed cost

==========================================================================
HOW MUCH TO ORDER, AND WHETHER IT WORKS AT ALL
==========================================================================

  lymphatic contour face brush
  HOW MUCH TO ORDER
    units    landed  profit/u   margin       cash  works
      100 $    4.01 $   -2.42  -118.8% $   401.38  no
      200 $    2.31 $   -0.72   -35.3% $   462.38  no
      500 $    1.29 $    0.30    14.7% $   645.38  no
     1000 $    1.01 $    0.58    28.4% $ 1,010.89  yes
     2000 $    1.01 $    0.58    28.4% $ 2,021.78  yes
     5000 $    1.01 $    0.58    28.4% $ 5,054.46  yes

    the smallest order that works is 723 units
    and it needs to sell for $2.04 to clear 25%, which is INR 169

  bamboo pet slicker brush
  HOW MUCH TO ORDER
    units    landed  profit/u   margin       cash  works
      100 $    6.01 $   -4.60  -275.2% $   601.46  no
      200 $    4.31 $   -2.89  -173.2% $   862.54  no
      500 $    3.37 $   -1.95  -116.6% $ 1,683.60  no
     1000 $    3.37 $   -1.95  -116.6% $ 3,367.20  no
     2000 $    3.37 $   -1.95  -116.6% $ 6,734.40  no
     5000 $    3.07 $   -1.65   -99.1% $15,372.00  no

    no order size works: even at 5,000 units the margin does not reach 25%
    and no selling price makes it work -- the goods cost more landed than this product sells for in India

WHAT THE OPTIONS LOOK LIKE
  product                              landed   profit   margin      cash  verdict
  lymphatic contour face brush       $   1.08 $   0.51    25.0% $  781.41  order it
  bamboo pet slicker brush           $   6.01 $  -4.60  -275.2% $  601.46  do not order it

WHAT TO DO
  lymphatic contour face brush: order 723 units or more ($781 of cash), which makes 0.51 a unit at 25.0%
  bamboo pet slicker brush: do not order it -- it does not work at any order size

==========================================================================
```

## What the numbers mean

### The two products

| | Lymphatic contour face brush | Bamboo pet slicker brush |
|---|---|---|
| Source | China, air | China, air |
| Sells in India for | $2.04 (₹169–249 on Amazon.in) | $1.67 (₹139–145 on Amazon.in) |
| Landed at 100 units | $4.01 | $6.01 |
| Break-even | **723 units** | **never** |
| Verdict | order 723 units or more | do not order it |

**The face brush is the answer.** At 100 units it loses money badly —
−118.8% margin. The freight per unit is the same at 100 units as it is
at 5,000 (both weight and volume scale with the units, so freight per
unit is flat), so what changes with volume is the **supplier's price**:
$1.20 at 20 units, $0.55 at 50, $0.50 at 100. At 723 units the landed
cost is $1.08 and the margin is exactly 25.0%.

**The pet slicker never works.** Not at 100 units, not at 5,000 — still
−99.1%. The landed cost exceeds what the product sells for in India,
because Amazon Basics and Depets already import it and Amazon's own
house brands set the price. A no-go, and the tool says so plainly
rather than finding some order size that makes it look plausible.

### The things that are easy to get wrong

- **Chargeable weight** is `max(actual, volumetric)`, and the volumetric
  divisor is 6000. For a light thing in a big box, the box is the cost.
  For these two brushes the opposite is true — the goods outweigh their
  own boxes — and the tool says so rather than assuming.
- **Duty is charged on the CIF**, not on the landed cost. Adding freight
  a second time here overstates the duty.
- **SWS is a share of the BCD**, not of the CIF. It is 10% of the basic
  duty, which is a much smaller number than 10% of the CIF.
- **The IGST is creditable** for a registered importer, so it is kept out
  of the landed cost and reported separately as cash flow. An importer
  who cannot claim it back gets a different landed cost, and the tool
  prices both cases.
- **A sea shipment carries fixed charges** a small order cannot avoid.
  Leaving them out makes small sea orders look better than they are.
- **The supplier's MOQ is the floor.** An order below the MOQ cannot be
  priced at all, and the tool says so rather than quoting a price it
  cannot get. The price ladder is where the MOQ shows up: `moq 20+` means
  20 units is the smallest order at $1.20.

### The duty rate is contested

HS 9603 90 00 (the brush heading) is carried as **contested**: 0% or 20%
basic customs duty. The tool does not pick one and hide the other. It
prices the order at both ends of the range, and:

- if the order clears the margin bar at **both** ends, the uncertainty
  is not costing the order anything, and the tool says `order it` — it
  will not refuse a decision it can actually make;
- if the order clears at one end and misses at the other, **which rate
  turns out to be right decides the order**, and the tool says exactly
  that;
- if the margin has failed outright, the contested rate is not the
  reason, and the tool does not blame it for the failure.

The face brush at 723 units clears 25.02% even at the worse 20% rate, so
it survives the uncertainty.

### Why this charges duty on the CIF and the sibling project does not

The repo also has `landed-cost-duty-calculator`, which computes a landed
cost too. It charges duty on the **value of the goods**, excluding
freight and insurance from the dutiable base. That is not a mistake in
either project — the two tools answer different questions under
different customs regimes:

| | `landed-cost-duty-calculator` | this tool |
|---|---|---|
| Duty base | goods value | **CIF** (goods + freight) |
| Why | freight and insurance are not part of the dutiable value there | under Indian customs the assessable value for BCD and AIDC is CIF |
| Question it answers | "is the broker's quoted landed cost higher than the parts are worth?" | "what does this order cost me in India, and should I place it?" |
| IGST | not modelled | creditable, so kept out of the landed cost and reported as cash flow |

If you are auditing an inbound shipment against a broker's quote, use the
other tool. If you are deciding whether to place a first import order
into India, this is the one.

### Everything carries a source

Every price, weight, freight rate and duty rate in the demo has a
`source` field with the URL it came from and the date it was quoted.
A number with no source is a guess, and a test fails if one appears.
The demo is also pinned to a single date (`2026-12-06`) — it does not
read the clock, so the rates do not quietly change under the reader.

## What this does not do

Stated plainly, because the tool is more useful when you know its edges:

- **It does not place orders.** Nothing here talks to a supplier. The
  prices are the ones found in the research, and a live quote may differ.
- **It does not do customs, freight forwarding or logistics.** It prices
  the shipment; it does not ship it.
- **It does not confirm the duty rate.** The rate is contested and is
  carried as contested. Getting a ruling from the CBIC or a customs
  broker is a separate piece of work that this tool cannot do.
- **It does not model everything.** Shipping insurance, port congestion,
  demurrage, a minimum order value from the supplier, payment terms,
  and returns are not in the numbers.
- **It does not cover Vietnam.** India's trade with Vietnam is
  overwhelmingly components and industrial inputs, not finished consumer
  goods. Vietnam sourcing for a finished consumer product found no
  credible quotes in this research; China is the realistic source for
  this product.
- **It does not read the clock.** The rates are good for the date they
  were quoted on. Re-check them before you act.

## Running it

```bash
python3 scripts/run_demo.py      # the demo
python3 -m pytest                # the tests
python3 check_regressions.py     # every defect is guarded by a test
python3 check_readme.py          # the README quotes the demo
make check                       # all of the above
```

The regression checker copies the project, puts each defect back one at
a time, and requires that the named test **fails**. A collection error
does not count: a suite that breaks is not a suite that noticed. Every
one of the 22 defects found while building this is guarded by a test.

## The layout

```
src/indialanded/
    model.py     the inputs: supplier offers, lanes, duty lines, selling prices
    engine.py    the arithmetic: chargeable weight, freight, duty, landed cost, verdicts
    report.py    rendering only -- it computes nothing
scripts/
    run_demo.py  the two researched products, with a source on every number
tests/
    test_engine.py  47 tests, one class per thing that is easy to get wrong
    test_demo.py    the demo, tested
```
