#!/usr/bin/env python3
"""
autopilot.py — Fully autonomous daily lead engine.

Runs the full pipeline end-to-end with zero human input:

  1. SCRAPE   — Pull last-24h AI/ML/Data job postings from public sources
                 that DO expose contact emails (HN Who's Hiring, ai-jobs.net,
                 WeWorkRemotely, company career pages).
  2. ENRICH   — For URL-only leads, probe the company domain for a contact
                 email on /careers, /contact, /about, /team pages.
  3. DEDUP    — Cross-check vs Postgres (email + company + URL).
  4. QUEUE    — Insert net-new leads with a personalised Avilx cover letter
                 rendered from a template.
  5. EMAIL    — Send up to DAILY_LIMIT emails with a per-lead delay.
  6. REPORT   — Print what happened, mirror to send_log.

Usage:
  python3 autopilot.py                 # full daily run
  python3 autopilot.py --scrape        # scrape + queue only (no email)
  python3 autopilot.py --enrich        # enrich URL-only leads only
  python3 autopilot.py --email         # send queued emails only
  python3 autopilot.py --dry           # preview, no writes, no sends
  python3 autopilot.py --max-emails 5  # cap emails this run

Environment:
  All SMTP / Postgres / .env config comes from .env (same as auto.py).

Cron-ready:
  0 9 * * * /usr/bin/python3 /path/autopilot.py >> /tmp/autopilot.log 2>&1
"""

import os
import re
import sys
import json
import time
import argparse
import subprocess
import urllib.parse
import html as _html
from pathlib import Path
from datetime import datetime
from typing import Optional
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from dotenv import load_dotenv

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from db.cron_lock import cron_lock  # noqa: E402 — needs the sys.path insert above
import lib.smtp_client as smtp_client  # noqa: E402 — needs the sys.path insert above

# --- env / config ---
load_dotenv(HERE / ".env")
# SMTP connection settings (host/port/auth) live in lib/smtp_client.py so the
# main send path and bin/send_followups.py share one client. See that module
# for the SMTP_AUTH=gmail|oauth2 switch.
#
# Sender identity. AVILX_FROM_NAME / AVILX_FROM_EMAIL are the authoritative
# pair — they name the person the email comes from.
#
# Gmail only lets you send as an address the authenticated account owns or
# has aliased, and it rejects a From header whose domain the account isn't
# authorised for. So the From header address and the SMTP envelope sender
# (MAIL FROM) must both be an address the login is allowed to use.
#
# ENVELOPE_FROM is what we hand to send_message() as MAIL FROM. It defaults
# to the From-header address, and falls back to the SMTP login only when the
# From address isn't usable as an envelope sender. When sending as a
# third-party provider (Mailgun/SendGrid) the envelope sender is the
# provider's bounce domain, which is a different thing entirely — see
# SETUP_MAILGUN.md.
FROM_NAME = os.getenv("AVILX_FROM_NAME", "Alex Morgan")
FROM_EMAIL = os.getenv("AVILX_FROM_EMAIL", "alex.morgan@avilx.com")
ENVELOPE_FROM = os.getenv("AVILX_ENVELOPE_FROM", "").strip() or FROM_EMAIL
YOUR_NAME = os.getenv("YOUR_NAME", FROM_NAME)
YOUR_COMPANY = os.getenv("YOUR_COMPANY", "Avilx")
YOUR_EMAIL = os.getenv("YOUR_EMAIL", "hello@avilx.com")
# Replies to an email sent as Alex should land with Alex, not the generic
# hello@ address. Set AVILX_REPLY_TO to override.
REPLY_TO = os.getenv("AVILX_REPLY_TO", "").strip() or FROM_EMAIL
# The one-click unsubscribe always goes to the generic mailbox, whoever
# sent the email. Set AVILX_UNSUB_EMAIL to override.
AVILX_UNSUB_EMAIL = os.getenv("AVILX_UNSUB_EMAIL", "").strip() or os.getenv("AVILX_EMAIL", "hello@avilx.com")
YOUR_PHONE = os.getenv("YOUR_PHONE", "")
YOUR_WHATSAPP = os.getenv("YOUR_WHATSAPP", "")
YOUR_WEBSITE = os.getenv("YOUR_WEBSITE", "https://avilx.com")
RESUME_DIR = Path(os.getenv("RESUME_DIR", str(Path.home() / "Documents" / "Resumes")))
DAILY_LIMIT = int(os.getenv("DAILY_LIMIT", "20"))
DELAY_BETWEEN_EMAILS_SEC = int(os.getenv("DELAY_BETWEEN_EMAILS_SEC", "90"))
LOG_FILE = HERE / "autopilot.log.jsonl"
REPORT_FILE = HERE / "autopilot_report.json"

# Master kill switch for real sends. DRY_RUN=true in .env means "never
# send", regardless of which flags the caller passes.
#
# This used to be dead config: .env has carried DRY_RUN=true all along,
# but nothing read it. Only the --dry CLI flag gated sends, and the
# shell drivers (auto_loop.sh, run_12h_cycle.sh) call `autopilot.py
# --email` WITHOUT --dry — so DRY_RUN=true was protecting nothing and
# those scripts would have mailed every queued lead.
#
# Set DRY_RUN=false in .env to allow real sends.
DRY_RUN = os.getenv("DRY_RUN", "true").strip().lower() in (
    "1", "true", "yes", "on",
)

# --- keywords that scream "we need senior eng NOW" ---
SCRAPE_KEYWORDS = [
    "AI engineer", "ML engineer", "machine learning engineer",
    "LLM engineer", "RAG engineer", "GenAI engineer", "Generative AI engineer",
    "AI agent engineer", "agentic AI", "AI platform engineer",
    "data platform engineer", "Databricks engineer", "MLOps engineer",
    "AI solutions architect", "ML infrastructure",
    "AI architect", "senior AI", "staff ML", "principal AI",
]

LOCATION_KEYWORDS_REMOTE = [
    "remote", "worldwide", "anywhere", "global", "work from home",
    "distributed", "async", "wfh",
]

EXCLUDE_TITLE = re.compile(
    r"\b(intern|junior|entry[- ]level|graduate|new grad|"
    r"data entry|data annotator|prompt engineer)\b",
    re.I,
)

PERSONAL_SIG = (
    f"{FROM_NAME}\n"
    f"{YOUR_COMPANY} — Global Build · Deploy · Engineers\n"
    f"(AI · Data · ML · Cloud · Databricks · 7+ clouds)\n"
    f"Delivery: China · APAC · US · EU | HQ: Ha Noi, Vietnam\n"
    f"📧 {FROM_EMAIL} | 💬 wa.me/{YOUR_WHATSAPP.lstrip('+')} | 🌐 {YOUR_WEBSITE}"
)


# =============================================================
# 1. SCRAPE — public sources that expose emails
# =============================================================

def _curl(url, timeout=12, max_retries=2):
    """Return (status_code, html_text) with per-call tempfile + 429 backoff.

    Per-call tempfile avoids the race that the old shared /tmp/_scrape.html had
    when scrapers run in parallel. 429 handling is essential — cron jobs that
    hammer a rate-limited endpoint will get silently zero-result runs without it.
    """
    import tempfile
    backoff = 1.0
    for attempt in range(max_retries + 1):
        try:
            with tempfile.NamedTemporaryFile(
                suffix=".html", delete=False
            ) as tmp:
                tmp_path = tmp.name
            try:
                out = subprocess.run(
                    ["curl", "-sL", "-m", str(timeout),
                     "-A", "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_0) "
                           "AppleWebKit/537.36 Chrome/129.0 Safari/537.36",
                     "-o", tmp_path, "-w", "%{http_code}", url],
                    capture_output=True, text=True,
                    timeout=timeout + 5,
                )
                code = int((out.stdout or "0").strip() or 0)
                if code == 429 and attempt < max_retries:
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                with open(tmp_path, "rb") as f:
                    html = f.read().decode("utf-8", errors="ignore")
                return code, html
            finally:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
        except Exception:
            if attempt < max_retries:
                time.sleep(backoff)
                backoff *= 2
                continue
            return 0, ""
    return 0, ""


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IGNORE_EMAIL = re.compile(
    r"(example\.com|your@|sentry|wixpress|cloudflare|googleapis|gstatic|"
    r"w3\.org|schema\.org|noreply|no-reply|donotreply|mailer-daemon|"
    r"@2x\.png|@1x\.png|\.png$|\.jpg$|\.svg$|licdn\.com|"
    r"schemaorg|placeholder|@avatar)",
    re.I,
)


def looks_like_contact_email(addr):
    """Filter obvious noise: noreply, image refs, schema.org, etc."""
    if IGNORE_EMAIL.search(addr):
        return False
    # Common ATS no-reply prefixes
    local = addr.split("@", 1)[0].lower()
    if local in ("noreply", "no-reply", "donotreply", "mailer-daemon", "postmaster"):
        return False
    return True


def _extract_real_emails(html):
    """Return list of real-looking email addresses (deduped, lowercase)."""
    found = set()
    for m in EMAIL_RE.findall(html):
        a = m.lower()
        if looks_like_contact_email(a):
            found.add(a)
    return sorted(found)


def scrape_hn_who_is_hiring():
    """Hacker News 'Ask HN: Who is hiring?' — most recent thread.

    These posts almost always include a direct contact email or careers URL
    inside the post body. We fetch the thread index and walk each comment.
    """
    leads = []
    # The Algolia HN search API
    api = (
        "https://hn.algolia.com/api/v1/search?query=ask+hn+who+is+hiring"
        "&tags=story&hitsPerPage=5"
    )
    code, html = _curl(api)
    if code != 200 or not html:
        return leads
    try:
        data = json.loads(html)
    except Exception:
        return leads
    for hit in data.get("hits", []):
        thread_id = hit.get("objectID")
        if not thread_id:
            continue
        # Load all comments
        items_url = f"https://hn.algolia.com/api/v1/items/{thread_id}"
        code2, html2 = _curl(items_url, timeout=20)
        if code2 != 200 or not html2:
            continue
        try:
            tree = json.loads(html2)
        except Exception:
            continue
        for node in _walk_hn_tree(tree):
            text = node.get("text", "") or ""
            if not text:
                continue
            lower = text.lower()
            if not any(kw.lower() in lower for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(text):
                continue
            emails = _extract_real_emails(text)
            # Pull external URL from text
            urls = re.findall(r"https?://[^\s)\"']+", text)
            urls = [u.rstrip(".,;:") for u in urls if "news.ycombinator.com" not in u]
            if not emails and not urls:
                continue
            # Try to find a company name (first quoted phrase or first capitalized line)
            company = _guess_company_from_hn_comment(text)
            role = _guess_role_from_hn_comment(text, company=company)
            leads.append({
                "company": company or "Unknown (HN)",
                "role": role or "AI/ML engineer (see comment)",
                "source": f"HN Who's Hiring {thread_id}",
                "source_url": f"https://news.ycombinator.com/item?id={node.get('id','')}",
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "extra_urls": urls[:3],
                "raw_excerpt": text[:400],
            })
    return leads


def _walk_hn_tree(node):
    """Yield every comment in an HN thread tree."""
    yield node
    for child in node.get("children") or []:
        yield from _walk_hn_tree(child)


# US state / territory codes, used to recognise a trailing "Hoboken, NJ".
# An explicit list rather than "any two capital letters": the generic
# pattern classified "Aiden.ai" and "Shield AI" as locations.
_US_STATE_CODES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA "
    "WA WV WI WY DC PR VI GU AS MP"
).split()

