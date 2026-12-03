# Patient No-Show Recovery

A tool that reads a clinic's diary, works out which empty slots are
worth chasing, and says what the clinic should do about each one.

A clinic books appointments into slots. Some fraction of the patients
who book do not turn up. Every one of those is an empty slot: the
clinician is paid, the room stays blocked, and the appointment fee is
not collected.

The clinic cannot easily see which slots it loses money on, because the
slot time itself is not the cost. The cost is the clinician's time and
the overhead the empty slot still carries. Some of the loss can be
clawed back -- a waitlisted patient can be offered the slot, and a
patient who keeps not turning up can be asked for a deposit. Some of it
cannot, and the most useful thing a tool can say is "leave this one
alone".

This tool works out which empty slots are worth chasing, which patients
are worth a deposit, and which ones are not worth the effort.

## What it does

It takes the clinic's slots, the bookings made on them, the patients it
knows about, the people on its waiting list, and its own assumptions,
and for each slot it works out:

- whether the slot was left empty at all, and if so whose fault that is
- what the empty slot costs the clinic, and what fee it misses
- whether somebody on the waiting list can actually take it
- whether a recovery call is worth what it costs
- what the clinic should do about it, and why

It then writes a report a clinic manager can act on, and a block per
slot for whoever has to deal with that slot.

## The checks

**What counts as an empty slot.** Not every booking that did not end
in an attendance left the clinic with an empty slot. A patient who
cancelled with enough notice freed the slot for somebody else. A
cancellation by the clinic is nobody's fault and is never counted
against the patient. A cancellation with too little notice did leave
the slot empty, and it is counted -- but as a late cancellation, not as
a no-show, because the patient did tell them.

**Whether the waiting list can take it.** A slot can only be filled
from the waiting list if somebody on the list is waiting for that kind
of appointment and is willing to take a slot at short notice. A slot
with nobody waiting for its kind of appointment is not recoverable,
however much money it is worth. A slot too close to the day is not
recoverable either, but for a different reason, and the report says
which one applies: nobody wanting this appointment is a fact about the
clinic, and the slot being too close to fill is a fact about the clock.

The patient who no-showed is never the one counted as filling the slot
they no-showed. They were offered it and did not turn up, so booking
them as the person who filled it would tell the clinic it had lost
nothing when it had lost a whole appointment. The rule is about the
slot rather than about the patient: the same patient is still on the
list for a different kind of appointment, and can still fill one.

**What the slot costs.** The clinician's own hourly rate is the anchor,
because a cardiology session and a physiotherapy session do not cost the
clinic the same. The clinic's general rate is the fallback for a slot
whose clinician the clinic has no rate for. The fee missed depends on
the length of the appointment, so an empty ten-minute slot is worth a
twentieth of an empty three-hour one.

**What a call is worth.** A recovery call brings back the appointment
fee, because the patient turning up is what collects the fee. It cannot
bring back the slot cost: the clinician was paid whether the patient
came or not. So a call is worth what the fee is worth and costs what a
call costs, and where the fee is worth less than the call, the tool
says to leave the slot alone. That is a judgement the clinic almost
never makes today, and it is a real selling point.

**Whether a no-show fee is money.** A fee charged is not money in the
bank. The tool works out the part of the fee the clinic can actually
collect and takes it off the money at stake, because that money is
already on its way into the account and calling it a loss would be
counting it twice. No fee is collected on a cancellation at all.

**Who is a chronic no-show.** The rate is worked out over a stated
window, not over all time, because a no-show three years ago says
nothing about this year. It is a rate and not a count: a patient with
three no-shows in five bookings is a problem, and a patient with three
no-shows in two hundred bookings is not. A patient with fewer than the
minimum number of bookings in the window has no rate at all, because a
rate over two bookings is not a rate.

**What a deposit is worth.** A deposit does not stop every no-show, so
what it is worth is what it stops, and the tool says so. A patient who
has already been asked for a deposit is not asked for another one.

## What the tool decides

**Whether a slot was lost at all.** A slot the waiting list took is
not a loss, and it is not reported as one. Counting it as a loss and
then counting the backfill as a recovery would count the same money
twice.

**Whether the loss is worth chasing.** A recovery call brings back the
fee and costs what a call costs. Where the fee is worth more than the
call, the slot is worth chasing. Where it is worth less, the tool says
to leave it alone rather than reporting a net positive that does not
exist.

**Whether to chase or to remind.** A patient who is on the waiting list
and was offered a slot and did not turn up is a different case from one
who simply forgot. The clinic took the slot off the list and left it
empty, so the answer is a deposit before the next slot is offered, not
a phone call about a fee.

**How much an empty slot is worth worrying about.** The band is cut on
the **money at stake**, not on the no-show rate. This is worth being
explicit about, because the rate looks like the more obvious thing to
band on and it is the wrong one. A rate is a fraction of the money by
construction, so banding on it would measure how often the clinic is
unlucky rather than how much it is out of pocket.

## The output

The report from `python3 scripts/run_demo.py`:

