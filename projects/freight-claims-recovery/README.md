# Freight Claims Recovery

What each freight claim is worth, which route gets the money -- the carrier
or the insurer -- how much is lost for good, and what has to be done about it
before the deadline runs out.

A shipper who suffers a loss in transit has two routes to the money: the
carrier under the convention the goods were carried under, and the cargo
insurer. A tool that adds the two together promises more money than the loss
was worth. A tool that picks one and ignores the other leaves money on the
table. This tool does both, and keeps them tied together.

## What it does

**Two routes, and the rule that ties them together.** Insurance is indemnity.
The carrier's money and the insurer's money together can never exceed the
loss. Adding them without that rule overstates what the claim is worth by the
carrier's whole share, which on a large claim is most of it.

**The cap is the carrier's limit, not a limit on the loss.** The sea
conventions cap the carrier at the *higher* of a limit per package and a limit
per kilogram. Light cargo is capped by the packages, heavy cargo by the
weight. Using the package limit for everything under-recovers by an order of
magnitude on heavy cargo.

**The time bar is the hard edge.** Damage claims have days to be notified --
three for apparent damage and seven for concealed damage under the sea
conventions, seven and fourteen under the CMR. Everything else -- short
delivery, delay, loss, contamination, temperature -- has a year. After the
bar the carrier can refuse the claim outright, and the carrier's share is
lost for good.

**English law has no convention bar.** The limitation period applies instead,
which is a different thing. This tool does not invent a deadline that does
not exist: it says there is no bar and points the reader at the limitation
period.

**The ship's own fault comes off the carrier's liability.** Two thirds under
the sea conventions and the CMR. Half where a maritime peril is involved
under the CMR. The carrier's own fault does not reduce the carrier's
liability at all -- the burden of showing it was not at fault is on the
carrier.

**The deductible is money kept, not money lost.** A shipper who carries a
deductible chose to keep it. Saying it was lost would be telling the
business it had lost money it still has.

## The rules it applies

| rule | what it decides |
|---|---|
| **indemnity** | the carrier's share and the insurer's share together never exceed the loss |
| **the package and weight caps** | the carrier's limit is the higher of the two, not the lower |
| **the time bar** | days to notify, by loss type and by convention |
| **fault** | two thirds off for the ship's fault, half off for a maritime peril under the CMR |
| **the deductible** | money the shipper keeps, not money lost |
| **the evidence** | a claim with no evidence cannot be pressed at all |

## What the tool decides

Four figures, kept apart on purpose.

| figure | what it means |
|---|---|
| **money recoverable** | what the two routes pay between them |
| **money unrecovered** | what no route reaches: no insurance, no claim made, no cap and no cover |
| **kept under the deductibles** | money the shipper chose to carry. Not lost. |
| **lost on late claims** | what the carriers would have paid if the claims had been made in time |

The two routes are reported apart as well as together, because they are
different jobs with different deadlines. The carrier's money runs out in
days. The insurer's money runs out in a year.

Every claim gets a **resolution** -- what to do about it -- and a **severity**
-- how urgent it is. The severity is cut on the money that can still be
recovered, not on the size of the loss. A claim that cannot be pressed any
more is worth nothing, however big it was.

## The output

Running it:

```bash
python3 scripts/run_demo.py
```

The whole book, as the demo prints it:

