"""
tests/test_no_guessed_emails.py — the pipeline must never invent an email
address from a domain guess.

Run:  python3 -m tests.test_no_guessed_emails

Why this matters: the pipeline's original derivation was
f"careers@{company_domain}". Most companies have no careers mailbox,
so those addresses hard-bounce. That is what got the Gmail account
throttled at a 27.3% bounce rate (24 of 88 sends bounced). Guessing is
also wrong under the project's rules: only a verified business address
or a published company contact may be mailed.

The pipeline now *verifies* — it fetches the company's own pages and
uses an address that appears there — and falls back to a URL-apply
lead when the company publishes nothing.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFTS = HERE.parent
sys.path.insert(0, str(DRAFTS))


def test_derive_email_from_company_never_guesses():
    """derive_email_from_company() must always return None.

    It used to return f"careers@{domain}" for any company in the
    known-domain map. Knowing the domain is not knowing the mailbox.
    """
    from find_more_leads import derive_email_from_company, domain_for_company

    for company in ("glean", "dremio", "scale ai", "airbnb", "snowflake",
                    "hex technologies", "unknown company xyz"):
        assert derive_email_from_company(company) is None, (
            f"derive_email_from_company({company!r}) guessed an address "
            f"instead of returning None"
        )

    # The domain itself is still knowable — that's what the enricher
    # probes to find a published address.
    assert domain_for_company("glean") == "glean.com"
    assert domain_for_company("unknown company xyz") is None


def test_derive_email_never_guesses():
    """derive_email(company, url) must not synthesize careers@<domain>."""
    from find_more_leads import derive_email

    assert derive_email("Acme", "https://www.acme.com/jobs/123") is None
    assert derive_email("Glean", "https://jobs.glean.com/123") is None
    assert derive_email("Acme", "not a url") is None


def test_emit_curated_emits_no_email():
    """find_clients.emit_curated() must not synthesize careers@<domain>.

    These leads used to be created with a guessed address for every
    company in the curated AI-native list — 103 of them.
    """
    from find_clients import emit_curated

    leads = emit_curated()
    assert leads, "expected the curated list to produce leads"
    for lead in leads:
        assert not lead.get("contact_email"), (
            f"emit_curated() produced a guessed address "
            f"{lead.get('contact_email')!r} for {lead.get('company')}"
        )
        # It should still point at the company's careers page so the
        # enricher can find a published address.
        assert lead.get("source_url", "").startswith("https://")


def test_no_pending_lead_carries_a_guessed_prefix():
    """No pending lead may hold an address we guessed.

    GUESSED_EMAIL_PREFIXES lists the prefixes the pipeline itself
    derives. A pending lead carrying one is an address that was never
    checked against anything the company published.
    """
    from db.lead_store import get_cursor
    from refine_pipeline import GUESSED_EMAIL_PREFIXES

    with get_cursor() as cur:
        cur.execute("""
            SELECT id, company, contact_email FROM leads
            WHERE status = 'pending'
              AND contact_email IS NOT NULL
              AND contact_email != ''
        """)
        rows = cur.fetchall()

    bad = []
    for r in rows:
        prefix = r["contact_email"].split("@")[0].lower()
        if prefix in GUESSED_EMAIL_PREFIXES:
            bad.append((r["id"], r["company"], r["contact_email"]))

    assert not bad, (
        "pending leads still carry guessed addresses (these would be "
        "mailed):\n  " + "\n  ".join(f"#{i} {c} -> {e}" for i, c, e in bad)
    )


if __name__ == "__main__":
    print("🧪 test_no_guessed_emails")
    test_derive_email_from_company_never_guesses()
    print("  ✓ derive_email_from_company never guesses")
    test_derive_email_never_guesses()
    print("  ✓ derive_email never guesses")
    test_emit_curated_emits_no_email()
    print("  ✓ emit_curated emits no address")
    test_no_pending_lead_carries_a_guessed_prefix()
    print("  ✓ no pending lead carries a guessed address")
    print("  ✅ all passed")
