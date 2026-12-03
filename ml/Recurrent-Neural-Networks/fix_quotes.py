#!/usr/bin/env python3
"""
fix_quotes.py — repair the two quoting artefacts that keep breaking the build.

`build_notebooks.py` stores each notebook cell as a big triple-quoted Python
string. Two things go wrong when that file is edited by hand or by a tool
that rewrites it:

1. A docstring *inside* a cell gets written as ``\\"\\"\\"text\\"\\"\\"``.
   Inside an outer ``\"\"\"...\"\"\"`` literal that terminates the outer
   string early, so the rest of the file is parsed as code and you get a
   confusing "unterminated string literal" error far from the real cause.

2. A closing ``\"\"\"`` gets truncated to a single ``"``. Same effect: the
   outer string never closes.

Both are mechanical to fix, so we fix them here rather than by hand each
time. Run:

    python fix_quotes.py

It rewrites build_notebooks.py in place and reports what it changed.
"""

from __future__ import annotations

import pathlib

HERE = pathlib.Path(__file__).resolve().parent
TARGET = HERE / "build_notebooks.py"


def fix(src: str) -> tuple[str, int, int]:
    """Return (fixed source, number of triple-quote fixes, number of lone-quote fixes)."""
    # 1. Escaped triple quotes -> ''' which is safe inside a \"\"\" literal.
    triple_fixes = src.count('\\"\\"\\"')
    src = src.replace('\\"\\"\\"', "'''")

    # 2. A line that is nothing but a single double quote should be \"\"\".
    lines = src.split("\n")
    lone_fixes = 0
    for i, line in enumerate(lines):
        if line.strip() == '"':
            lines[i] = '"""'
            lone_fixes += 1
    src = "\n".join(lines)

    return src, triple_fixes, lone_fixes


def main() -> int:
    if not TARGET.exists():
        print(f"not found: {TARGET}")
        return 1

    original = TARGET.read_text()
    fixed, triple_fixes, lone_fixes = fix(original)

    if fixed == original:
        print("nothing to fix")
        return 0

    TARGET.write_text(fixed)
    print(f"fixed {triple_fixes} escaped triple-quote group(s)")
    print(f"fixed {lone_fixes} truncated closing quote(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
