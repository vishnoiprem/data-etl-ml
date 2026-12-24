import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import bulk_create as b


class Fake:
    def __init__(self, existing=()):
        self.created, self.existing, self.n = [], set(existing), 0

    def search_keys(self, jql):
        return ["X-0"] if any(l in jql for l in self.existing) else []

    def create_issue(self, project, type_name, summary, description="", labels=None, parent=None, **kw):
        self.n += 1
        self.created.append((type_name, summary, parent, labels))
        return f"X-{self.n}"


SPEC = {"project": "X", "epics": [{"summary": "E", "stories": [{"summary": "S", "subtasks": [{"summary": "T"}]}]}]}


def test_tree_and_parents():
    c = Fake()
    b.run(SPEC, c, False)
    assert [t[0] for t in c.created] == ["Epic", "Story", "Sub-task"]
    assert [t[2] for t in c.created] == [None, "X-1", "X-2"]


def test_idempotent_skips_existing():
    fp = b.fingerprint("X", ("E",))
    c = Fake(existing=[fp])
    b.run(SPEC, c, False)
    assert [t[0] for t in c.created] == ["Story", "Sub-task"]


def test_dry_run_creates_nothing(capsys):
    b.run(SPEC, None, True)
    assert capsys.readouterr().out.count("+") == 3
