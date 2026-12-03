"""Regression tests for bounce deny-list keying.

Two bugs fixed 2026-11-29:

1. check_bounces.mark_bounced() only added the bounced domain to the deny
   list when the address matched a lead row. A bounce for an address we no
   longer track never entered the deny list, so the pipeline would keep
   attempting it and burn daily send quota.

2. refine_pipeline.dedup_and_deny() keyed the deny list by the raw domain,
   while every other site (and email_guard.can_send_to itself) keys by
   registrable domain. A bounce at mail.example.com added
   "mail.example.com" while the guard checks "example.com" -- the deny
   never took effect.
"""

import pytest


def test_unknown_bounce_still_denies_domain(monkeypatch):
    """A bounce with no matching lead row must still deny the domain."""
    from state import bounce_deny_store as bds

    added = []
    monkeypatch.setattr(bds, "add", lambda d: added.append(d) or True)

    import check_bounces

    counts = check_bounces.mark_bounced(
        {"nobody@unknown-bounce-test.com": "Address not found"}
    )

    assert counts["unknown"] == 1, "address should be reported as unknown"
    assert "unknown-bounce-test.com" in added, (
        "deny-list add must happen even when no lead row matched"
    )


def test_unknown_bounce_uses_registrable_domain(monkeypatch):
    """The deny key must be the registrable domain, not the raw host."""
    from state import bounce_deny_store as bds

    added = []
    monkeypatch.setattr(bds, "add", lambda d: added.append(d) or True)

    import check_bounces

    check_bounces.mark_bounced({"a@b.mail.unknown-bounce-test.com": "nope"})

    assert added == ["unknown-bounce-test.com"], (
        f"expected registrable domain key, got {added}"
    )


def test_dedup_and_deny_keys_by_registrable_domain(monkeypatch):
    """refine_pipeline must deny the registrable domain for a subdomain bounce."""
    from state import bounce_deny_store as bds

    added = []
    monkeypatch.setattr(bds, "add", lambda d: added.append(d) or True)

    import refine_pipeline

    class FakeRow(dict):
        pass

    class FakeCursor:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a, **k):
            return None

        def fetchall(self):
            # A bounced lead whose address is a subdomain of example.com
            return [FakeRow({"domain": "mail.regtest-xyz.com", "count": 1})]

    monkeypatch.setattr(
        refine_pipeline, "get_cursor", lambda: FakeCursor(), raising=False
    )
    monkeypatch.setattr("db.lead_store.get_cursor", lambda: FakeCursor())

    refine_pipeline.dedup_and_deny(verbose=False)

    assert added == ["regtest-xyz.com"], (
        f"expected registrable domain key, got {added}"
    )
    assert "mail.regtest-xyz.com" not in added, (
        "raw domain must not be used as the deny key"
    )
