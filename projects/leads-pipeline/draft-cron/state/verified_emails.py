"""
state/verified_emails.py — addresses confirmed published by the company.

The pipeline used to derive contacts from domain guesses:
f"careers@{company_domain}". A guess is not a published contact, and
mailing guesses is what got the sender account throttled at a 27.3%
bounce rate. The pipeline now verifies: an address goes in this file
only after someone fetched the company's own pages (contact, legal,
press, .well-known/security.txt) and saw the address there.

This is a Python module rather than a JSON file on purpose — the repo
root .gitignore excludes *.json, and this list is provenance that must
be reviewed and version-controlled. It is a short, hand-checked list.

Why a file and not a DB column: the set is small, changes rarely, and a
schema change would be a larger migration for the same guarantee. The DB
keeps the address on the lead row; this file is the record that says
"we checked, and here is where".

How an address gets in:
  1. Someone (or an agent) fetches the company's own page and finds
     the address there.
  2. The lead's contact_email is set to it and source_url is set to the
     page that publishes it.
  3. The address is added to VERIFIED below with that page as evidence.

An address NOT in this list is not necessarily wrong — it may be a
published address we simply have not recorded yet. But it is also not
verified, and the pipeline must not treat it as one.

Note the prefix of a verified address says nothing about whether it was
verified. `hello@writer.com` and `info@confluent.io` are verified
published addresses; `careers@redis.com` was a guess. Only this list
distinguishes them.
"""

