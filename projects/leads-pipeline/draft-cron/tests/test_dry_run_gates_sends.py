"""
tests/test_dry_run_gates_sends.py — DRY_RUN in .env must actually stop sends.

Run:  python3 -m tests.test_dry_run_gates_sends

Why this matters: .env has carried DRY_RUN=true for the whole life of the
project, but nothing read it. Only the --dry CLI flag gated sends, and
the shell drivers call `autopilot.py --email` without --dry:

    auto_loop.sh:122      "$PY" "$HERE/autopilot.py" --email --max-emails 10 ...
    run_12h_cycle.sh:41   "$PY" "$HERE/autopilot.py" --email --mode "$MODE" ...

So DRY_RUN=true was protecting nothing. With guessed careers@ addresses
in the queue, running either script would have mailed every one of them —
the exact behaviour that got the Gmail account throttled at a 27.3%
bounce rate.

DRY_RUN is the master kill switch: when it is on, nothing sends, no
matter what flags a caller passes.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DRAFTS = HERE.parent
sys.path.insert(0, str(DRAFTS))


def test_dry_run_defaults_to_on():
    """DRY_RUN must default to True — a missing/unreadable setting must
    never mean "send for real"."""
    import os
    import importlib

    import autopilot
    importlib.reload(autopilot)
    # .env in this repo sets DRY_RUN=true, so the loaded value is True.
    assert autopilot.DRY_RUN is True, (
        f"expected DRY_RUN=True from .env, got {autopilot.DRY_RUN!r}"
    )

    # And with the env var absent it must still default to on.
    saved = os.environ.pop("DRY_RUN", None)
    try:
        importlib.reload(autopilot)
        assert autopilot.DRY_RUN is True, (
            "DRY_RUN must default to True when unset — a missing setting "
            "must never silently enable real sends"
        )
    finally:
        if saved is not None:
            os.environ["DRY_RUN"] = saved
        importlib.reload(autopilot)


def test_send_queued_emails_forces_dry_when_dry_run_on():
    """With DRY_RUN on, send_queued_emails(dry=False) must not send."""
    import autopilot

    assert autopilot.DRY_RUN is True

    # Monkeypatch the actual send so we can detect if it is called.
    calls = []
    original = autopilot._send_one
    autopilot._send_one = lambda lead: calls.append(lead)
    try:
        sent, failed, bounced = autopilot.send_queued_emails(
            max_emails=5, dry=False, mode="pitch_pod"
        )
    finally:
        autopilot._send_one = original

    assert not calls, (
        f"send_queued_emails called _send_one {len(calls)} time(s) "
        f"despite DRY_RUN=true — real sends must be impossible"
    )


def test_send_followups_respects_dry_run():
    """bin/send_followups.py must also honour DRY_RUN."""
    import os
    import subprocess

    env = dict(os.environ)
    env["DRY_RUN"] = "true"
    env["PYTHONPATH"] = str(DRAFTS)

    r = subprocess.run(
        [sys.executable, str(DRAFTS / "bin" / "send_followups.py"), "--max", "1"],
        capture_output=True, text=True, env=env, cwd=str(DRAFTS), timeout=120,
    )
    assert "DRY_RUN=true" in (r.stdout + r.stderr), (
        "send_followups.py did not report that DRY_RUN blocked it — "
        f"stdout was:\n{r.stdout}\nstderr:\n{r.stderr}"
    )


if __name__ == "__main__":
    print("🧪 test_dry_run_gates_sends")
    test_dry_run_defaults_to_on()
    print("  ✓ DRY_RUN defaults to on")
    test_send_queued_emails_forces_dry_when_dry_run_on()
    print("  ✓ send_queued_emails cannot send while DRY_RUN is on")
    test_send_followups_respects_dry_run()
    print("  ✓ send_followups.py honours DRY_RUN")
    print("  ✅ all passed")