# Cities that show up in HN "Who is Hiring" headlines. Without these,
# "San Diego" and "Redwood City" read as company names.
_KNOWN_CITIES = (
    "san francisco|new york|new york city|los angeles|chicago|seattle|"
    "boston|austin|denver|atlanta|san diego|san jose|redwood city|"
    "palo alto|menlo park|mountain view|sunnyvale|santa clara|santa monica|"
    "burlingame|san mateo|fremont|daly city|walnut creek|berkeley|"
    "oakland|bay area|sf bay|silicon valley|brooklyn|queens|manhattan|"
    "boulder|portland|philadelphia|pittsburgh|miami|minneapolis|"
    "detroit|dallas|houston|phoenix|charlotte|raleigh|nashville|"
    "orlando|tampa|fort worth|el paso|seattle wa|washington dc|"
    "london|berlin|paris|amsterdam|dublin|lisbon|madrid|barcelona|"
    "toronto|vancouver|montreal|sydney|melbourne|auckland|"
    "tokyo|osaka|seoul|beijing|shanghai|shenzhen|singapore|bangalore|"
    "hyderabad|pune|delhi|mumbai|chennai|taipei|hong kong|"
    "zurich|geneva|vienna|milan|rome|prague|stockholm|oslo|helsinki|"
    "new delhi|abu dhabi|dubai|sao paulo|lagos|nairobi"
).split("|")


def _hn_headline_segments(text):
    """Split an HN comment headline into pipe segments.

    HN "Who is Hiring" headlines are usually
    `Company | Location | Role | Type` — but the order varies, some
    posts start with the role, and the whole thing is sometimes a
    single line with no pipes at all. So we never trust position;
    we classify each segment by what it looks like.

    HTML is stripped from the whole headline *before* splitting. The
    embedded links contain escaped slashes ("<a href=\"https:&#x2F;&#x2F;
    x.com\">..."), so splitting first would cut the tag in half and
    leave fragments like '<a href="https:' behind.

    Only REAL pipes split here. Escaped pipes (&#x2F;) are left inside
    their segment, because they are often used *within* one field to
    list several openings ("Senior Backend &#x2F; Senior Frontend").
    Splitting on them globally kept only the last title in the list.
    The company and role classifiers split escaped pipes themselves,
    and only when the whole segment is not already a good candidate.
    """
    head = text.splitlines()[0] if text else ""
    head = re.sub(r"<a\b[^>]*>.*?</a>", " ", head, flags=re.I | re.S)
    head = re.sub(r"<[^>]*>", " ", head)
    parts = [p.strip() for p in head.split("|") if p.strip()]
    if not parts:
        # No separators — the headline is a single free-text line, e.g.
        # "Sift Science, San Francisco, is Hiring Machine Learning Engineers".
        # Return it as one segment; the company/role classifiers below
        # handle the "X, City, is Hiring Y" shape.
        return [head.strip()] if head.strip() else []
    return parts


def _guess_company_from_hn_comment(text):
    """Best-effort company name from an HN 'Who is Hiring' comment.

    The segment order varies across posts, so we classify segments by
    content: a company is a segment that is NOT a role, NOT a location,
    and NOT compensation/employment-type noise. Taking `parts[1]`
    blindly (the old behaviour) picked the *location* on the common
    `Company | Location | Role` format, so the company column ended up
    holding "San Francisco, CA" and every email body said so.
    """
    segments = _hn_headline_segments(text)
    for seg in segments:
        # A headline that used escaped pipes for its fields ("Solvvy&#x2F;
        # Palo Alto, CA&#x2F;Full-time") holds several things in one
        # segment. Split it and try each piece.
        for piece in _hn_split_escaped(seg):
            seg = _hn_clean_segment(piece.splitlines()[0])
            # A segment that still contains a pipe means the headline used a
            # different separator (e.g. an HTML-escaped one) and we failed to
            # split it — it holds several things, not one company name.
            if "|" in seg:
                continue
            # "Sift Science, San Francisco, is Hiring Machine Learning Engineers"
            # is one segment but holds three things. Cut it at the first comma
            # that introduces a city, then drop any "is Hiring ..." tail.
            seg = re.split(r",\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s*(?:,|$)", seg)[0].strip()
            seg = re.sub(r",?\s*\bis\s+Hiring\b.*$", "", seg, flags=re.I).strip()
            seg = re.sub(r"\s*\|\s*$", "", seg).strip()
            # "tCell.io, Inc" — the comma introduces a legal suffix, not a city.
            m = re.match(r"^(.*?),\s*(Inc\.?|LLC|Ltd\.?|GmbH|AG|Corp\.?|Co\.?)$", seg, re.I)
            if m:
                seg = m.group(1).strip()
            # "Sendery ( https://sendery.co )" — drop the site in brackets.
            seg = re.sub(r"\s*\(\s*https?://[^)]*\)", "", seg).strip()
            if not seg or len(seg) > 60:
                continue
            if _hn_is_role_segment(seg) or _hn_is_location_segment(seg):
                continue
            if _hn_is_skill_segment(seg):
                continue
            if _hn_is_noise_segment(seg):
                continue
            return seg

    # Format: "CompanyName (YC W25) is hiring..."
    m = re.search(r"^([A-Z][A-Za-z0-9&'.\- ]{1,40})\s*\((?:YC|W)\d+\)", text, re.M)
    if m:
        return m.group(1).strip()
    # Some headlines carry no company at all — the post opens with the
    # location ("Menlo Park, CA | ONSITE | Deep Learning / Computer
    # Vision Researcher"). The body then says "Helm.ai is an early-stage
    # startup team ...", so take the subject of the first "X is ...".
    m = re.search(r"\b([A-Z][A-Za-z0-9&'.\- ]{1,40}?)\s+is\s+(?:an?|the)\b", text)
    if m:
        cand = m.group(1).strip()
        if (cand and not _hn_is_role_segment(cand)
                and not _hn_is_skill_segment(cand)
                and not _hn_is_location_segment(cand)):
            return cand
    # Fallback: the first segment, if it is short enough to be a name.
    # Returning the whole headline here is what put
    # "Shield AI | San Diego, CA | Full-Time | Onsite | US Citizen" into
    # the company column.
    for seg in segments:
        seg = _hn_clean_segment(seg.splitlines()[0])
        if seg and "|" not in seg and len(seg) <= 60:
            return seg
    first_line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    return first_line[:60] if first_line else None


def _hn_is_role_segment(seg):
    """True if the segment reads like a job title.

    The words are matched with an optional trailing "s" because HN posts
    usually name the *opening* in the plural: "Software Engineers",
    "Machine Learning Engineers and Scientists". Matching only the
    singular left those segments unclassified, so the role extractor
    fell through and returned the company name instead.
    """
    return bool(re.search(_HN_ROLE_TITLE_RE, seg, re.I))


# A job *title* ("Senior ML Engineer") is a better role than a bare
# skill area ("Deep Learning"), so the two are classified separately and
# the title wins when a headline offers both.
_HN_ROLE_TITLE_RE = (
    r"\b(engineer|developer|architect|scientist|researcher|designer|"
    r"manager|lead|analyst|admin|writer|director|intern|specialist|"
    r"consultant|programmer|devops|sre|qa|tester)s?\b"
)

# Bare disciplines and technologies. These are still role-ish — a
# headline segment reading "Deep Learning" is the job area, not the
# company — but they rank below an actual title.
_HN_ROLE_SKILL_RE = (
    r"\b(deep learning|machine learning|computer vision|nlp|"
    r"data science|data engineering|site reliability|platform|"
    r"infrastructure|security|backend|frontend|full[- ]?stack|"
    r"web rtc|voice ai|mobile|ios|android)\b"
)


def _hn_is_skill_segment(seg):
    """True if the segment names a discipline rather than a job title."""
    return bool(re.search(_HN_ROLE_SKILL_RE, seg, re.I))


def _hn_is_location_segment(seg):
    """True if the segment reads like a place rather than a company.

    A segment that names a job title is never a location, even when it
    also looks like one: "Manager, Network Contracting (Southeast Region)"
    contains a comma followed by a capitalised word, which the city
    heuristic would otherwise swallow. Role-ness wins.

    The trailing US-state-code test uses an explicit list of the 50
    states plus DC, not "any two uppercase letters". The generic form
    misfired on real company names — "Aiden.ai" and "Shield AI" both
    end in a two-letter token and were classified as locations, which
    threw away their company.
    """
    if _hn_is_role_segment(seg):
        return False
    # A bare discipline is role-ish too: "Security, Machine Learning" is
    # the job area, not "Security, Machine" (a city).
    if _hn_is_skill_segment(seg):
        return False
    if re.search(r"(?:^|[\s,()])(?:" + "|".join(_US_STATE_CODES) + r")\s*$", seg):
        return True
    # A known city, optionally followed by a state code:
    # "San Diego", "Redwood City", "San Francisco, CA".
    city_alt = "|".join(re.escape(c) for c in _KNOWN_CITIES)
    if re.search(r"(?:^|[\s,()])(?:" + city_alt + r")\s*(?:,\s*[A-Z]{2}\b)?\s*$",
                 seg, re.I):
        return True
    return bool(re.search(
        r"\b(remote|onsite|on-site|hybrid|anywhere|worldwide|wfh|distributed|"
        r"full[- ]?time|part[- ]?time|contract|contractor|internship|"
        r"freelance|us|usa|eu|uk|apac|china|singapore|japan|korea|india|"
        r"london|nyc|berlin|seoul|tokyo|toronto|paris|amsterdam|dublin|"
        r"madrid|zurich|vienna|milan|sydney|auckland)\b"
        r"|,\s*[A-Z][a-z]+",         # "San Francisco, CA", "Hoboken, NJ"
        seg, re.I | re.M,
    ))


def _hn_is_noise_segment(seg):
    """True if the segment is compensation, a URL, or a generic marker."""
    return bool(re.search(
        r"^\s*(location|stack|tech|tools|apply|salary|comp|rate)\s*[:\-]"
        r"|\$|usd|eur|gbp|inr|\bper (hour|year|yr)\b"
        r"|^https?:|www\.|^#"
        r"|\b(fte|fulltime|permanent|secondment)\b"
        r"|\b(h1-b|visa|sponsorship available|no visa)\b"
        r"|^\s*(equity|stock|options|bonus|benefits)\s*$",
        seg, re.I,
    ))


def _hn_clean_segment(seg):
    """Strip HTML tags and entities from one headline segment.

    Anchor tags are removed *with their text*: in an HN headline the
    anchor text is always the URL it links to ("<a href=\"...\">https://
    humanapi.co</a>"), so keeping the text leaves fragments like
    "humanapi.co" and "careers" in the role column.
    """
    seg = re.sub(r"<a\b[^>]*>.*?</a>", " ", seg, flags=re.I | re.S)
    seg = re.sub(r"<[^>]+>", " ", seg)
    for entity, char in (("&amp;", "&"), ("&#x2F;", "/"), ("&#47;", "/"),
                         ("&quot;", '"'), ("&#39;", "'"), ("&nbsp;", " ")):
        seg = seg.replace(entity, char)
    return re.sub(r"\s+", " ", seg).strip()


