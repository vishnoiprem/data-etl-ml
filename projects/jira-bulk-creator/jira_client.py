"""Minimal Jira Cloud REST v3 client (create + search only)."""
import os

import requests


def adf(text: str) -> dict:
    """Wrap plain text in Atlassian Document Format."""
    paras = [p for p in text.split("\n\n") if p.strip()] or [""]
    return {
        "type": "doc",
        "version": 1,
        "content": [
            {"type": "paragraph", "content": [{"type": "text", "text": p}]} if p else {"type": "paragraph"}
            for p in paras
        ],
    }


class JiraClient:
    def __init__(self, base_url=None, email=None, token=None, session=None):
        self.base_url = (base_url or os.environ["JIRA_BASE_URL"]).rstrip("/")
        self.session = session or requests.Session()
        self.session.auth = (email or os.environ["JIRA_EMAIL"], token or os.environ["JIRA_API_TOKEN"])
        self.session.headers.update({"Accept": "application/json", "Content-Type": "application/json"})

    def _call(self, method, path, **kw):
        r = self.session.request(method, f"{self.base_url}/rest/api/3{path}", timeout=30, **kw)
        if not r.ok:
            raise RuntimeError(f"Jira {method} {path} -> {r.status_code}: {r.text[:500]}")
        return r.json()

    def search_keys(self, jql: str) -> list[str]:
        data = self._call("POST", "/search/jql", json={"jql": jql, "fields": ["summary"], "maxResults": 50})
        return [i["key"] for i in data.get("issues", [])]

    def create_issue(self, project, issue_type, summary, description="", labels=None,
                     parent=None, priority=None, assignee_id=None, extra_fields=None) -> str:
        fields = {
            "project": {"key": project},
            "issuetype": {"name": issue_type},
            "summary": summary[:255],
            "description": adf(description),
            "labels": labels or [],
        }
        if parent:
            fields["parent"] = {"key": parent}
        if priority:
            fields["priority"] = {"name": priority}
        if assignee_id:
            fields["assignee"] = {"accountId": assignee_id}
        fields.update(extra_fields or {})
        return self._call("POST", "/issue", json={"fields": fields})["key"]
