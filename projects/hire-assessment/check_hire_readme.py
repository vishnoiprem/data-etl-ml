"""Check that the README quotes the demo's own output.

A README with made-up numbers in it is worse than no README, so every
block of output in it has to be exactly what the demo prints.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
README = HERE / "README.md"


def main() -> int:
    demo = subprocess.run(
        [sys.executable, "scripts/run_demo.py"],
        cwd=HERE,
        capture_output=True,
        text=True,
    )
    if demo.returncode != 0:
        print("the demo did not run")
        print(demo.stderr)
        return 1

    readme = README.read_text()
    # The fence may carry a language tag, so the opening fence is
    # matched with or without one.
    blocks = re.findall(r"```(?:[a-z]*)\n(.*?)```", readme, re.S)

    problems = 0
    checked = 0
    for block in blocks:
        text = block.rstrip("\n")
        # A block of report output. The rule line across the top, or
        # the indented lines a report wraps its sentences into.
        is_output = "====" in text or text.startswith("  Days ") or text.startswith("    - ")
        if not is_output:
            continue
        checked += 1
        if text not in demo.stdout:
            print("the README shows output the demo does not print:")
            for line in text.splitlines()[:6]:
                print(f"    {line}")
            print()
            problems += 1

    print(f"checked {len(blocks)} block(s) in the README")
    print(f"{checked} of them are report output")
    if problems:
        print(f"{problems} block(s) do not match the demo")
        return 1
    print("every output block in the README is what the demo prints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
