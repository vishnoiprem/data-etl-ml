"""The report: what the reader is shown, and what they are not shown."""

from __future__ import annotations

from datetime import date

from cic.engine import assess
from cic.model import (
    Cause,
    Claim,
    Document,
    Evidence,
    LossKind,
    Policy,
    Status,
)
from cic.report import render_claim, render_report

AS_AT = date(2026, 3, 31)


def make_policy(**overrides) -> Policy:
    """A policy, with the paperwork rules the demo uses."""
    base = {
        "as_at": AS_AT,
        "filing_days": 30,
        "lead_days": 14,
        "remedy_cost": 800.0,
        "critical_value": 100_000.0,
        "high_value": 25_000.0,
        "medium_value": 5_000.0,
        "required_documents": (
            (
                LossKind.THEFT,
                (
                    Document.INVOICE,
                    Document.PACKING_LIST,
                    Document.BILL_OF_LADING,
                    Document.POLICE_REPORT,
                ),
            ),
            (
                LossKind.DAMAGE,
                (
                    Document.INVOICE,
                    Document.PACKING_LIST,
                    Document.BILL_OF_LADING,
                    Document.SURVEY_REPORT,
                    Document.PHOTOGRAPHS,
                ),
            ),
        ),
        "excluded_causes": (Cause.INADVERTENT_LOSS,),
    }
    base.update(overrides)
    return Policy(**base)


ALL_THEFT_PAPERS = (
    Document.INVOICE,
    Document.PACKING_LIST,
    Document.BILL_OF_LADING,
    Document.POLICE_REPORT,
)

ALL_DAMAGE_PAPERS = (
    Document.INVOICE,
    Document.PACKING_LIST,
    Document.BILL_OF_LADING,
    Document.SURVEY_REPORT,
    Document.PHOTOGRAPHS,
)


def make_claim(**overrides) -> Claim:
    """A claim, with sensible defaults."""
    base = {
        "reference": "CLM-TEST-0001",
        "kind": LossKind.THEFT,
        "cause": Cause.THEFT,
        "loss_on": date(2026, 2, 20),
        "filed_on": date(2026, 2, 28),
        "status": Status.FILED,
        "goods_value": 50_000.0,
        "claimed_amount": 50_000.0,
        "documents": ALL_THEFT_PAPERS,
        "evidence": Evidence.STRONG,
        "note": "a pallet went missing",
    }
    base.update(overrides)
    return Claim(**base)


def report_for(*claims, policy=None) -> str:
    """The report for a set of claims."""
    the_policy = policy or make_policy()
    return render_report(assess(tuple(claims), the_policy), the_policy)


def section(text: str, heading: str) -> str:
    """One section of the report, by its heading.

    A section runs from its heading to the next heading. The headings
    are the lines in capitals; the claims inside a section start in
    column one, so indentation cannot be used to find the end.
    """
    lines = text.splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        if line.startswith(heading):
            inside = True
            continue
        if inside and line and not line.startswith(" ") and line.isupper():
            break
        if inside:
            out.append(line)
    return "\n".join(out)


class TestTheHeadline:
    """The first thing the reader sees."""

    def test_the_headline_says_the_money_at_stake(self):
        text = report_for(make_claim())
        assert "50,000.00 is at stake" in text

    def test_the_headline_says_the_money_recoverable_now(self):
        text = report_for(make_claim())
        assert "50,000.00 of it can be recovered now" in text

    def test_the_headline_does_not_call_money_that_was_paid_lost(self):
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 3, 1), paid_amount=50_000.0)
        text = report_for(claim)
        assert "has been lost for good" in text
        assert "0.00 has been lost for good" in text

    def test_the_book_summary_shows_the_money_at_stake(self):
        text = report_for(make_claim())
        assert "money at stake         50,000.00" in text


class TestTheMoneyIsNotConfused:
    """The three figures are kept apart."""

    def test_an_unfiled_claim_is_not_said_to_have_lost_its_money(self):
        claim = make_claim(loss_on=date(2026, 3, 20), filed_on=None, status=Status.OPEN)
        text = report_for(claim)
        working = section(text, "WHAT STILL NEEDS WORK")
        assert "cannot be recovered" not in working

    def test_an_unfiled_claim_is_said_to_be_at_stake(self):
        claim = make_claim(loss_on=date(2026, 3, 20), filed_on=None, status=Status.OPEN)
        text = report_for(claim)
        assert "50,000.00 is at stake and can still be recovered" in text

    def test_an_unfiled_claim_says_it_has_not_been_filed(self):
        claim = make_claim(loss_on=date(2026, 3, 20), filed_on=None, status=Status.OPEN)
        text = report_for(claim)
        assert "the claim has not been filed" in text

    def test_a_paid_claim_is_not_said_to_be_at_stake(self):
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 3, 1))
        text = report_for(claim)
        assert "is at stake and can still be recovered" not in text

    def test_a_paid_claim_is_not_counted_as_lost(self):
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 3, 1))
        text = report_for(claim)
        assert "money lost for good    0.00" in text


