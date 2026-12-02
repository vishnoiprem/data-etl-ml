"""Execute every course notebook end to end.

A notebook that looks right but crashes on the third cell is worse than no
notebook at all, so this runs them all and reports which ones fail.

Usage:
    python test_notebooks.py            # run every notebook
    python test_notebooks.py 04 05      # run only notebooks whose name starts 04/05

Each notebook runs in its own process so a crash in one cannot affect
another, and so memory is released between runs.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent

# The interpreter that has TensorFlow etc. installed.
PY = HERE.parent.parent / ".venv" / "bin" / "python"


def run_one(path: pathlib.Path, timeout: int = 900) -> tuple[bool, str, float]:
    """Execute a notebook with nbconvert. Returns (ok, output, seconds)."""
    start = time.time()
    try:
        proc = subprocess.run(
            [
                str(PY),
                "-m",
                "jupyter",
                "nbconvert",
                "--to",
                "notebook",
                "--execute",
                "--stdout",
                f"--ExecutePreprocessor.timeout={timeout}",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=timeout + 120,
            cwd=str(HERE),
        )
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT after {timeout}s", time.time() - start

    elapsed = time.time() - start
    if proc.returncode != 0:
        return False, (proc.stderr or proc.stdout)[-4000:], elapsed
    return True, "", elapsed


def main() -> int:
    selectors = sys.argv[1:]
    notebooks = sorted(HERE.glob("*.ipynb"))
    if selectors:
        notebooks = [n for n in notebooks if any(n.name.startswith(s) for s in selectors)]

    if not notebooks:
        print("no notebooks found")
        return 1

    print(f"Running {len(notebooks)} notebook(s)\n")
    failures = []
    for nb in notebooks:
        print(f"  {nb.name} ... ", end="", flush=True)
        ok, out, secs = run_one(nb)
        if ok:
            print(f"OK ({secs:.0f}s)")
        else:
            print(f"FAILED ({secs:.0f}s)")
            failures.append((nb.name, out))

    print()
    if failures:
        for name, out in failures:
            print("=" * 70)
            print(f"FAILURE: {name}")
            print("=" * 70)
            print(out)
            print()
        print(f"{len(failures)}/{len(notebooks)} notebooks FAILED")
        return 1

    print(f"all {len(notebooks)} notebooks ran cleanly")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
