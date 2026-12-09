"""Thin Jira Cloud client bound to one project."""
import os

import requests


def _adf(text):
    return {"type": "doc", "version": 1,
            "content": [{"type": "paragraph", "content": [{"type": "text", "text": text or "-"}]}]}


class Jira:
    def __init__(self, base_url, email, token, project, issue_type="Bug"):
        self.base, self.project, self.issue_type = base_url.rstrip("/") + "/rest/api/3", project, issue_type
        self.s = requests.Session()
        self.s.auth = (email, token)

    def _call(self, method, path, **kw):
        r = self.s.request(method, self.base + path, timeout=30, **kw)
        if not r.ok:
            raise RuntimeError(f"Jira {method} {path} -> {r.status_code}: {r.text[:500]}")
        return r.json()

    def search_keys(self, jql):
        return [i["key"] for i in self._call(
            "POST", "/search/jql", json={"jql": jql, "fields": ["summary"], "maxResults": 5}).get("issues", [])]

    def comment(self, key, text):
        self._call("POST", f"/issue/{key}/comment", json={"body": _adf(text)})

    def create_issue(self, summary, description, labels, priority):
        fields = {"project": {"key": self.project}, "issuetype": {"name": self.issue_type},
                  "summary": summary[:255], "description": _adf(description),
                  "labels": labels, "priority": {"name": priority}}
        return self._call("POST", "/issue", json={"fields": fields})["key"]


def from_env():
    return Jira(os.environ["JIRA_BASE_URL"], os.environ["JIRA_EMAIL"], os.environ["JIRA_API_TOKEN"],
                os.environ["JIRA_PROJECT"], os.environ.get("JIRA_ISSUE_TYPE", "Bug"))
