# rules-of-origin-exposure

Whether a preferential origin claim will hold, and what it is worth.

A business that imports under a trade agreement gets a lower duty rate
because of where the goods came from. The claim is worth the difference
between the two rates, and it is lost entirely if the claim fails.

This tool works out, for each shipment:

- whether the **rule** that applies to this product is met on the facts;
- whether the **evidence** supporting the claim is on file, which is a
  different thing from the facts being right; and
- how much **duty is at stake** if the claim does not hold.

## The three duties are three different numbers

The arithmetic has to survive being checked against a customs bill.
These are never merged:

| figure | what it is |
|---|---|
| the duty at the preferential rate | what the business paid |
| the duty at the standard rate | what it would have paid without the preference |
| the duty already paid | what was actually paid, which can be something else entirely |

The **difference between the two rates** is what the preference was
worth, and the **money at stake** is what is genuinely in question: the
preference was claimed, and something about the shipment puts it in
doubt.

A claim that holds has nothing at stake. A shipment where nothing was
claimed — declared at the standard rate — has nothing at stake, and
nothing to be short of. Neither is a shipment with no rule under the
agreement, because there was never a preference to claim.

## The rules it applies, in the order they are applied

1. **The claim needs a rule.** A product with no rule under the
   agreement has no preference to claim.
2. **The rule has to have been in force when the claim was made**, and
   the agreement has to have been in force too.
3. **The rule has to be met on the facts.** A fact the business has not
   supplied is not a fact that is satisfied — an unknown is not a yes.
4. **The evidence has to be on file**, which is a separate thing from
   the facts being right.
5. **The goods have to have come straight through**, which is a
   condition of the preference rather than of the rule.

## The rules of origin it knows

| kind | what it requires |
|---|---|
| `wholly_obtained` | the goods have to be the product of the country |
| `value_tolerance` | enough of the value has to come from the country |
| `tariff_change` | the goods have to move to the heading the rule names |
| `direct_transport` | the goods have to come straight through |

### The tariff-change rule, precisely

The rule names the heading the goods must **end up in**, which is the
shipment's own tariff code. The heading the goods started from is the
shipment's origin heading. The rule is met when the goods are in the
required heading *and* came from a different one. If the origin heading
has not been supplied, the rule is not met — an unknown is not a yes.

### Two yardsticks on the value tolerance

The agreement sets a threshold and the business may set its own
tolerance. **The stricter of the two is what is applied.** A business
may hold itself to a higher standard than the agreement; it may not
claim a preference the agreement does not give. The reason on the page
quotes the threshold that was actually applied, so the reader is never
left looking for the wrong number.

### The de minimis

Below the de minimis no duty is collected at all, so there is no duty to
be short of and no preference to lose. This is a rule about whether the
exposure exists, not about how serious it is.

## Running it

```bash
python3 scripts/run_demo.py
```

## The report

```
THE SHIPMENTS
  8 shipments

  8 shipments, 3 of them worth acting on
  105,920.00 of preference is at stake across the book
  the worst of them is critical

WHAT NEEDS ATTENTION
  RO-1005 - the goods were shipped from Malaysia and the claim is for Vietnam, so the goods did not come straight through and the 40,000.00 preference is at stake
  RO-1003 - the goods have to be the product of Vietnam outright, and only 22.0% of the value was added there, so the Vietnam origin claim is not met and the 24,000.00 preference is at stake
  RO-1002 - the Vietnam origin claim is supported by the facts and the rule is met, but the evidence is not on file, so the 40,000.00 preference cannot be defended yet

WHAT TO DO
  RO-1005 - set aside 40,000.00 for the duty at the standard rate, and check whether this shipment can be declared under another arrangement
  RO-1003 - set aside 24,000.00 for the duty at the standard rate, because this shipment does not qualify for the preference
  RO-1002 - put the evidence for this origin claim on file -- the supplier's declaration, the origin statement and the supporting records -- because the authority has to be able to see the claim is right

WHAT THE STATUSES MEAN
  qualified            the rule is met and the evidence is on file, so the preference holds
  evidence_missing     the rule is met but the evidence is not on file
  not_met              the rule is not met, so the preference cannot be claimed
  at_risk              something about the shipment puts the preference at risk
  unknown              not enough is known to say

WHAT THE SEVERITIES MEAN
  critical             the business is about to be presented with a bill it has not budgeted for
  high                 the exposure has to be set aside
  medium               worth watching
  low                  worth knowing, not worth acting on
  none                 nothing here is wrong

WHAT THE RULES MEAN
  wholly_obtained      the goods have to be the product of the country
  value_tolerance      enough of the value has to come from the country
  tariff_change        the goods have to move to the heading the rule names
  direct_transport     the goods have to come straight through
```

