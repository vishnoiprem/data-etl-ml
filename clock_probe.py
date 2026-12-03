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
    if not src.is_dir():
        return names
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
    if src.is_dir() and str(src) not in sys.path:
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

    # The project's own test helpers are patched too, so a fixture that
    # reads the wall clock reads the same clock as the code it is
    # testing. They are not imported by name here: the test directory
    # has to stay off `sys.path`, because a test file called `app.py`
    # or `config.py` would then shadow the project's own module of
    # that name. They are patched by file path instead, once the test
    # runner has imported them.
    patched.extend(_patch_by_path(target, (src, src.parent / "tests")))

    return patched


def _patch_by_path(
    target: datetime.date, roots: tuple[Path, ...]
) -> list[str]:
    """Patch every already-imported module that lives under `roots`.

    A module is patched when the file it came from is inside one of
    the directories, so the project's own source and its own test
    helpers are moved together. Modules from elsewhere are left alone.

    Two copies of the same file can be loaded under different module
    names -- pytest imports a project's `conftest.py` under its own
    rules, and it can produce a second copy of it. Patching by file
    path reaches every copy, whichever name it was given.
    """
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

    resolved = []
    for root in roots:
        if not root.is_dir():
            continue
        try:
            resolved.append(root.resolve())
        except OSError:
            continue

    touched: list[str] = []
    for name, module in list(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if not origin:
            continue
        try:
            path = Path(origin).resolve()
        except OSError:
            continue
        if not any(
            path == root or root in path.parents for root in resolved
        ):
            continue
        if hasattr(module, "date"):
            module.date = _FakeDate
        if hasattr(module, "datetime"):
            module.datetime = _FakeDatetime
        touched.append(name)
    return touched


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

    # pytest imports the project's test helpers itself, and it may do
    # so under a different module name than the one this script would
    # have used. Re-running the patch once pytest has collected reaches
    # every copy of the project's own files, whichever name each one
    # was given.
    class _MoveClockPlugin:
        """Re-patch the project's own modules after pytest collects."""

        def pytest_collection_finish(self, session):
            move_clock(target, src)

    return pytest.main(args, plugins=[_MoveClockPlugin()])


if __name__ == "__main__":
    raise SystemExit(main())
