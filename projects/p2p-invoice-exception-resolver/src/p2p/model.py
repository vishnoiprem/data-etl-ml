"""The inputs: the invoices, the orders behind them, and what the business knows.

An accounts payable team receives supplier invoices. Before an invoice is
paid it has to be matched three ways: against the purchase order the
goods were ordered on, against the goods receipt that says what
actually arrived, and against the contract price the business agreed to
pay. When those three do not agree, the invoice is an exception, and
exceptions are where money goes missing.

Left alone, a bad invoice costs the business real money. A price that is
higher than the contract is an overpayment. A discount the business
missed the deadline for is money handed to the supplier for nothing. A
duplicate that gets paid twice is money paid for goods the business
already paid for. This tool reads a book of invoices and works out which
ones will cost money, how much, and what to do about each one.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ExceptionKind(str, Enum):
    """What is wrong with an invoice.

    The kinds are not all the same, and the difference matters. Some of
    them are about the money the business is about to hand over (a price
    variance, a tax error, a duplicate). Some are about the calendar (an
    invoice that has gone past its payment date, a discount that has
    been missed). Some are about the paperwork behind the invoice (no
    purchase order, no contract).
    """

    #: The invoice price is not the price the business agreed to pay.
    PRICE_VARIANCE = "price_variance"

    #: The goods did not all arrive, or did not arrive at all.
    SHORT_RECEIPT = "short_receipt"

    #: The invoice has been paid before.
    DUPLICATE = "duplicate"

    #: The invoice is past its payment date.
    PAST_DUE = "past_due"

    #: The early payment discount has been missed.
    DISCOUNT_MISSED = "discount_missed"

    #: The invoice names a purchase order the business has no record of.
    NO_PO = "no_po"

    #: The invoice names a supplier with no live contract.
    NO_CONTRACT = "no_contract"

    #: The tax on the invoice is not the tax the contract says.
    WRONG_TAX = "wrong_tax"

    #: The invoice is a credit note, and is not an ordinary invoice.
    CREDIT_NOTE = "credit_note"


class Action(str, Enum):
    """What the business should do about an invoice."""

    #: Pay the invoice as it stands. There is nothing to fix.
    PAY = "pay"

    #: Do not pay yet. Something has to be settled with the supplier
    #: before the money goes out.
    HOLD = "hold"

    #: Ask the supplier to correct the invoice and reissue it.
    REQUEST_CREDIT_NOTE = "request_credit_note"

    #: Pay now and take the discount, where the discount is still on the
    #: table.
    PAY_AND_TAKE_DISCOUNT = "pay_and_take_discount"

    #: Ask the supplier for the money back, where the business has
    #: already paid it.
    RECOVER = "recover"

    #: The invoice is a credit note and is settled by reducing what the
    #: business owes.
    APPLY_CREDIT = "apply_credit"


class Severity(str, Enum):
    """How much an invoice is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class Supplier:
    """A supplier the business buys from."""

    #: The business's own reference for the supplier.
    supplier_code: str

    #: The supplier's name, as it appears on the invoices.
    name: str

    #: The price the business has agreed to pay, where there is a
    #: contract. A supplier with no contract price has no agreement with
    #: the business at all.
    contract_price: float | None = None

    #: The contract price as a rate of tax. A contract may fix the tax
    #: as well as the price.
    contract_tax_rate: float | None = None

    #: Whether the contract is live on the day of the review. A contract
    #: that has run out does not price anything.
    contract_active: bool = True

    #: The percentage the business takes off, if it pays within
    #: ``discount_days`` days of the invoice date. A rate rather than a
    #: figure because it applies to the invoice value.
    discount_rate: float = 0.0

    #: The number of days within which the discount is available, counted
    #: from the invoice date.
    discount_days: int = 0

    #: The rate the business is charged on invoices it pays late.
    late_penalty_rate: float = 0.0


@dataclass(frozen=True, slots=True)
class InvoiceLine:
    """One line on an invoice.

    Lines are matched to the order and the receipt by their own
    reference, because a supplier will not necessarily put the same
    goods on one line as the buyer ordered them on.
    """

    #: The buyer's own reference for the line, as it appears on the
    #: purchase order and the goods receipt.
    line_ref: str

    #: How many units the invoice says.
    quantity: float

    #: The price per unit the invoice says.
    unit_price: float


@dataclass(frozen=True, slots=True)
class PurchaseOrder:
    """An order the business placed with a supplier."""

    #: The business's own reference for the order.
    po_number: str

    #: The supplier the order was placed with.
    supplier_code: str

    #: The lines ordered, with the price agreed for each.
    lines: tuple[InvoiceLine, ...]


@dataclass(frozen=True, slots=True)
class GoodsReceipt:
    """A record of goods arriving against an order.

    This is what says what actually turned up. Without it, an invoice
    has nothing to be matched against on the goods side.
    """

    #: The order the goods arrived against.
    po_number: str

    #: The date the goods were received.
    received_on: date

    #: The lines received, with the quantity that arrived.
    lines: tuple[InvoiceLine, ...]