## A shipment in full

```
THE SHIPMENT  RO-1005
  RO-1005  aluminium sheet coils
    the goods were shipped from Malaysia and the claim is for Vietnam, so the goods did not come straight through and the 40,000.00 preference is at stake
    status                     at_risk
    severity                   critical
    rule applied               EVFTA-R5
    what the rule needs        direct_transport
    origin claimed             Vietnam
    shipped from               Malaysia
    duty at 0.0% preferential              0.00
    duty at 8.0% standard             40,000.00
    duty already paid                      0.00
    the preference is worth           40,000.00
    at stake if the claim fails        40,000.00
    value added in Vietnam                85.0%
    evidence on file                        yes
    coils staged in Malaysia before they came over
    WHAT TO DO  set aside 40,000.00 for the duty at the standard rate, and check whether this shipment can be declared under another arrangement

THE SHIPMENT  RO-1003
  RO-1003  woven polyester filtration cloth
    the goods have to be the product of Vietnam outright, and only 22.0% of the value was added there, so the Vietnam origin claim is not met and the 24,000.00 preference is at stake
    status                     not_met
    severity                   high
    rule applied               EVFTA-R3
    what the rule needs        wholly_obtained
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard             24,000.00
    duty already paid                      0.00
    the preference is worth           24,000.00
    at stake if the claim fails        24,000.00
    value added in Vietnam                22.0%
    evidence on file                        yes
    the cloth is woven and finished in Bangladesh
    WHAT TO DO  set aside 24,000.00 for the duty at the standard rate, because this shipment does not qualify for the preference

THE SHIPMENT  RO-1002
  RO-1002  branded pharmaceutical formulations
    the Vietnam origin claim is supported by the facts and the rule is met, but the evidence is not on file, so the 40,000.00 preference cannot be defended yet
    status                     evidence_missing
    severity                   medium
    rule applied               EVFTA-R4
    what the rule needs        value_tolerance
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard             40,000.00
    duty already paid                      0.00
    the preference is worth           40,000.00
    at stake if the claim fails        40,000.00
    value added in Vietnam                71.0%
    evidence on file                         no
    the licence fee and the packing go on top of the price
    WHAT TO DO  put the evidence for this origin claim on file -- the supplier's declaration, the origin statement and the supporting records -- because the authority has to be able to see the claim is right

THE SHIPMENT  RO-1004
  RO-1004  stainless steel butt weld fittings
    the goods stayed in 7307.29 and the rule needs them to move to 7307.29, so the Vietnam origin claim is not met and the 1,920.00 preference is at stake
    status                     not_met
    severity                   low
    rule applied               EVFTA-R2
    what the rule needs        tariff_change
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard              1,920.00
    duty already paid                      0.00
    the preference is worth            1,920.00
    at stake if the claim fails         1,920.00
    value added in Vietnam                90.0%
    evidence on file                        yes
    the fittings we build frames with
    WHAT TO DO  set aside 1,920.00 for the duty at the standard rate, because this shipment does not qualify for the preference

THE SHIPMENT  RO-1001
  RO-1001  frozen concentrated orange juice
    the Vietnam origin claim is supported by the evidence on file and the rule is met, so the 288,000.00 preference holds
    status                     qualified
    severity                   none
    rule applied               EVFTA-R1
    what the rule needs        value_tolerance
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard            288,000.00
    duty already paid                      0.00
    the preference is worth          288,000.00
    at stake if the claim fails             0.00
    value added in Vietnam                62.0%
    evidence on file                        yes
    our orange juice programme
    WHAT TO DO  nothing to do

THE SHIPMENT  RO-1006
  RO-1006  precision moulded plastic housings
    there is no rule for 3926.90 under the agreement, so there is no preference to claim
    status                     unknown
    severity                   none
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard             20,000.00
    duty already paid                      0.00
    the preference is worth                0.00
    at stake if the claim fails             0.00
    value added in Vietnam                80.0%
    evidence on file                        yes
    supplied free to the works that assemble them
    WHAT TO DO  nothing to do

THE SHIPMENT  RO-1007
  RO-1007  hand tools for the service centre
    no preferential origin claim was made on this shipment, so there is nothing at stake
    status                     unknown
    severity                   none
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard              7,200.00
    duty already paid                  7,200.00
    the preference is worth                0.00
    at stake if the claim fails             0.00
    value added in Vietnam                70.0%
    evidence on file                        yes
    declared at the standard rate; the preference was not claimed
    WHAT TO DO  nothing to do

THE SHIPMENT  RO-1008
  RO-1008  a sample case of fittings
    the 600.00 of goods is below the 1,000.00 de minimis, so no duty is collected on it and there is nothing at stake
    status                     unknown
    severity                   none
    rule applied               EVFTA-R2
    what the rule needs        tariff_change
    origin claimed             Vietnam
    shipped from               Vietnam
    duty at 0.0% preferential              0.00
    duty at 8.0% standard                 48.00
    duty already paid                      0.00
    the preference is worth               48.00
    at stake if the claim fails             0.00
    value added in Vietnam                10.0%
    evidence on file                         no
    a sample case, sent free
    WHAT TO DO  nothing to do
```

