"""
playbook.py -- the rules, and the positions you normally take.

The playbook is the knowledge. It says which clauses matter, how bad
each one is, and what to ask for instead.

The risks below are written from the **supplier's** side, because
that is the side most of these contracts are read from: a software
company signing a customer agreement, an agency signing a client
MSA. `analyse` flips the reading for the customer side.

The keyword lists require *every* word to be present. That is
deliberate. A rule matching on "indemnify" alone finds the
definitions section, the recitals, and a passing reference in
another clause -- and reports all three as indemnity findings. The
multi-word keys are what make the matches real.
"""

from __future__ import annotations

from .model import (
    ClausePattern,
    ClauseType,
    Party,
    Playbook,
    Position,
    Risk,
    Severity,
)

#: The rules that say what to do about a clause.
PATTERNS: tuple[ClausePattern, ...] = (
    # -- Liability ------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Uncapped liability",
        keywords=("liability", "unlimited"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "Liability is not capped. A single claim can exceed the "
            "entire value of the contract, and in a bad year more than "
            "one can land at once."
        ),
        red_line=True,
        counter="Cap aggregate liability at the fees paid in the preceding twelve months.",
    ),
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Liability cap on the whole contract",
        keywords=("aggregate liability", "total fees"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.HIGH,
        explanation=(
            "The cap is tied to the total fees under the contract, so a "
            "claim near the end of the term is barely covered."
        ),
        red_line=True,
        counter="Cap at the fees paid in the preceding twelve months, which is the market standard.",
    ),
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Liability cap on a rolling period",
        keywords=("aggregate liability", "months preceding"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "The cap is the fees paid over a rolling period. This is the "
            "market standard and there is nothing to push back on."
        ),
        counter="Keep this as it is.",
    ),
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Cap excludes data protection claims",
        keywords=("liability", "data protection"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "Data protection claims are carved out of the cap. Those "
            "are the claims most likely to be large, and they are the "
            "ones you least want uncapped."
        ),
        red_line=True,
        counter="Bring data protection claims inside the cap, or cap them separately at a high but finite amount.",
    ),
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Indirect and consequential damages excluded",
        keywords=("indirect", "consequential"),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
        # Excluding indirect damages is good for both sides, so this
        # one must not flip when you read the contract from the
        # other side.
        flips_with_party=False,
        explanation=(
            "Indirect and consequential damages are excluded. This is "
            "the clause you want: lost profit and lost revenue claims "
            "cannot be used to multiply a small failure into a large "
            "bill."
        ),
        counter="Keep this as it is.",
    ),
    ClausePattern(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        name="Liability cap excludes confidentiality breaches",
        keywords=("liability", "confidentiality"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.HIGH,
        explanation=(
            "Confidentiality breaches sit outside the cap. A leaked "
            "trade secret can cost more than every invoice combined."
        ),
        red_line=True,
        counter="Bring confidentiality claims inside the cap.",
    ),
    # -- Indemnity ------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.INDEMNITY,
        name="Uncapped indemnity",
        keywords=("indemnify", "all losses"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "The indemnity covers all losses, with no cap and no "
            "limitation to third-party claims. You can be made to pay "
            "for your customer's own negligence."
        ),
        red_line=True,
        counter="Limit the indemnity to third-party claims caused by your breach, and bring it inside the liability cap.",
    ),
    ClausePattern(
        clause_type=ClauseType.INDEMNITY,
        name="Indemnity for the other party's negligence",
        keywords=("indemnify", "negligence"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "You indemnify the other side for its own negligence. Their "
            "mistake becomes your bill."
        ),
        red_line=True,
        counter="Remove this, or narrow it to your own gross negligence or wilful misconduct.",
    ),
    ClausePattern(
        clause_type=ClauseType.INDEMNITY,
        name="IP infringement indemnity",
        keywords=("indemnify", "infringement"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.HIGH,
        explanation=(
            "An infringement indemnity is normal in software contracts. "
            "Check that it is limited to your own deliverables and that "
            "it sits inside the cap."
        ),
        counter="Limit it to third-party claims alleging your deliverables infringe their rights.",
    ),
    # -- Termination ----------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.TERMINATION,
        name="Termination for convenience",
        keywords=("terminate", "convenience"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "They can walk away at will. The revenue you planned around "
            "is not committed, so you carry the cost of the capacity "
            "you built for it."
        ),
        counter="Ask for notice, or for a termination fee that covers the committed costs.",
    ),
    ClausePattern(
        clause_type=ClauseType.TERMINATION,
        name="Termination for breach with no cure period",
        keywords=("terminate", "breach"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "No cure period. A missed service credit can end the "
            "contract before anyone has tried to fix it."
        ),
        counter="Ask for a thirty-day cure period, except for payment default.",
    ),
    ClausePattern(
        clause_type=ClauseType.TERMINATION,
        name="Termination for insolvency",
        keywords=("terminate", "insolvency"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "Either party may terminate on insolvency. This is market "
            "standard and is fair to both sides."
        ),
        counter="Keep this as it is.",
    ),
    ClausePattern(
        clause_type=ClauseType.TERMINATION,
        name="Termination on a change of control",
        keywords=("terminate", "change of control"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "Your acquirer decides whether to keep you. That is a risk "
            "to your pipeline, not to the customer, and it is often "
            "signed without being discussed."
        ),
        counter="Ask that termination on change of control requires your consent where the acquirer is a competitor.",
    ),
    # -- Payment --------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.PAYMENT_TERMS,
        name="Extended payment terms",
        keywords=("days",),
        # The payment obligation, written the several ways contracts
        # write it. Keying on a single phrase fired on one wording
        # out of five.
        alternatives=(
            "pay each invoice",
            "pay all invoices",
            "pay within",
            "payable within",
            "settle each invoice",
        ),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "The longer the term, the longer you are funding the "
            "customer's working capital out of your own cash."
        ),
        counter="Thirty days from invoice is standard. Ninety days needs a credit check and a rate rise.",
    ),
    ClausePattern(
        clause_type=ClauseType.PAYMENT_TERMS,
        name="Suspension right for non-payment",
        keywords=("suspend", "non-payment"),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "You can stop work when they do not pay. This is the clause "
            "that makes the rest of the payment terms workable."
        ),
        counter="Keep this as it is.",
    ),
    ClausePattern(
        clause_type=ClauseType.PAYMENT_TERMS,
        name="Late payment interest",
        keywords=("late payment", "interest"),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
        explanation="Interest on late payment. Standard and worth having.",
        counter="Keep this as it is.",
    ),
    # -- IP -------------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.IP_OWNERSHIP,
        name="All intellectual property transfers",
        keywords=("intellectual property", "vest"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "Ownership of the work passes to the customer. If you build "
            "the same thing for someone else later, you are infringing "
            "your own product."
        ),
        red_line=True,
        counter="The customer owns what they pay for. Everything else stays yours, and you keep your background IP and a licence to use your own components.",
    ),
    ClausePattern(
        clause_type=ClauseType.IP_OWNERSHIP,
        name="Work made for hire",
        keywords=("work made for hire",),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "Work made for hire assigns ownership on creation, before "
            "anyone has agreed a price for it."
        ),
        red_line=True,
        counter="Replace with an assignment on payment, limited to the deliverables.",
    ),
    ClausePattern(
        clause_type=ClauseType.IP_OWNERSHIP,
        name="Feedback licence",
        keywords=("feedback", "licence"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "A licence over feedback you give. Usually harmless, but "
            "read what it covers before agreeing to it broadly."
        ),
        counter="Check the licence is non-exclusive and does not cover your pre-existing IP.",
    ),
    # -- Confidentiality -------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.CONFIDENTIALITY,
        name="Mutual confidentiality obligations",
        keywords=("confidential", "obligations"),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
    # Confidentiality runs both ways, so the reading does not
    # flip. The customer is as bound by it as the supplier.
    flips_with_party=False,
        explanation="Confidentiality runs both ways. Nothing to push back on.",
        counter="Keep this as it is.",
    ),
    ClausePattern(
        clause_type=ClauseType.CONFIDENTIALITY,
        name="Confidentiality obligations stated",
        keywords=("keep confidential",),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
    # Good for both sides, so the reading does not flip.
    flips_with_party=False,
        explanation=(
            "Each side is told to keep the other's information "
            "confidential. This is the usual shape of the clause and "
            "there is nothing to push back on."
        ),
        counter="Keep this as it is, and check the exclusions are there.",
    ),
    ClausePattern(
        clause_type=ClauseType.CONFIDENTIALITY,
        name="Perpetual confidentiality",
        keywords=("confidential", "perpetual"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "Confidentiality lasts forever. Normal for trade secrets, "
            "and worth checking the exclusions are there."
        ),
        counter="Check the standard exclusions are present: public information, and anything you already knew.",
    ),
    # -- Data protection ------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.DATA_PROTECTION,
        name="Controller and processor roles defined",
        keywords=("controller", "processor"),
        risk=Risk.FAVOURABLE,
        severity=Severity.INFORMATIONAL,
        # Correct roles protect the customer as much as the supplier,
        # so the reading does not flip.
        flips_with_party=False,
        explanation=(
            "The roles under data protection law are set out. Getting "
            "these right is what stops you from accepting obligations "
            "you do not have."
        ),
        counter="Keep this as it is, and check the processing schedule matches what you actually do.",
    ),
    ClausePattern(
        clause_type=ClauseType.DATA_PROTECTION,
        name="Unlimited liability for data breaches",
        keywords=("data protection", "unlimited liability"),
        risk=Risk.OUTRIGHT_DANGEROUS,
        severity=Severity.CRITICAL,
        explanation=(
            "Data protection liability is uncapped, separately from the "
            "rest of the contract. Regulatory fines alone can exceed "
            "every invoice on the account."
        ),
        red_line=True,
        counter="Bring data protection claims inside the cap, or cap them separately at a high but finite amount.",
    ),
    ClausePattern(
        clause_type=ClauseType.DATA_PROTECTION,
        name="Sub-processor consent required",
        keywords=("sub-processor", "consent"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "Every sub-processor needs consent. If you rely on several "
            "hosting and tooling vendors, each change becomes a "
            "negotiation."
        ),
        counter="Ask for general written authorisation with a notice and objection window instead of consent for each one.",
    ),
    # -- Service levels -------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.SERVICE_LEVELS,
        name="Service credits as sole remedy",
        keywords=("service credit", "exclusive remedy"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "Service credits are the only thing you owe for missing the "
            "target. That protects you from larger claims, but it also "
            "caps what the customer can claim, so make sure the credit "
            "is actually worth something."
        ),
        counter="Check the credit is a meaningful percentage of the monthly fee, and that it does not fall away after a few incidents.",
    ),
    ClausePattern(
        clause_type=ClauseType.SERVICE_LEVELS,
        name="Termination right on repeated service failures",
        keywords=("availability target", "terminate"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "Repeated service failures let them walk away. It is a "
            "reasonable protection for them, but the threshold decides "
            "how reachable it is."
        ),
        counter="Check the number of consecutive failures needed, and that credits are counted before termination rights arise.",
    ),
    # -- Governing law --------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.GOVERNING_LAW,
        name="Governing law and jurisdiction",
        keywords=("jurisdiction", "governed by"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "Which law applies and whose courts hear it. A foreign "
            "forum is a real cost when a dispute happens."
        ),
        counter="Ask for your home jurisdiction, or a neutral one with the language of the contract.",
    ),
    # -- Renewal --------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.RENEWAL,
        name="Automatic renewal",
        keywords=("automatically renew",),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "The contract renews itself unless you cancel in time. "
            "Nobody reads the notice date, and that is how a good "
            "customer becomes an accidental one."
        ),
        counter="Ask for a notice period you can diarise, and put the reminder in your own calendar.",
    ),
    ClausePattern(
        clause_type=ClauseType.RENEWAL,
        name="Price increase on renewal",
        keywords=("increase", "renewal"),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "Prices can rise at renewal. Common and reasonable, as long "
            "as the cap on the increase is stated."
        ),
        counter="Check the increase is capped, for example at the published index or a percentage.",
    ),
    # -- Non-solicit ----------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.NON_SOLICIT,
        name="Non-solicitation of staff",
        keywords=("not solicit", "employees"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "You cannot approach their staff. For a small company that "
            "hires from its customers, this can quietly stop you "
            "recruiting."
        ),
        counter="Ask for a carve-out for roles you have advertised, and for a twelve-month limit.",
    ),
    # -- Assignment -----------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.ASSIGNMENT,
        name="Assignment of the contract",
        keywords=("assign", "contract"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "The contract can be assigned. If it lands with a competitor "
            "or a company that will not pay you, you have no recourse."
        ),
        counter="Ask that assignment requires your consent, and add a right to terminate if it is assigned to a competitor.",
    ),
    # -- Force majeure --------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.FORCE_MAJEURE,
        name="Force majeure relief",
        keywords=("force majeure",),
        risk=Risk.NEUTRAL,
        severity=Severity.INFORMATIONAL,
        explanation=(
            "Neither side is liable for events outside their control. "
            "Standard, as long as it does not cover things you can "
            "actually control, like a shortage of your own staff."
        ),
        counter="Check the carve-out list, and that payment obligations are not excused for events you could have insured against.",
    ),
    # -- Audit ----------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.AUDIT,
        name="Audit rights",
        keywords=("audit", "records"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "They can come and look at your records. Broad audit rights "
            "take time you are not billing for, and can reach things "
            "that are not about the contract at all."
        ),
        counter="Limit the audit to records that relate to the contract, no more than once a year, and on reasonable notice, at their cost.",
    ),
    # -- Insurance ------------------------------------------------------
    ClausePattern(
        clause_type=ClauseType.INSURANCE,
        name="Insurance requirement",
        keywords=("insurance", "aggregate"),
        risk=Risk.UNFAVOURABLE,
        severity=Severity.MEDIUM,
        explanation=(
            "A required level of cover can cost more than the contract "
            "is worth, and the cover has to be in place before the "
            "work starts."
        ),
        counter="Check the limits against the size of the contract, and that the requirement runs for the term plus one year.",
    ),
)


