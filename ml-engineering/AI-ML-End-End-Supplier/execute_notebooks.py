"""Execute every notebook in this course, end to end.

A notebook that looks right but crashes on the third cell is worse than no
notebook at all, so this runs them all and reports which ones fail.

Usage:
    python execute_notebooks.py            # run every notebook
    python execute_notebooks.py 03 04      # run only notebooks starting 03/04

Each notebook runs in its own process so a crash in one cannot affect
another, and so memory is released between runs.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent

# The interpreter that has the dependencies installed.
PY = HERE.parent.parent / ".env" / "bin" / "python"


def check_json(path: pathlib.Path) -> str | None:
    """Return the parse error if the notebook is not valid JSON."""
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return str(exc)
    return None


def run_one(path: pathlib.Path, timeout: int = 3600) -> tuple[bool, str, float]:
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
        notebooks = [n for n in notebooks if n.name[:2] in selectors]

    if not notebooks:
        print("no notebooks matched")
        return 1

    failures = []
    for notebook in notebooks:
        parse_error = check_json(notebook)
        if parse_error is not None:
            print(f"running {notebook.name} ...", flush=True)
            print(f"  FAILED -- invalid JSON: {parse_error}", flush=True)
            failures.append((notebook.name, parse_error))
            continue

        print(f"running {notebook.name} ...", flush=True)
        ok, output, elapsed = run_one(notebook)
        if ok:
            print(f"  OK ({elapsed:.1f}s)", flush=True)
        else:
            print(f"  FAILED ({elapsed:.1f}s)", flush=True)
            failures.append((notebook.name, output))

    print()
    if failures:
        for name, output in failures:
            print(f"===== {name} =====")
            print(output)
        print(f"{len(failures)} of {len(notebooks)} notebooks failed")
        return 1

    print(f"all {len(notebooks)} notebooks ran clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