@dataclass(frozen=True, slots=True)
class Invoice:
    """A supplier invoice.

    This is the thing the business is about to pay.
    """

    #: The supplier's own reference for the invoice.
    invoice_number: str

    #: The supplier that sent it.
    supplier_code: str

    #: The date the invoice is dated.
    invoice_date: date

    #: The date the payment falls due.
    due_date: date

    #: The lines on the invoice.
    lines: tuple[InvoiceLine, ...]

    #: The rate of tax the invoice applies.
    tax_rate: float = 0.0

    #: The purchase order the invoice says it is against. An invoice
    #: with no order behind it cannot be matched.
    po_number: str | None = None

    #: Whether this invoice is a credit note rather than a demand for
    #: money. A credit note reduces what the business owes; it is not
    #: an invoice to be paid.
    is_credit_note: bool = False

    #: The date the invoice was received into the business. The clock
    #: for "how late is this" runs from here, not from the date the
    #: supplier happened to write on it.
    received_on: date | None = None

    @property
    def net(self) -> float:
        """The invoice before tax."""
        return sum(line.quantity * line.unit_price for line in self.lines)

    @property
    def tax_amount(self) -> float:
        """The tax on the invoice."""
        return self.net * self.tax_rate

    @property
    def total(self) -> float:
        """The invoice including tax."""
        return self.net + self.tax_amount


@dataclass(frozen=True, slots=True)
class Payment:
    """A payment the business has already made.

    Payments are how the tool knows two things: what has already been
    paid for, and whether an invoice has been paid twice.
    """

    #: The invoice the payment was made against.
    invoice_number: str

    #: The date the payment was made.
    paid_on: date

    #: How much was paid.
    amount: float


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the tax
    authority or the supplier sets, and they are the numbers the report
    is written against.

    Every field here has to change an outcome somewhere. A setting that
    changes nothing is worse than no setting, because it lies to the
    reader about how careful the business is being.
    """

    #: The price variance the business will accept and not query.
    #: This is a figure in money on one invoice.
    price_tolerance_amount: float = 0.0

    #: The price variance the business will accept and not query, as a
    #: rate of the agreed price. The business states this as a
    #: percentage, so this is the rule that is applied: the amount
    #: tolerance is a rounding allowance, not a second test.
    price_tolerance_rate: float = 0.0

    #: What it costs the business to query one invoice with a supplier.
    #: The time of the person chasing it, plus the goodwill.
    chase_cost: float = 0.0

    #: The number of days after the due date before the business treats
    #: an invoice as late enough to be worth a penalty.
    late_days_grace: int = 0

    #: The value bands the severity is cut at.
    critical_value: float = 50_000.0
    high_value: float = 20_000.0
    medium_value: float = 5_000.0

    #: The date the review is done as at. The clock for "how late is
    #: this" and "is the discount still available" is pinned to this
    #: day, so the same book always gives the same answer.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The invoices, the paperwork behind them, and the policy."""

    invoices: tuple[Invoice, ...]
    suppliers: tuple[Supplier, ...] = ()
    purchase_orders: tuple[PurchaseOrder, ...] = ()
    goods_receipts: tuple[GoodsReceipt, ...] = ()
    payments: tuple[Payment, ...] = ()
    policy: Policy = field(default_factory=Policy)

    def supplier(self, supplier_code: str) -> Supplier | None:
        """The supplier with this code, if the business has one."""
        for supplier in self.suppliers:
            if supplier.supplier_code == supplier_code:
                return supplier
        return None

    def purchase_order(self, po_number: str) -> PurchaseOrder | None:
        """The order with this number, if the business has one."""
        for order in self.purchase_orders:
            if order.po_number == po_number:
                return order
        return None

    def receipt_for(self, po_number: str) -> GoodsReceipt | None:
        """The goods receipt against this order, if there is one."""
        for receipt in self.goods_receipts:
            if receipt.po_number == po_number:
                return receipt
        return None

    def payments_for(self, invoice_number: str) -> tuple[Payment, ...]:
        """Every payment made against this invoice."""
        return tuple(
            payment
            for payment in self.payments
            if payment.invoice_number == invoice_number
        )


@dataclass(frozen=True, slots=True)
class Exception:
    """One thing wrong with an invoice."""

    kind: ExceptionKind

    #: Why the exception is there, in plain words.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: The money at stake on this exception on its own. This is the
    #: money the business will lose if it leaves the exception alone.
    money_at_stake: float = 0.0

    #: The quantity the money was worked out on, where the exception is
    #: about a quantity rather than a whole invoice. Used so the report
    #: can say "3 units", not "the invoice".
    units: float | None = None


@dataclass(frozen=True, slots=True)
class InvoiceAssessment:
    """What the tool worked out about one invoice."""

    invoice: Invoice

    #: Everything wrong with the invoice.
    exceptions: tuple[Exception, ...]

    #: What the business should do about this invoice.
    action: Action

    #: The money at stake on the whole invoice: the sum of the money on
    #: each exception. A clean invoice has nothing at stake, and a
    #: duplicate has only the recovery on it, because the invoice value
    #: itself is not money the business still owes.
    exposure: float

    #: The amount of the invoice including tax. This is the figure the
    #: reader weighs the invoice by, and it is the same measure on
    #: every invoice.
    invoice_total: float

    #: Whether the discount is still available on this invoice, as at
    #: the review date. A discount that is still on the table is money
    #: waiting to be saved, not money lost.
    discount_available: bool = False

    #: The discount the business would take if it paid on time.
    discount_amount: float = 0.0

    #: The date the discount has to be paid by, where there is one.
    discount_deadline: date | None = None

    #: The severity of the invoice.
    severity: Severity = Severity.NONE

    #: Whether chasing this exception is worth what it costs.
    worth_chasing: bool = False

    @property
    def amount_at_stake(self) -> float:
        """The money the reader weighs this invoice by.

        This is the money at stake on the invoice, which is the same
        measure as the exposure. It is here as its own name because the
        report prints it beside the severity, and a figure and a band
        computed from different measures is the classic way to mislead
        a reader.
        """
        return self.exposure

    @property
    def is_clean(self) -> bool:
        """Whether there is nothing wrong with this invoice."""
        return not self.exceptions
