#!/usr/bin/env python3
"""
backfill_emails.py — For pending leads with no contact_email, look for one
the company actually publishes.

This used to derive f"careers@{domain}" from a known-domain map. That
was a guess, not a contact: most companies have no careers mailbox, and
mailing one is what got the sender account throttled at a 27.3% bounce
rate. The pipeline now verifies instead of guessing — we fetch the
company's own pages (careers, jobs, contact, about) and use an address
that appears there.

An address is only written if it was found on a page the company
controls. If nothing is published, the lead stays URL-only for manual
follow-up.

Idempotent. Skips companies whose domain is in BOUNCE_DENY. Respects
the (LOWER(company), LOWER(contact_email)) unique index.

Run:  python3 backfill_emails.py
       python3 backfill_emails.py --verbose
"""

import sys
import argparse
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))


def backfill(verbose=False, limit=500):
    from db.lead_store import get_cursor
    from state.bounce_deny_store import BOUNCE_DENY as PERSISTED_DENY
    from lib.email_guard import _reg_domain as _reg_domain
    from lib.email_guard import _reg_domain_from_host as _reg_domain_from_host
    from refine_pipeline import dedup_and_deny
    from autopilot import enrich_url_only_lead
    from find_more_leads import domain_for_company

    # First, refresh BOUNCE_DENY from current bounced leads (idempotent)
    dedup_and_deny(verbose=verbose)

    effective_deny = set(PERSISTED_DENY)

    count_updated = 0
    count_skipped_no_match = 0
    count_skipped_bounce_deny = 0
    count_skipped_collision = 0
    count_skipped_duplicate_company = 0

    # First pass: figure out which (company → email) pairs have multiple
    # pending-no-email leads. For those, only backfill the lowest id.
    with get_cursor() as cur:
        cur.execute("""
            SELECT id, company, source_url FROM leads
            WHERE status = 'pending'
              AND (contact_email IS NULL OR contact_email = '')
            ORDER BY id
            LIMIT %s
        """, (limit,))
        leads = [dict(r) for r in cur.fetchall()]

    # Group by company; only the lowest id wins
    by_company = {}
    for lead in leads:
        by_company.setdefault(lead["company"].lower(), []).append(lead)

    eligible = set()
    for ls in by_company.values():
        ls.sort(key=lambda l: l["id"])
        eligible.add(ls[0]["id"])
        if len(ls) > 1:
            count_skipped_duplicate_company += len(ls) - 1

    if verbose:
        print(f"  [backfill] candidates: {len(leads)}  "
              f"eligible: {len(eligible)}  "
              f"skipped (dup-company): {count_skipped_duplicate_company}")

    for lead in leads:
        if lead["id"] not in eligible:
            continue
        company = lead["company"]
        # Skip domains we already know bounce.
        dom = domain_for_company(company)
        if dom:
            reg = _reg_domain_from_host(dom)
            if reg and reg in effective_deny:
                count_skipped_bounce_deny += 1
                continue

        # Look for an address the company publishes on its own pages.
        # enrich_url_only_lead fetches the source page, then probes
        # /careers, /jobs, /hiring, /contact, /about on the company
        # domain. It only returns an address that appeared in the HTML.
        probe = {
            "company": company,
            "source_url": lead.get("source_url")
            or (f"https://{dom}/careers" if dom else None),
            "contact_email": None,
        }
        try:
            probe = enrich_url_only_lead(probe)
        except Exception as e:
            if verbose:
                print(f"  [backfill] #{lead['id']:3d} {company[:30]:30s} "
                      f"probe error: {e}")
            count_skipped_no_match += 1
            continue

        em = (probe.get("contact_email") or "").strip()
        if not em:
            count_skipped_no_match += 1
            continue

        # Never write an address on a domain we know bounces.
        em_reg = _reg_domain(em)
        if em_reg and em_reg in effective_deny:
            count_skipped_bounce_deny += 1
            continue

        # Check collision: same (company, email) on a different lead
        with get_cursor() as cur:
            cur.execute("""
                SELECT 1 FROM leads
                WHERE LOWER(company) = LOWER(%s)
                  AND LOWER(contact_email) = LOWER(%s)
                  AND id != %s
                LIMIT 1
            """, (company, em, lead["id"]))
            if cur.fetchone():
                count_skipped_collision += 1
                continue
            cur.execute("""
                UPDATE leads SET contact_email = %s, apply_method = 'email',
                                updated_at = NOW()
                WHERE id = %s AND status = 'pending'
            """, (em, lead["id"]))
        count_updated += 1
        if verbose:
            print(f"  [backfill] #{lead['id']:3d} {company[:30]:30s} → {em}")

    if verbose:
        print(f"  [backfill] updated={count_updated} "
              f"no_published_match={count_skipped_no_match} "
              f"deny={count_skipped_bounce_deny} "
              f"collision={count_skipped_collision} "
              f"dup_company={count_skipped_duplicate_company}")
    return count_updated


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", "-v", action="store_true")
    ap.add_argument("--limit", type=int, default=500)
    args = ap.parse_args()
    n = backfill(verbose=args.verbose, limit=args.limit)
    print(f"\nbackfill_emails: updated {n} leads")
    return 0


if __name__ == "__main__":
    sys.exit(main() or 0)
