"""Smoke test: every diagram helper in course_tools must render without error.

Run:  python test_diagrams.py
It writes each diagram to ./diagrams/ so you can eyeball them.
"""

import pathlib
import warnings

warnings.filterwarnings("ignore")

import course_tools as ct

OUT = pathlib.Path(__file__).resolve().parent / "diagrams"
OUT.mkdir(exist_ok=True)

failures = []
for name in ct.__all__:
    fn = getattr(ct, name)
    try:
        fig = fn()
        fig.savefig(OUT / f"{name}.png", bbox_inches="tight")
        print(f"OK   {name}")
    except Exception as e:  # noqa: BLE001
        failures.append((name, e))
        print(f"FAIL {name}: {type(e).__name__}: {e}")

print()
if failures:
    print(f"{len(failures)} diagram(s) failed")
    raise SystemExit(1)
print(f"all {len(ct.__all__)} diagrams rendered")
