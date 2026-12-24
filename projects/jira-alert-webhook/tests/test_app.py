import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import app


class Fake:
    project = "OPS"

    def __init__(self, open_keys=()):
        self.open_keys, self.calls = list(open_keys), []

    def search_keys(self, jql):
        return self.open_keys

    def comment(self, key, text):
        self.calls.append(("comment", key))

    def create_issue(self, summary, description, labels, priority):
        self.calls.append(("create", summary, priority))
        return "OPS-1"


P = {"source": "airflow", "title": "dag x failed", "severity": "critical"}


def test_creates_when_none_open():
    c = Fake()
    assert app.handle_alert(P, c) == {"action": "created", "key": "OPS-1"}
    assert c.calls == [("create", "[airflow] dag x failed", "Highest")]


def test_comments_when_open_exists():
    c = Fake(["OPS-9"])
    assert app.handle_alert(P, c) == {"action": "commented", "key": "OPS-9"}


def test_validation_and_auth(monkeypatch):
    cl = app.app.test_client()
    assert cl.post("/alert", json={"source": "a"}).status_code == 400
    monkeypatch.setenv("WEBHOOK_SECRET", "s")
    assert cl.post("/alert", json=P).status_code == 401