```
THE BOOK OF FREIGHT CLAIMS
Read as at 2026-03-31

The book lost 934,500.00. 874,833.35 of it can be recovered: 171,756.00 from the carriers and 703,077.35 from the insurers. 24,666.65 cannot be recovered by either route. 35,000.00 is kept under the deductibles, and 24,300.04 was lost because claims were made after the time bar. Bringing the carrier claims worth bringing costs 7,000.00.

WHAT THE BOOK LOOKS LIKE
    claims in the book     17
    money lost             934,500.00
    money recoverable      874,833.35
    owed by carriers       171,756.00
    owed by insurers       703,077.35
    lost on late claims     24,300.04
    kept under deductible  35,000.00
    money unrecovered      24,666.65
    cost of bringing them  7,000.00
    worst severity         critical

WHAT FALLS DUE SOON
    FRT-2026-0436  38,500.00  3 days left

WHAT STILL NEEDS MAKING
    FRT-2026-0449  33,000.00  no convention bar, so the limitation period has to be checked

THE CLAIMS
FRT-2026-0401  a concealed damage claim for 185,000.00, delivered on 2026-03-20
    crates found wet and crushed on arrival
    The loss was the carrier's fault. The goods were worth 185,000.00 and were carried in 40 packages weighing 12,000.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-24, within the time bar.
    Under this convention the carrier's liability is limited to 34,666.84, so the carrier owes 34,666.84.
    The insurer owes 147,833.16 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    182,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0401
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-20
    notified on       2026-03-24
    time bar on       2026-03-27
    days to time bar  -4
    packages          40
    weight kg         12,000.00
    goods value       185,000.00
    carrier cap       34,666.84
    carrier owes      34,666.84
    carrier lost      0.00
    insurer owes      147,833.16
    total recovered   182,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          critical
    resolution        Press the carrier

FRT-2026-0408  an apparent damage claim for 92,000.00, delivered on 2026-03-25
    pallets crushed because they were stacked badly
    The loss was the shipper's own fault. The goods were worth 92,000.00 and were carried in 12 packages weighing 3,600.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-27, within the time bar.
    Under this convention the carrier's liability is limited to 10,400.05. The loss was the shipper's own fault, and that takes off two thirds of the carrier's liability. The carrier owes 3,466.68.
    The insurer owes 86,033.32 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    89,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0408
    loss              apparent damage
    fault             the shipper's own fault
    regime            the Hague-Visby rules
    delivered on      2026-03-25
    notified on       2026-03-27
    time bar on       2026-03-28
    days to time bar  -3
    packages          12
    weight kg         3,600.00
    goods value       92,000.00
    carrier cap       10,400.05
    carrier owes      3,466.68
    carrier lost      0.00
    insurer owes      86,033.32
    total recovered   89,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0412  a concealed damage claim for 64,000.00, delivered on 2026-03-10
    reefer lost power and the cargo spoiled
    The loss was the carrier's fault. The goods were worth 64,000.00 and were carried in 8 packages weighing 2,400.00 kg, under the Hague-Visby rules.
    The time bar has passed. The claim has to be notified to the carrier by 2026-03-17, and that date is behind us, so the carrier can refuse it outright.
    Under this convention the carrier's liability would have been 6,933.37 at most. Because the claim has run out of time, that money is lost.
    The insurer owes 61,500.00 for the whole loss, less the deductible.
    The evidence is strong.
    61,500.00 of the loss can be recovered. Claim on the insurer for the whole loss. The claim against the carrier ran out of time, so the carrier's share is lost and there is nothing to bring.

    reference         FRT-2026-0412
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-10
    notified on       -
    time bar on       2026-03-17
    days to time bar  -14
    packages          8
    weight kg         2,400.00
    goods value       64,000.00
    carrier cap       6,933.37
    carrier owes      0.00
    carrier lost      6,933.37
    insurer owes      61,500.00
    total recovered   61,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Claim on the insurer after the bar

FRT-2026-0415  a short delivery claim for 38,500.00, delivered on 2026-02-20
    two pallets short on delivery
    The loss was the carrier's fault. The goods were worth 38,500.00 and were carried in 6 packages weighing 1,800.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-02, within the time bar.
    Under this convention the carrier's liability is limited to 5,200.03, so the carrier owes 5,200.03.
    The insurer owes 30,799.97 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    36,000.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0415
    loss              short delivery
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-02-20
    notified on       2026-03-02
    time bar on       2027-02-20
    days to time bar  326
    packages          6
    weight kg         1,800.00
    goods value       38,500.00
    carrier cap       5,200.03
    carrier owes      5,200.03
    carrier lost      0.00
    insurer owes      30,799.97
    total recovered   36,000.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0419  an apparent damage claim for 26,000.00, delivered on 2026-03-27
    a single crate arrived with a broken corner
    The loss was nobody's fault. The goods were worth 26,000.00 and were carried in 1 package weighing 20.00 kg, under the Hague-Visby rules.
    The time bar has passed. The claim has to be notified to the carrier by 2026-03-30, and that date is behind us, so the carrier can refuse it outright.
    Under this convention the carrier's liability would have been 866.67 at most. Because the claim has run out of time, that money is lost.
    The insurer owes 23,500.00 for the whole loss, less the deductible.
    The evidence is weak, and it will not hold a claim up on its own. It has to be put in order before the money can be claimed.
    23,500.00 of the loss can be recovered. Get the evidence in order, then claim on the insurer for the whole loss. The claim against the carrier ran out of time, so the carrier's share is lost and there is nothing to bring.

    reference         FRT-2026-0419
    loss              apparent damage
    fault             nobody's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-27
    notified on       -
    time bar on       2026-03-30
    days to time bar  -1
    packages          1
    weight kg         20.00
    goods value       26,000.00
    carrier cap       866.67
    carrier owes      0.00
    carrier lost      866.67
    insurer owes      23,500.00
    total recovered   23,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          weak
    severity          medium
    resolution        Claim on the insurer after the bar

FRT-2026-0423  a delay claim for 120,000.00, delivered on 2026-01-10
    delivery missed the contract date by six weeks
    The loss was the carrier's fault. The goods were worth 120,000.00 and were carried in 20 packages weighing 6,000.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-02-20, within the time bar.
    Under this convention the carrier's liability is limited to 17,333.42, so the carrier owes 17,333.42.
    The insurer owes 100,166.58 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    117,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0423
    loss              delay
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-01-10
    notified on       2026-02-20
    time bar on       2027-01-10
    days to time bar  285
    packages          20
    weight kg         6,000.00
    goods value       120,000.00
    carrier cap       17,333.42
    carrier owes      17,333.42
    carrier lost      0.00
    insurer owes      100,166.58
    total recovered   117,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          critical
    resolution        Press the carrier

FRT-2026-0426  a loss claim for 44,000.00, delivered on 2026-02-15
    the container never arrived and was never found
    The loss was the carrier's fault. The goods were worth 44,000.00 and were carried in 4 packages weighing 1,200.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-25, within the time bar.
    Under this convention the carrier's liability is limited to 3,466.68, so the carrier owes 3,466.68.
    The insurer owes 38,033.32 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    41,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0426
    loss              loss
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-02-15
    notified on       2026-03-25
    time bar on       2027-02-15
    days to time bar  321
    packages          4
    weight kg         1,200.00
    goods value       44,000.00
    carrier cap       3,466.68
    carrier owes      3,466.68
    carrier lost      0.00
    insurer owes      38,033.32
    total recovered   41,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0431  a temperature claim for 18,000.00, delivered on 2026-03-05
    pharmaceutical shipment arrived outside its temperature range
    The loss was the carrier's fault. The goods were worth 18,000.00 and were carried in 3 packages weighing 900.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-12, within the time bar.
    Under this convention the carrier's liability is limited to 2,600.01, so the carrier owes 2,600.01.
    The insurer owes 12,899.99 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is none, and it will not hold a claim up on its own. It has to be put in order before the money can be claimed.
    15,500.00 of the loss can be recovered. Get the evidence in order, then press the carrier. The claim was made in time, so it can still be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0431
    loss              temperature
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-05
    notified on       2026-03-12
    time bar on       2027-03-05
    days to time bar  339
    packages          3
    weight kg         900.00
    goods value       18,000.00
    carrier cap       2,600.01
    carrier owes      2,600.01
    carrier lost      0.00
    insurer owes      12,899.99
    total recovered   15,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          none
    severity          medium
    resolution        Complete the evidence

FRT-2026-0434  a concealed damage claim for 72,000.00, delivered on 2026-03-26
    damage found when the cases were opened
    The loss was the carrier's fault. The goods were worth 72,000.00 and were carried in 10 packages weighing 3,000.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-30, within the time bar.
    Under this convention the carrier's liability is limited to 8,666.71, so the carrier owes 8,666.71.
    The insurer owes 60,833.29 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    69,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0434
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-26
    notified on       2026-03-30
    time bar on       2026-04-02
    days to time bar  2
    packages          10
    weight kg         3,000.00
    goods value       72,000.00
    carrier cap       8,666.71
    carrier owes      8,666.71
    carrier lost      0.00
    insurer owes      60,833.29
    total recovered   69,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0436  a concealed damage claim for 41,000.00, delivered on 2026-03-27
    the claim has not been made yet and the clock is running
    The loss was the carrier's fault. The goods were worth 41,000.00 and were carried in 6 packages weighing 1,800.00 kg, under the Hague-Visby rules.
    The claim has not been notified to the carrier yet. The time bar is 2026-04-03, which is 3 days away.
    Under this convention the carrier's liability is limited to 5,200.03, so the carrier owes 5,200.03.
    The insurer owes 33,299.97 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    38,500.00 of the loss can be recovered. Claim the carrier before the time bar. After it the carrier can refuse the claim outright: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0436
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-27
    notified on       -
    time bar on       2026-04-03
    days to time bar  3
    packages          6
    weight kg         1,800.00
    goods value       41,000.00
    carrier cap       5,200.03
    carrier owes      5,200.03
    carrier lost      0.00
    insurer owes      33,299.97
    total recovered   38,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Claim before the time bar

FRT-2026-0437  a concealed damage claim for 54,000.00, delivered on 2026-03-12
    pallets crushed because they were stacked badly
    The loss was the shipper's own fault. The goods were worth 54,000.00 and were carried in 5 packages weighing 1,500.00 kg, under the CMR.
    The claim was notified on 2026-03-20, within the time bar.
    Under this convention the carrier's liability is limited to 4,666.69. The loss was the shipper's own fault, and that takes off two thirds of the carrier's liability. The carrier owes 1,555.56.
    The insurer owes 49,944.44 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    51,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0437
    loss              concealed damage
    fault             the shipper's own fault
    regime            the CMR
    delivered on      2026-03-12
    notified on       2026-03-20
    time bar on       2026-03-26
    days to time bar  -5
    packages          5
    weight kg         1,500.00
    goods value       54,000.00
    carrier cap       4,666.69
    carrier owes      1,555.56
    carrier lost      0.00
    insurer owes      49,944.44
    total recovered   51,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0441  an apparent damage claim for 31,000.00, delivered on 2026-03-18
    hatch covers torn away in a storm at sea
    The loss was the carrier's fault with a maritime peril. The goods were worth 31,000.00 and were carried in 7 packages weighing 2,100.00 kg, under the CMR.
    The claim was notified on 2026-03-24, within the time bar.
    Under this convention the carrier's liability is limited to 6,533.37. A maritime peril is involved, and under the CMR that takes off half of the carrier's liability. The carrier owes 3,266.68.
    The insurer owes 25,233.32 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    28,500.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0441
    loss              apparent damage
    fault             the carrier's fault with a maritime peril
    regime            the CMR
    delivered on      2026-03-18
    notified on       2026-03-24
    time bar on       2026-03-25
    days to time bar  -6
    packages          7
    weight kg         2,100.00
    goods value       31,000.00
    carrier cap       6,533.37
    carrier owes      3,266.68
    carrier lost      0.00
    insurer owes      25,233.32
    total recovered   28,500.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0445  a short delivery claim for 22,500.00, delivered on 2026-03-22
    one case short on a US import leg
    The loss was the carrier's fault. The goods were worth 22,500.00 and were carried in 2 packages weighing 600.00 kg, under COGSA.
    The claim was notified on 2026-03-28, within the time bar.
    Under this convention the carrier's liability is limited to 1,000.00, so the carrier owes 1,000.00.
    The insurer owes 19,000.00 for the rest of the loss. The two between them cannot exceed the loss, because insurance is indemnity.
    The evidence is strong.
    20,000.00 of the loss can be recovered. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0445
    loss              short delivery
    fault             the carrier's fault
    regime            COGSA
    delivered on      2026-03-22
    notified on       2026-03-28
    time bar on       2027-03-22
    days to time bar  356
    packages          2
    weight kg         600.00
    goods value       22,500.00
    carrier cap       1,000.00
    carrier owes      1,000.00
    carrier lost      0.00
    insurer owes      19,000.00
    total recovered   20,000.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          medium
    resolution        Press the carrier

FRT-2026-0448  a delay claim for 48,000.00, delivered on 2026-03-08
    a chartered vessel ran aground and missed the slot
    The loss was the carrier's fault. The goods were worth 48,000.00 and were carried in 3 packages weighing 900.00 kg, under English law.
    The claim was notified on 2026-03-16. English law sets no convention time bar; the limitation period applies instead.
    English law sets no convention limit on the carrier's liability, so the carrier owes 48,000.00.
    The carrier is making good the whole loss, so there is nothing for the insurer to pay.
    The evidence is strong.
    48,000.00 of the loss can be recovered. Press the carrier for payment. The claim is supported, and English law sets no convention time bar, so the limitation period is what has to be checked: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0448
    loss              delay
    fault             the carrier's fault
    regime            English law
    delivered on      2026-03-08
    notified on       2026-03-16
    time bar on       none
    days to time bar  -
    packages          3
    weight kg         900.00
    goods value       48,000.00
    carrier cap       48,000.00
    carrier owes      48,000.00
    carrier lost      0.00
    insurer owes      0.00
    total recovered   48,000.00
    deductible kept   0.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Press the carrier

FRT-2026-0449  a short delivery claim for 33,000.00, delivered on 2026-03-20
    the claim has not been made yet and English law sets no bar
    The loss was the carrier's fault. The goods were worth 33,000.00 and were carried in 4 packages weighing 1,500.00 kg, under English law.
    The claim has not been notified to the carrier yet. English law sets no convention time bar; the limitation period applies instead, so the deadline has to be checked against it.
    English law sets no convention limit on the carrier's liability, so the carrier owes 33,000.00.
    The carrier is making good the whole loss, so there is nothing for the insurer to pay.
    The evidence is strong.
    33,000.00 of the loss can be recovered. Claim the carrier. The claim has not been made yet, and English law sets no convention time bar, so the limitation period is what has to be checked: it costs 500.00 to bring the carrier claim.

    reference         FRT-2026-0449
    loss              short delivery
    fault             the carrier's fault
    regime            English law
    delivered on      2026-03-20
    notified on       -
    time bar on       none
    days to time bar  -
    packages          4
    weight kg         1,500.00
    goods value       33,000.00
    carrier cap       33,000.00
    carrier owes      33,000.00
    carrier lost      0.00
    insurer owes      0.00
    total recovered   33,000.00
    deductible kept   0.00
    unrecovered       0.00
    evidence          strong
    severity          high
    resolution        Claim the carrier

FRT-2026-0452  a concealed damage claim for 16,500.00, delivered on 2026-03-20
    the carrier agreed to pay the full value of this one
    The loss was the carrier's fault. The goods were worth 16,500.00 and were carried in 4 packages weighing 1,200.00 kg, under the Hague-Visby rules.
    The time bar has passed. The claim has to be notified to the carrier by 2026-03-27, and that date is behind us, so the carrier can refuse it outright.
    Under this convention the carrier's liability would have been 16,500.00 at most. Because the claim has run out of time, that money is lost.
    The insurer owes 14,000.00 for the whole loss, less the deductible.
    The evidence is strong.
    14,000.00 of the loss can be recovered. Claim on the insurer for the whole loss. The claim against the carrier ran out of time, so the carrier's share is lost and there is nothing to bring.

    reference         FRT-2026-0452
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-20
    notified on       2026-03-28
    time bar on       2026-03-27
    days to time bar  -4
    packages          4
    weight kg         1,200.00
    goods value       16,500.00
    carrier cap       16,500.00
    carrier owes      0.00
    carrier lost      16,500.00
    insurer owes      14,000.00
    total recovered   14,000.00
    deductible kept   2,500.00
    unrecovered       0.00
    evidence          strong
    severity          medium
    resolution        Claim on the insurer after the bar

FRT-2026-0455  a concealed damage claim for 29,000.00, delivered on 2026-03-14
    no cargo insurance was bought on this one
    The loss was the carrier's fault. The goods were worth 29,000.00 and were carried in 5 packages weighing 1,500.00 kg, under the Hague-Visby rules.
    The claim was notified on 2026-03-20, within the time bar.
    Under this convention the carrier's liability is limited to 4,333.35, so the carrier owes 4,333.35.
    There is no cargo insurance on this shipment, so the carrier is the only route to the money.
    The evidence is strong.
    24,666.65 cannot be recovered by either route. Press the carrier for payment. The claim is supported and it was made in time, so it is ready to be paid.

    reference         FRT-2026-0455
    loss              concealed damage
    fault             the carrier's fault
    regime            the Hague-Visby rules
    delivered on      2026-03-14
    notified on       2026-03-20
    time bar on       2026-03-21
    days to time bar  -10
    packages          5
    weight kg         1,500.00
    goods value       29,000.00
    carrier cap       4,333.35
    carrier owes      4,333.35
    carrier lost      0.00
    insurer owes      0.00
    total recovered   4,333.35
    deductible kept   0.00
    unrecovered       24,666.65
    evidence          strong
    severity          low
    resolution        Press the carrier

WHAT THE RESOLUTIONS MEAN

  Press the carrier
      The claim is supported and it was made in time, or there is no
      convention bar to miss. The carrier owes money and wants chasing.

  Claim before the time bar
      The claim has not been notified to the carrier yet. There is still
      time, and after the bar the carrier can refuse it outright. There
      is no carrier to press until the claim is made.

  Claim the carrier
      The claim has not been notified to the carrier yet, and there is no
      convention bar to race. English law sets no time bar; the
      limitation period applies instead, and it has to be checked.

  Complete the evidence
      The evidence does not hold the claim up. It can still be paid once
      the gap is filled. On a claim that ran out of time the money is
      claimed from the insurer instead.

  Claim on the insurer
      The carrier's liability is capped too low to cover the loss. The
      insurer covers the rest.

  Claim on the insurer after the bar
      The claim against the carrier ran out of time, so the carrier's
      share is lost and there is nothing left to bring. The insurer
      covers the whole loss.

  Do not claim
      Neither route pays. Spending money on it would be money spent for
      nothing.

  Nothing to do
      The claim is settled, or it does not apply to this business.

WHAT THE SEVERITIES MEAN

The severity is cut on the money that can still be recovered. A claim
whose time bar has passed recovers nothing from the carrier, but it is
still worth its value if it goes to the insurer instead, and it is often
the most urgent thing in the book because the clock is running on it.

  critical
      More than the critical value can be recovered. These have to be
      worked first.

  high
      More than the high value can be recovered.

  medium
      More than the medium value can be recovered.

  low
      Some money can be recovered. It is worth having, and it is not worth
      urgent work.

  none
      Nothing can be recovered. The claim cannot be pressed and the
      insurer does not cover it.
```

