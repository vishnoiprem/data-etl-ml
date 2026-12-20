# Case Studies — Endow Reporting Pipeline

|  |  |
|---|---|
| **Prepared for** | Endow (Endow Global Education / Endow Connect) |
| **Classification** | Confidential |
| **Date** | 15 December 2026 |
| **Scope** | MySQL → cloud data warehouse → reporting tables, scheduled ingestion, source reconciliation |

---

## 1. Summary

Endow needs one production MySQL database turned into trustworthy, fast reporting tables, with proof that the numbers match the source. I have solved that problem in three settings. They are **not the same kind of evidence**, so each is labelled below.

| # | Case study | Evidence type | What you can inspect |
|---|---|---|---|
| 1 | Lazada Group (Alibaba) | 🟦 **Real, production**: employment | Architecture and metrics only |
| 2 | Standard Chartered Bank | 🟦 **Real, production**: employment | Architecture and metrics only |
| 3 | Reference build: MySQL → Databricks → Power BI | 🟨 **Synthetic**: demo, no client | Full code, schema, DAX |

**How to read the labels**

- 🟦 **Real** — ran in production with real data and real users. I was staff, not a vendor. I can describe it; I cannot share code or data.
- 🟨 **Synthetic** — built by me on invented data to match your requirement. Fully shareable. It is a working sample, **not a track record**.

---

## 2. The architecture pattern (common to all three)

Every case study uses the same idea: keep raw data, a shared model, and reporting tables in separate layers, and log every load.

```mermaid
flowchart LR
    A["Source DB<br/>(MySQL)"] -->|"incremental load<br/>by watermark"| B["RAW layer<br/>append-only + audit columns"]
    B -->|"clean + conform"| C["MODEL layer<br/>shared dimensions + facts"]
    C -->|"scheduled rebuild"| D["MART layer<br/>pre-aggregated tables"]
    D --> E["BI / dashboards"]

    L["Load control table<br/>watermark · rows · status"] -.-> B
    R["Reconciliation job<br/>row counts + content hash"] -.->|compares| A
    R -.->|compares| C
    R -->|"fail → alert"| H(["👤 Human reviews"])

    classDef src fill:#F6C24A,stroke:#B88A1E,color:#000
    classDef layer fill:#306FC7,stroke:#1F4C8F,color:#fff
    classDef ctrl fill:#43938F,stroke:#2D6A67,color:#fff
    classDef human fill:#DA3832,stroke:#9C2420,color:#fff
    class A src
    class B,C,D,E layer
    class L,R ctrl
    class H human
```

*Blue = data layers · Yellow = source · Green = control and audit · Red = human decision point.*

### Who does what: automated vs human

| Step | Automated | Human |
|---|---|---|
| Extract changes since last watermark | ✅ Scheduler | |
| Load to raw, write control row | ✅ Pipeline | |
| Build model and marts | ✅ Scheduler | |
| Reconcile source vs warehouse | ✅ Scheduled job | |
| Raise alert on mismatch | ✅ Job | |
| **Investigate and fix a mismatch** | | 👤 Data engineer |
| **Define what "funnel" / "completion" means** | | 👤 Endow business owner |
| **Approve a change to a metric definition** | | 👤 Endow + engineer, via version control |

The pipeline runs by itself. People are needed only to **define** metrics and to **respond** when a check fails.

---

## 3. Case study 1 — Lazada Group (Alibaba) 🟦 Real

**Role:** VP Data Engineering · **Period:** Jul 2018 – Jan 2024 · **Location:** Thailand, six markets

**Problem.** Reporting sat in market-specific systems, the same metric meant different things per country, and the batch layer could not serve logistics inside a useful window.

**What I built.** A cloud lakehouse on Alibaba Cloud with three layers, plus a real-time path:

```mermaid
flowchart LR
    S["Operational<br/>sources"] --> ODS["ODS<br/>raw + audit columns"]
    ODS --> CDM["CDM<br/>conformed dimensions + facts"]
    CDM --> ADS["ADS<br/>dashboard-ready tables"]
    S -->|"real-time"| F["Flink"] --> CH["ClickHouse<br/>last-mile delivery insights"]
    classDef a fill:#306FC7,color:#fff,stroke:#1F4C8F
    classDef b fill:#43938F,color:#fff,stroke:#2D6A67
    class ODS,CDM,ADS a
    class F,CH b
```

| Measure | Result |
|---|---|
| Daily events processed | 100M+ |
| Data growth absorbed | 10x without re-architecture |
| Production tables owned | 600+ |
| Real-time logistics insights | 20M+ per day |

**What transfers to Endow**

- **Layer separation.** A schema change in Endow Connect does not break a dashboard.
- **Conformed dimensions.** Student, course and consultancy are defined once and shared by all three reports.
- **Pre-aggregated marts.** A funnel table rebuilt on a schedule is far cheaper than computing it live.

---

## 4. Case study 2 — Standard Chartered Bank 🟦 Real

**Role:** Big Data Consultant · **Period:** Feb 2016 – Jul 2018 · **Location:** Singapore HQ, 15 countries

**Problem.** Anti-money-laundering across 15 markets. Every figure had to be auditable by query, retained for 7 years (MAS), and ready by T+1.

**What I built.** A Hadoop / HDFS / Hive platform with Spark:

