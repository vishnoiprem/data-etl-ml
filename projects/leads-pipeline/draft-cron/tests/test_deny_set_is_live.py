"""Regression test: find_more_leads.BOUNCE_DENY must be the LIVE store set.

Before 2026-11-29, find_more_leads.py did:

    BOUNCE_DENY = { ...seed... }
    BOUNCE_DENY |= _PERSISTED_DENY      # snapshot copy, taken once at import

That made the module's set a *copy*. Any domain denied later through
state.bounce_deny_store (by check_bounces, by refine_pipeline, or by another
process) was invisible to find_more_leads -- so the pipeline would keep
mailing a domain the guard had already denied.

This test asserts the module's set is the same object as the store's, and that
additions and removals both propagate.
"""

import importlib


def test_find_more_leads_uses_live_store_set():
    from state import bounce_deny_store as bds

    # Re-import fresh so we get the module-level wiring, not a cached copy
    # from another test's import.
    import find_more_leads

    importlib.reload(find_more_leads)

    assert find_more_leads.BOUNCE_DENY is bds.BOUNCE_DENY, (
        "find_more_leads.BOUNCE_DENY must be the same object as the store's "
        "live set, not a snapshot copy"
    )


def test_additions_propagate_to_find_more_leads():
    from state import bounce_deny_store as bds
    import find_more_leads

    importlib.reload(find_more_leads)

    probe = "live-set-propagation-test.example.org"
    bds.add(probe)
    try:
        assert probe in find_more_leads.BOUNCE_DENY, (
            "a domain denied in the store must be visible to find_more_leads"
        )
    finally:
        bds.remove(probe)


def test_removals_propagate_to_find_more_leads():
    from state import bounce_deny_store as bds
    import find_more_leads

    importlib.reload(find_more_leads)

    probe = "live-set-removal-test.example.org"
    bds.add(probe)
    assert probe in find_more_leads.BOUNCE_DENY
    bds.remove(probe)
    assert probe not in find_more_leads.BOUNCE_DENY, (
        "a domain removed from the store must disappear from find_more_leads "
        "too -- otherwise a stale copy keeps a domain denied forever"
    )


def test_seed_domains_remain_denied():
    import find_more_leads

    importlib.reload(find_more_leads)

    # The hardcoded seed must still be present after the live-set wiring.
    for dom in ("anthropic.com", "hex.tech", "toggl.com"):
        assert dom in find_more_leads.BOUNCE_DENY, (
            f"seed domain {dom} missing from find_more_leads.BOUNCE_DENY"
        )