#: Where you normally stand. A clause that matches this is not a
#: finding worth escalating -- it is your normal position, and the
#: tool should say so rather than making you remember it.
SUPPLIER_POSITIONS: dict[ClauseType, Position] = {
    ClauseType.LIMITATION_OF_LIABILITY: Position(
        clause_type=ClauseType.LIMITATION_OF_LIABILITY,
        text="Aggregate liability capped at the fees paid in the preceding twelve months.",
    ),
    ClauseType.INDEMNITY: Position(
        clause_type=ClauseType.INDEMNITY,
        text="Indemnity limited to third-party claims arising from our breach.",
    ),
    ClauseType.TERMINATION: Position(
        clause_type=ClauseType.TERMINATION,
        text="Termination on thirty days notice, with a cure period for breach.",
    ),
    ClauseType.PAYMENT_TERMS: Position(
        clause_type=ClauseType.PAYMENT_TERMS,
        text="Payment within thirty days of invoice.",
    ),
    ClauseType.IP_OWNERSHIP: Position(
        clause_type=ClauseType.IP_OWNERSHIP,
        text="Customer owns the deliverables on payment; our background IP stays ours.",
    ),
    ClauseType.DATA_PROTECTION: Position(
        clause_type=ClauseType.DATA_PROTECTION,
        text="Processor obligations under the standard processing schedule.",
    ),
    ClauseType.SERVICE_LEVELS: Position(
        clause_type=ClauseType.SERVICE_LEVELS,
        text="Service credits of up to 10% of the monthly fee as the sole remedy.",
    ),
    ClauseType.CONFIDENTIALITY: Position(
        clause_type=ClauseType.CONFIDENTIALITY,
        text="Mutual confidentiality with the standard exclusions.",
    ),
    ClauseType.AUDIT: Position(
        clause_type=ClauseType.AUDIT,
        text="Audit of contract-related records only, once a year, on notice.",
    ),
}


def supplier_playbook() -> Playbook:
    """The rules, read from the supplier's side."""
    return Playbook(name="Standard supplier playbook", patterns=PATTERNS, party=Party.SUPPLIER)


def customer_playbook() -> Playbook:
    """The rules, read from the customer's side.

    The patterns are the same. The risk of each one is written from
    the supplier's point of view, so it is flipped for the customer --
    see `analyse._risk_for`.
    """
    return Playbook(name="Standard customer playbook", patterns=PATTERNS, party=Party.CUSTOMER)


def supplier_positions() -> dict[ClauseType, Position]:
    """Your standard positions, as a supplier."""
    return dict(SUPPLIER_POSITIONS)