def _guess_role_from_hn_comment(text, company=None):
    """Pick the most 'role-like' segment (contains 'engineer', etc.).

    `company` is the already-derived company name. When it is passed, a
    segment that merely repeats the company is deprioritised — posts like
    "Sentenai | Boston, MA | Sentenai | Full-time" would otherwise yield
    the company as the role when a distinct title exists elsewhere. A
    repeat is still used as a last resort: many posts genuinely name the
    role after the company ("Vungle | ... | Vungle") and returning the
    company there is more useful than returning nothing.
    """
    segments = _hn_headline_segments(text)
    company_l = (company or "").strip().lower()

    def _is_company_repeat(part):
        p = part.strip().lower()
        if not p or not company_l:
            return False
        return p == company_l or p in company_l or company_l in p

    role_candidates = []   # strong: a job title, not a place, not the company
    skill_candidates = []  # weaker: a bare discipline ("Deep Learning")
    weak_candidates = []   # role words that repeat the company

    # Prefer a segment that reads like a title: role words, and not a place.
    # The location check has to tolerate the HTML-escaped separators HN
    # posts contain ("Solvvy&#x2F;Palo Alto, CA&#x2F;Full-time") — those
    # are one segment after escaping, so we also split on the entity.
    #
    # The whole segment is tried first. One segment often holds several
    # openings joined by escaped pipes ("Senior Backend &#x2F; Senior
    # Frontend &#x2F; Senior Machine Learning"), and splitting it kept
    # only the last one. Splitting is the fallback, for headlines where
    # the escaped pipes really do separate unrelated fields.
    for seg in segments:
        whole = _hn_clean_segment(seg)
        if (len(whole) > 4 and _hn_is_role_segment(whole)
                and not _hn_is_location_segment(whole)
                and not _hn_is_noise_segment(whole)
                and not _is_company_repeat(whole)):
            role_candidates.append(whole[:100])
            continue
        for part in _hn_split_escaped(seg):
            part = _hn_clean_segment(part)
            if len(part) <= 4 or _hn_is_location_segment(part):
                continue
            if _hn_is_noise_segment(part):
                continue
            if _hn_is_role_segment(part):
                if _is_company_repeat(part):
                    weak_candidates.append(part[:100])
                else:
                    role_candidates.append(part[:100])
            elif _hn_is_skill_segment(part) and not _is_company_repeat(part):
                skill_candidates.append(part[:100])
    if role_candidates:
        return role_candidates[0]
    if skill_candidates:
        return skill_candidates[0]

    # Some posts have no separate role segment — the title is embedded in a
    # headline like "Sift Science, San Francisco, is Hiring Machine Learning
    # Engineers" or "Solvvy/Palo Alto/Full-time/Onsite" (where the title
    # appears later in the body). Pull the title out of those.
    m = re.search(r"\bis\s+Hiring\s+(.+)", text, re.I)
    if m:
        cand = m.group(1).split("<p>")[0].split("\n")[0].strip(" .,")
        if cand and len(cand) <= 100 and _hn_is_role_segment(cand):
            if not _is_company_repeat(cand):
                return cand
            weak_candidates.append(cand)
    m = re.search(r"\bHiring\s+(?:for\s+)?([A-Z][\w /&\-]{4,60}Engineers?)\b", text)
    if m:
        cand = m.group(1).strip()
        if not _is_company_repeat(cand):
            return cand
        weak_candidates.append(cand)

    if weak_candidates:
        return weak_candidates[0]

    # Fallback: first non-empty part that isn't a location or the company.
    for seg in segments:
        for part in _hn_split_escaped(seg):
            part = _hn_clean_segment(part)
            if (part and not _hn_is_location_segment(part)
                    and not _is_company_repeat(part) and not _hn_is_noise_segment(part)):
                return part[:100]
    # Last resort: the company repeated in the headline ("Vungle | ... |
    # Vungle"). Many posts name the opening after the company, and
    # returning the company beats returning nothing.
    for seg in segments:
        for part in _hn_split_escaped(seg):
            part = _hn_clean_segment(part)
            if (part and _is_company_repeat(part)
                    and not _hn_is_location_segment(part)
                    and not _hn_is_noise_segment(part)):
                return part[:100]
    return None


def _hn_split_escaped(seg):
    """Split a segment on literal pipes AND on HTML-escaped pipes (&#x2F;).

    Separators inside parentheses are left alone. "UI Engineer
    (HTML&#x2F;CSS&#x2F;JS&#x2F;Backbone)" is one job title, and
    splitting it produced the truncated "UI Engineer (HTML".
    """
    parts = []
    buf = []
    depth = 0
    i = 0
    n = len(seg)
    while i < n:
        ch = seg[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)

        if depth == 0 and seg.startswith("|", i):
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        if depth == 0 and (seg.startswith("&#x2F;", i)
                           or seg.startswith("&#47;", i)
                           or seg.startswith("&amp;", i)):
            parts.append("".join(buf))
            buf = []
            i += len(seg[i:i + 6])
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def scrape_weworkremotely():
    """WWR categories feed — many posts include an apply email in description."""
    leads = []
    feeds = [
        "https://weworkremotely.com/categories/remote-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-devops-sysadmin-jobs.rss",
    ]
    for feed_url in feeds:
        code, xml = _curl(feed_url, timeout=20)
        if code != 200 or not xml:
            continue
        # Parse RSS items
        items = re.findall(r"<item>(.*?)</item>", xml, re.S)
        for item in items:
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m and desc_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            link = link_m.group(1).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1))
            desc = re.sub(r"\s+", " ", desc).strip()
            lower = (title + " " + desc).lower()
            if not any(kw.lower() in lower for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(title + " " + desc):
                continue
            emails = _extract_real_emails(desc)
            # Extract company from "Company: ..."
            comp_m = re.search(r"<company>(.*?)</company>", item, re.S)
            company = (comp_m.group(1).strip() if comp_m
                       else title.split(" - ")[0].strip() if " - " in title
                       else title.split(":")[0].strip())
            leads.append({
                "company": company,
                "role": title,
                "source": "weworkremotely",
                "source_url": link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400],
            })
    return leads


def scrape_ai_jobs_net():
    """ai-jobs.net — public job board with emails in descriptions."""
    leads = []
    # Search the public feed
    urls = [
        "https://ai-jobs.net/?feed=job_feed&search=remote+ai+engineer",
        "https://ai-jobs.net/?feed=job_feed",
    ]
    for url in urls:
        code, xml = _curl(url, timeout=20)
        if code != 200 or not xml:
            continue
        items = re.findall(r"<item>(.*?)</item>", xml, re.S)
        for item in items[:50]:  # cap per feed
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m and desc_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            link = link_m.group(1).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1))
            desc = re.sub(r"\s+", " ", desc).strip()
            lower = (title + " " + desc).lower()
            if not any(kw.lower() in lower for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(title + " " + desc):
                continue
            emails = _extract_real_emails(desc)
            # company from <ai:company> or parse title
            comp_m = re.search(r'<ai:company>(.*?)</ai:company>', item, re.S)
            company = (comp_m.group(1).strip() if comp_m
                       else re.split(r" - | at ", title, 1)[0].strip())
            leads.append({
                "company": company,
                "role": title,
                "source": "ai-jobs.net",
                "source_url": link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400],
            })
    return leads


def scrape_reddit_ml_jobs():
    """Reddit r/forhire, r/jobbit, r/MachineLearning, r/RemoteJobs, etc.

    Reddit's .json / .rss endpoints are now blocked without auth. So we
    hit Bing's public RSS search (no auth) for site:reddit.com queries
    in the job-hire subs. Each result is a real post with a permalink
    we can revisit.
    """
    leads = []
    # Bing query: site:reddit.com restricted to hiring subs, with AI/ML keywords
    queries = [
        ('site:reddit.com/r/forhire (hiring OR "we are hiring") '
         '(AI OR ML OR "data engineer" OR "LLM" OR "data scientist")'),
        ('site:reddit.com/r/jobbit (hiring OR "we are hiring") '
         '(AI OR ML OR "data engineer" OR "LLM" OR "data scientist")'),
        ('site:reddit.com/r/MachineLearning (hiring OR "we are hiring") '
         '(AI OR ML OR "data engineer" OR "LLM" OR "data scientist")'),
        ('site:reddit.com/r/RemoteJobs (hiring OR "we are hiring") '
         '(AI OR ML OR "data engineer" OR "LLM" OR "data scientist")'),
        ('site:reddit.com/r/dataengineering (hiring OR "we are hiring")'),
    ]
    for q in queries:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode(
            {"q": q, "format": "rss", "count": "30"}
        )
        code, xml = _curl(url, timeout=15)
        if code != 200 or not xml or "<rss" not in xml[:200].lower():
            continue
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1)) if desc_m else ""
            desc = re.sub(r"&[a-z]+;", " ", desc)
            desc = re.sub(r"\s+", " ", desc).strip()
            text = f"{title}\n{desc}"
            if EXCLUDE_TITLE.search(text):
                continue
            # Must actually mention our keyword set
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            # Filter FAQ/meta posts
            if re.search(r"\b(FAQ|meta|thread|announcement)\b", text, re.I):
                continue
            emails = _extract_real_emails(text)
            # Reddit permalink sometimes is missing - construct a fallback
            url_link = link_m.group(1).strip()
            if "reddit.com" not in url_link:
                continue
            # Try to extract company from the title
            company = None
            m = re.search(r"(?:at|@|for)\s+([A-Z][\w&'.\- ]{1,40})(?:\s+|,|\.|\|)",
                          title)
            if m:
                company = m.group(1).strip().rstrip("—-–")
            if not company:
                m = re.search(r"\[(?:Hiring|Hire)\]\s*(.*?)(?:\s*[\|\-—–]|\s*$)",
                              title)
                if m:
                    company = m.group(1).strip()[:60]
            if not company:
                # Pull subreddit from URL
                sm = re.search(r"reddit\.com/r/(\w+)/", url_link)
                company = f"r/{sm.group(1)}" if sm else "reddit"
            leads.append({
                "company": company,
                "role": title[:120],
                "source": f"reddit (via bing)",
                "source_url": url_link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400] or title[:400],
            })
    return leads


