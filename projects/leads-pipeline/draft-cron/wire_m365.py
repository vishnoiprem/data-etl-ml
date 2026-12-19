#!/usr/bin/env python3
"""Wire the Entra app credentials into .env and flip the transport to oauth2.

Usage:
    python3 wire_m365.py <client_id> <client_secret>

Safe to re-run: it rewrites only the AVILX_M365_* and transport keys,
leaves every other key in .env untouched, and never prints the secret.
"""
import re
import sys
from pathlib import Path

ENV = Path("/Users/vishnoiprem/PycharmProjects/data-etl-ml-engineering/projects/leads-pipeline/draft-cron/.env")


def set_key(text: str, key: str, value: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.M)
    line = f"{key}={value}"
    if pattern.search(text):
        return pattern.sub(lambda _: line, text, count=1)
    # Append, keeping the file tidy.
    if not text.endswith("\n"):
        text += "\n"
    return text + line + "\n"


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    client_id, client_secret = sys.argv[1].strip(), sys.argv[2].strip()
    if not client_id or not client_secret:
        print("both client_id and client_secret are required")
        return 2

    if not ENV.exists():
        print(f"ERROR: {ENV} not found")
        return 1

    text = ENV.read_text()
    before = text

    text = set_key(text, "AVILX_M365_CLIENT_ID", client_id)
    text = set_key(text, "AVILX_M365_CLIENT_SECRET", client_secret)
    text = set_key(text, "AVILX_M365_TENANT_ID", "NETORGFT20933709.onmicrosoft.com")
    text = set_key(text, "AVILX_M365_SENDER", "alex.morgan@avilx.com")
    text = set_key(text, "AVILX_M365_TOKEN_PATH", "./state/m365_token.json")

    # Transport switch: Gmail -> Outlook SMTP AUTH
    text = set_key(text, "SMTP_AUTH", "oauth2")
    text = set_key(text, "AVILX_SMTP_HOST", "smtp-mail.outlook.com")
    text = set_key(text, "AVILX_SMTP_PORT", "587")
    text = set_key(text, "AVILX_SMTP_USE_SSL", "false")

    if text == before:
        print("no changes needed — .env already configured")
        return 0

    ENV.write_text(text)
    # Restrict permissions: .env holds a live client secret.
    ENV.chmod(0o600)

    print("✅ .env updated")
    print(f"   AVILX_M365_CLIENT_ID    = {client_id[:8]}…{client_id[-4:]} (len {len(client_id)})")
    print(f"   AVILX_M365_CLIENT_SECRET = <set, len {len(client_secret)}, not printed>")
    print("   AVILX_M365_TENANT_ID    = NETORGFT20933709.onmicrosoft.com")
    print("   AVILX_M365_SENDER       = alex.morgan@avilx.com")
    print("   SMTP_AUTH               = oauth2")
    print("   AVILX_SMTP_HOST         = smtp-mail.outlook.com:587 (STARTTLS)")
    print("   DRY_RUN unchanged — still true, nothing sends yet")
    print()
    print("Next:")
    print("   .venv/bin/python -m lib.m365_auth --device-code")
    return 0


if __name__ == "__main__":
    sys.exit(main())