```
PATIENT NO-SHOW RECOVERY

  10 empty slots
  8 of them cost the clinic money
  2 of them were filled from the waiting list
  6 of them are worth chasing
  1 of them are not worth the effort
  1 patient is a chronic no-show
  the worst of them is critical
  966.00 is what the 8 lost slots cost the clinic
  420.00 comes back from chasing the 6 slots worth chasing, after what the calls cost
  144.80 was saved by the waiting list over the 2 slots it filled
  120.00 is what a deposit from the 1 chronic no-show would be worth
  the empty slots on the book are: 9 no_show, 1 late_cancellation

WHAT NEEDS ATTENTION
  SL-0012  550.50  critical  chase the patient  no_show
  SL-0009  118.00  medium  chase the patient  no_show
  SL-0007  90.50  medium  chase the patient  no_show
  SL-0003  68.33  low  chase the patient  late_cancellation
  SL-0006  43.83  low  chase the patient  no_show
  SL-0008  43.83  low  chase the patient  no_show
  SL-0013  43.83  low  send a reminder  no_show
  SL-0011  7.17  low  leave it alone  no_show

WHAT TO DO
  SL-0012
    Chase the patient.
      A recovery call brings back 300.00 of fee and costs 25.00. Nobody on the waiting list is waiting for a surgical_review appointment, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1013 and ask them to take the slot, or send a reminder for the next one.
  SL-0009
    Chase the patient.
      A recovery call brings back 90.00 of fee and costs 25.00. Nobody on the waiting list is waiting for a physio_review appointment, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1009 and ask them to take the slot, or send a reminder for the next one.
  SL-0007
    Chase the patient.
      A recovery call brings back 60.00 of fee and costs 25.00. The slot starts in 11 hours, which is too close to fill for an offer to be worth making, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1007 and ask them to take the slot, or send a reminder for the next one.
  SL-0003
    Chase the patient.
      A recovery call brings back 40.00 of fee and costs 25.00. Nobody on the waiting list is waiting for a skin_consultation appointment, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1003 and ask them to take the slot, or send a reminder for the next one.
  SL-0006
    Chase the patient.
      A recovery call brings back 40.00 of fee and costs 25.00. Nobody on the waiting list is waiting for a skin_consultation appointment, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1006 and ask them to take the slot, or send a reminder for the next one.
  SL-0008
    Chase the patient.
      A recovery call brings back 40.00 of fee and costs 25.00. Nobody on the waiting list is waiting for a skin_consultation appointment, so the slot cannot be filled and the only way to get the patient in is to chase them.
      WHAT TO DO        Call PT-1008 and ask them to take the slot, or send a reminder for the next one.
  SL-0013
    Send a reminder.
      PT-1014 is on the waiting list and was offered this slot, and did not turn up. A slot taken off the waiting list and left empty is a slot another patient could not have had.
      WHAT TO DO        Ask PT-1014 for a deposit before the next slot is offered to them, and confirm by text on the day.
  SL-0011
    Leave it alone.
      A recovery call brings back 20.00 of fee and costs 25.00. Chasing this patient costs more than it recovers, so there is nothing to win here.
      WHAT TO DO        Leave this one alone. A recovery call would cost more than it recovers.

THE CHRONIC NO-SHOWS
  PT-1002
    no-shows          6 of 6 bookings in the window
    deposit           33.33
    worth             120.00
      PT-1002 has missed 6 of 6 bookings in the last 180 days, which is a rate of 100%. That is at or above the 30% at which a patient is treated as a chronic no-show.
      WHAT TO DO        Ask PT-1002 for a deposit of 33.33 on their next booking. On the no-shows they have caused in the last 180 days that is worth 120.00.

WHAT THE EMPTY SLOTS MEAN
  attended                     the patient came to the appointment
  no_show                      the patient did not turn up at all
  cancelled_by_patient         the patient cancelled with notice
  cancelled_by_clinic          the clinic cancelled the appointment
  late_cancellation            the patient cancelled too late to refill it

WHAT THE SEVERITIES MEAN
  critical     a lot of money went out of this slot
  high         a meaningful amount went out of this slot
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing was lost here
```

And a block for each slot under the heading `THE SLOTS`, so whoever has
to deal with one does not have to find it in the list. `SL-0011` is the
one worth reading: it is a real loss, and the right thing to do about it
is nothing at all.

```
  SL-0011
    patient         PT-1012
    clinician       CL-03
    starts          2025-12-05T11:00:00
    appointment     physio_review
    booked on       2025-11-13
    what happened   no-show
    slot cost       11.67
    fee not taken   20.00
    money at stake  7.17
    waiting list    Nobody on the waiting list is waiting for a physio_review appointment
    a call is worth  20.00 and costs 25.00
    verdict         leave it alone
      A recovery call brings back 20.00 of fee and costs 25.00. Chasing this patient costs more than it recovers, so there is nothing to win here.
      WHAT TO DO        Leave this one alone. A recovery call would cost more than it recovers.
```