def scrape_twitter_x_jobs():
    """X/Twitter 'hiring' / 'we are hiring' posts.

    Uses the public syndication API at tweet-url.json — no auth needed
    for individual tweet lookups, but the public search is rate-limited
    to ~180 calls/15min. We hit a small set of high-signal queries.

    If you have TWITTER_BEARER_TOKEN in env, we use the v2 search API
    (much better rate limit + longer history).
    """
    leads = []
    bearer = os.getenv("TWITTER_BEARER_TOKEN", "").strip()
    queries = [
        "we are hiring AI engineer",
        "hiring ML engineer remote",
        "looking for AI agent engineer",
        "hiring data platform engineer",
        "hiring senior AI LLM",
        "hiring RAG engineer",
        "hiring GenAI engineer",
    ]
    if bearer:
        # v2 recent search
        for q in queries:
            url = (
                "https://api.twitter.com/2/tweets/search/recent"
                f"?query={urllib.parse.quote(q + ' -is:retweet lang:en')}"
                "&max_results=50&tweet.fields=created_at,author_id,text"
                "&expansions=author_id&user.fields=username,name,description"
            )
            try:
                out = subprocess.run(
                    ["curl", "-sL", "-m", "20",
                     "-H", f"Authorization: Bearer {bearer}",
                     "-A", "avilx-lead-bot/1.0",
                     url],
                    capture_output=True, text=True, timeout=25,
                )
                if out.returncode != 0 or not out.stdout:
                    continue
                data = json.loads(out.stdout)
            except Exception:
                continue
            users = {u["id"]: u for u in data.get("includes", {}).get("users", [])}
            for t in data.get("data", []) or []:
                text = t.get("text", "")
                if EXCLUDE_TITLE.search(text):
                    continue
                emails = _extract_real_emails(text)
                urls = re.findall(r"https?://[^\s)\"']+", text)
                urls = [u for u in urls if "twitter.com" not in u and "x.com" not in u]
                if not emails and not urls:
                    continue
                author = users.get(t.get("author_id", ""), {}) or {}
                handle = author.get("username", "unknown")
                company = (author.get("name") or handle).strip()[:60]
                leads.append({
                    "company": company or f"@{handle}",
                    "role": text[:120],
                    "source": f"twitter @{handle}",
                    "source_url": f"https://x.com/{handle}/status/{t.get('id')}",
                    "contact_email": emails[0] if emails else None,
                    "extra_emails": emails[1:5],
                    "extra_urls": urls[:3],
                    "raw_excerpt": text[:400],
                })
    else:
        # Fallback: Nitter public instances (often down, but worth a try)
        nitter_hosts = ["nitter.net", "nitter.poast.org", "nitter.privacydev.net"]
        for q in queries[:3]:  # cap to keep this fast
            for host in nitter_hosts:
                url = f"https://{host}/search?f=tweets&q={urllib.parse.quote(q)}"
                code, html = _curl(url, timeout=10)
                if code != 200 or not html:
                    continue
                # Pull tweet text + handle from Nitter's HTML
                for m in re.finditer(
                    r'<a class="username"[^>]*>@([\w]+)</a>.*?'
                    r'<div class="tweet-content[^"]*"[^>]*>(.*?)</div>',
                    html, re.S,
                ):
                    handle = m.group(1)
                    body = re.sub(r"<[^>]+>", " ", m.group(2))
                    body = re.sub(r"\s+", " ", body).strip()
                    if not body or EXCLUDE_TITLE.search(body):
                        continue
                    emails = _extract_real_emails(body)
                    if not emails:
                        continue
                    leads.append({
                        "company": f"@{handle}",
                        "role": body[:120],
                        "source": f"twitter @{handle} (via nitter)",
                        "source_url": f"https://x.com/{handle}",
                        "contact_email": emails[0],
                        "extra_emails": emails[1:5],
                        "raw_excerpt": body[:400],
                    })
                if leads:
                    break  # one nitter host succeeded
    return leads


def scrape_remotive():
    """Remotive.io public job feed — JSON API, no auth.

    Capped to software/developer roles and our keyword set.
    """
    leads = []
    url = "https://remotive.com/api/remote-jobs?category=software-dev&limit=100"
    code, body = _curl(url, timeout=20)
    if code != 200 or not body:
        return leads
    try:
        data = json.loads(body)
    except Exception:
        return leads
    for jl in (data.get("jobs") or [])[:50]:
        title = (jl.get("title") or "").strip()
        company = (jl.get("company_name") or "").strip()
        desc = (jl.get("description") or "")
        text = f"{title}\n{desc}"
        if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
            continue
        if EXCLUDE_TITLE.search(text):
            continue
        # Strip HTML for email extraction
        text_plain = re.sub(r"<[^>]+>", " ", text)
        emails = _extract_real_emails(text_plain)
        leads.append({
            "company": company or "Remotive",
            "role": title,
            "source": "remotive",
            "source_url": jl.get("url", ""),
            "contact_email": emails[0] if emails else None,
            "extra_emails": emails[1:5],
            "raw_excerpt": re.sub(r"\s+", " ", text_plain)[:400],
        })
    return leads


def scrape_jobicy():
    """Jobicy.com public feed — JSON API."""
    leads = []
    for tag in ["data-science", "ai-ml-engineering", "software-engineer", "devops"]:
        url = f"https://jobicy.com/api/v2/remote-jobs?count=50&tag={tag}"
        code, body = _curl(url, timeout=20)
        if code != 200 or not body:
            continue
        try:
            data = json.loads(body)
        except Exception:
            continue
        for jl in (data.get("jobList") or [])[:30]:
            title = (jl.get("jobTitle") or "").strip()
            company = (jl.get("companyName") or "").strip()
            desc = (jl.get("jobDescription") or "")
            text = f"{title}\n{desc}"
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(text):
                continue
            text_plain = re.sub(r"<[^>]+>", " ", text)
            emails = _extract_real_emails(text_plain)
            leads.append({
                "company": company or "Jobicy",
                "role": title,
                "source": f"jobicy:{tag}",
                "source_url": jl.get("url", ""),
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": re.sub(r"\s+", " ", text_plain)[:400],
            })
    return leads


def scrape_discord_jobs():
    """Public Discord servers that post jobs (no auth needed for public channels).

    Strategy: search for Discord server invite links on the open web via
    Google-style search. For each invite, we just record the URL — we
    don't join the server (that would need a user token).

    For practical leads, we focus on a small set of well-known public
    hiring servers whose invite links appear on Reddit/LinkedIn posts.

    Note: actual scraping inside Discord requires a user/bot token.
    Without one, this is a directory of leads-to-prospect, not direct
    contacts. Mark them with `apply_method=url` so the email pipeline
    skips them and a manual outreach workflow picks them up.
    """
    # Curated list of public AI/Data hiring Discord servers — invites are
    # stable. Update this list as you discover more.
    SERVERS = [
        ("MLOps Community",       "https://discord.gg/MLOps"),
        ("DSPy",                  "https://discord.gg/XCGyv2DuGM"),
        ("Weights & Biases",      "https://discord.gg/wandb"),
        ("LangChain",             "https://discord.gg/langchain"),
        ("LlamaIndex",            "https://discord.gg/eN6D2HQ6aX"),
        ("OpenAI Dev",            "https://discord.gg/openai"),
        ("HuggingFace",           "https://discord.gg/huggingface"),
        ("PyTorch",               "https://discord.gg/pytorch"),
        ("Databricks Community",  "https://discord.gg/databricks"),
        ("Snowflake Builders",    "https://discord.gg/snowflake"),
        ("dbt Community",         "https://discord.gg/getdbt"),
        ("Apache Airflow",        "https://airflow.apache.org/community/"),
    ]
    leads = []
    for name, invite in SERVERS:
        leads.append({
            "company": name,
            "role": "Discord community (look for #jobs / #hiring channels)",
            "source": "discord (directory)",
            "source_url": invite,
            "contact_email": None,
            "extra_emails": [],
            "raw_excerpt": f"Public hiring-focused Discord server: {invite}",
            "apply_method": "url",
        })
    return leads


def scrape_telegram_jobs():
    """Public Telegram channels that post jobs.

    Telegram's public channels can be fetched via the `t.me/s/<channel>`
    web preview — no auth needed. We crawl a curated list of well-known
    AI/Data hiring channels.
    """
    CHANNELS = [
        ("remoteai",       "https://t.me/s/remoteai"),
        ("ai_jobs",        "https://t.me/s/ai_jobs"),
        ("ml_jobs",        "https://t.me/s/ml_jobs"),
        ("data_jobs",      "https://t.me/s/data_jobs"),
        ("ds_jobs",        "https://t.me/s/ds_jobs"),
        ("remotedevjobs",  "https://t.me/s/remotedevjobs"),
        ("weworkremotely", "https://t.me/s/weworkremotely_jobs"),
    ]
    leads = []
    for ch_name, url in CHANNELS:
        code, html = _curl(url, timeout=15)
        if code != 200 or not html:
            continue
        # Each message is wrapped in <div class="tgme_widget_message_wrap">
        for m in re.finditer(
            r'<div class="tgme_widget_message_wrap"[^>]*>(.*?)(?=<div class="tgme_widget_message_wrap"|</div></div></div></div>\s*</div>\s*</body)',
            html, re.S,
        ):
            chunk = m.group(1)
            text_m = re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
                               chunk, re.S)
            if not text_m:
                continue
            text = re.sub(r"<[^>]+>", " ", text_m.group(1))
            text = re.sub(r"&[a-z]+;", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            if not text or len(text) < 20:
                continue
            lower = text.lower()
            if not any(kw.lower() in lower for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(text):
                continue
            emails = _extract_real_emails(text)
            leads.append({
                "company": f"Telegram @{ch_name}",
                "role": text[:120],
                "source": f"telegram:{ch_name}",
                "source_url": url,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": text[:400],
            })
        if not leads:
            # Still record the channel as a URL lead so we know it was checked
            leads.append({
                "company": f"Telegram @{ch_name}",
                "role": "Telegram hiring channel",
                "source": f"telegram:{ch_name}",
                "source_url": url,
                "contact_email": None,
                "raw_excerpt": "Telegram hiring channel — view on web to see posts",
                "apply_method": "url",
            })
    return leads


def scrape_asian_chat_jobs():
    """WeChat / Zalo / Line — Asian chat platforms.

    These are closed networks (no public search API like Discord/Telegram).
    We do a best-effort web search for public posts that mention hiring
    into these networks, then record the post URL as a manual-lead.

    Specifically we hit Bing's public search (no auth, ~10 queries/min)
    for WeChat Official Accounts that post jobs and Zalo OA channels.
    """
    leads = []
    queries = [
        '"wechat" "hiring" "AI engineer" "data scientist"',
        '"zalo" "tuyển" "AI engineer" OR "data engineer"',
        '"wechat group" "AI jobs" "apply"',
    ]
    for q in queries:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode({
            "q": q, "format": "rss",
        })
        code, xml = _curl(url, timeout=15)
        if code != 200 or not xml:
            continue
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1)) if desc_m else ""
            desc = re.sub(r"\s+", " ", desc).strip()
            text = f"{title}\n{desc}"
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            if EXCLUDE_TITLE.search(text):
                continue
            emails = _extract_real_emails(text)
            leads.append({
                "company": "WeChat/Zalo (CN/VN chat)",
                "role": title[:120],
                "source": "bing:wechat_zalo",
                "source_url": link_m.group(1).strip(),
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400] or title[:400],
                "apply_method": "url",  # mark as manual-outreach
            })
    return leads