class TestTheUncoveredClaim:
    """A claim the policy does not cover."""

    def _text(self):
        # The claim is unfiled on purpose. If the report were to talk
        # about the deadline of a claim it must not claim on, the
        # sentence it would print is the "N days left" one. A claim
        # that was already filed would print a different sentence and
        # the test would pass without noticing anything.
        return report_for(
            make_claim(cause=Cause.PACKING_ERROR, filed_on=None, status=Status.OPEN)
        )

    def test_it_says_the_policy_does_not_cover_it(self):
        assert "the policy does not cover it" in self._text()

    def test_it_does_not_talk_about_a_filing_deadline(self):
        # The claim's own prose says nothing about the deadline. There
        # is nothing to file, so there is no window and no clock.
        working = section(self._text(), "WHAT STILL NEEDS WORK")
        assert "deadline" not in working
        assert "the insurer can refuse it outright" not in working

    def test_a_covered_claim_does_talk_about_the_deadline(self):
        # The other side of the same rule: a claim that can be claimed
        # on says when the window shuts.
        claim = make_claim(loss_on=date(2026, 3, 25), filed_on=None, status=Status.OPEN)
        working = section(report_for(claim), "WHAT STILL NEEDS WORK")
        assert "days left before the deadline" in working

    def test_it_does_not_show_a_days_to_deadline_figure(self):
        assert "days to deadline" not in self._text()

    def test_it_does_not_say_the_policy_does_not_cover_it_twice(self):
        # The reader is told the policy does not cover it, once. A
        # second telling is noise: it reads as emphasis when it is
        # really the same fact said twice.
        text = self._text()
        working = section(text, "WHAT STILL NEEDS WORK")
        assert working.count("does not cover") == 1

    def test_it_says_not_to_claim(self):
        assert "Do not claim on this one" in self._text()

    def test_its_instruction_is_indented_like_the_rest(self):
        # Every line of a claim's prose starts with four spaces. A line
        # that starts in column one looks like it belongs to the next
        # thing.
        for line in self._text().splitlines():
            if "Do not claim on this one" in line:
                assert line.startswith("    "), f"not indented: {line!r}"

    def test_a_claim_with_nothing_left_s_instruction_is_indented(self):
        # A claim for goods that were worth nothing has nothing
        # recoverable, nothing at stake and nothing lost, so it takes
        # the branch that prints the instruction on its own. That is
        # the branch that lost its indentation.
        claim = make_claim(goods_value=0.0, claimed_amount=0.0)
        text = report_for(claim)
        for line in text.splitlines():
            if "Press the claim with the insurer for payment" in line:
                assert line.startswith("    "), f"not indented: {line!r}"


class TestTheDeclinedClaim:
    """A claim the insurer has turned down."""

    def _text(self):
        return report_for(make_claim(status=Status.DECLINED))

    def test_it_says_the_insurer_declined_it(self):
        assert "the insurer has declined the claim" in self._text()

    def test_it_is_not_said_to_be_at_stake(self):
        assert "is at stake and can still be recovered" not in self._text()

    def test_it_has_its_own_section(self):
        text = report_for(make_claim(status=Status.DECLINED))
        assert "WHAT THE INSURER DECLINED" in text

    def test_it_is_not_in_the_section_for_claims_that_need_work(self):
        text = report_for(make_claim(status=Status.DECLINED))
        working = section(text, "WHAT STILL NEEDS WORK")
        assert "CLM-TEST-0001" not in working

    def test_it_is_in_the_section_for_declined_claims(self):
        text = report_for(make_claim(status=Status.DECLINED))
        declined = section(text, "WHAT THE INSURER DECLINED")
        assert "CLM-TEST-0001" in declined


class TestTheClaimThatHoldsUp:
    """A claim that is filed and ready."""

    def test_it_says_to_press_the_claim_not_to_file_it(self):
        text = report_for(make_claim())
        assert "Press the claim with the insurer for payment" in text
        assert "File the claim with the insurer. The papers are in order" not in text

    def test_it_names_the_filing_days_from_the_policy(self):
        text = report_for(make_claim(), policy=make_policy(filing_days=45))
        assert "within the 45 day deadline" in text


