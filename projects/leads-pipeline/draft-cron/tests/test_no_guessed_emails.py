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


def test_no_pending_lead_carries_an_unverified_address():
    """No pending lead may hold an address we never verified.

    The prefix says nothing: `hello@writer.com` and
    `info@confluent.io` are addresses the companies publish, while
    `careers@redis.com` was a guess. What separates them is
    state/verified_emails.py — the provenance record of addresses
    confirmed on a company-controlled page.

    A pending lead whose address is not in that record would be mailed
    on the strength of a guess, which is exactly how the sender
    reputation got burned.
    """
    from db.lead_store import get_cursor
    from state.verified_emails import is_verified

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
        if not is_verified(r["contact_email"]):
            bad.append((r["id"], r["company"], r["contact_email"]))

    assert not bad, (
        "pending leads carry addresses we never verified (these would be "
        "mailed on a guess):\n  "
        + "\n  ".join(f"#{i} {c} -> {e}" for i, c, e in bad)
    )


def test_no_lead_in_any_status_carries_an_unverified_address():
    """No lead, in ANY status, may hold an address we never verified.

    The pending-only check above covers what gets mailed today. This one
    covers the latent risk: a lead that is currently `failed` or `bounced`
    still holds its old address in the row, and a one-line change to a
    SELECT that stops filtering on status would mail it.

    That is not hypothetical. These 58 failed leads carried 29 unverified
    addresses — including `careers@forms.gle` (a Google Form URL used as
    a mailbox), `%sn@quora.com` (a malformed placeholder) and
    `git@hf.co` (a git protocol address, not a mailbox at all). None
    could have been delivered, and none should have been sitting in the
    table looking like a real contact.

    The address is cleared; `source_url` is kept so the lead stays
    traceable to the posting it came from.
    """
    from db.lead_store import get_cursor
    from state.verified_emails import is_verified

    with get_cursor() as cur:
        cur.execute("""
            SELECT id, company, status, contact_email FROM leads
            WHERE contact_email IS NOT NULL
              AND contact_email != ''
        """)
        rows = cur.fetchall()

    bad = []
    for r in rows:
        if not is_verified(r["contact_email"]):
            bad.append((r["id"], r["company"], r["status"], r["contact_email"]))

    assert not bad, (
        "leads hold addresses that were never verified — even a non-pending "
        "lead can be mailed if a query forgets to filter on status:\n  "
        + "\n  ".join(f"#{i} {c} [{st}] -> {e}" for i, c, st, e in bad)
    )


def test_every_verified_address_has_evidence():
    """Each verified address must name the page that publishes it.

    Without evidence, the list is just a list of addresses someone liked
    the look of. The URL is what makes it provenance — it is what a
    reviewer opens to check the address is really published.
    """
    from state.verified_emails import VERIFIED

    no_evidence = [em for em, url in VERIFIED.items() if not url.strip()]
    not_a_url = [
        em for em, url in VERIFIED.items()
        if url.strip() and not url.startswith(("http://", "https://"))
    ]

    assert not no_evidence, (
        "verified addresses with no publishing page:\n  "
        + "\n  ".join(sorted(no_evidence))
    )
    assert not not_a_url, (
        "verified addresses whose evidence is not a URL:\n  "
        + "\n  ".join(sorted(not_a_url))
    )


def test_verified_list_has_no_duplicate_keys():
    """The verified list must not contain the same address twice.

    A duplicate key in a dict literal is silently collapsed — the second
    entry is just dropped, so the count stays wrong and the reviewer
    sees a line that looks like it records something it does not. This
    actually happened: `support@fiddler.ai` was pasted in twice.

    Comparing the literal's source lines catches it before Python does.
    """
    import re
    from state.verified_emails import VERIFIED

    src = Path(__file__).resolve().parent.parent / "state" / "verified_emails.py"
    text = src.read_text()
    keys = re.findall(r'^\s*"([^"]+)":\s*"https?://', text, re.M)

    dupes = sorted({k for k in keys if keys.count(k) > 1})
    assert not dupes, (
        "duplicate keys in the verified list (the later one is silently "
        f"dropped by Python):\n  " + "\n  ".join(dupes)
    )
    assert len(keys) == len(VERIFIED), (
        f"the source has {len(keys)} entries but the dict has "
        f"{len(VERIFIED)} — some were collapsed as duplicates"
    )


