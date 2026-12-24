# Google role-related round: model answers

Question wording is reconstructed from the session transcript. Items marked (cut off) came through as fragments.
Answers use only facts you gave me. Put your real example wherever you see `[your example]`.
Numbering matches the question list.

---

## Opening

**1. Tell me about yourself.**
I'm Prem, 16 years in data and analytics. Today I own the data and AI platform for Makro Thailand at CP Axtra, built end to end to drive revenue: governed data layers, sales and margin dashboards, ML and a chat-with-data capability. Before that I was a VP at Lazada, and earlier I worked in banking and financial services, so I know regulated and digital-native environments. I grew my team from 5 to 10. I'm keen to apply this on Google Cloud.

**2-3. Format.** Happy with 15-minute buckets. I'll keep answers focused and anonymise customers.

---

## Scenario 1: Shared analytics platform (5x data, SLA missed, streaming lag, 2x cost, replatform pushed)

**5. How would you lead the investigation and arrive at a decision? (cut off)**
Don't decide on a replatform before diagnosing. Agree success criteria (regulatory SLA, streaming lag target, cost per unit). Build a timeline of batch, ad-hoc and streaming load for the 7am window, find the critical path, and break down cost. Hypothesis: shared capacity. Fix first: workload isolation, partitioning, incremental loads, query tuning, autoscaling caps. Replatform only if the architecture still can't meet targets with headroom for projected growth, proven by a time-boxed proof of concept. Cost grew 2x while data grew 5x, so unit cost actually improved.

**6. Batch or streaming?**
Decide by the latency the business needs. Batch for regulatory and daily reports (fixed deadline, reproducible, cheaper). Streaming only where someone acts within minutes (operational dashboard). Isolate them with separate capacity. Don't stream everything. GCP: Pub/Sub, Dataflow, BigQuery for streaming; BigQuery and Dataflow batch or Dataproc for batch.

**7. What is the criticality of the jobs? (cut off)**
Tier 1: regulatory reports (legal consequence). Tier 2: executive BI and 7am daily reports. Tier 3: streaming dashboards (graceful degradation). Tier 4: ad-hoc and NetOps SQL (quota, throttle). For each job record owner, deadline, dependencies, runtime trend and cost, then trace the Tier 1 critical path.

**8. Technical metrics?**
By layer, at p95/p99, on one timeline. Ingestion/CDC: lag, throughput, backlog, retries. Streaming: oldest unacked message, watermark delay. Batch: stage duration vs baseline, queue wait. Compute: CPU/memory peak vs average, slot use, skew, spill. Query: bytes scanned, slot-seconds, queued queries. Storage: small files, growth. Network: throughput, egress, cross-region traffic. Cost: per job/team/TB. Business metrics say that we fail; technical metrics say where.

**9. How do you root-cause it: ingestion, compute, serving or orchestration?**
Compare a bad day with a good day, with a timestamp at every handoff: source commit, landed, job triggered, compute started, compute finished, serving refreshed. Landed late means ingestion (check CDC lag, backlog). Landed on time but started late means orchestration (queue time, pool limits). Started on time but ran long means compute (compare runtime growth with data growth: proportional means capacity, more than proportional means skew or a full rescan). Compute finished but report late means serving (refresh time, concurrency). Then ask why repeatedly until it's fixable, fix one thing, and re-measure. `[your example]`

**10. How do you approach a problem? (cut off)**
Clarify impact and set targets. Check whether the three problems share one cause (shared capacity). Investigate with evidence, stage by stage. Fix in order of impact and effort. Escalate to replatform only with data. Add alerts on leading indicators so it doesn't recur.

**11. These are outcomes. What caused them?**
Growth was the trigger, not the cause. Likely causes: everything on one shared pool, designs that don't scale (full reloads, full scans, no pruning, small files, skew), an under-sized CDC apply path, fixed capacity with no autoscaling or limits, and no workload priorities. Prove with a timeline: if CDC lag spikes when batch or ad-hoc runs, it's contention; if it rises during source bulk jobs and drains slowly, it's apply throughput.

**12. Storage cost or compute cost?**
Break cost down by storage, compute, streaming and network, by team and job. If compute: full scans, so partition pruning, clustering, select only needed columns, incremental loads, materialized views. If storage: retention and lifecycle, tiering, compaction, remove unused tables. Add guardrails: query cost limits, autoscaling caps, budget alerts, chargeback. Track cost per unit.

**13. Tune/optimise versus full replatform? (cut off)**
Tune first (cheap, fast, generates evidence). Replatform only if the limit is architectural: a scaling ceiling, no isolation, missing capability, or a cost model that breaks at projected volume. Compare options on SLA, cost per unit, risk, effort and headroom for 12+ months of growth, with a time-boxed proof of concept and agreed success criteria.

**14. What factors if it's only one table?**
One hot table is a data-design problem, not a platform problem. Check its share of runtime, bytes scanned, cost and CDC lag; its access pattern; its write pattern (heavy updates and deletes, merges into a huge table); its layout (partition and cluster keys vs real filters, small files, skew); its growth and how much is cold history. Fix: re-partition or cluster on real keys, split hot and cold, incremental loads, merge only changed partitions, compact, add a materialized view. Replatform only if the pattern repeats across many tables or the requirement can't be met after redesign.