def scrape_linkedin_jobs():
    """LinkedIn public job search.

    LinkedIn's public guest API (no auth needed) returns a JSON job
    listing when you hit the jobs search URL. We query it for AI/ML
    roles and extract the job IDs. The actual job page often has the
    recruiter's contact in the description (some posts include it;
    most don't — those are marked URL-only leads).

    For higher-quality results, set LINKEDIN_COOKIE in env to a
    logged-in `li_at` cookie. That gives us access to InMail-eligible
    recruiter profiles.

    NOTE: LinkedIn aggressively rate-limits and bans scrapers. We send
    at most 1 request per source per run.
    """
    leads = []
    # Only 2 queries — LinkedIn is slow + rate-limited
    queries = [
        ("AI engineer remote", "remote"),
        ("machine learning engineer remote", "remote"),
    ]
    for q, geo in queries:
        # LinkedIn's guest job search endpoint
        params = {"keywords": q, "location": geo or "Worldwide",
                  "f_TPR": "r86400",  # past 24h
                  "sortBy": "DD", "start": 0}
        if geo:
            params["geoId"] = ""
        url = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?" + \
              urllib.parse.urlencode(params)
        # LinkedIn blocks bots without proper UA + cookie
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_0) "
                          "AppleWebKit/537.36 (KHTML, like Gecko) "
                          "Chrome/129.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
        }
        li_at = os.getenv("LINKEDIN_COOKIE", "")
        if li_at:
            headers["Cookie"] = f"li_at={li_at}"
        try:
            out = subprocess.run(
                ["curl", "-sL", "-m", "8"] +  # 8s per query (LinkedIn is slow)
                sum([["-H", f"{k}: {v}"] for k, v in headers.items()], []) +
                [url],
                capture_output=True, text=True, timeout=12,
            )
            if out.returncode != 0 or not out.stdout:
                continue
            html = out.stdout
        except Exception:
            continue
        # Each job card: <div class="base-card" data-entity-urn="...">...
        for card in re.findall(
            r'<div class="base-card[^"]*"[^>]*>(.*?)</div></div></div>',
            html, re.S,
        )[:30]:
            title_m = re.search(r'<h3[^>]*class="base-search-card__title"[^>]*>(.*?)</h3>',
                                card, re.S)
            company_m = re.search(r'<h4[^>]*class="base-search-card__subtitle"[^>]*>.*?<a[^>]*>(.*?)</a>',
                                  card, re.S)
            link_m = re.search(r'<a[^>]*class="base-card__full-link"[^>]*href="([^"]+)"', card)
            if not (title_m and company_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            company = re.sub(r"<[^>]+>", "", company_m.group(1)).strip()
            link = link_m.group(1).split("?")[0] if link_m else ""
            text = f"{title} {company}"
            if EXCLUDE_TITLE.search(text):
                continue
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            leads.append({
                "company": company[:60] or "LinkedIn lead",
                "role": title[:120],
                "source": "linkedin",
                "source_url": link,
                "contact_email": None,  # LinkedIn never exposes emails
                "extra_emails": [],
                "raw_excerpt": f"{title} at {company}",
                "apply_method": "url",  # manual outreach
            })
    return leads


def scrape_indeed_jobs():
    """Indeed job search via Bing (Indeed deprecated their public RSS).

    Indeed now requires login for full job listings. We use Bing search
    restricted to site:indeed.com to find current job postings, then
    extract the company + role from the title. Most leads will be
    URL-only (no email exposed).
    """
    leads = []
    queries = [
        "site:indeed.com (AI OR ML OR \"data engineer\" OR LLM OR \"machine learning\") engineer remote",
        "site:indeed.com \"AI engineer\" \"$\" remote",
        "site:indeed.com (Databricks OR Spark OR Kafka OR Snowflake) engineer",
    ]
    for q in queries:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode(
            {"q": q, "format": "rss", "count": "30"}
        )
        code, xml = _curl(url, timeout=15)
        if code != 200 or not xml or "<rss" not in xml[:200].lower():
            continue
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S)[:20]:
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1)) if desc_m else ""
            desc = re.sub(r"\s+", " ", desc).strip()
            text = f"{title}\n{desc}"
            if EXCLUDE_TITLE.search(text):
                continue
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            link = link_m.group(1).strip()
            if "indeed.com" not in link:
                continue
            # Title format: "Title - Company - Location" or "Title at Company"
            parts = re.split(r"\s+(?:at|@|-)\s+", title)
            company = parts[1] if len(parts) >= 2 else "Indeed lead"
            actual_title = parts[0] if len(parts) >= 1 else title
            emails = _extract_real_emails(text)
            leads.append({
                "company": company[:60],
                "role": actual_title[:120],
                "source": "indeed (via bing)",
                "source_url": link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400] or title[:400],
                "apply_method": "url" if not emails else "email",
            })
    return leads


def scrape_monster_jobs():
    """Monster.com via Bing search (Monster deprecated their public RSS).

    Same approach as Indeed — Bing search restricted to site:monster.com.
    """
    leads = []
    queries = [
        "site:monster.com (AI OR ML OR \"data engineer\" OR LLM) engineer",
        "site:monster.com Databricks engineer",
        "site:monster.com \"data platform\" engineer",
    ]
    for q in queries:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode(
            {"q": q, "format": "rss", "count": "25"}
        )
        code, xml = _curl(url, timeout=15)
        if code != 200 or not xml or "<rss" not in xml[:200].lower():
            continue
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S)[:15]:
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1)) if desc_m else ""
            desc = re.sub(r"\s+", " ", desc).strip()
            text = f"{title}\n{desc}"
            if EXCLUDE_TITLE.search(text):
                continue
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            link = link_m.group(1).strip()
            if "monster.com" not in link:
                continue
            parts = re.split(r"\s+(?:at|@|-)\s+", title)
            company = parts[1] if len(parts) >= 2 else "Monster lead"
            actual_title = parts[0] if len(parts) >= 1 else title
            emails = _extract_real_emails(text)
            leads.append({
                "company": company[:60],
                "role": actual_title[:120],
                "source": "monster (via bing)",
                "source_url": link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400] or title[:400],
                "apply_method": "url" if not emails else "email",
            })
    return leads


def scrape_glassdoor_jobs():
    """Glassdoor via Bing search (public job URLs only — no easy apply data).

    Glassdoor's anti-bot is very aggressive; this is a low-yield but
    high-quality source for senior roles.
    """
    leads = []
    queries = [
        "site:glassdoor.com AI engineer remote",
        "site:glassdoor.com machine learning engineer",
        "site:glassdoor.com LLM engineer",
        "site:glassdoor.com data platform engineer",
    ]
    for q in queries:
        url = "https://www.bing.com/search?" + urllib.parse.urlencode(
            {"q": q, "format": "rss", "count": "25"}
        )
        code, xml = _curl(url, timeout=15)
        if code != 200 or not xml or "<rss" not in xml[:200].lower():
            continue
        for item in re.findall(r"<item>(.*?)</item>", xml, re.S)[:15]:
            title_m = re.search(r"<title>(.*?)</title>", item, re.S)
            link_m = re.search(r"<link>(.*?)</link>", item)
            desc_m = re.search(r"<description>(.*?)</description>", item, re.S)
            if not (title_m and link_m):
                continue
            title = re.sub(r"<[^>]+>", "", title_m.group(1)).strip()
            desc = re.sub(r"<[^>]+>", " ", desc_m.group(1)) if desc_m else ""
            desc = re.sub(r"\s+", " ", desc).strip()
            text = f"{title}\n{desc}"
            if EXCLUDE_TITLE.search(text):
                continue
            if not any(kw.lower() in text.lower() for kw in SCRAPE_KEYWORDS):
                continue
            link = link_m.group(1).strip()
            if "glassdoor.com" not in link:
                continue
            # Title format varies; try to extract company
            parts = re.split(r"\s+(?:at|@|-)\s+", title)
            company = parts[1] if len(parts) >= 2 else "Glassdoor lead"
            emails = _extract_real_emails(text)
            leads.append({
                "company": company[:60],
                "role": title[:120],
                "source": "glassdoor (via bing)",
                "source_url": link,
                "contact_email": emails[0] if emails else None,
                "extra_emails": emails[1:5],
                "raw_excerpt": desc[:400] or title[:400],
                "apply_method": "url",
            })
    return leads


SCRAPERS = [
    ("hn_who_is_hiring",   scrape_hn_who_is_hiring),
    ("weworkremotely",     scrape_weworkremotely),
    ("ai_jobs_net",        scrape_ai_jobs_net),
    ("reddit_ml_jobs",     scrape_reddit_ml_jobs),
    ("twitter_x_jobs",     scrape_twitter_x_jobs),
    ("remotive",           scrape_remotive),
    ("jobicy",             scrape_jobicy),
    ("discord_jobs",       scrape_discord_jobs),
    ("telegram_jobs",      scrape_telegram_jobs),
    ("asian_chat_jobs",    scrape_asian_chat_jobs),
    ("linkedin_jobs",      scrape_linkedin_jobs),
    ("indeed_jobs",        scrape_indeed_jobs),
    ("monster_jobs",       scrape_monster_jobs),
    ("glassdoor_jobs",     scrape_glassdoor_jobs),
]