## The statuses

| status | what it means |
|---|---|
| `qualified` | the rule is met and the evidence is on file, so the preference holds |
| `evidence_missing` | the rule is met but the evidence is not on file |
| `not_met` | the rule is not met, so the preference cannot be claimed |
| `at_risk` | something about the shipment puts the preference at risk |
| `unknown` | not enough is known to say |

## The severities

| severity | what it means |
|---|---|
| `critical` | the business is about to be presented with a bill it has not budgeted for |
| `high` | the exposure has to be set aside |
| `medium` | worth watching |
| `low` | worth knowing, not worth acting on |
| `none` | nothing here is wrong |

## Using it

```python
from roo import Agreement, Policy, Rule, RuleKind, Shipment, assess

agreement = Agreement(
    agreement_id="EVFTA",
    standard_rate=0.08,
    preferential_rate=0.00,
    rules=(
        Rule(
            rule_id="EVFTA-R1",
            kind=RuleKind.VALUE_TOLERANCE,
            domestic_value_share=0.40,
            required_tariff_code="2009.12",
        ),
    ),
)

book = assess(
    (
        Shipment(
            shipment_id="RO-1",
            tariff_code="2009.12",
            claimed_origin="Vietnam",
            shipped_from="Vietnam",
            value=3_600_000.0,
            domestic_value_share=0.62,
            evidence_on_file=True,
            agreement=agreement,
        ),
    ),
    Policy(domestic_value_tolerance=0.40, value_threshold=5_000.0),
)

for exposure in book.problems:
    print(exposure.shipment.shipment_id, exposure.reason_text)
```

## The checks

```bash
python3 -m pytest                # the tests
python3 check_roo_regressions.py # break the code on purpose and check the tests notice
python3 check_roo_readme.py      # check this README quotes the demo's own output
```

The regression checker reverts each of the twenty defects this tool was
built to avoid, one at a time, and insists the suite fails each time. A
test that cannot fail on the broken code is not guarding anything, so
the build is not finished until every one of them does.

## What it deliberately does not do

- It does not **decide** whether a claim qualifies. It applies the
  rules it is given and reports what it finds.
- It does not **value** the goods. That is a different tool
  (`customs-valuation-exposure`).
- It does not **classify** the goods into a tariff heading. That is
  `tariff-classification-checker`.
- It does not **guess** an origin. An origin the business has not
  supplied is not an origin that qualifies.