---

## Scenario 2: 120 TB OLTP + OLAP migration, under 30 minutes of downtime

**16. How do you keep the data consistent? (cut off)**
Treat OLTP and OLAP separately; the 30 minutes applies to the OLTP cutover. Snapshot plus CDC plus a short cutover. Record the log position at snapshot start and read the snapshot as of that position. Start CDC from that position. Apply idempotently (upsert by key with a sequence guard) to handle at-least-once delivery. Control legacy writers. Validate continuously (counts, checksums) and rehearse. Cutover: freeze writes, drain CDC to zero lag, validate, switch connection, verify.

**17. Schema changes and reversibility.**
Schema changes travel in the same ordered stream as data. Add column: auto-apply. Drop column: soft drop (keep until the rollback window ends). Widening type: apply. Incompatible type change: expand and contract. Use a versioned type mapping and drift detection. Reversibility: after cutover run reverse replication so on-prem stays current. Rollback is the same drain, validate, switch in the opposite direction, rehearsed, with backward-compatible schema changes during the rollback window. Single writer at a time, loop prevention by tagging origin.

**18. Consistent snapshot-to-CDC handoff? (cut off)**
One timeline defined by the log position (LSN, SCN, GTID). Snapshot as of that position (repeatable-read or AS OF SCN), CDC from exactly that position. For multi-day snapshots keep log retention longer than the snapshot, or use chunked, watermark-based reads. Make overlap safe with idempotent apply guarded by log position. Preserve per-key and transaction order, tombstones for deletes, DDL at the right position. Verify with checksums at a common position.

**19. Snapshot at 10:40. Where should CDC start?**
From the log position at 10:40 (snapshot start), not from when the snapshot finishes. Starting at completion loses every change made during the snapshot. Use the position, not the wall-clock time (clock skew, IST vs Singapore). If the snapshot isn't strictly consistent, start slightly earlier: duplicates are harmless with idempotent apply, data loss isn't recoverable. Make sure source logs are retained.

**20. How do you handle duplicates with at-least-once delivery? (cut off)**
Don't prevent them, make apply idempotent. Unique event identity (log position plus table and primary key). Land raw, then MERGE on the primary key taking the latest event per key. Ordering guard: apply only if sequence is greater than the stored one. Tombstones for deletes. Atomic offset checkpointing. Per-key ordering. Monitor the duplicate rate.

**21. From your experience, how did you handle this in the past?**
`[Use one real case: a data move, an incremental or CDC load, duplicates, a schema change that broke a pipeline, a cutover or rollback.]` Template: "In `[project]` we `[moved X]`. The challenge was `[Y]`. I handled it with `[technique]`, validated with `[reconciliation]`, and the result was `[outcome]`." If it's only partly the same, say so plainly and bridge to what you'd add at 120 TB (rehearsals, reverse replication, log-retention checks).

**22. How do you maintain message ordering (insert/update/delete, append-only bug)?**
Don't rely on arrival order. Carry the source sequence on every event. Partition by primary key (Kafka partition key or Pub/Sub ordering key) so per-key order is preserved. Guard the apply by sequence. If the sink is append-only, land every event with operation type and sequence, then derive current state as the latest event per key, excluding keys whose latest operation is a delete. Use a watermark or reorder window for late events. Alert on sequence gaps and regressions.

**23. Schema evolution without a lakebase (transactional target)?**
Explicit, controlled DDL: schema as code (Flyway or Liquibase style). Apply DDL at the right position in the stream (drain before it, apply, continue). Expand and contract; soft drop until the rollback window closes. Schema registry (Avro or Protobuf) with compatibility rules for the events, optionally land in a flexible raw table first. Change control and drift detection, round-trip-safe type mapping.

**24. Reverse sync every 30 minutes into a separate table.**
Workable, and the shadow table is a good idea. Harden it: at rollback, stop writes and run a final drain so no 30 minutes are lost; use a monotonic change sequence (not wall-clock timestamps) with an overlap window; capture deletes; merge idempotently; keep type mappings that round-trip; reconcile each run and rehearse the table switch. Trade-off: continuous reverse CDC gives lower lag and a smaller final delta at higher complexity.

**25. Warehouse versus lake? (cut off)**
Warehouse: structured, modelled, strong SQL, BI and governance. Lake: raw data of any format, cheap, flexible, good for ML, risk of a swamp. Lakehouse: open formats on object storage with ACID, schema enforcement and SQL performance. Choose by workload: regulatory and BI to a warehouse or lakehouse, raw history and ML to a lake or lakehouse, OLTP stays on a transactional database fed by CDC.

**26. Did you work on open table formats? What are they?**
A metadata layer over Parquet in object storage that makes files behave like tables: Delta Lake (created by Databricks, now Linux Foundation), Iceberg (created at Netflix, Apache), Hudi (created at Uber, Apache). They add ACID, schema enforcement and evolution, time travel, row-level updates, deletes and merges, and data skipping. `[Say which you actually used, most likely Delta on Databricks.]`

