# jira-bulk-creator

Create a Jira Epic → Story → Sub-task tree from a YAML spec. Re-runs are safe: each issue is
tagged with a `auto-<hash>` label derived from its position in the spec and skipped if present.

```bash
export JIRA_BASE_URL=https://yourorg.atlassian.net JIRA_EMAIL=you@org.com JIRA_API_TOKEN=...
python bulk_create.py spec.example.yaml --dry-run   # preview
python bulk_create.py spec.example.yaml             # create
pytest tests
```
Never commit tokens; this repo is public. Renaming a summary in the spec creates a new issue.
