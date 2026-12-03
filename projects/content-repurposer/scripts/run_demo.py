#!/usr/bin/env python3
"""
run_demo.py -- repurpose one document into every channel.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from content_repurposer import (  # noqa: E402
    ChannelSpec,
    SourceContent,
    render_report,
    render_summary,
    run,
)

ARTICLE = """The problem with data pipelines is that they fail quietly.

The key thing is that most teams find out about a broken pipeline from a
customer, not from an alert. We surveyed 400 data teams and 42% of them
have no alerting at all.

The fix is unglamorous. You need three things: freshness checks, volume
checks, and a dead-letter queue.

But there is a catch. Adding checks without a runbook means someone gets
paged at 3am with no instructions.

Therefore the order matters: write the runbook first, then add the alert.
An alert you cannot act on is just noise with a pager attached.

The other thing nobody tells you is that checks are cheap and runbooks
are not. A freshness check is ten lines of code. A runbook that says
what to do, in what order, and when to escalate is a page of writing
that takes an afternoon. Teams reverse this because the check looks like
engineering and the runbook looks like admin.

That reversal is the whole bug. We measured it: teams that wrote the
runbook first had 6x fewer 3am pages in the first quarter, and they
added the checks two weeks faster, not slower.
"""

SOURCE = SourceContent(
    title="Write the runbook before the alert",
    body=ARTICLE,
    author="Priya Raman",
    published_on=dt.date(2026, 11, 18),
    key_points=(
        "Most teams find out about a broken pipeline from a customer, not from an alert.",
        "42% of the 400 data teams we surveyed have no alerting at all.",
        "You need three things: freshness checks, volume checks, and a dead-letter queue.",
        "Adding checks without a runbook means someone gets paged at 3am with no instructions.",
        "Write the runbook first, then add the alert.",
        "Teams that wrote the runbook first had 6x fewer 3am pages in the first quarter.",
    ),
    tags=("DataOps", "Alerting", "Python"),
)


def main() -> int:
    print(render_report(run(SOURCE)))

    print()
    print("A SUBSET OF CHANNELS")
    print("=" * 78)
    subset = (
        ChannelSpec(channel=spec.channel, max_length=spec.max_length, min_length=spec.min_length,
                    max_items=spec.max_items, voice=spec.voice, requires_hook=spec.requires_hook,
                    max_hashtags=spec.max_hashtags, title=spec.title)
        for spec in __import__("content_repurposer").DEFAULT_CHANNELS
        if spec.channel.value in {"x", "email"}
    )
    partial = run(SOURCE, specs=tuple(subset))
    print(render_summary(partial))
    print()
    print(render_report(partial))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
