"""Tests that the rules do not fire on the wrong clause."""

from __future__ import annotations

from contract_clause_analyzer import analyse, supplier_playbook


class TestRulesDoNotFireOnTheWrongClause:
    """A rule that fires on the wrong clause is as bad as one that
    never fires at all."""

    def test_the_suspension_clause_is_not_a_payment_term(self, contract):
        """The clause about suspending work for non-payment is not
        a clause about how long the customer has to pay.

        It matched the payment terms rule because it mentioned an
        invoice and a number of days."""
        review = analyse(contract, supplier_playbook())
        payment = [f for f in review.findings if f.name == "Extended payment terms"]
        assert len(payment) == 1
        assert "pay each invoice" in payment[0].quote

    def test_a_clause_that_merely_mentions_payment_is_not_a_payment_term(self):
        contract = """
3. Fees and Payment

3.1 Supplier may suspend performance of the Services where any invoice
remains unpaid for more than fifteen (15) days after its due date,
provided that Supplier has first given Customer written notice of the
overdue amount and a further seven (7) days to pay.
"""
        review = analyse(contract, supplier_playbook())
        assert not [f for f in review.findings if f.name == "Extended payment terms"]