def scrape_all():
    """Run every scraper in parallel, return de-duped list keyed on (company, role).

    Each scraper runs in its own thread with a 60s hard timeout. The total
    wall-clock is bounded by the slowest scraper instead of the sum of all
    of them. Set AVILX_SCRAPE_PARALLEL=0 to fall back to sequential.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    use_parallel = os.getenv("AVILX_SCRAPE_PARALLEL", "1") == "1"
    timeout = int(os.getenv("AVILX_SCRAPE_TIMEOUT", "60"))
    all_leads = []
    print(f"  running {len(SCRAPERS)} scrapers "
          f"({'parallel' if use_parallel else 'sequential'}, "
          f"timeout={timeout}s each)")
    if use_parallel:
        with ThreadPoolExecutor(max_workers=len(SCRAPERS)) as pool:
            futures = {pool.submit(fn): name for name, fn in SCRAPERS}
            # Track unfinished futures so we can cancel them if the
            # overall timeout fires. Without this, a stuck Playwright
            # Chromium browser (used by scrape_x_com) outlives the
            # Python process and becomes an orphan.
            unfinished = set(futures)
            try:
                for fut in as_completed(futures, timeout=timeout + 30):
                    unfinished.discard(fut)
                    name = futures[fut]
                    try:
                        found = fut.result(timeout=timeout)
                        print(f"  scrape.{name}: {len(found)} candidates")
                        all_leads.extend(found)
                    except Exception as e:
                        print(f"  scrape.{name} error: {type(e).__name__}: {str(e)[:80]}")
            except (TimeoutError, Exception) as e:
                if str(e) == "" or "TimeoutError" in type(e).__name__:
                    print(f"  scrape: overall timeout — cancelling "
                          f"{len(unfinished)} unfinished scraper(s)")
                else:
                    print(f"  scrape: loop error: {type(e).__name__}: {str(e)[:80]}")
            for fut in unfinished:
                fut.cancel()
    else:
        for name, fn in SCRAPERS:
            try:
                found = fn()
                print(f"  scrape.{name}: {len(found)} candidates")
                all_leads.extend(found)
            except Exception as e:
                print(f"  scrape.{name} error: {e}")
    # Dedup in-process
    seen = set()
    deduped = []
    for ld in all_leads:
        key = (ld["company"].lower(), ld["role"][:60].lower())
        if key in seen:
            continue
        seen.add(key)
        deduped.append(ld)
    return deduped


# =============================================================
# 2. ENRICH — for URL-only leads, hunt for a contact email
# =============================================================

def enrich_url_only_lead(lead):
    """Given a lead dict with no contact_email but with source_url,
    try to find a real contact email on the source page or the company domain.
    Returns updated lead."""
    from db.lead_store import find_duplicate

    url = lead.get("source_url")
    if not url or lead.get("contact_email"):
        return lead

    # 1. Fetch source page, scan for emails
    code, html = _curl(url, timeout=12)
    if code == 200 and html:
        emails = _extract_real_emails(html)
        if emails:
            lead["contact_email"] = emails[0]
            lead["extra_emails"] = emails[1:5]
            return lead

    # 2. Derive company domain, probe /careers /contact /hiring
    domain = (_company_domain_from_url(url)
              or _known_domain_for_company(lead["company"])
              or _company_domain_from_company(lead["company"]))
    if not domain:
        return lead
    for path in ("/careers", "/careers/", "/jobs", "/jobs/", "/hiring",
                 "/contact", "/contact-us", "/team", "/about", "/about-us"):
        probe = f"https://{domain}{path}"
        code, html = _curl(probe, timeout=10)
        if code == 200 and html:
            emails = _extract_real_emails(html)
            if emails:
                lead["contact_email"] = emails[0]
                lead["extra_emails"] = emails[1:5]
                lead["enrich_source"] = probe
                return lead
    return lead


def _company_domain_from_url(url):
    try:
        host = urllib.parse.urlparse(url).hostname or ""
        host = host.lower()
        if host.startswith("www."):
            host = host[4:]
        if host.endswith("linkedin.com") or host.endswith("indeed.com"):
            return None
        # Only treat as company site if it has at least 2 dots
        if host.count(".") >= 1 and not host.endswith(".gg"):
            return host
    except Exception:
        pass
    return None


def _company_domain_from_company(company):
    """Heuristic: 'Acme Corp' -> 'acmecorp.com' (just guess; we verify by probe)."""
    if not company or company == "Unknown (HN)":
        return None
    slug = re.sub(r"[^A-Za-z0-9]", "", company).lower()
    if not slug:
        return None
    return f"{slug}.com"


def _known_domain_for_company(company):
    """Authoritative company→domain lookup, if we know the company.

    Used to probe for a genuinely published address. The domain is known;
    the mailbox is not — the probe verifies by fetching the company's
    own pages.
    """
    try:
        from find_more_leads import domain_for_company
        return domain_for_company(company)
    except Exception:
        return None


# =============================================================
# 3+4. DEDUP + QUEUE — insert net-new into Postgres
# =============================================================

def queue_leads(leads, dry=False):
    """Insert leads into Postgres, skipping duplicates.

    Returns (inserted, skipped) counts.
    """
    from db.lead_store import insert_lead, find_duplicate
    inserted, skipped, errored = 0, 0, 0
    # Patterns that scream "this is a test row, not a real lead" — skip them
    JUNK_EMAIL_RE = re.compile(
        r"@(?:example\.com|example\.org|test\.com|localhost|invalid)$",
        re.I,
    )
    JUNK_COMPANY_RE = re.compile(
        r"^(?:TestCo|OldCo|DemoCo|SampleCo|FakeCo)[-_]?[a-f0-9]+$",
        re.I,
    )
    for ld in leads:
        try:
            email = (ld.get("contact_email") or "").strip()
            company = (ld.get("company") or "").strip()
            # Skip test/junk rows before they waste a send slot
            if email and JUNK_EMAIL_RE.search(email):
                skipped += 1
                continue
            if company and JUNK_COMPANY_RE.match(company):
                skipped += 1
                continue
            # If no email and not enrichable, mark for manual follow-up
            if not email:
                # Try enrich
                ld = enrich_url_only_lead(ld)
                email = (ld.get("contact_email") or "").strip()
            if not email:
                # Skip but record as URL-only lead (apply_method=url)
                role = ld["role"]
            else:
                role = ld["role"]
            # Dedupe: by company + email (or company + role if no email)
            dup = find_duplicate(ld["company"], email or f"no-email@{ld['source']}", role)
            if dup:
                skipped += 1
                continue
            if dry:
                inserted += 1
                continue
            cover_subject, cover_body = _build_cover_letter(ld)
            stack = _guess_stack(ld)
            lead_row = {
                "company": ld["company"],
                "role": role,
                "contact_email": email,
                "contact_phone": None,
                "apply_method": "email" if email else "url",
                "stack": stack,
                "rate": "Not listed",
                "source_url": ld.get("source_url", ""),
                "jd_text": ld.get("raw_excerpt", ""),
                "cover_letter_subject": cover_subject,
                "cover_letter_body": cover_body,
            }
            insert_lead(lead_row, source=f"autopilot:{ld.get('source','unknown')}")
            inserted += 1
        except Exception as e:
            errored += 1
            print(f"  queue error for {ld.get('company')}: {e}")
    return inserted, skipped, errored


def _guess_stack(lead):
    text = (lead.get("role", "") + " " + lead.get("raw_excerpt", "")).lower()
    bits = []
    for k in ("python", "pytorch", "tensorflow", "langchain", "llama",
              "rag", "llm", "openai", "anthropic", "aws", "azure", "gcp",
              "databricks", "snowflake", "spark", "kubernetes", "kafka",
              "airflow", "dbt", "vector", "embedding", "agent", "agentic",
              "mlops", "fine-tun", "transformer", "nlp", "cv", "computer vision"):
        if k in text:
            bits.append(k)
    return ", ".join(bits[:10]) or "AI / ML"


def _build_cover_letter(lead):
    """Render a short, role-aware cover letter.

    Branches on lead.apply_mode:
      - 'apply_personal' → Prem personally applies (cover_letter.render_solo_*)
      - 'pitch_pod'      → Avilx pod pitch (cover_letter.render_* — default)

    The cover_letter.render_for_mode() dispatcher handles both
    so this function is now a thin wrapper.
    """
    from cover_letter import render_for_mode
    return render_for_mode(lead)[:2]


# =============================================================
# 5. EMAIL — send queued leads with daily cap
# =============================================================

def send_queued_emails(max_emails=None, dry=False, mode="pitch_pod"):
    """Pull pending email leads from Postgres, send up to max_emails, mark sent.

    mode:
      'pitch_pod'      — default; only Avilx-pod-pitch leads
                         (column value 'pitch_pod')
      'apply_personal' — only Prem-personal-apply leads
                         (column value 'apply_personal')
      'both'           — both queues interleaved by lead id

    Each lead's stored cover_letter_subject/body (rendered at queue time,
    matching its apply_mode) is what actually gets sent — the mode arg
    here is only a *selector* for which rows to pull, not a re-renderer.

    DRY_RUN=true in .env forces dry mode even when the caller passes
    dry=False. That is the master kill switch: no caller, shell script
    or cron entry can accidentally send while it is on.
    """
    if DRY_RUN:
        if not dry:
            print("  [dry] DRY_RUN=true in .env — no emails will be sent")
        dry = True
    from db.lead_store import get_pending_leads, update_status, is_opted_out
    if max_emails is None:
        max_emails = DAILY_LIMIT

    pending = [l for l in get_pending_leads()
               if l.get("contact_email") and l.get("apply_method") == "email"]
    pending = [l for l in pending if not is_opted_out(l["contact_email"])]
    # Verified-address filter: only mail an address the company actually
    # publishes. An address that is not in state/verified_emails.py was
    # never checked against a company-controlled page — it may be a
    # pipeline guess (f"careers@{domain}"), and guessing is what got the
    # sender account throttled at a 27.3% bounce rate.
    try:
        from state.verified_emails import is_verified
        before = len(pending)
        pending = [l for l in pending if is_verified(l["contact_email"])]
        skipped_unverified = before - len(pending)
        if skipped_unverified:
            print(f"  [verified] skipped {skipped_unverified} leads whose "
                  f"address is not confirmed published by the company")
    except Exception as e:
        # If the verify store is missing/broken, fail closed: an
        # unverified send is worse than a missed send.
        print(f"  [verified] warn: {e} — skipping all sends this run")
        return 0, 0, 0
    # BOUNCE_DENY filter: skip any email whose domain has bounced before
    # (e.g. careers@<X> for companies without a real careers mailbox).
    # This is the cheapest way to drop the bounce rate — SMTP RCPT TO
    # validation won't help (Gmail accepts anything) and full SMTP
    # probe-per-lead adds 1-2s per send.
    #
    # Match by REGISTERED domain, not full domain — otherwise
    # jobs@mail.workable.com would slip past a denylist entry for
    # "workable.com". The find_more_leads scraper uses the same
    # extraction (lib.email_guard._reg_domain), which also handles
    # two-label public suffixes like 'com.au'.
    from lib.email_guard import _reg_domain as _reg_domain
    try:
        from state.bounce_deny_store import BOUNCE_DENY
        before = len(pending)
        pending = [l for l in pending
                   if _reg_domain(l["contact_email"]) not in BOUNCE_DENY]
        skipped_bounce = before - len(pending)
        if skipped_bounce:
            print(f"  [bounce-deny] skipped {skipped_bounce} leads on denylisted domains")
    except Exception as e:
        # If the deny store is missing/broken, fail open — better to send
        # a few extra emails than to silently block all sends.
        print(f"  [bounce-deny] warn: {e}")
    # Apply mode filter at the cursor, not in Python — single round-trip.
    if mode != "both":
        pending = [l for l in pending
                   if (l.get("apply_mode") or "pitch_pod") == mode]
    pending = pending[:max_emails]

    sent, failed, bounced = 0, 0, 0
    _MODE_LABELS = {
        "pitch_pod": "POD-PITCH",
        "apply_personal": "APPLY-PERSONAL",
    }
    for lead in pending:
        if dry:
            md = lead.get("apply_mode", "pitch_pod")
            label = _MODE_LABELS.get(md, md.upper())
            print(f"  [dry] [{label}] would email {lead['contact_email']} re: {lead['company']}")
            sent += 1
            continue
        try:
            _send_one(lead)
            update_status(lead["id"], "sent_email")
            # Append to send_log so the tail-log check (lib/email_guard)
            # can dedup this recipient for the next 24h. Without this
            # call, the guard would re-allow a recipient we just sent to.
            try:
                from db.lead_store import log_send
                log_send(
                    lead["id"],
                    lead["contact_email"],
                    lead.get("cover_letter_subject") or "",
                    "success",
                )
            except Exception as _e:
                # Never fail a send because of a log write
                print(f"    ⚠️  log_send failed: {_e}")
            sent += 1
            print(f"  ✅ {lead['company']} → {lead['contact_email']}")
            if sent < len(pending):
                time.sleep(DELAY_BETWEEN_EMAILS_SEC)
        except RecipientInvalid as e:
            # Hard bounce from SMTP (or our own MX probe). Mark status='bounced'
            # (NOT 'failed') so the lead is permanently blocked and the
            # bounce flow can auto-add the domain to BOUNCE_DENY on the
            # next IMAP poll. Without this routing, the 27% bounce rate
            # throttle keeps re-triggering.
            try:
                from db.lead_store import mark_bounced_by_id
                mark_bounced_by_id(lead["id"], reason=f"{e.code} {e.reason[:80]}")
            except Exception as _e:
                print(f"    ⚠️  mark_bounced_by_id failed: {_e}")
                update_status(lead["id"], "failed", error=str(e))
            bounced += 1
            print(f"  🚫 {lead['company']} → {lead['contact_email']}  bounced: {e.code} {e.reason[:60]}")
            # No sleep — bounced sends are cheap, no need to throttle.
        except Exception as e:
            update_status(lead["id"], "failed", error=str(e))
            try:
                from db.lead_store import log_send
                log_send(lead["id"], lead["contact_email"],
                         lead.get("cover_letter_subject") or "",
                         "fail", error=str(e)[:200])
            except Exception:
                pass
            failed += 1
            print(f"  ❌ {lead['company']} → {lead['contact_email']}  err: {e}")
    return sent, failed, bounced


def _pick_resume(lead) -> Optional[Path]:
    """Return the Path to the best resume to attach for this lead.

    Order:
      1. A JD-tailored .docx (or .pdf) generated for this (company, role).
      2. The resume_file path the lead row already has.
      3. The default RESUME_DIR / Prem_Resume_2026.pdf.

    Returns None if no resume is found at all.
    """
    # 1) JD-tailored: best fit if available
    try:
        from resume_tailor import tailor_resume
        tailored = tailor_resume(lead)
        if tailored and tailored.exists():
            return tailored
    except Exception as e:
        # Tailoring is best-effort — never break a send because of it.
        import sys
        print(f"    ⚠️  resume_tailor failed for lead {lead.get('id')}: {e}",
              file=sys.stderr)

    # 2) Lead's stored resume_file. Defense-in-depth: refuse any
    # path that resolves outside RESUME_DIR. resume_file comes from
    # the leads table; today only trusted writers set it, but a
    # future migration / backfill / compromised credentials could
    # set it to /etc/passwd and exfiltrate via email attachment.
    rf = lead.get("resume_file")
    if rf:
        try:
            resume_root = RESUME_DIR.resolve()
            # First try RESUME_DIR / rf (the common case)
            p = (RESUME_DIR / rf).resolve()
            if p.is_relative_to(resume_root) and p.exists():
                return p
            # If rf is an absolute path inside RESUME_DIR, accept it
            p_abs = Path(rf).resolve()
            if p_abs.is_relative_to(resume_root) and p_abs.exists():
                return p_abs
            # Path is outside RESUME_DIR — refuse silently rather
            # than crash, so a single bad row doesn't break the loop.
            import sys as _sys
            print(f"    ⚠️  resume_file outside RESUME_DIR, skipping: {rf}",
                  file=_sys.stderr)
        except (OSError, ValueError):
            pass

    # 3) Default fallback
    for name in ("Prem_Resume_2026.pdf", "Pv_Cv_Data_Ai_2026.pdf",
                 "PREM_2026.pdf", "Prem_Resume_2026.docx"):
        p = RESUME_DIR / name
        if p.exists():
            return p
    return None


def _render_email_html(lead: dict) -> str:
    """Render the designed HTML body of the email.

    Layout:
      - Navy gradient header with "Avilx" + tagline + role pill
      - Hi {company} line
      - The cover letter (cover_letter_body) — auto-converted \n to <br>
      - Value-prop strip: BUILD · DEPLOY · ENGINEERS
      - Stats strip: 15+ yrs · 7+ clouds · $40-70/hr · 8+ yrs avg
      - Signature block
      - Footer with tracking_id, unsubscribe mailto, anti-spam disclosure
    """
    company = (lead.get("company") or "your team").strip()
    role = (lead.get("role") or "this role").strip()
    tracking_id = (lead.get("tracking_id") or "").strip()
    body_text = (lead.get("cover_letter_body")
                 or "Hi — quick intro from Avilx, a senior AI/Data/ML/Cloud pod.")

    # Convert cover letter body to HTML (preserve paragraphs)
    # Each \n\n → </p><p>, single \n → <br>
    paragraphs = []
    for chunk in re.split(r"\n{2,}", body_text.strip()):
        chunk = chunk.strip()
        if not chunk:
            continue
        # Strip the PERSONAL_SIG lines from the body — we render our own sig
        if "Avilx — Global Build" in chunk or "Delivery:" in chunk[:30]:
            continue
        if FROM_NAME in chunk and "Avilx" in chunk and len(chunk) < 600:
            continue
        # Escape HTML FIRST so any < > & in the raw body become
        # entities. The **bold** regex below still works because ** is
        # not escaped, and the <strong> tags we add are then real tags,
        # not user-controlled.
        html_chunk = _html.escape(chunk, quote=False)
        html_chunk = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html_chunk)
        html_chunk = html_chunk.replace("\n", "<br>")
        paragraphs.append(f"<p>{html_chunk}</p>")

    # Footer (tracking + opt-out).
    # The unsubscribe link deliberately points at the generic AVILX_EMAIL
    # mailbox, NOT the sender address — one-click unsubscribe has to land
    # somewhere that is monitored regardless of who sent the email.
    unsub_mailto = (
        f"mailto:{AVILX_UNSUB_EMAIL}?subject=unsubscribe%20{urllib.parse.quote(company)}"
        f"&body=Please%20remove%20me%20from%20the%20Avilx%20outreach%20list."
    )
    tracking_pill = (
        f'<span style="display:inline-block;padding:2px 8px;'
        f'background:#f1f5f9;color:#475569;border-radius:10px;'
        f'font-size:11px;font-family:Menlo,monospace;">'
        f'tracking: {tracking_id}</span>'
    ) if tracking_id else ""

    # Escape any HTML in company/role for safety
    from html import escape
    company_safe = escape(company)
    role_safe = escape(role)

    # JD snippet (short, in italics) — to prove we read the JD
    jd_snippet = ""
    raw = (lead.get("jd_text") or "").strip()
    if raw:
        snippet = re.sub(r"\s+", " ", raw)[:160]
        if len(raw) > 160:
            snippet += "…"
        jd_snippet = (
            f'<p style="margin:14px 0 4px;font-size:12px;color:#94a3b8;'
            f'font-style:italic;line-height:1.5;border-left:3px solid #cbd5e1;'
            f'padding-left:10px;">{escape(snippet)}</p>'
        )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="color-scheme" content="light only">
<title>Avilx × {company_safe}</title>
</head>
<body style="margin:0;padding:0;background:#f1f5f9;
             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,
                          'Helvetica Neue',Arial,sans-serif;
             color:#1e293b;-webkit-font-smoothing:antialiased;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="background:#f1f5f9;padding:24px 12px;">
  <tr>
    <td align="center">
      <table role="presentation" width="600" cellpadding="0" cellspacing="0"
             style="max-width:600px;background:#ffffff;border-radius:12px;
                    overflow:hidden;box-shadow:0 4px 20px rgba(15,23,42,0.08);">

        <!-- Header: navy gradient -->
        <tr>
          <td style="background:linear-gradient(135deg,#0f172a 0%,#1e3a8a 60%,#1d4ed8 100%);
                     padding:28px 32px 24px;color:#ffffff;">
            <div style="font-size:13px;letter-spacing:0.18em;
                        text-transform:uppercase;color:#93c5fd;margin-bottom:4px;">
              Global Build · Deploy · Engineers
            </div>
            <div style="font-size:30px;font-weight:700;letter-spacing:-0.02em;
                        line-height:1.1;margin:0;">
              Avilx<span style="color:#60a5fa;">.</span>
            </div>
            <div style="font-size:14px;color:#cbd5e1;margin-top:10px;
                        line-height:1.5;">
              Senior-only AI · Data · ML · Cloud pod<br>
              Databricks Champion · 7+ clouds · 8+ yrs avg
            </div>
            <div style="margin-top:18px;display:inline-block;
                        background:rgba(255,255,255,0.12);border:1px solid rgba(255,255,255,0.25);
                        padding:6px 14px;border-radius:99px;font-size:13px;
                        color:#e0e7ff;">
              re: <strong style="color:#ffffff;">{role_safe}</strong>
              {f' at <strong style="color:#ffffff;">{company_safe}</strong>' if company_safe != "your team" else ""}
            </div>
          </td>
        </tr>

        <!-- Body -->
        <tr>
          <td style="padding:28px 32px 12px;font-size:15px;line-height:1.7;
                     color:#1e293b;">
            {''.join(paragraphs)}
            {jd_snippet}
          </td>
        </tr>

        <!-- Value-prop strip -->
        <tr>
          <td style="padding:14px 32px 0;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0"
                   style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;
                          overflow:hidden;">
              <tr>
                <td style="padding:14px 0;text-align:center;width:33.33%;
                           border-right:1px solid #e2e8f0;">
                  <div style="font-size:11px;color:#64748b;letter-spacing:0.1em;
                              text-transform:uppercase;">Build</div>
                  <div style="font-size:14px;font-weight:600;color:#0f172a;margin-top:2px;">
                    Production in 2 wks
                  </div>
                </td>
                <td style="padding:14px 0;text-align:center;width:33.33%;
                           border-right:1px solid #e2e8f0;">
                  <div style="font-size:11px;color:#64748b;letter-spacing:0.1em;
                              text-transform:uppercase;">Deploy</div>
                  <div style="font-size:14px;font-weight:600;color:#0f172a;margin-top:2px;">
                    On your cloud
                  </div>
                </td>
                <td style="padding:14px 0;text-align:center;width:33.33%;">
                  <div style="font-size:11px;color:#64748b;letter-spacing:0.1em;
                              text-transform:uppercase;">Engineers</div>
                  <div style="font-size:14px;font-weight:600;color:#0f172a;margin-top:2px;">
                    Senior-only, 8+ yrs
                  </div>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- Stats strip -->
        <tr>
          <td style="padding:18px 32px 0;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td style="text-align:center;width:25%;">
                  <div style="font-size:22px;font-weight:700;color:#1d4ed8;line-height:1;">15+</div>
                  <div style="font-size:11px;color:#64748b;margin-top:4px;
                              text-transform:uppercase;letter-spacing:0.08em;">years</div>
                </td>
                <td style="text-align:center;width:25%;">
                  <div style="font-size:22px;font-weight:700;color:#1d4ed8;line-height:1;">7+</div>
                  <div style="font-size:11px;color:#64748b;margin-top:4px;
                              text-transform:uppercase;letter-spacing:0.08em;">clouds</div>
                </td>
                <td style="text-align:center;width:25%;">
                  <div style="font-size:22px;font-weight:700;color:#1d4ed8;line-height:1;">$40-70</div>
                  <div style="font-size:11px;color:#64748b;margin-top:4px;
                              text-transform:uppercase;letter-spacing:0.08em;">/hr staff</div>
                </td>
                <td style="text-align:center;width:25%;">
                  <div style="font-size:22px;font-weight:700;color:#1d4ed8;line-height:1;">$120-180</div>
                  <div style="font-size:11px;color:#64748b;margin-top:4px;
                              text-transform:uppercase;letter-spacing:0.08em;">/hr squad</div>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- Signature -->
        <tr>
          <td style="padding:24px 32px 4px;font-size:14px;line-height:1.7;
                     color:#1e293b;">
            <p style="margin:0 0 4px;">— {FROM_NAME}</p>
            <p style="margin:0;color:#475569;font-size:13px;">
              Founder · Avilx<br>
              <a href="{YOUR_WEBSITE}" style="color:#1d4ed8;text-decoration:none;">{YOUR_WEBSITE}</a>
              · <a href="mailto:{FROM_EMAIL}" style="color:#1d4ed8;text-decoration:none;">{FROM_EMAIL}</a>
              {f'· <a href="https://wa.me/{YOUR_WHATSAPP.lstrip("+")}" style="color:#1d4ed8;text-decoration:none;">WhatsApp</a>' if YOUR_WHATSAPP else ''}
            </p>
            <p style="margin:8px 0 0;color:#94a3b8;font-size:12px;">
              HQ: Ha Noi, Vietnam · Delivery: China · APAC · US · EU
            </p>
          </td>
        </tr>

        <!-- Footer -->
        <tr>
          <td style="padding:18px 32px 24px;border-top:1px solid #e2e8f0;
                     margin-top:18px;">
            <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td style="font-size:11px;color:#94a3b8;line-height:1.6;">
                  Sent because your team posted a role we can staff for.
                  You're not on a list — this is a 1:1 intro.
                  {tracking_pill}
                  <br>
                  <a href="{unsub_mailto}" style="color:#94a3b8;text-decoration:underline;">
                    Opt out of future outreach
                  </a>
                </td>
              </tr>
            </table>
          </td>
        </tr>

      </table>
    </td>
  </tr>
</table>
</body>
</html>"""


