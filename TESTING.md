# Testing every project

One command, every project, one number at the end.

```
python3 test_all_projects.py
```

That is the whole thing. It finds every project under `projects/` that has
a `tests/` directory, runs each one's suite on its own, and prints the pass
rate across the lot.

```
================================================================================
  EVERY PROJECT, TESTED
================================================================================

  ok   supplier-scorecard           64 passed in   0.8s
  ok   spend-audit                   55 passed in   0.6s
  ...
  ok   tech-trend-radar             212 passed in 149.2s

----------------------------------------------------------------------
  projects   40 ok, 0 failed, 0 empty, 0 could not run
  tests      3553 passed, 0 failed, 0 skipped, 0 errored
  pass rate  100.00%  (3553 of 3553)

  every project's tests pass
```

The exit status is 0 when everything passed and 1 when something did not,
so it drops straight into CI without any extra work.

## What "simple" means here

- **One command.** No arguments, no flags, no setup.
- **One number.** The pass rate, at the bottom.
- **The failing project named.** Not a wall of pytest output — the
  project, what went wrong, and the command to run it on its own.
- **No dependencies.** It uses the `python3` already on the machine and
  `pytest`, which every project already needs.

## The options

| | |
|---|---|
| `python3 test_all_projects.py` | every project |
| `python3 test_all_projects.py supplier` | only projects whose name contains `supplier` |
| `python3 test_all_projects.py -v` | show each project's full pytest output |
| `python3 test_all_projects.py --json` | the results as JSON, for CI |
| `python3 test_all_projects.py --check-clock` | every project, with the clock set to tomorrow |
| `python3 test_all_projects.py --clock 2027-03-15` | every project, with the clock set to that date |

## The clock

A test that depends on today's date is a time bomb. It passes today, fails
tomorrow, and the failure looks like a bug in the code rather than a bug in
the test. The date it was written on is buried in the test file and nothing
says it.

That happened here. `chargeback-defender` built its dates around
`2026-11-30`, which was the day it was written, and the suite broke the
moment the calendar rolled over. The fix was to pin the clock in the
project's `conftest.py` and derive every test date from that one place.

`--check-clock` runs every project with the clock moved a day forward, so
the next one is caught now rather than tomorrow. It is a slow run — it
doubles the time of the sweep — so it is not part of the default. Run it
before a commit that touches a project whose tests talk about dates.

`--clock` sets the date outright, and `--clock-offset N` sets it N days
from now. A day is the useful offset: it catches a hardcoded date, and it
leaves a recency window — measured in hours — with fixtures that still
make sense.

## Why the projects are run one at a time

Each project is a separate thing with its own `pytest.ini`, its own `src/`
layout, and its own package name. Running them all in one pytest process
would put thirty unrelated packages on one `sys.path` and let project A's
`model.py` shadow project B's. Running them separately means each suite
sees exactly what it would see on its own, and a failure is unambiguously
that project's failure.

It is also slower, and that is the trade. Most suites take under a second;
the slow ones are the AI projects that load models — `tech-trend-radar`
takes about two and a half minutes and `trade-sourcing-ai` about a minute
and a half.

## The root `pytest.ini`

The repository root has a `pytest.ini` that points at `tests/` only. Without
it, a bare `pytest` at the root would try to collect all thirty-three
projects into one process — the shadowing problem above, and a great deal
slower.

```
pytest -q                       # the root suite, which tests the runner
python3 test_all_projects.py    # every project
```

## A note on the pass rate

The pass rate says the suites pass. It does not say the projects are
correct — a suite that passes proves nothing about the code, which is why
every project also ships a `check_*_regressions.py` that puts each known
defect back and checks the suite catches it.

The two together are the real answer:

- **the runner** says nothing is broken
- **the regression scripts** say the tests would notice if it were

Run one project fully with:

```
cd projects/supplier-scorecard
make test
make regressions
make readme
```

## The runner has its own tests

The runner is the thing that says whether the whole set is healthy, so it
is tested like anything else — `tests/test_test_all_projects.py`, 26
tests, including four that **break a real project on purpose** and check
the runner notices:

- a broken project is reported as broken
- a broken project gives a failing exit status
- a broken project lowers the pass rate
- a broken project is named in the list of what to fix

A runner that only ever says "pass" is exactly the thing that must not
happen, so it is checked rather than assumed.

```
$ python3 check_runner_regressions.py
10 of 10 defects are guarded by a test
```