`SL-0002` and `SL-0005` are the slots the waiting list took. They are
on the book, they are in the slots list, and they are worth nothing:
the money is not lost because somebody else is in the chair.

```
  SL-0002
    patient         PT-1002
    clinician       CL-01
    starts          2025-12-02T10:00:00
    appointment     cardiology_review
    booked on       2025-11-03
    what happened   no-show
    slot cost       55.00
    fee not taken   60.00
    money at stake  0.00
    waiting list    PT-2001 can take it
    a call is worth  0.00 and costs 0.00
    verdict         offer it to the waiting list
      PT-2001 was on the waiting list for a cardiology_review appointment and can take this slot. The slot was filled, so nothing was lost.
      WHAT TO DO        Offer this slot to PT-2001 and confirm the booking. Nothing was lost here.
```

The demo's diary also carries the slots that are *not* losses: `SL-0001`
was attended, `SL-0004` was cancelled by the clinic, and `SL-0010` was
cancelled by the patient with three days' notice. None of the three
appears in the report's lost totals, and `SL-0004` never appears
anywhere: the clinic cancelled it, so there is nobody to chase and
nothing to count against the patient.

## What the empty slots mean

The report's key, under the heading `WHAT THE EMPTY SLOTS MEAN`:

```
  attended                     the patient came to the appointment
  no_show                      the patient did not turn up at all
  cancelled_by_patient         the patient cancelled with notice
  cancelled_by_clinic          the clinic cancelled the appointment
  late_cancellation            the patient cancelled too late to refill it
```

## What the severities mean

The report's key, under the heading `WHAT THE SEVERITIES MEAN`:

```
  critical     a lot of money went out of this slot
  high         a meaningful amount went out of this slot
  medium       worth working towards
  low          worth knowing, not worth the work
  none         nothing was lost here
```

## Running it

```
python3 -m pytest                  # the tests
python3 scripts/run_demo.py        # the report
python3 check_nsr_regressions.py   # prove the tests guard the defects
python3 check_nsr_readme.py        # prove the README quotes the demo
```

`check_nsr_regressions.py` is the one that matters. It lists every
defect found while building this tool and applies each one to a copy of
the source, then requires that a test **failed**. A suite that breaks
is not a suite that noticed, so only a `FAILED` line counts. Every
revert is also run on its own, so two reverts that touch one number
cannot mask each other.

There are 25 of them, and they are the defects that got through while
the tool was being built: a cancellation by the clinic counted as a
patient no-show, a proper cancellation treated as a no-show, a notice
threshold that was not the clinic's own, a slot that had already gone by
counted as an empty slot, the severity cut on the recovery value rather
than the money at stake, a call counted as recovering the clinician's
time as well as the fee, a slot with nobody waiting for it counted as
recoverable, the no-show fee counted as the whole fee rather than the
collectible part, a fee charged on a cancellation, a filled slot still
counted as a loss, the backfill saving counted as the whole slot rather
than what the clinic can expect, a slot too late to fill counted as
recoverable, the no-show history measured over all time rather than
over the window, a patient made a chronic no-show on the count rather
than the rate, a deposit counted as if it stopped every no-show, a rate
given for a patient with too few bookings, the chaseable total taken
as the whole money at stake rather than what chasing brings back, a
patient asked for a second deposit, totals that did not say how many
slots they covered, filled slots listed as needing attention, a slot not
worth a call told to chase the patient, a slot too close to fill
reported as having nobody waiting, every clinician's slot costed at one
flat rate, a waitlisted patient who no-showed reported as nobody
waiting for the slot, and a patient who no-showed a slot booked as the
person who filled it -- so the clinic was told it had lost nothing when
it had lost a whole appointment.

`check_nsr_readme.py` is the one that keeps this file honest. It runs
the demo and requires that every line of the report this README quotes
appears here, character for character.

## The settings

The clinic's own assumptions live in `Policy` -- the cost of an empty
slot per hour, the hours' notice a patient has to give, the lead time
before a slot is too close to fill, the share of waitlisted patients
who will take a short-notice slot, the share of no-show fees that are
collected, the no-show fee, the fee per minute, the cost of a recovery
call, the share of no-shows a deposit would stop, the history window,
the minimum number of bookings for a rate to mean anything, the rate at
which a patient is chronic, the share of the fee taken as a deposit, and
the values the severity bands are cut at. They are facts about the
clinic, not about the problem, and they are the numbers the report is
written against.

The clock is pinned in `Policy.as_at` and never read from the system,
so the same book always gives the same report.

## Using it

```python
from nsr import Book, assess, assess_patients, render_report

book = Book(slots=slots, bookings=bookings, policy=policy)
assessments = assess(book)
patients = assess_patients(book)
print(render_report(assessments, patients, book.policy))
```

## Layout

```
src/nsr/model.py     the slots, the bookings, the patients, and the policy
src/nsr/engine.py    the judgement: the losses, the recoveries, the verdicts
src/nsr/report.py    what the reader sees
tests/               the tests
scripts/run_demo.py  the demo the README quotes
```
