"""Move the clock, so a test that depends on today's date is caught.

A project whose tests read the real clock is a time bomb. It passes
today, fails tomorrow, and the failure looks like a real bug in the
code rather than a bug in the test. The date it was written on is
buried in the test file and nothing says it.

This module moves the clock in a project's own modules only, so the
tests run as if it were another day. `date.today`, `datetime.now` and
`datetime.utcnow` are replaced in every module the project ships.

It is deliberately not freezegun. freezegun freezes the whole
interpreter, which breaks pandas-based projects with a C-extension
error that has nothing to do with the date. Patching the project's
own modules is enough to catch the time bombs, and it breaks nothing
else.

Run it directly:

    python clock_probe.py 2026-12-01 -q
"""

from __future__ import annotations

import datetime
import importlib
import sys
from pathlib import Path


def _module_names(src: Path) -> list[str]:
    """Every module the project ships, as importable names."""
    names: list[str] = []
    for package in sorted(p for p in src.iterdir() if p.is_dir()):
        if not (package / "__init__.py").exists():
            continue
        names.append(package.name)
        for path in package.rglob("*.py"):
            parts = list(path.relative_to(src).with_suffix("").parts)
            if parts[-1] == "__init__":
                parts.pop()
            names.append(".".join(parts))
    return sorted(set(names))


def move_clock(target: datetime.date, src: Path) -> list[str]:
    """Move the clock in every module under `src`.

    Returns the modules that were patched, so the caller can say how
    many there were.
    """
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

    patched: list[str] = []

    class _FakeDate(datetime.date):
        @classmethod
        def today(cls) -> datetime.date:
            return target

    class _FakeDatetime(datetime.datetime):
        @classmethod
        def now(cls, tz=None) -> datetime.datetime:
            stamp = datetime.datetime.combine(target, datetime.time.min)
            if tz is not None:
                stamp = stamp.replace(tzinfo=tz)
            return stamp

        @classmethod
        def utcnow(cls) -> datetime.datetime:
            return cls.now()

    for name in _module_names(src):
        try:
            module = importlib.import_module(name)
        except Exception:
            continue
        if hasattr(module, "date"):
            module.date = _FakeDate
            patched.append(name)
        if hasattr(module, "datetime"):
            module.datetime = _FakeDatetime
            if name not in patched:
                patched.append(name)

    return patched


def main() -> int:
    import pytest

    if len(sys.argv) < 2:
        print("usage: clock_probe.py YYYY-MM-DD [pytest args...]")
        return 2

    target = datetime.date.fromisoformat(sys.argv[1])
    args = sys.argv[2:] or ["-q"]

    project = Path.cwd()
    src = project / "src"
    if src.is_dir():
        sys.path.insert(0, str(src))
        move_clock(target, src)

    return pytest.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