def test_verified_addresses_are_deliverable():
    """A published address is not the same as a deliverable one.

    Lavender publishes both `team@lavender.ai` and `team@lavender.com`
    on the same privacy page — but `lavender.com` has no MX records at
    all, so mail there hard-bounces exactly like a guess. We keep the
    `.ai` address, which is in the page's `mailto:` link and has
    working MX.

    So "the company wrote it down" is not sufficient. The domain has to
    accept mail. `can_send_to()` ends in an MX probe, which is exactly
    the check that catches this — so run it over the whole verified list.
    """
    from lib.email_guard import can_send_to
    from state.verified_emails import VERIFIED

    undeliverable = []
    for em in sorted(VERIFIED):
        ok, reason = can_send_to(em)
        if not ok:
            undeliverable.append((em, reason))

    assert not undeliverable, (
        "verified addresses whose domain does not accept mail — these "
        "would hard-bounce:\n  "
        + "\n  ".join(f"{em}  ({reason})" for em, reason in undeliverable)
    )


def test_send_path_will_not_mail_an_unverified_address():
    """The send path itself must refuse an unverified address.
    The DB check above catches the current state; this catches the
    future. If a lead somehow holds an address we never verified, the
    send path must skip it rather than mail it.
    """
    import autopilot

    # An address nobody published.
    fake = "definitely-not-verified@totally-not-a-real-domain.invalid"
    called = []
    original = autopilot._send_one
    autopilot._send_one = lambda lead: called.append(lead)
    try:
        from db.lead_store import get_cursor
        with get_cursor() as cur:
            cur.execute("""
                SELECT id FROM leads
                WHERE status='pending' AND contact_email IS NOT NULL
                LIMIT 1
            """)
            row = cur.fetchone()
            if not row:
                print("  (no pending lead to test with — skipping)")
                return
            lead_id = row["id"]
            cur.execute(
                "UPDATE leads SET contact_email=%s WHERE id=%s",
                (fake, lead_id),
            )
        try:
            autopilot.send_queued_emails(max_emails=50, dry=False,
                                        mode="pitch_pod")
        finally:
            from db.lead_store import get_cursor
            with get_cursor() as cur:
                cur.execute(
                    "UPDATE leads SET contact_email=NULL WHERE id=%s",
                    (lead_id,),
                )
    finally:
        autopilot._send_one = original

    assert not any(
        l.get("contact_email", "").lower() == fake for l in called
    ), f"the send path mailed the unverified address {fake}"


if __name__ == "__main__":
    print("🧪 test_no_guessed_emails")
    test_derive_email_from_company_never_guesses()
    print("  ✓ derive_email_from_company never guesses")
    test_derive_email_never_guesses()
    print("  ✓ derive_email never guesses")
    test_emit_curated_emits_no_email()
    print("  ✓ emit_curated emits no address")
    test_no_pending_lead_carries_an_unverified_address()
    print("  ✓ every pending lead carries a verified address")
    test_no_lead_in_any_status_carries_an_unverified_address()
    print("  ✓ no lead in any status carries an unverified address")
    test_every_verified_address_has_evidence()
    print("  ✓ every verified address names the page that publishes it")
    test_verified_list_has_no_duplicate_keys()
    print("  ✓ the verified list has no duplicate keys")
    test_verified_addresses_are_deliverable()
    print("  ✓ every verified address is deliverable (MX resolves)")
    test_send_path_will_not_mail_an_unverified_address()
    print("  ✓ the send path refuses an unverified address")
    print("  ✅ all passed")
