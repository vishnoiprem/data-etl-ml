"""Webhook that turns alerts into Jira tickets, de-duplicated by fingerprint.

POST /alert  {"source": "airflow", "title": "dag x failed", "severity": "high", "details": "..."}
A matching open ticket gets a comment instead of a duplicate; otherwise a new Bug is created.
"""
import hashlib
import hmac
import os

from flask import Flask, jsonify, request

import jira

app = Flask(__name__)
PRIORITY = {"critical": "Highest", "high": "High", "medium": "Medium", "low": "Low"}


def fingerprint(source: str, title: str) -> str:
    # Dedup key, not a security primitive: it only has to be stable and
    # unlikely to collide across distinct alerts.
    digest = hashlib.sha1(f"{source}|{title}".encode(), usedforsecurity=False).hexdigest()
    return "alert-" + digest[:12]


def handle_alert(payload: dict, client) -> dict:
    source, title = payload["source"], payload["title"]
    fp = fingerprint(source, title)
    open_keys = client.search_keys(
        f'project = "{client.project}" AND labels = "{fp}" AND statusCategory != Done')
    details = payload.get("details", "")
    if open_keys:
        client.comment(open_keys[0], f"Alert fired again.\n\n{details}")
        return {"action": "commented", "key": open_keys[0]}
    key = client.create_issue(
        f"[{source}] {title}", details,
        labels=[fp, "auto-alert", source],
        priority=PRIORITY.get(payload.get("severity", "medium").lower(), "Medium"))
    return {"action": "created", "key": key}


@app.post("/alert")
def alert():
    secret = os.environ.get("WEBHOOK_SECRET")
    # Constant-time comparison so the secret cannot be recovered by timing
    # the rejection. The endpoint still fails open when WEBHOOK_SECRET is
    # unset, which is the documented local-dev path.
    if secret and not hmac.compare_digest(request.headers.get("X-Webhook-Secret", ""), secret):
        return jsonify(error="unauthorized"), 401
    body = request.get_json(silent=True) or {}
    if not body.get("source") or not body.get("title"):
        return jsonify(error="source and title required"), 400
    return jsonify(handle_alert(body, jira.from_env())), 200


if __name__ == "__main__":
    app.run(port=int(os.environ.get("PORT", 5055)))
