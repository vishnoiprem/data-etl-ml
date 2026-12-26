# Makro Retail Pricing Agent: Runnable Reference Architecture

**Purpose:** Interview-ready, locally runnable prototype of a governed pricing agent. **Not connected to Makro production systems.** All SKU, cost, competitor, and catalog data in this demo are synthetic.

## Architecture

```mermaid
flowchart LR
  C[Competitor feeds] --> I[Ingest + SKU match + freshness]
  S[Sales / inventory] --> I
  I --> G[(Governed analytics snapshot)]
  G --> A[Pricing recommender / agent]
  A --> P[Deterministic policy engine]
  ERP[(ERP cost service)] --> P
  PR[(Pricing policy and floors)] --> P
  PM[(Promotions)] --> P
  CAT[(Catalog price + version)] --> P
  SKU[(Product eligibility)] --> P
  P -->|hard fail| B[Blocked]
  P -->|manual review| H[Human review queue]
  P -->|auto eligible| PUB[Publishing service]
  H -->|approved and revalidated| PUB
  H -->|stale or expired| X[Expire and regenerate]
  X --> A
  PUB -->|CAS update| CAT
  PUB --> AUD[(Immutable audit events)]
  B --> AUD
  H --> AUD
  MON[Monitoring / alerts] --- AUD
```

## Key trust boundary
The agent reads the governed analytical snapshot to propose a price. The policy engine separately reads authoritative cost, floors, promotions, SKU eligibility, current price and catalog version. The publisher independently rechecks policy and performs compare-and-swap (CAS) against catalog version. The agent never writes the catalog.

## Weekend queue handling
- Recommendations have a TTL (demo: 15 minutes) and store the competitor observation time, proposal timestamp, and catalog version.
- The queue shows *expired* rather than inviting reviewers to approve a stale price. On approval, current market observation and authoritative policy are checked again. If material market changes occurred, cancel the old proposal and generate a new one; never silently substitute a new price under an old approval.
- Coalesce pending recommendations per SKU; do not accumulate four hours of obsolete suggestions. Prioritize by business impact and freshness. If review capacity is exhausted, leave price unchanged rather than bypassing approval.
- Alert Pricing Operations on queue age and expiry; alert Data Engineering on data lag; alert Pricing Platform on policy rejection spikes. Keep an audit record of superseded, expired, blocked and published decisions.

## Run locally
Python 3.10+; no third-party dependencies:

```bash
python pricing_agent.py
python -m unittest test_pricing_agent.py -v
```

Expected demo scenarios: eligible low-risk SKU auto-publishes, a high-value SKU goes to review, a stale queued approval expires, and a cost increase blocks an unsafe proposal. Output includes a JSON event audit.

## Policy (illustrative, not Makro-approved)
- Auto-publish only explicitly eligible SKUs with current catalog price < $20, proposed change <= 5%, no active promotion, fresh source data, and minimum price/margin met.
- Manual review for other *otherwise valid* proposals; hard-rule violations cannot be overridden by approval.
- No catalog update if cost is stale, promotion data missing, or catalog version changed.
- Revalidation is mandatory even after approval. Real implementation needs transactional catalog API, RBAC, idempotency keys, signed/versioned policy decisions, alerting, reconciliation, retries with backoff, and a durable queue.

## Production mapping for Makro (proposed, not verified)
- Governed analytical layer: Databricks Delta tables with ingestion freshness and version metadata.
- Authoritative operational interfaces: ERP/cost API, pricing rules service, promotion API, product master, catalog API.
- Orchestration: LangGraph or workflow engine for recommendation lifecycle; keep policy in deterministic Python/service code.
- Event and monitoring: durable event bus, audit store, Databricks monitoring / cloud observability, Teams/PagerDuty notifications.
- Rollout: shadow mode, replay/backtest, limited SKU pilot, canary publishing, business-approved policy thresholds, rollback drill.

## Evaluation
- Safety: 0 unauthorized writes, 0 floor breaches, 0 stale approvals published.
- Operational: policy rejection rate by reason, snapshot lag, review queue p95 age, expiration rate, CAS conflict rate, rollback rate.
- Business: contribution margin, revenue, conversion, inventory turnover, competitor price gap; use controlled A/B or switchback tests and watch guardrail metrics.

## What this demo does not do
It does not scrape real competitors, call an LLM, connect to Makro ERP, send notifications, or persist state across runs. These interfaces are intentionally mocked to keep the example reproducible and avoid suggesting live production access.
