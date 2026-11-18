# jira-alert-webhook

Flask webhook: alerts in, de-duplicated Jira tickets out. Same alert while a ticket is still open →
comment on it; otherwise a new ticket (severity → priority).

```bash
export JIRA_BASE_URL=... JIRA_EMAIL=... JIRA_API_TOKEN=... JIRA_PROJECT=OPS WEBHOOK_SECRET=...
python app.py
curl -X POST localhost:5055/alert -H 'X-Webhook-Secret: ...' -H 'Content-Type: application/json' \
  -d '{"source":"airflow","title":"dag x failed","severity":"high","details":"..."}'
pytest tests
```