**27. What problem do they solve?**
Parquet gives efficient files, not tables. Without a table format there are no row-level updates or deletes, no atomic commits, no versioning, weak schema handling, and slow file listing and small-file problems. Open table formats add the table: transactions, row-level changes, versions and schema management, on open files that many engines can read.

**28. Deleted and updated records.**
Files are immutable, so changes create a new table version. Copy-on-write rewrites affected files; merge-on-read writes small delete markers (Delta deletion vectors, Iceberg delete files, Hudi delta logs) merged at read time and folded in by compaction. A MERGE is committed atomically in metadata. Old files stay for time travel until VACUUM or snapshot expiry. For compliance deletes, the physical cleanup is required too.

---

## Scenario 3: CEO's 12-month transformation, fixed budget

**30. As advisor, how do you modernise with a limited budget? (cut off)**
Start from business outcomes, not technology. Agree 3 to 5 measurable outcomes with baselines. Prioritise by value versus effort. Phase the roadmap (foundations and an early win in months 1 to 3, scale in 4 to 9, optimise and hand over in 10 to 12). Protect the budget: reuse what works, fund in tranches with 10 to 15% contingency, FinOps from day one, decommission legacy as you go. Governance and change management early. Monthly scorecard, open risk management.

**31. Business units with conflicting priorities.**
Anchor on enterprise outcomes, score all requests with common criteria (value, effort, readiness, reuse, time sensitivity), build shared foundations once as platform work, decide through a steering committee with visible data, fund with a base plus capacity allocation, and sequence early wins for every unit.

**32. CIO wants modernisation; estate undocumented; security wants control; domains want autonomy.**
Guardrails, not gates: security defines non-negotiables as policy as code on a paved road. Teams self-serve inside it. Risk-based approval so only exceptions go to security. Clear shared responsibility. Federated governance with domain ownership. Undocumented estate: automated discovery (scan systems, logs, lineage, cost), then interviews for the highest-value and highest-risk domains first, with documentation as code and a catalog.

**33. Security "job zero" versus business value.**
Agree the minimum security bar for go-live (non-negotiable), quantify the risk and the value, then look for a phased or compensated path: limited pilot, compensating controls, reduced scope, or a time-bound exception for non-critical gaps with a named risk owner. Disagreements go to the CIO, CISO and business sponsor together. Never override a security non-negotiable. Shift security left (threat modelling, secure templates, automated checks).

**34. First 30 days and artifacts.**
Week 1 align: stakeholder map, one-page outcomes and success criteria, constraints. Week 2 discover: current-state inventory, lineage maps, risk and gap register. Week 3 guardrails and priorities: security baseline, governance model (RACI), scored backlog. Week 4 plan: target architecture, phased roadmap, budget plan, risk register, KPI scorecard, and sign-off. Documentation stays in a versioned shared space from day one.

**35. Separating business outcomes from technology preferences; first use cases.**
Ask of every request: what business result changes and how is it measured? Standard format: "for X, we want outcome Y, measured by Z, from baseline to target". Tool preferences become options evaluated later. Score outcomes on value, feasibility, time to value, reuse and risk. First use cases: measurable win within about 90 days, exercise the foundations, span different units, have a clear owner and data, meet the security bar, plus one regulatory item if there's a deadline.

**36. The CIO's problem is a business objective.**
Two conversations at different levels: outcomes, measures and trade-offs with the CIO; guardrails, data products and constraints with security and the domains. I'm the translation layer, turning objectives into requirements and technical risks into business terms.

**37. Central control versus domain autonomy when leaders disagree.**
Decide what must be central (security, privacy, regulatory, shared platform, cost visibility) and what is domain-owned. Explicit decision rights (RACI). Resolve disagreement with an options paper tested against criteria both leaders agreed earlier. Reduce stakes with a time-boxed pilot. Escalate to a steering committee with a deadline, then everyone commits. Build trust with a shared dashboard and review the boundary quarterly based on evidence.

**38. Leaders with 20 years who don't want outside influence.**
Influence without authority. Listen first (their knowledge is an asset and holds the undocumented parts). Co-design and give real ownership. Lead with their pain points and a quick win. Prove with a small low-risk pilot. Build allies and keep CIO backing in the background. Stay firm only on non-negotiables.

**39. Getting the central and domain teams to collaborate.**
Shared goal and shared metrics on one scorecard. A joint federated council with real decision rights. Run the platform as a product with domains as customers. Embed people across the boundary. A joint pilot to build trust. Written working rules (response times, escalation) and early conflict resolution.

---

## What to strengthen before the next round
- Replace each `[your example]` with a real, specific story (numbers, what broke, what you changed).
- Practise mapping Databricks and Azure work to GCP services (BigQuery, Dataflow, Datastream, Database Migration Service, Composer, Dataplex) until it's fluent.
- Keep each answer to 2 to 3 minutes, with the recommendation first.