class RecipientInvalid(Exception):
    """Reserved for future use. NOT raised by current send path.

    Gmail's SMTP frontend says OK (250) to ANY RCPT TO request — it does
    not actually validate the recipient at that layer. Bounces come back
    asynchronously as a separate "Delivery Status Notification (Failure)"
    email, which `check_bounces.py` catches via IMAP.

    We keep this exception type so the caller (`send_queued_emails`) can
    still distinguish "rejected before send" from "rejected during send"
    in the future if/when we add a different verification mechanism
    (e.g. probing the destination MX directly).
    """
    def __init__(self, email, code, reason):
        self.email = email
        self.code = code
        self.reason = reason
        super().__init__(f"Recipient invalid: {email} ({code} {reason})")


def _verify_recipient(addr: str, timeout: int = 15) -> None:
    """MX probe: does the domain in `addr` actually accept mail?

    Why: Gmail's SMTP returns 250 ("accepted") for EVERY recipient, even
    nonexistent addresses. Hard bounces come back hours later via IMAP.
    By then we've already triggered Gmail's bounce-rate throttle. So we
    do a real DNS MX lookup before sending and raise RecipientInvalid
    on failure — the lead gets marked 'bounced' and the domain is added
    to BOUNCE_DENY so we never try it again.

    This is the in-loop equivalent of the pre-send `can_send_to` guard
    in `lib/email_guard.py`. Both call _mx_probe; both short-circuit on
    failure. Kept as a no-op when dnspython is missing or the env says
    AVILX_SKIP_MX_PROBE=1.
    """
    if os.getenv("AVILX_SKIP_MX_PROBE", "0") == "1":
        return
    try:
        from lib.email_guard import _mx_probe
    except Exception:
        return  # lib/email_guard not importable → fail open
    # Extract the registered domain
    try:
        dom = addr.split("@", 1)[1].strip()
        # Registrable domain — shared helper so the MX probe and the
        # deny list agree (handles two-label suffixes like 'com.au').
        from lib.email_guard import _reg_domain_from_host as _rdh
        dom = _rdh(dom)
    except Exception:
        return  # malformed addr → SMTP will catch it
    err = _mx_probe(dom, timeout=min(timeout, 3.0))
    if err:
        # Synthetic 5xx code so the existing RecipientInvalid handler
        # in send_queued_emails routes it to mark_bounced_by_id.
        raise RecipientInvalid(addr, 550, f"MX probe failed: {err}")


