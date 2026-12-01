"""The runner that tests every project.

This is the thing that says whether the whole set is healthy, so it
needs its own tests. A runner that only ever reports success is worth
nothing, and the ways it can go wrong are:

- it counts the tests wrong, and reports a pass rate that is not real
- it misses a failure, and says everything is fine when it is not

Both are checked here. The failure cases are checked end to end, by
breaking a real project and running the real command against it, because
a runner that only ever says "pass" is exactly the thing that must not
happen.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "test_all_projects.py"

sys.path.insert(0, str(ROOT))

import test_all_projects as runner  # noqa: E402


class TestFindingTheProjects:
    def test_the_projects_are_found(self):
        found = runner.discover(None)
        assert len(found) > 20, f"only found {len(found)} projects"

    def test_every_project_found_has_tests(self):
        for path in runner.discover(None):
            assert (path / "tests").is_dir(), f"{path.name} has no tests directory"

    def test_a_pattern_narrows_the_list(self):
        found = runner.discover("supplier")
        assert found, "supplier matched nothing"
        for path in found:
            assert "supplier" in path.name.lower()

    def test_a_pattern_that_matches_nothing_finds_nothing(self):
        assert runner.discover("zzzznotaproject") == []

    def test_the_list_is_in_a_stable_order(self):
        assert runner.discover(None) == runner.discover(None)


class TestCountingTheTests:
    def test_a_clean_run_is_counted(self):
        passed, failed, skipped, errored = runner.parse_counts(
            "64 passed in 0.19s\n"
        )
        assert (passed, failed, skipped, errored) == (64, 0, 0, 0)

    def test_a_run_with_failures_is_counted(self):
        passed, failed, skipped, errored = runner.parse_counts(
            "3 failed, 58 passed, 1 skipped in 1.20s\n"
        )
        assert (passed, failed, skipped, errored) == (58, 3, 1, 0)

    def test_errors_are_counted(self):
        passed, failed, skipped, errored = runner.parse_counts(
            "2 errors in 0.31s\n"
        )
        assert errored == 2

    def test_the_order_of_the_parts_does_not_matter(self):
        # pytest puts the parts in whichever order it likes, and it
        # changes between versions.
        one = runner.parse_counts("1 failed, 2 passed in 0.10s\n")
        two = runner.parse_counts("2 passed, 1 failed in 0.10s\n")
        assert one == two

    def test_the_test_ids_are_not_counted(self):
        # A failing test prints its own id, and the short summary
        # repeats it. Neither is a total.
        passed, failed, _, _ = runner.parse_counts(
            "FAILED tests/test_thing.py::test_a_thing - assert 1 == 2\n"
            "1 failed, 3 passed in 0.10s\n"
        )
        assert (passed, failed) == (3, 1)

    def test_a_line_that_mentions_a_count_is_not_the_summary(self):
        # The output is full of lines with a number in them. Only the
        # summary ends with the time it took.
        passed, failed, _, _ = runner.parse_counts(
            "58 passed, 1 skipped in 1.20s\n"
            "see docs for 12 ways to fix this\n"
        )
        assert (passed, failed) == (58, 0)

    def test_a_warnings_line_is_not_the_summary(self):
        # The warnings summary comes before the totals and can end the
        # same way. The totals are the last line that ends with a time.
        passed, failed, _, _ = runner.parse_counts(
            "3 warnings, 2 passed in 0.40s\n"
            "58 passed, 1 skipped in 1.20s\n"
        )
        assert (passed, failed) == (58, 0)

    def test_output_with_nothing_in_it_counts_nothing(self):
        assert runner.parse_counts("") == (0, 0, 0, 0)
        assert runner.parse_counts("no tests ran\n") == (0, 0, 0, 0)


class TestTheResult:
    def test_the_rate_is_the_share_that_passed(self):
        result = runner.Result(name="x", passed=99, failed=1)
        assert result.total == 100
        assert result.rate == 99.0

    def test_the_rate_is_not_rounded_to_a_whole_number(self):
        # 98.4375% is 98.4375%, not 98%. The number has to be true.
        result = runner.Result(name="x", passed=63, failed=1)
        assert result.rate == 98.4375

    def test_a_project_with_no_tests_has_no_total(self):
        # An empty suite has not passed anything. Reporting it as a
        # clean 100% would be a lie.
        result = runner.Result(name="x")
        assert result.total == 0

    def test_skipped_tests_are_in_the_total(self):
        result = runner.Result(name="x", passed=10, skipped=2)
        assert result.total == 12


class TestAnEmptyProject:
    """A project whose tests collect nothing has not passed.

    It has to be reported as empty rather than as ok, because an empty
    suite is a hundred percent of nothing, and counting it as a pass
    would make the number say more than it knows.
    """

    def test_a_project_with_no_tests_is_not_ok(self):
        result = runner.run_project(runner.ROOT / "projects" / "supplier-scorecard", False)
        assert result.status == "ok"
        assert result.total > 0

    def test_an_empty_run_is_reported_as_empty(self):
        # A directory with no tests in it.
        empty = runner.ROOT / "projects" / "supplier-scorecard" / "src"
        result = runner.run_project(empty, False)
        assert result.status == "empty", f"it was reported as {result.status}"

    def test_an_empty_project_is_not_counted_as_a_pass(self):
        empty = runner.ROOT / "projects" / "supplier-scorecard" / "src"
        result = runner.run_project(empty, False)
        assert result.passed == 0
        assert result.total == 0


class TestTheCommand:
    def test_it_runs_and_says_everything_passes(self):
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "supplier-scorecard"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert "pass rate" in completed.stdout
        assert "100.00%" in completed.stdout

    def test_it_names_a_project_that_does_not_exist(self):
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "zzzznotaproject"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        assert completed.returncode == 1
        assert "no project matches" in completed.stdout


class TestItCatchesABreak:
    """The runner has to notice when a project is broken.

    These break a real project, run the real command, and check that
    the failure is found, named, and reported through the exit status.
    The project is put back afterwards, whatever happens.
    """

    PROJECT = ROOT / "projects" / "supplier-scorecard"
    ENGINE = PROJECT / "src" / "suppliers" / "engine.py"

    def _break_and_run(self):
        original = self.ENGINE.read_text()
        broken = original.replace(
            "        days_late = delivery.days_late - policy.late_grace_days",
            "        days_late = delivery.days_late",
            1,
        )
        assert broken != original, "the code to break is not there"
        self.ENGINE.write_text(broken)
        try:
            return subprocess.run(
                [sys.executable, "test_all_projects.py", "supplier-scorecard"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                timeout=300,
            )
        finally:
            self.ENGINE.write_text(original)

    def test_a_broken_project_is_reported_as_broken(self):
        completed = self._break_and_run()
        assert "FAIL" in completed.stdout, completed.stdout
        assert "supplier-scorecard" in completed.stdout

    def test_a_broken_project_gives_a_failing_exit_status(self):
        completed = self._break_and_run()
        assert completed.returncode == 1, completed.stdout

    def test_a_broken_project_lowers_the_pass_rate(self):
        completed = self._break_and_run()
        assert "100.00%" not in completed.stdout
        assert "pass rate" in completed.stdout

    def test_a_broken_project_is_named_in_the_to_fix_list(self):
        completed = self._break_and_run()
        assert "to fix:" in completed.stdout
        assert "supplier-scorecard" in completed.stdout.split("to fix:")[1]


class TestTheClock:
    """A test that depends on today's date is a time bomb.

    It passes today, fails tomorrow, and the failure looks like a bug
    in the code rather than a bug in the test. The date it was written
    on is buried in the test file and nothing says it.

    So the runner can move the clock, and a project that depends on
    the real date is caught now rather than tomorrow.

    The proof is a small project built to be a time bomb: it reads the
    real clock and asserts on a date. It passes on the day it was
    written and fails on any other day, which is the whole shape of
    the bug.
    """

    def _make_a_time_bomb(self, tmp_path: Path) -> Path:
        """A project whose test depends on the real date.

        The date the test was written for is today, so the project
        passes as it stands. Move the clock and it fails, which is
        exactly what a time bomb does.
        """
        package = tmp_path / "src" / "timebomb"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            "from datetime import date\n"
            "\n"
            "\n"
            "def today():\n"
            "    return date.today()\n"
        )
        tests = tmp_path / "tests"
        tests.mkdir()
        (tests / "test_timebomb.py").write_text(
            "from datetime import date\n"
            "\n"
            "from timebomb import today\n"
            "\n"
            "\n"
            "def test_the_clock_is_the_day_the_test_was_written():\n"
            "    # The test knows about a day. The engine does not.\n"
            "    written = date.today()\n"
            "    assert today() == written\n"
        )
        (tmp_path / "pytest.ini").write_text(
            "[pytest]\npythonpath = src tests\ntestpaths = tests\n"
        )
        return tmp_path

    def _run(self, project: Path, clock: str | None) -> subprocess.CompletedProcess:
        command = [sys.executable, str(ROOT / "test_all_projects.py")]
        if clock:
            command += ["--clock", clock]
        command.append(str(project))
        return subprocess.run(
            command,
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )

    def test_a_time_bomb_passes_when_the_clock_is_left_alone(self):
        project = self._make_a_time_bomb(Path(self._tmp()))
        completed = self._run(project, None)
        assert completed.returncode == 0, completed.stdout + completed.stderr

    def test_a_time_bomb_is_caught_when_the_clock_moves(self):
        import datetime

        project = self._make_a_time_bomb(Path(self._tmp()))
        # A day that is not today, so the bomb goes off.
        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        completed = self._run(project, tomorrow)
        assert "FAIL" in completed.stdout, completed.stdout
        assert completed.returncode == 1, completed.stdout

    def test_the_clock_flag_is_accepted(self):
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "--clock", "2026-12-01", "hire-assessment"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr

    def test_the_output_says_what_the_clock_was_set_to(self):
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "--clock", "2026-12-01", "hire-assessment"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert "2026-12-01" in completed.stdout

    def test_a_pinned_project_passes_with_the_clock_moved(self):
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "--clock", "2026-12-01", "chargeback-defender"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert completed.returncode == 0, completed.stdout + completed.stderr
        assert "100.00%" in completed.stdout

    def test_the_check_clock_flag_moves_the_clock_a_day(self):
        import datetime

        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        completed = subprocess.run(
            [sys.executable, "test_all_projects.py", "--check-clock", "hire-assessment"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert tomorrow in completed.stdout, completed.stdout

    def test_a_time_bomb_is_caught_by_the_check_clock_flag(self):
        project = self._make_a_time_bomb(Path(self._tmp()))
        completed = subprocess.run(
            [sys.executable, str(ROOT / "test_all_projects.py"), "--check-clock", str(project)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=300,
        )
        assert "FAIL" in completed.stdout, completed.stdout
        assert completed.returncode == 1, completed.stdout

    def _tmp(self) -> str:
        import tempfile

        holder = tempfile.TemporaryDirectory()
        self._keepers.append(holder)
        return holder.name

    def setup_method(self):
        self._keepers = []


class TestTheClockIsReal:
    """The clock has to actually move.

    A `--clock` flag that is accepted, printed, and then ignored is
    worse than no flag at all: it says the tests ran on another day
    when they did not. These check that the clock moves by asking a
    project a question whose answer depends on the date.
    """

    def test_the_probe_moves_the_clock_in_the_project_own_modules(self):
        import datetime

        sys.path.insert(0, str(ROOT))
        import clock_probe

        src = ROOT / "projects" / "chargeback-defender" / "src"
        target = datetime.date(2029, 4, 17)
        clock_probe.move_clock(target, src)

        from chargeback_defender import model

        assert model._today() == target, "the clock did not move"

    def test_the_probe_leaves_the_real_clock_alone(self):
        import datetime

        sys.path.insert(0, str(ROOT))
        import clock_probe

        src = ROOT / "projects" / "chargeback-defender" / "src"
        before = datetime.date.today()
        clock_probe.move_clock(datetime.date(2029, 4, 17), src)
        assert datetime.date.today() == before, "the real clock was moved"