## What the resolutions mean

Each resolution says what to do about one claim. The demo prints the full
list at the end of every run; here it is:

```
WHAT THE RESOLUTIONS MEAN

  Press the carrier
      The claim is supported and it was made in time, or there is no
      convention bar to miss. The carrier owes money and wants chasing.

  Claim before the time bar
      The claim has not been notified to the carrier yet. There is still
      time, and after the bar the carrier can refuse it outright. There
      is no carrier to press until the claim is made.

  Claim the carrier
      The claim has not been notified to the carrier yet, and there is no
      convention bar to race. English law sets no time bar; the
      limitation period applies instead, and it has to be checked.

  Complete the evidence
      The evidence does not hold the claim up. It can still be paid once
      the gap is filled. On a claim that ran out of time the money is
      claimed from the insurer instead.

  Claim on the insurer
      The carrier's liability is capped too low to cover the loss. The
      insurer covers the rest.

  Claim on the insurer after the bar
      The claim against the carrier ran out of time, so the carrier's
      share is lost and there is nothing left to bring. The insurer
      covers the whole loss.

  Do not claim
      Neither route pays. Spending money on it would be money spent for
      nothing.

  Nothing to do
      The claim is settled, or it does not apply to this business.
```

## What the severities mean

```
WHAT THE SEVERITIES MEAN

The severity is cut on the money that can still be recovered. A claim
whose time bar has passed recovers nothing from the carrier, but it is
still worth its value if it goes to the insurer instead, and it is often
the most urgent thing in the book because the clock is running on it.

  critical
      More than the critical value can be recovered. These have to be
      worked first.

  high
      More than the high value can be recovered.

  medium
      More than the medium value can be recovered.

  low
      Some money can be recovered. It is worth having, and it is not worth
      urgent work.

  none
      Nothing can be recovered. The claim cannot be pressed and the
      insurer does not cover it.
```

## Two lists the reader needs

**WHAT FALLS DUE SOON** holds the claims whose time bar is close. The figure
on each line is the whole amount at stake, not just the carrier's share of
it -- the insurer's money is at stake on the claim as much as the carrier's,
and showing only the carrier's share makes a claim look far smaller than it
is.

**WHAT STILL NEEDS MAKING** holds the claims that have never been made and
have no bar to race. Under English law there is no convention bar, so these
claims are in no falling due list -- but they still have to be made, and
without their own section they would be invisible to anyone reading the book
by its headings.

## Running the checks

```bash
python3 -m pytest                  # the tests
python3 check_fcr_regressions.py   # prove the tests guard something
python3 check_fcr_readme.py        # prove this README quotes the demo
```

`check_fcr_regressions.py` undoes one decision the code makes and requires
that the suite fails when it is undone. A revert that passes silently proves
nothing, so the cure is always to find out why the fixture did not isolate
the rule -- never to weaken the assertion.

## The layout

```
src/fcr/model.py    the inputs and the policy
src/fcr/engine.py   what the tool works out
src/fcr/report.py   what the reader is shown
scripts/run_demo.py a book of seventeen claims to read
```