def _send_one(lead):
    """Build + send one email via SMTP with retry + backoff.

    Retries up to 3 times on transient failures (network blip, Gmail 4xx
    "try again later"). Only raises after the final attempt — the caller
    is then responsible for marking the lead as `failed`.

    Renders a multipart/alternative email:
      - text/plain: fallback for clients that strip HTML
      - text/html : designed email (gradient header, value-prop strip,
                    stats strip, JD-tailored summary, signature, footer)

    Tries to attach a JD-tailored resume (resume_tailor.tailor_resume).
    Falls back to the default resume file from the lead row, then to
    RESUME_DIR/Prem_Resume_2026.pdf.

    Note on bounce prevention: Gmail's SMTP accepts any RCPT TO at send
    time, so we can't pre-validate. The real bounce detection runs in
    `check_bounces.py` (IMAP poll on the sender inbox) — every morning
    the cron job reads the "Delivery Status Notification (Failure)"
    messages Gmail sent us and marks the corresponding leads as bounced.
    """
    addr = lead["contact_email"]
    if not addr:
        raise ValueError("Lead has no contact_email")
    # ---- PRE-VALIDATE: currently a no-op (see docstring) ----
    # Kept as a hook in case we add a 3rd-party validator later.
    _verify_recipient(addr)

    msg = MIMEMultipart("mixed")
    msg["From"] = f"{FROM_NAME} <{FROM_EMAIL}>"
    msg["To"] = lead["contact_email"]
    subject = (lead.get("cover_letter_subject")
               or f"Avilx × {lead['company']}")
    # Strip CR/LF/tab from subject — multi-line subject is a malformed
    # MIME header and will bounce.
    subject = re.sub(r"[\r\n\t]+", " ", subject).strip()
    msg["Subject"] = subject
    msg["Reply-To"] = REPLY_TO

    # ---- build body (HTML + plain-text alternative) ----
    text = (lead.get("cover_letter_body")
            or "Hi — quick intro from Avilx (avilx.com), senior AI/Data/ML/Cloud pod.")
    html = _render_email_html(lead)

    body = MIMEMultipart("alternative")
    body.attach(MIMEText(text, "plain", "utf-8"))
    body.attach(MIMEText(html, "html", "utf-8"))
    msg.attach(body)

    # ---- pick the right resume ----
    resume_path = _pick_resume(lead)
    if resume_path and resume_path.exists() \
            and resume_path.stat().st_size <= 5 * 1024 * 1024:
        ctype = "application/pdf" if resume_path.suffix.lower() == ".pdf" \
                else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        maintype, subtype = ctype.split("/", 1)
        with open(resume_path, "rb") as f:
            part = MIMEBase(maintype, subtype)
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header(
            "Content-Disposition",
            f"attachment; filename={resume_path.name}",
        )
        msg.attach(part)
        print(f"    📎 attached: {resume_path.name} "
              f"({resume_path.stat().st_size // 1024} KB)")

    # The SMTP session, auth mode and retry policy all live in
    # lib/smtp_client.py — shared with bin/send_followups.py so there is one
    # place that knows how to authenticate and one place that knows the
    # permanent-vs-transient error classification.
    #
    # send_message() derives MAIL FROM from the From header by default, so we
    # pass envelope_sender explicitly: the envelope address stays decoupled
    # from the visible From header.
    def _on_attempt(attempt, sleep_s, err):
        if attempt > 1:
            print(f"    ⚠️  attempt {attempt} failed ({err}); "
                  f"retrying in {sleep_s}s")

    smtp_client.send_with_retry(
        msg,
        envelope_from=ENVELOPE_FROM,
        envelope_to=lead["contact_email"],
        on_attempt=_on_attempt,
    )
    # SUCCESS: caller (send_queued_emails) does the atomic
    # update_status + log_send in a single transaction. We just return.


# =============================================================
# 6. REPORT + main
# =============================================================

def run_pipeline(args):
    print(f"\n{'='*60}\n🤖 AVILX AUTOPILOT — {datetime.now().isoformat()}\n{'='*60}")
    report = {"started_at": datetime.now().isoformat()}
    # Derive run mode (default = full pipeline)
    args.scrape_only = bool(getattr(args, "scrape_only", False) or args.scrape or args.enrich)
    args.email_only  = bool(getattr(args, "email_only",  False) or args.email)
    # ---- Step 0: bounce-sync (auto-mark any new bounces) ----
    if not getattr(args, "no_bounce_sync", False):
        try:
            from check_bounces import scan_bounces, mark_bounced
            print("\n[0/4] BOUNCE-SYNC — scan Gmail for delivery failures")
            bounce_map, _ = scan_bounces(since_days=7)
            if bounce_map:
                counts = mark_bounced(bounce_map, dry=args.dry)
                report["bounce_sync"] = counts
                print(f"  → marked {counts.get('marked', 0)} newly bounced, "
                      f"{counts.get('already_bounced', 0)} already, "
                      f"{counts.get('unknown', 0)} unknown")
            else:
                print("  → no new bounces in last 7 days")
                report["bounce_sync"] = {"marked": 0}
        except Exception as e:
            print(f"  ⚠️  bounce-sync failed: {e}")
            report["bounce_sync"] = {"error": str(e)}
    if not args.email_only:
        print("\n[1/4] SCRAPE — public sources")
        leads = scrape_all()
        report["scraped"] = len(leads)
        print(f"  → {len(leads)} unique candidates after dedup")
        print("\n[2/4] ENRICH — probe companies for missing emails")
        for ld in leads:
            if not ld.get("contact_email") and ld.get("source_url"):
                enrich_url_only_lead(ld)
        with_email = sum(1 for l in leads if l.get("contact_email"))
        report["with_email_after_enrich"] = with_email
        print(f"  → {with_email}/{len(leads)} have an email now")
        print("\n[3/4] QUEUE — insert net-new into Postgres")
        ins, skp, err = queue_leads(leads, dry=args.dry)
        report["queue"] = {"inserted": ins, "skipped_dup": skp, "errored": err}
        print(f"  → inserted {ins}, skipped {skp} dup, errored {err}")
    if not args.scrape_only:
        print("\n[4/4] EMAIL — send up to {} queued leads".format(args.max_emails))
        sent, failed, bounced = send_queued_emails(max_emails=args.max_emails, dry=args.dry)
        report["email"] = {"sent": sent, "failed": failed, "bounced": bounced}
        print(f"  → sent {sent}, bounced {bounced}, failed {failed}")
    report["finished_at"] = datetime.now().isoformat()
    # Atomic write: dump to .tmp, fsync, then rename. Prevents a
    # half-written JSON file from breaking the next run's parser if
    # the process is killed mid-write.
    _tmp = REPORT_FILE.with_suffix(".tmp")
    with open(_tmp, "w") as f:
        json.dump(report, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(_tmp, REPORT_FILE)
    print(f"\n✅ Report → {REPORT_FILE}")
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scrape", action="store_true", help="Scrape + queue only (no send)")
    p.add_argument("--enrich", action="store_true", help="Enrich only (no scrape, no send)")
    p.add_argument("--email", action="store_true", help="Send queued emails only")
    p.add_argument("--dry", action="store_true", help="Preview, no writes, no sends")
    p.add_argument("--max-emails", type=int, default=DAILY_LIMIT,
                   help=f"Max emails to send this run (default {DAILY_LIMIT})")
    p.add_argument("--no-lock", action="store_true",
                   help="Skip cron lock (only for interactive debugging)")
    p.add_argument("--no-bounce-sync", action="store_true",
                   help="Skip the bounce-sync step at the start of the run")
    p.add_argument("--mode",
                   choices=("pitch_pod", "apply_personal", "both"),
                   default="pitch_pod",
                   help="Outreach mode: 'pitch_pod' (Avilx sells a senior "
                        "engineering pod to the company — default), "
                        "'apply_personal' (Prem personally applies for the "
                        "role, with his own resume), or 'both' (interleave "
                        "both queues).")
    args = p.parse_args()

    scrape_only = args.scrape or args.enrich
    email_only = args.email

    def _run():
        if not (scrape_only or email_only):
            return run_pipeline(args)
        if scrape_only:
            print(f"\n🤖 AVILX AUTOPILOT — scrape/enrich only")
            leads = scrape_all()
            for ld in leads:
                if not ld.get("contact_email"):
                    enrich_url_only_lead(ld)
            ins, skp, err = queue_leads(leads, dry=args.dry)
            print(f"\n→ inserted {ins}, skipped {skp}, errored {err}")
            return
        if email_only:
            print(f"\n🤖 AVILX AUTOPILOT — email only (mode={args.mode})")
            sent, failed, bounced = send_queued_emails(
                max_emails=args.max_emails, dry=args.dry, mode=args.mode,
            )
            print(f"\n→ sent {sent}, bounced {bounced}, failed {failed}")
            return

    if args.no_lock:
        return _run()

    # Cron lock: prevent overlapping runs (would double-send).
    with cron_lock("avilx.autopilot") as got:
        if not got:
            print("⚠️  Another autopilot run is in progress. Exiting (no-op).")
            return
        return _run()


if __name__ == "__main__":
    main()