# email (lowercase) -> the page that publishes it
VERIFIED: dict[str, str] = {
    # --- verified against the company's own pages ---
    "privacy@6sense.com": "https://6sense.com/privacy-policy/",
    "legal@glean.com": "https://www.glean.com/terms",
    "press@elevenlabs.io": "https://elevenlabs.io/press",
    "careers@deepgram.com": "https://jobs.ashbyhq.com/deepgram",
    "legal@assemblyai.com": "https://www.assemblyai.com/contact",
    "support@runwayml.com": "https://runway.com/terms-of-use",
    "support@wandb.com": "https://wandb.ai/careers",
    "sales@modal.com": "https://modal.com/blog",
    "support@replicate.com": "https://www.replicate.com/terms",
    "security@together.ai": "https://www.together.ai/.well-known/security.txt",
    "press@anyscale.com": "https://anyscale.com/about",
    "legal@scale.com": "https://scale.com/legal",
    "support@lemon.io": "https://www.lemon.io/contact",
    # --- job-board sourced, confirmed on the company's own site ---
    "careers@mantech.com": "https://www.mantech.com/contact/",
    "contact@opsfleet.com": "https://www.opsfleet.com/contact-us",
    "info@sendery.co": "https://sendery.co",
    "info@sentenai.com": "https://sentenai.com/company.html",
    "info@sift.com": "https://sift.com/legal",
    "support@pika.art": "https://pika.art/privacy-policy",
    "hello@buildq.ai": "https://buildq.ai/careers/founding-engineer",
    # --- AI-native batch 1 ---
    "hello@windsurf.com": "https://www.windsurf.com/privacy",
    "privacy@cognition.ai": "https://cognition.com/privacy-policy",
    "contact@factory.com": "https://factory.com/contact",
    "privacy@sierra.ai": "https://sierra.ai/privacy-policy",
    "security@decagon.ai": "https://decagon.ai/.well-known/security.txt",
    "privacy@hebbia.ai": "https://www.hebbia.com/privacy",
    "hello@writer.com": "https://writer.com/contact",
    "lawschools@harvey.ai": "https://www.harvey.ai/contact",
    "marketing@evenuplaw.com": "https://www.evenuplaw.com/contact",
    "support@ironcladhq.com": "https://legal.ironcladapp.com/privacy-policy",
    "security@spellbook.com": "https://spellbook.com/privacy-policy",
    # Lavender publishes both team@lavender.ai and team@lavender.com on the
    # same page, but lavender.com has no MX records at all — mail there
    # hard-bounces. The .ai address is the one in the mailto: link and the
    # only one with working MX.
    "team@lavender.ai": "https://lavender.ai/privacy-policy",
    "hello@regie.ai": "https://www.regie.ai/contact",
    "team@clay.com": "https://www.clay.com/privacy",
    "folks@folk.app": "https://folk.app/privacy-policy",
    "sales@tavus.io": "https://www.tavus.io/contact",
    "support@heygen.com": "https://www.heygen.com/contact-us",
    "sales@synthesia.io": "https://www.synthesia.io/press",
    "partners@stability.ai": "https://stability.ai/contact",
    "partnership@ideogram.ai": "https://www.ideogram.ai",
    "careers@recraft.ai": "https://www.recraft.ai/contact",
    "support@clearcaptions.com": "https://www.clearcaptions.com/terms",
    "david@submagic.co": "https://www.submagic.co/privacy-policy",
    "mail@descript.com": "https://www.descript.com/terms",
    # --- AI-native batch 2 ---
    "support@resemble.ai": "https://www.resemble.ai/privacy-policy/",
    "security@cresta.ai": "https://www.cresta.com/.well-known/security.txt",
    "privacy@asapp.com": "https://www.asapp.com/privacy-policy/",
    "hello@polyai.com": "https://www.polyai.io/contact",
    "pr@cognigy.com": "https://www.cognigy.com/contact",
    "press@kore.com": "https://www.kore.ai/contact-us/",
    "enterprise@haptik.ai": "https://www.haptik.ai/contact-us",
    "dpo@observe.ai": "https://www.observe.ai/privacy-policy",
    "privacy@gong.io": "https://www.gong.io/legal/privacy-policy/",
    "privacy@outreach.io": "https://www.outreach.ai/legal/privacy",
    "privacy@salesloft.com": "https://www.salesloft.com/privacy-policy/",
    "security@moveworks.ai": "https://www.moveworks.com/.well-known/security.txt",
    "info@forethought.ai": "https://forethought.ai/contact/",
    "press@intercom.com": "https://www.intercom.com/",
    "privacy@zendesk.com": "https://www.zendesk.com/privacy/",
    "media@hubspot.com": "https://www.hubspot.com/company-news",
    "pr@salesforce.com": "https://www.salesforce.com/news/stories/",
    "media@palantir.com": "https://www.palantir.com/contact/",
    "pr@c3.ai": "https://c3.ai/contact/",
    "press@mongodb.com": "https://www.mongodb.com/company/newsroom",
    "security@elastic.co": "https://www.elastic.co/legal/privacy-policy",
    "info@confluent.io": "https://www.confluent.io/contact/",
    # --- AI-native batch 3 ---
    "privacy@redis.com": "https://redis.io/legal/privacy-policy/",
    "privacy@dataiku.com": "https://www.dataiku.com/privacy/",
    "privacy@datarobot.com": "https://www.datarobot.com/privacy/",
    "sales@h2o.ai": "https://h2o.ai/contact/",
    "support@comet.com": "https://www.comet.com/site/about-us/contact-us/",
    "sales@lightning.ai": "https://lightning.ai/",
    "info@hopsworks.ai": "https://www.hopsworks.ai/privacy-policy/",
    "support@fiddler.ai": "https://www.fiddler.ai/privacy-policy",
    "transition@whylabs.ai": "https://www.whylabs.ai/privacy-policy",
    "security@labelbox.com": "https://www.labelbox.com/security",
    "info@superannotate.com": "https://www.superannotate.com/privacy-policy/",
    "security@encord.com": "https://encord.com/privacy/",
    "contact@argilla.io": "https://argilla.io/privacy-policy",
    "support@langchain.dev": "https://docs.langchain.com/",
    "privacy@runllama.ai": "https://www.llamaindex.ai/privacy-policy",
    "privacy@pinecone.io": "https://www.pinecone.io/legal/privacy-policy/",
    "hello@weaviate.io": "https://weaviate.io/contact",
    "hello@trychroma.com": "https://www.trychroma.com/",
    "info@qdrant.com": "https://qdrant.tech/contact-us/",
    "privacy@vespa.ai": "https://www.vespa.ai/privacy-policy/",
    # NOTE: support@marqo.ai is published by Marqo on its privacy policy,
    # but it is deliberately NOT listed here. marqo.ai's MX record points
    # at `marqo-ana-48a.pages.dev`, which has no MX of its own — so the
    # domain accepts no mail at all and every message to it hard-bounces.
    # (marqo.io has working MX but is a parked domain that times out, and
    # publishes no address.) Marqo is reachable by form only, so its lead
    # stays URL-apply.
    # --- role addresses replaced with the published one ---
    # Lambda publishes this on lambda.com's own legal pages, but the mailbox
    # lives on lambda.ai (lambda.com has no mailboxes of its own).
    "legal@lambda.ai": "https://lambda.com/legal/terms-of-service",
    "support@getregistered.com": "https://www.getregistered.com/legal",
    "info@fluencetraining.com": "https://www.fluencetraining.com/terms-of-use",
    "media@comma.ai": "https://comma.ai/press",
    "info@postie.com": "https://postie.com/",
    # --- named individuals who published their own address ---
    # These came from Hacker News job posts where the recruiter or
    # founder wrote the address. The post is the company's own, so the
    # address is a company-published contact even though it is not on
    # the website.
    "pauly.devy@kaveronix.com": "https://news.ycombinator.com/item?id=4478769287",
    "vlad.korobov@antithesis.com": "https://news.ycombinator.com/item?id=4478769287",
    "nicholas.hanson@govstar.us": "https://news.ycombinator.com/item?id=4478769287",
    "ben@genesistherapeutics.ai": "https://news.ycombinator.com/item?id=22665398",
    "jhano@flow.io": "https://news.ycombinator.com/item?id=22665398",
    "ilya.valmianski@kp.org": "https://news.ycombinator.com/item?id=22665398",
    "cdecarolis@nrec.ri.cmu.edu": "https://news.ycombinator.com/item?id=22665398",
    "danny.an@kernel.co": "https://news.ycombinator.com/item?id=12846216",
    "dlarsen@connexity.com": "https://news.ycombinator.com/item?id=13541679",
    "danielle@planet.com": "https://news.ycombinator.com/item?id=13541679",
    "adam.dorwart@shieldai.com": "https://news.ycombinator.com/item?id=13541679",
    "vlad@helm.ai": "https://news.ycombinator.com/item?id=13541679",
    "felix@xbird.io": "https://news.ycombinator.com/item?id=13541679",
    "clay@opendoor.com": "https://news.ycombinator.com/item?id=15384262",
    "el@inmarketingwetrust.com.au": "https://inmarketingwetrust.com.au/",
    "eric.hess@protective.com": "https://weworkremotely.com/remote-jobs/protective-life",
    # --- other role addresses confirmed on company pages ---
    "career@threatmark.com": "https://www.threatmark.com/careers",
    "krishan@ksctrading.com": "https://ksctrading.com/",
    "support@paystone.com": "https://www.paystone.com/about-us",
    "sea-hr@beyondsoft.com": "https://int.beyondsoft.com/careers/",
}


def is_verified(email: str) -> bool:
    """True if `email` was confirmed published by the company."""
    return (email or "").strip().lower() in VERIFIED


def source_url(email: str) -> str:
    """The page that publishes `email`, or '' if unknown."""
    return VERIFIED.get((email or "").strip().lower(), "")


def count() -> int:
    return len(VERIFIED)


def all_verified() -> dict:
    """The whole record: {email: source_url}."""
    return dict(VERIFIED)


if __name__ == "__main__":
    print(f"{len(VERIFIED)} verified addresses")
    for em, url in sorted(VERIFIED.items()):
        print(f"  {em:38s} {url}")