class TestTheClaimThatNeedsPapers:
    """A claim that is short of paperwork."""

    def test_it_lists_what_is_still_needed(self):
        claim = make_claim(documents=(Document.INVOICE, Document.PACKING_LIST))
        text = report_for(claim)
        assert "Still needed: the bill of lading, the police report." in text

    def test_it_says_the_papers_are_what_is_missing_not_that_it_is_unfiled(self):
        claim = make_claim(documents=(Document.INVOICE,))
        text = report_for(claim)
        assert "the papers and the evidence are not yet in order" in text
        assert "the claim has not been filed" not in text

    def test_an_unfiled_claim_says_it_has_not_been_filed(self):
        claim = make_claim(loss_on=date(2026, 3, 20), filed_on=None, status=Status.OPEN)
        text = report_for(claim)
        assert "the claim has not been filed" in text

    def test_it_says_how_to_put_it_right(self):
        claim = make_claim(documents=(Document.INVOICE,))
        text = report_for(claim)
        assert "Get the missing papers and better evidence" in text


class TestTheCauseWording:
    """The cause is a reason, not a label."""

    def test_a_storm_is_a_storm(self):
        claim = make_claim(kind=LossKind.DAMAGE, cause=Cause.STORM)
        text = report_for(claim)
        assert "The loss was caused by a storm." in text

    def test_the_carriers_fault_is_the_carriers_own_handling(self):
        claim = make_claim(kind=LossKind.DAMAGE, cause=Cause.CARRIER_FAULT)
        text = report_for(claim)
        assert "The loss was caused by the carrier's own handling." in text

    def test_a_packing_error_is_the_shippers_own_packing_error(self):
        claim = make_claim(cause=Cause.PACKING_ERROR)
        text = report_for(claim)
        assert "The loss was caused by the shipper's own packing error," in text

    def test_no_raw_underscores_are_shown(self):
        claim = make_claim(kind=LossKind.DAMAGE, cause=Cause.CARRIER_FAULT)
        text = report_for(claim)
        assert "carrier_fault" not in text


class TestTheFallingDue:
    """The claims whose deadline is close."""

    def test_it_shows_what_is_at_stake_not_what_is_recovered(self):
        # A loss on 20 March closes on 19 April, which is 19 days after
        # the book is read. That is outside the 14 day lead, so use a
        # loss on 25 March: its deadline is 24 days away, still outside.
        # A loss on 5 March closes on 4 April, 4 days away: inside.
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None, status=Status.OPEN)
        text = report_for(claim)
        row = [
            line
            for line in text.splitlines()
            if "CLM-TEST-0001" in line and "days left" in line
        ]
        assert row, "the claim should appear in the falling due list"
        assert "50,000.00" in row[0]

    def test_it_uses_the_lead_days_from_the_policy(self):
        # The claim is 4 days from its deadline. With a lead of 5 days
        # it falls due soon; with a lead of 2 days it does not.
        claim = make_claim(loss_on=date(2026, 3, 5), filed_on=None, status=Status.OPEN)
        assert "WHAT FALLS DUE SOON" in report_for(claim, policy=make_policy(lead_days=5))
        assert "WHAT FALLS DUE SOON" not in report_for(claim, policy=make_policy(lead_days=2))


class TestTheHeadings:
    """The report is not written twice."""

    def test_the_resolutions_heading_appears_once(self):
        text = report_for(make_claim())
        assert text.count("WHAT THE RESOLUTIONS MEAN") == 1

    def test_the_severities_heading_appears_once(self):
        text = report_for(make_claim())
        assert text.count("WHAT THE SEVERITIES MEAN") == 1


class TestTheSettledClaims:
    """Claims that have been paid."""

    def test_a_paid_claim_is_listed_as_settled(self):
        claim = make_claim(status=Status.PAID, paid_on=date(2026, 2, 8), paid_amount=48_500.0)
        text = report_for(claim)
        assert "WHAT HAS BEEN SETTLED" in text
        assert "paid 48,500.00 on 2026-02-08" in text


class TestTheExplanations:
    """The glossaries at the end."""

    def test_the_severities_are_explained_in_terms_of_money_at_stake(self):
        text = report_for(make_claim())
        assert "the critical value is at stake" in text

    def test_nothing_to_do_covers_a_declined_claim(self):
        text = report_for(make_claim())
        glossary = section(text, "WHAT THE RESOLUTIONS MEAN")
        assert "it has been declined" in glossary

    def test_every_resolution_is_explained(self):
        text = report_for(make_claim())
        for phrase in (
            "Press the claim",
            "File the claim before the deadline",
            "Complete the evidence",
            "Resubmit the claim",
            "Do not claim",
            "Nothing to do",
        ):
            assert phrase in text


class TestTheClaimOnItsOwn:
    """One claim, rendered on its own."""

    def test_it_carries_the_reference(self):
        text = render_claim(
            assess((make_claim(),), make_policy())[0],
            make_policy(),
        )
        assert "CLM-TEST-0001" in text

    def test_it_carries_the_money_figures(self):
        text = render_claim(
            assess((make_claim(),), make_policy())[0],
            make_policy(),
        )
        assert "goods value      50,000.00" in text
        assert "claimed          50,000.00" in text
        assert "at stake         50,000.00" in text
        assert "recoverable      50,000.00" in text