| Area | Detail |
|---|---|
| Ingestion | Sqoop batch from core banking, retail and CIB; Kafka for high-value wires. Landing zone partitioned by country, source, date |
| Layers | ODS (750+ per-country raw tables) → CDM (unified cross-country) → ADS (analysis-ready) |
| Transformation | Four Spark jobs: entity resolution, transaction aggregation, behavioural features, sanctions/PEP screening |
| Search | "Lucid Search" on Elasticsearch: 10M+ entities, <200ms, fuzzy / phonetic / cross-script |
| Orchestration | Fully automated, auditable daily lifecycle |

| Measure | Result |
|---|---|
| Countries | 15 |
| Daily transactions | 50M+ |
| SLA | T+1, met |
| Uptime | 99.9%, no missed regulatory SLAs |

**What transfers to Endow: auditability.** Four habits from a regulated bank, scaled down:

1. **Every load is logged** — row counts, watermark, batch date, status in a control table.
2. **Raw data is never overwritten** — a bad transform is re-run from source, not patched.
3. **Reconciliation is a scheduled job** that fails loudly, not something remembered before a board meeting.
4. **Definitions are versioned** — the transform code *is* the metric; changes carry a reason.

---

## 5. Case study 3 — Reference build 🟨 Synthetic

> **This is a demonstration, not a client engagement.** It has not carried real traffic, real data volumes or on-call. Read it as a sample of how I build, not as a track record. Case studies 1 and 2 are the track record.

A runnable e-commerce platform built to have **the same shape as your requirement**:

| Your requirement | What the reference build does |
|---|---|
| Production MySQL source | MySQL 8.0, 16 tables, full DDL |
| Scheduled ingestion to cloud warehouse | Hourly incremental load, orchestrator-driven |
| Transform into reporting tables | Star schema, then six pre-aggregated marts |
| Reconcile against source | Per-row content hash + load-control row counts |
| SQL and Python | PySpark and SQL |
| Cloud platform | Databricks with Delta Lake |

### The four parts that matter

**① Incremental load with a watermark.** Each table is read by a JDBC predicate on `updated_at`, bounded by the last successful watermark, then `MERGE`d into Delta on the primary key. Late updates land correctly; no duplicates. Each run records watermark, row count, batch date and status.

**② Per-row content hash.** A SHA-256 over all source columns is stored with ingestion time, batch date and source ID. Row counts catch missing loads; **hashes catch silent corruption**: a changed column type, a join that dropped rows, a timezone shift.

**③ Star schema, then marts.** Business logic (fulfilment days, commission, margin, RFM) is computed once in the model, not per dashboard.

| Layer | Reference build | Your equivalent |
|---|---|---|
| Dimensions | calendar, user, product, seller | calendar, student, course/scholarship, consultancy |
| Facts | orders, order items, inventory, events | applications with stage transitions and dates |
| Marts | GMV, product, seller, RFM, category, warehouse | funnel, scholarship activity, consultancy performance |

**④ Power BI semantic layer.** 189 lines of DAX over the model, not raw tables. "Completion rate" is defined once, so two dashboards cannot quietly disagree.

**Shareable:** MySQL DDL, ingestion and transform code, dimensional model, marts, DAX. Runs locally under Docker. All data synthetic.

---

## 6. Your requirement → evidence

Each row says what the evidence is and how strong it is.

| Your requirement | Evidence | Case | Strength |
|---|---|---|---|
| MySQL → cloud warehouse, scheduled | Watermark incremental JDBC load + control table | 3 | 🟨 Demo, inspectable code |
| Transform into reporting tables | ODS/CDM/ADS layering; star schema + marts | 1, 2 | 🟦 Production |
| | Star schema + six marts | 3 | 🟨 Demo |
| Reconcile against source | Auditable loads and reconciliation discipline | 2 | 🟦 Production |
| | Content hash + row-count checks | 3 | 🟨 Demo |
| SQL and Python | Spark/SQL in production; PySpark/SQL in demo | 1, 2, 3 | 🟦 / 🟨 |
| Databricks or alternative | Databricks + Delta Lake | 3 | 🟨 Demo only |
| | Alibaba Cloud lakehouse; Hadoop/Hive | 1, 2 | 🟦 Production, **not Databricks** |
| Funnel reporting | Funnel-shaped mart pattern (applications → stages) is *proposed*, not yet built | n/a | ⬜ Not yet demonstrated |
| Multi-tenant readiness | 15-country separation by country-keyed partitions and per-country tables | 2 | 🟦 Production |

> **Gaps stated plainly.** I have **not** run Databricks in production (it appears only in the reference build). I have **not** yet built an education-funnel mart; I have built the same pattern for e-commerce. Snowflake and BigQuery are workable alternatives, but I am not claiming experience with them here.

---

## 7. References and confidentiality

- **Cases 1 and 2 are employment, not client work.** I can describe architecture and outcomes on a call. I cannot share client data, screenshots or code.
- **Named references need consent.** I will ask former colleagues first and share no name or contact without their agreement.
- **Case 3 is fully shareable.** Every byte is synthetic and mine.
- **Figures come from my own records.** I am happy to be challenged on any of them.

---

## 8. Proposed scoping call

| # | Topic | Why it matters |
|---|---|---|
| 1 | Walk through the MySQL schema: tables, row volumes, whether `updated_at` exists and is reliable | Decides if incremental load is simple or needs another approach (e.g. CDC) |
| 2 | Agree the three reports and what "correct" means for each | A funnel definition is a business decision first, an engineering one second |
| 3 | Choose the platform | Databricks is a reasonable default; I will recommend on your volume and team, not my familiarity |
| 4 | Fix the reconciliation contract: what is checked, how often, who is alerted | Makes the human step in §2 concrete |

*Still to send on request: engineer profile and rate, engagement model with QA and handover, NDA and data-handling terms.*
