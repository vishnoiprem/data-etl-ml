# Rewired (2nd Edition) — A Working Playbook for AI Transformation

### How to actually rewire a company for AI: the theory, the operating model, the step-by-step, and the receipts

> **Provenance note.** This manuscript is a working interpretation and extension of the framework in McKinsey's *Rewired* (2nd ed., Lamarre, Smaje, Levin, Singla, Sukharevsky). It uses the book's published architecture — the six core capabilities, the three eras of capability evolution, and the seven-section structure — and then adds operational depth, step-by-step playbooks, and worked examples. The company case studies referenced in the real book (DBS Bank, Freeport-McMoRan, LATAM Airlines, Toyota Motor North America) are **not reproduced here**; Section 7 is represented by composite scenarios, clearly labelled as such, rather than by summary of a copyrighted account.

---

## How to Use This Book

Every chapter follows the same four-part rhythm, on purpose. If you are here to *act*, read the **Playbook** and the **Example** sections and skip the rest. If you are here to *understand*, read **Theory** first, then **Why It Breaks** (the failure modes), then the playbook. If you are building an internal deck or defending a proposal, the **Example** sections and the **Proof** callouts are written to be lifted directly.

Three symbols recur, and they are load-bearing:

| Symbol | Meaning |
|---|---|
| **THEORY** | The concept itself, stated so you could teach it to your team. |
| **PLAYBOOK** | Concrete steps, in order, with the artifact each step produces. |
| **EXAMPLE** | A real-shaped scenario — real companies, real systems, real numbers where they are defensible, reconstructed detail where they are not. |

**Three entry points, depending on who you are:**

| If you are... | Start here | Why |
|---|---|---|
| A **CEO / C-suite** with 12 months and a mandate | **Ch. 8 — The Five Sins** → **Ch. 9 — Working With Your Top Team** → **Ch. 1 — Transformation Manifesto** → the diagnostic at the end of it | The five sins tell you what's structurally broken; the 12 themes tell you what to do about it |
| A **CFO / board member** asked to approve the investment | **Ch. 2 — The Economics of Tech & AI Transformations** → **Ch. 14 — Measuring and Defending the Investment** | The six questions boards actually ask, then the ledger that answers them honestly |
| A **business or domain leader** who has to deliver | **Ch. 10 — Finding the Workflow to Rewire** → Ch. 11 → Ch. 12 → Ch. 13 | The four-chapter operational spine: find it, evaluate it, ship it, change the rules, prove it |
| A **technology leader** building the platform | **Ch. 6 (six roles)** → Ch. 11 (eval harness) → Ch. 12 (deployment ladder) | The platform is worthless without the operating model around it |

---

## Table of Contents

**Part I — The Premise & The Manifesto**

| Ch | Title | What you get |
|---|---|---|
| — | **Introduction: Your Guide to Rewired** | Why the 2E exists · the six core capabilities (Exhibit I.1) · the three eras (Exhibit I.2) · what the book is and isn't |
| 1 | **Your Transformation Manifesto** | The 12 defining themes with diagnostic questions and mechanisms · the 12-point self-assessment |
| 2 | **The Economics of Tech & AI Transformations** | The six questions boards ask · 20% EBITDA · ≤3 domains · 3× cash-on-cash · stage-gated investment · transformation waves |
| 3 | **What "Rewired" Actually Means** | The core thesis: the org chart changes, not just the tooling |
| 4 | **What We Mean by "Tech & AI Transformation"** | The definition, phrase by phrase, with what each one rules out · a worked transformation with a full ledger |
| 5 | **The Two Theories You Need Before You Touch Technology** | Coordination-cost theory · the level-by-level rewrite (L4→L0) · diagnostic for where you're stuck |

**Part II — The Operational Playbooks**

| Ch | Title | What you get |
|---|---|---|
| 6 | **The Operating Model — Six Roles, Not One AI Team** | Platform, AI PM, AI engineer, data engineer, domain expert, change lead · the two-loop cadence |
| 7 | **The Feedback Loop** | Fast loop vs. slow loop · the three bottleneck rules · the failure-taxonomy monthly review |

**Section One — Creating the Transformation Roadmap**

| Ch | Title | What you get |
|---|---|---|
| 8 | **The Five Sins — Why Transformations Stall Before They Start** | The C-suite scene, verbatim in structure · the five sins · the two root causes · the time-out playbook |
| 9 | **Inspired, Aligned, and Ready to Go — Working With Your Top Team** | Digital savvy (MIT: 48% outperformance, only 7% compliant) · learning journeys & the 20-hour rule · the four vision ingredients · the four rewired leader traits |

**Part II — The Operational Playbooks**

| Ch | Title | What you get |
|---|---|---|
| 10 | **Playbook 1 — Finding the Workflow to Rewire** | The seven-step workflow hunt · handoff classification · the "delete it" label |
| 11 | **Playbook 2 — Building the Evaluation Harness** | Rubric → golden set → CI → live judge → adversarial set · the sampling trap |
| 12 | **Playbook 3 — The Deployment Ladder** | Shadow → suggest → assist → auto-within-bounds → sampled audit → full auto · error-cost economics |
| 13 | **Playbook 4 — Changing the Rules of Work** | The six rules that must change: unit of work, SLA, QA, escalation, expert role, comp |
| 14 | **Playbook 5 — Measuring and Defending the Investment** | The full ledger · the counterfactual holdout · when a headline metric should get worse |

**Part III — Anti-Patterns, the Long Game, and Getting Started**

| Ch | Title | What you get |
|---|---|---|
| 15 | **Eight Ways to Fail** | The chatbot graveyard · the demo-to-prod cliff · the shadow AI policy · and six more, each with the tell and the fix |
| 16 | **The Long Game — Building the Reflex** | The three-stage maturity trajectory · why the central team must shrink · rotating people through the loop |
| 17 | **A 90-Day Starter Plan** | Week-by-week plan · the three things most likely to be skipped |
| A | **Appendix A — Diagnostic in One Page** | 14 statements + 10 capability statements, scored |
| B | **Appendix B — Glossary** | The terms used throughout |

> **A note on honesty.** Some examples in this book are composites built from public reporting and from patterns I have seen repeatedly in production systems. Where a number is reconstructed rather than measured, I say so inline. I would rather give you a smaller true thing than a larger invented one — a book that lies to you once will lose you in a boardroom.

---

# Part I — The Premise & The Manifesto

## Introduction: Your Guide to Rewired

> *"When we wrote [the first edition], GenAI had just broken into the public consciousness and agentic AI was a glimmer in someone's eye. These technologies have roared to the top of the corporate agenda since then, forcing companies to come to terms with a fresh wave of change."*

That was the opening of the first edition. It has aged well — but it now reads as a description of where the market was *three years ago*, not where it is.

### THEORY: Why this second edition exists

Two forces drove the update.

**Force 1 — Agentic AI introduced new capability requirements.** The first edition assumed AI would largely *support* work at the margins: assist a decision, draft a document, summarize a report. Agentic AI changes the unit of work. When a system can plan, call tools, read unstructured input, and act across systems, the capability requirements shift from "use AI" to "**build and operate agentic workflows**," and from "structured data" to "**unstructured data integration**." These are not incremental upgrades to existing practices; they are new practices.

**Force 2 — Managerial expectations moved.** Leaders are now expected to be able to *reimagine the business with technology*, not merely sponsor it. And the depth of organizational change demanded has increased, because faster innovation cycles require faster decision-making, which requires an operating model that can move. A leadership team that could in 2022 approve a transformation program now has to *run* one.

All told, in the real book 40% of the second edition is entirely new and another 25% substantially expanded. The field moved that fast in three years.

### THEORY: What the book is *not* about

Three exclusions, stated early because they determine everything that follows.

**Not about tool adoption.** Rewired is not about the broad adoption of AI tools in employees' day-to-day work. That's important — and it quickly becomes table stakes. Tool adoption is a *hygiene factor*: necessary, cheap to copy, and worth nothing as a differentiator.

**Not about technology for technology's sake.** We deliberately spend little time describing specific tools or algorithms. The subject is how technology — particularly AI — gets applied to create meaningful performance improvement.

**Not a catalog of use cases.** The question is not "what can AI do?" It is "where do leaders decide to apply technology for maximum value, and how do they build, scale, and sustain those solutions so the value actually shows up in performance?"

And the boundary of the whole enterprise is set by one distinction:

> **Competitive advantage comes from reimagining core business processes, products, and services end to end with AI systems developed and embedded at the core.** Not from adopting tools.

### THEORY: The Rewired enterprise — six core capabilities

The first edition described six core capabilities required for enterprises to outcompete in a Tech & AI world (Exhibit I.1). **That insight is unchanged.** Companies must be strong across all six to win. What has changed is what "good" looks like within each — that's the "timely" half of "timeless and timely."

```mermaid
graph TD
    VA["<b>VALUE ALIGNMENT</b><br/>Where to play · what to build<br/>· ambition &amp; value<br/>· roadmap creation"]

    VA --> DEL["<b>DELIVERY CAPABILITIES</b><br/>· Operating model<br/>· Tech &amp; data platforms"]
    VA --> CHG["<b>CHANGE MANAGEMENT</b><br/>· Adoption<br/>· Scaling<br/>· Trust / risk"]
    VA --> TAL["<b>TALENT</b><br/>· Tech bench<br/>· Tech-capable business leaders"]

    style VA fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style DEL fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style CHG fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style TAL fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
```

> **How to read it.** Value alignment sits on top because it decides *where* to play. The other three are the delivery capacity — you need all four, and a company strong in only one has a specific, diagnosable failure: strong value alignment without delivery capability produces good plans that never ship; strong delivery without value alignment produces impressive capability pointed at the wrong problem.

The six capabilities, and the six sections of the real book that develop them:

| # | Capability | What it must master | Book section |
|---|---|---|---|
| 1 | **Value alignment & roadmap** | Inspiring and aligning the top team; focusing investment on a small number of high-impact business domains; keeping domain reimagination in senior business leaders' hands | **Section 1** — Creating the Transformation Roadmap |
| 2 | **Talent bench** | Attracting and growing tech talent; building tech-capable senior business leaders; transforming IT talent; skills-based talent systems; human–agent collaboration | **Section 2** — Building Your Talent Bench |
| 3 | **Operating model** | Structure (who owns what), management systems (how decisions are made), processes (how work flows), talent (which skills go where), culture (what guides behavior) | **Section 3** — An Operating Model That Outruns the Competition |
| 4 | **Technology & data platforms** | Platform architecture, modern engineering practices, build-once-reuse, the shift from copilots to autonomous agent factories, building agentic systems | **Section 4** — Technology for Speed and Distributed Innovation |
| 5 | **Data everywhere** | Modern data architecture, productization of data, federated governance, unstructured data for GenAI/agentic, automated data protection in an LLM world, data as a strategic asset class | **Section 5** — Embedding Data Everywhere |
| 6 | **Adoption & scaling** | Adoption at domain level (end users in solution design, reconfiguring surrounding processes), scaling at enterprise level (modular architecture, field deployment), engineering digital trust, course-correcting stalled momentum | **Section 6** — Adoption and Scaling — Your Force Multipliers |

**Why the framework endures.** The six capabilities describe what an organization must master to **absorb any new technology** and consistently turn it into business value. That is a statement about organizational structure, not about any particular technology — which is why it survived three years of radical change in what the technology can do. Companies that historically led their industries in the strategic use of technology tend to lead again in the AI era, because they are the ones with the capabilities to absorb it fastest.

### THEORY: Evolution of Rewired capabilities — three eras

What evolves is not the framework but **the frontier of best practice within each capability** (Exhibit I.2).

| Era | What it is | The dominant practice | Status |
|---|---|---|---|
| **1. Early wins** | Established companies experiment with modern tech and deliver initial point-solution successes | Bolt AI onto existing workflows | Well understood; where most companies are |
| **2. Scaling value** | Realizing full Tech & AI potential by reinventing a **small number of priority business domains end to end** | Rebuild the domain, not the task | Practices well understood, **far from widely mastered** |
| **3. AI enterprise** | AI embedded in the operating fabric of the enterprise — synchronized across functions, systems, and time horizons | Redesign the operating model itself | Only beginning to take shape; **no organization has fully realized it yet** |

**The rule that matters:** *Companies can accelerate their way through an era but not skip over it.*

```mermaid
flowchart LR
    E1["<b>ERA 1 — EARLY WINS</b><br/><br/>Point solutions<br/>Bolt AI onto<br/>existing workflows<br/><br/><i>Well understood</i>"]
    E2["<b>ERA 2 — SCALING VALUE</b><br/><br/>Rebuild the domain,<br/>not the task<br/>1–3 domains<br/>reinvented end to end<br/><br/><i>Understood, not<br/>widely mastered</i>"]
    E3["<b>ERA 3 — AI ENTERPRISE</b><br/><br/>AI embedded in the<br/>operating fabric<br/>~20× software output<br/>for the same budget<br/><br/><i>Just beginning<br/>to take shape</i>"]

    E1 -->|"capabilities<br/>compound"| E2 -->|"capabilities<br/>compound"| E3

    style E1 fill:#dbe7f0,stroke:#1f3a5f,color:#1f3a5f
    style E2 fill:#b8cde0,stroke:#1f3a5f,color:#1f3a5f
    style E3 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

```mermaid
flowchart TB
    SKIP["<b>Skipping ahead</b><br/>Attempt Era 3 thinking<br/>with Era 1 capability"]
    FAIL["<b>It doesn't work</b><br/>The company concludes<br/>'the technology doesn't work'"]
    LOSS["<b>Competitive distance<br/>never compounds</b>"]

    SKIP --> FAIL --> LOSS

    style SKIP fill:#fdecec,stroke:#c0392b,color:#7b241c
    style FAIL fill:#fdecec,stroke:#c0392b,color:#7b241c
    style LOSS fill:#c0392b,stroke:#c0392b,color:#fff
```

**Why skipping is the most common failure.** The three eras are a *prerequisite stack*, not a menu. Era 1 capabilities (experimenting, delivering point solutions) build on Era 2 capabilities (reinventing domains end to end), which build on Era 3 capabilities (running an AI-native enterprise). A company that jumps from Era 1 straight to attempting Era 3 does not accelerate — it breaks. And because the failure looks like a technology failure rather than a sequencing failure, the organization draws the wrong conclusion and stops.

**The compounding mechanism.** Each era's capability stack is the prerequisite for the next, so the value of time spent in an era is not linear — it is the thing that makes the next era faster. This is why companies that historically led their industries in the strategic use of technology tend to lead again in the AI era: they are not smarter about AI, they are **faster at absorbing it**, because they already have the capabilities that make absorption cheap.

This is the compounding mechanism. Era 1 capabilities (experimenting, delivering point solutions) build on Era 2 capabilities (reinventing domains end to end), which build on Era 3 capabilities (running an AI-native enterprise). Each era's capability stack is the prerequisite for the next. Skipping ahead is why so many companies stall: they attempt Era 3 thinking with Era 1 capability, and it does not work, and they conclude the technology doesn't work.

| Capability | Era 1: Early wins | Era 2: Scaling value | Era 3: AI enterprise |
|---|---|---|---|
| **Roadmap** | Ad hoc use-case scanning | Portfolio of domain transformations, CEO-sponsored | Domains reimagined continuously, not in programs |
| **Talent** | Hiring AI specialists | Tech-capable business leaders at scale | Human–agent teams as the default unit of delivery |
| **Operating model** | Central AI team, additive to the org | Dedicated domain teams owning end-to-end outcomes | Dynamic, continuously reallocated across domains |
| **Technology & data** | Copilots and assistants | Agentic workflows in production | Agent factories; software output up ~20× for same budget |
| **Data** | Dashboards and self-serve BI | Productized, discoverable, governed data products | Data as a continuously enriched strategic asset class |
| **Adoption & scaling** | Pilot-to-prod in one domain | Replicating across markets/factories | Embedded in the operating fabric, self-scaling |

**The opening thesis of the second edition, made concrete.** Consider the difference between *assist* and *embed*:

- **Assist:** AI supports work at the margins. A planner gets a suggestion. A nurse gets a summary. The workflow is unchanged; a tool sits beside it.
- **Embed:** planning, execution, exception handling, and operational decision-making are **continuously synchronized across functions, systems, and time horizons**. This is not science fiction. It is the emerging reality — hospitals, airlines, banks, manufacturing plants, retail networks.

And the second-order effect is what makes the S-curve argument concrete: **imagine what becomes possible with 20× more software development output for the same budget.** Digital products, services, and business models that were once uneconomical — or simply impossible — suddenly come within reach. That is not a linear improvement in efficiency; it is a change in the *frontier of what the business can be*.

### THEORY: About this second edition

*Rewired* was intended from the outset as a **living, open-source book**, periodically updated as the field evolves. The second edition was an unusual exercise: the field changed faster than the drafting cycle could absorb.

The evidence base also expanded — over the past three years, continued methodological study drawing on experience from roughly **200 companies**, with deep dives into about **20** across industries that are world-class at generating game-changing value with AI. Those companies define the current frontier of best practice.

**What this book is.** A working manual — the tools leaders actually use: decision frameworks, operating model designs, technology and data architectures, checklists, and resourcing models drawn from real transformations.

**Who it's for.** Leaders accountable for results: CEOs and C-suite executives, whose active leadership is essential; business and functional leaders turning technology into measurable performance gains; and executives and board directors who feel the weight of responsibility but not yet the comfort of fluency with technology. It does not aim to turn leaders into technologists. **It equips them to ask the right questions, make the right trade-offs, and lead with conviction in an AI-driven world.**

**How to use it.** It follows the natural arc of a Tech & AI transformation, from setting direction to scaling impact. Each section is also self-contained, so readers can return to the capabilities most relevant to their role or challenge. **This is a book to be used, not just read.**

### The closing note

How companies harness technology to create sustainable competitive advantage is one of the defining leadership challenges of our time. It's not a program with an end date. It is a permanent shift in how value is created, how work gets done, and how organizations learn and adapt.

Accepting that reality changes the nature of leadership: **from overseeing projects to continuously shaping an enterprise for speed, scale, and reinvention.**

To borrow Jeff Bezos's phrase — it is still day one for your Tech & AI transformation. The opportunity is vast. So is the responsibility.

### THEORY: How this manuscript maps onto the book's six sections

This manuscript develops the six capabilities in a different order and at a different depth than the published book. Here is the mapping, so you can navigate to the part you need:

| Real book section | This manuscript | Depth here |
|---|---|---|
| — | **Introduction: Your Guide to Rewired** | The framing: why the 2E exists, the six capabilities (Exhibit I.1), the three eras (Exhibit I.2) |
| — | **Ch. 1 — Your Transformation Manifesto** | The 12 defining themes, each with its diagnostic question and the mechanism behind it |
| — | **Ch. 2 — The Economics of Tech & AI Transformations** | The six questions boards ask · 20% EBITDA · ≤3 domains · 3× cash-on-cash · stage-gated investment · transformation waves · TSR outperformance |
| **Section 1** — Transformation Roadmap | **Ch. 8** (five sins, time-out), **Ch. 9** (top team: learning journeys, vision, four traits), **Ch. 2** (economics), **Ch. 4** (definition), **Ch. 5** (two theories), **Ch. 10** (finding the workflow) | Deep — includes workflow selection criteria for agentic automation |
| **Section 2** — Talent Bench | **Ch. 1** (themes 4–5: leadership capability, 70% shifts), **Ch. 6** (six roles) | Moderate — the manifesto carries the thesis; full talent-bench mechanics (hiring, skills-based systems) are not developed |
| **Section 3** — Operating Model | **Ch. 5** (level-by-level rewrite), **Ch. 6** (six roles), **Ch. 13** (rules of work) | Deep — this is the manuscript's strongest section |
| **Section 4** — Technology & Data Platforms | **Ch. 1** (themes 7, 11), **Ch. 11** (eval harness), **Ch. 12** (deployment ladder) | Moderate — covers agentic construction and platform-as-asset; full platform architecture not developed |
| **Section 5** — Embedding Data Everywhere | **Ch. 1** (theme 8), **Ch. 7** (feedback loop) | Thin — data architecture, productization, and federated governance are not developed |
| **Section 6** — Adoption & Scaling | **Ch. 1** (themes 9, 10), **Ch. 12** (ladder), **Ch. 13** (rules), **Ch. 14** (measurement) | Deep |
| **Section 7** — Journey Stories | Composite scenarios throughout | Not reproduced — see provenance note |

---

## Chapter 1: Your Transformation Manifesto

*A letter to CEOs, senior executives, technology and AI practitioners, business leaders, and board directors.*

The companies that are truly innovating with AI are doing something very different: **they conceptualize and develop AI systems that reshape their products, services, core business processes, and organizational systems.** In doing so, they create competitive advantage.

These leading companies — many profiled in the second edition of *Rewired* — are already realizing game-changing results. **Their advantage does not come from the tech they use; those tools are broadly available. Their advantage comes from how, and how fast, they apply technology to solving real business problems at scale.**

This chapter is the Transformation Manifesto: the defining themes that separate companies successfully transforming their business with technology and AI from the rest. Each theme ends with a question — because a theme you can't answer is a theme you haven't decided.

---

### 1. Technology alone doesn't create advantage — enduring capabilities do

**Who are the early winners at AI?** The same companies that have been winning before, by building capabilities that allow them to harness any technology effectively. We call them **rewired companies**. When these new capabilities are built — and they take time to build — the company accelerates its business transformation with technology and outperforms. The capabilities *become* the competitive advantage. **[Section One]**

> **Are you building enduring capabilities for the journey — or merely delivering one-off solutions?**

**The mechanism.** Technology is a *rental*. Capabilities are an *asset*. A rental stops paying the moment a competitor rents the same thing on the same day. This is the difference between an AI program and a transformation, and it is why the six-capability framework in the Introduction endures while the technology beneath it changes every eighteen months.

**Why this compounds.** Each era's capabilities are the prerequisite for the next (see the three eras table above). A company with Era 1 capabilities can absorb a new platform quickly — that is why historically tech-strong companies lead again in the AI era. A company without them does not just fall behind; it concludes the technology doesn't work, because it tried to skip an era.

**What it looks like in practice.** The rewired company doesn't ask "what should we use AI for?" It asks "which capability, if we had it, would change our business model?" — and then builds the capability.

---

### 2. Focus on your economic leverage points

**Economic leverage points are your best focal points.** Any business model has a few key economic leverage points that provide the biggest impact when improved with AI. In mining, **process yield and throughput** is a key economic leverage point — and that's where Freeport-McMoRan achieved game-changing impact. In automotive, **supply-chain integration** is a key leverage point — and that's where Toyota Motor North America had its AI breakthrough.

**Most companies have long lists of scattered use cases. Successful ones focus on achieving deep business transformation in the few areas that strategically matter.** That's where they double down to build AI systems. **[Section One]**

> **Have you disproportionately focused your AI efforts on your economic leverage points?**

**How to find yours.** Economic leverage points are where a **small change in a rate produces a large change in profit.** They are structural, not functional:

| Lever | Where it shows | Why AI moves it |
|---|---|---|
| **Yield** | Mining, manufacturing, pharma | AI on process data finds the conditions that produce good output and the ones that waste it |
| **Throughput** | Logistics, plants, service ops | AI removes the coordination waits — the gap between work *finished* and work *done* |
| **Supply-chain integration** | Automotive, retail, electronics | AI closes the loop between demand signal and replenishment decision |
| **Asset utilization** | Airlines, hospitals, fleets | AI matches capacity to demand in real time instead of forecasting it |
| **Cycle time** | Banking, insurance, claims | AI collapses the approval chain (see Chapter 13) |

**The discipline.** A long use-case list is a symptom of *not having chosen*. The rewired company picks **one to three domains** and reinvents them end to end. A use-case list of 40 items is not a portfolio; it's a way of avoiding a decision.

---

### 3. If the value doesn't move the business, you're getting it wrong

**We studied the impact achieved by 20 companies across industries that have proven themselves to be leaders in AI.** On average, their technology- and AI-driven business transformations delivered:

- a **20% EBITDA uplift**
- reached **breakeven in 1–2 years**
- generated **$3 of incremental EBITDA for every $1 invested**

These companies concentrated their efforts on **one to three business domains, deeply reinventing them with AI.** That required creative problem solving, coordinated use of tech and non-tech levers, maniacal focus on the customers/users, and clear accountability for the business KPIs that mattered most. They made substantial, stage-gated investments and still continue to improve and stay ahead. **[Section One]**

> **Will your business transformation plan result in game-changing value — or will the wins be incremental?**

**Read the $3:1 carefully.** It is a *return* figure, which means it already nets out the costs that usually get omitted — the eval effort, the supervision, the integration work, the rule rewrites, the time to build the capability. Chapter 14's full-ledger method is how you compute the $3 rather than a flattering variant of it. The companies that hit 3:1 did **not** skip the ledger; they did it and still cleared the bar.

**"Stage-gated" is doing real work in that sentence.** Not "funded indefinitely." Not "funded until proven." Stage-gated means: fund a stage, measure against a pre-agreed business metric, and release the next stage's money or kill it. The failure mode this prevents is the pilot that runs for three years because nobody was ever going to say no.

**Why the range is 1–2 years to breakeven.** Faster implies the investment was too small to matter or the scope was trivial. Slower implies the domain wasn't actually reinvented. **If you can't name the stage gates and their business metrics, you don't have a transformation plan — you have a wish.**

> **Go deeper.** These four numbers are the headline, not the argument. Chapter 2 works through the six questions behind them — the composition of the benefit (three domains or fewer), the return measurement (cash-on-cash, and what the denominator must include), the transformation waves, and why the stage-gated investment model is the structural difference between a Tech & AI transformation and an ERP program.

---

### 4. Build the Tech & AI muscle of your senior business leaders

**Building the Tech & AI muscle of your senior business leaders should be a top priority.** We don't have a single success story where senior business leaders were not in the driver's seat. IT leaders can support, of course, but **it is business leaders who need to drive the transformation.**

At leading companies, they actively own the tech agenda — from defining how the business will be reimagined with technology, to steering solution development, to ensuring value delivery. These leaders — **usually one to three levels below the CEO** — combine deep business domain expertise with technology, data, and AI know-how that makes them formidable business transformers. **[Section Two]**

> **Are your senior business leaders tech- and AI-capable?**

**Why the CEO cannot delegate this.** The rewiring decisions — rewriting an SLA, deleting an approval step, moving an escalation threshold, changing a comp plan, retiring a role — redistribute authority and cost. A CEO can delegate the *building*. They cannot delegate the *decision rights*. But they can delegate the *muscle*, and they must.

**What "tech-capable" means in practice** (a testable definition, since "AI literate" is not a testable thing):

| Can they... | How to tell |
|---|---|
| Explain what the model can and cannot do in their domain, without hype | Ask them to describe where their agent will fail |
| Name the economic leverage point in their function | Ask where a 1% rate change hits P&L |
| Push back on a business case built on adoption metrics | Ask: "what if the agent is 91% accurate — what happens to our cost?" |
| Reason about data as an asset, not a pipe | Ask what they'd enrich and why |
| Judge whether a proposal is a capability or a tool | Ask: "would this survive the next model release?" |
| Make a trade-off call between experience and unit cost | Ask them to name the decision they'd make and who'd own it |

**The deeper mechanism — human roles shift up the value stack.** As AI agents take on more of the coordination, execution, and routine decision-making work:

- **Engineers** spend less time on routine coding and more on designing architecture, workflows, constraints, and quality controls.
- **Business and solution leaders** focus less on task management and more on setting objectives, defining success metrics, and making trade-offs.

The result: **fewer people doing higher-leverage work, with clearer accountability and faster learning loops.** That is what we're observing in the first agentic deployments. How quickly this transition happens remains uncertain. But one thing is becoming clear: **your talent density matters.**

---

### 5. Talent density — the "70% shifts"

**Every Tech & AI transformation is a people transformation.** Leading companies increase their tech talent density by following what we call the **"70% shifts"**:

> - **70%+** of talent should be **in-house**
> - **70%+** of them should be **"doer" engineers** who build great software-based solutions
> - **70%+** of them should be at **higher skill levels** (competent or expert)

This produces **small, highly skilled teams that outperform large armies of lower-skilled staff.**

On the business side, leaders evolve into **domain and solution owners**, accountable for outcomes and leading cross-functional agile teams. Leading companies have largely completed this transition, which results in higher talent density and much tighter business ownership.

> **Do you have enough talent density to pull off this transition to a Tech & AI–capable company?**

**How to apply it to your own org.** The three 70% shifts are a diagnostic, not an aspiration — measure each today:

| Shift | Measure it like this | The typical starting point |
|---|---|---|
| **70% in-house** | % of tech capability delivered by employees vs. contractors/SIEs | 40–60% in-house at most large firms; a large offshore/consultancy dependency is the tell |
| **70% doers** | % of technical headcount who *ship* vs. who manage, architect, or staff-engineer | Often 30–50% "doers"; the rest is overhead |
| **70% high skill** | % of technical staff at competent/expert vs. junior | A pyramid with a wide junior base is a *cost* structure, not a *capability* |

**Why small and skilled beats large and mediocre.** The 70% shifts are not about cost. They are about **decision latency**. A small senior team with clear ownership resolves disagreements in hours; a large junior-heavy team resolves them in quarters. Chapter 5's coordination-cost formula makes the same point from the other direction: every additional party multiplies the handoff cost.

**The retention trap.** "Doer" is a label that flatters on an org chart and ranks below management in most promotion ladders. If doer engineers can't advance without becoming managers, the 70% shift is a headcount plan, not a career path — and the best people leave. **This is a compensation-structure problem, and it is the most common way the 70% shifts quietly fail.**

---

### 6. Speed is the defining organizational advantage

**We are in an innovation race among companies with access to the same technologies.** Companies win that race when their operating model:

- **redeploys resources more rapidly** to important opportunities
- **empowers teams to act** without excessive dependencies
- **reduces the latency from insight to decision, and from decision to action**

Speed requires **embedding engineering and other functional talent directly in the business**, maximizing technology and data reuse through platforms, and governing with clear business outcomes and sustained funding tied to results, not projects.

This shortens cycle times dramatically. **Without it, no company can truly innovate with Tech & AI at scale; they will simply be too slow.** **[Section Three]**

> **What are you doing to increase the metabolic rate of your organization?**

**"Metabolic rate" is the right metaphor.** Not size, not headcount — **throughput per unit of organizational mass.** Two organizations with identical headcount and budget can differ 10× in how fast they convert insight into shipped change. The difference is structural, and it is entirely a Section Three (operating model) question.

**Where the latency actually lives.** Most leaders measure cycle time as *development* cycle time. The real latency is upstream of that:

| Latency source | Typical magnitude | Fix |
|---|---|---|
| Insight → a decision being made | Weeks–months | Decision rights (Chapter 5, Chapter 13) |
| Decision → funding released | Weeks–months | Stage gates tied to business metrics |
| Funding → team empowered | Months | Embed, don't staff (Chapter 6) |
| Team → first shipped increment | Days–weeks | Platform reuse (Section 4) |
| Shipped → adopted | Weeks–months | **Adjacent process reconfiguration (Chapter 13)** |

Notice the last row. **The final step is usually the longest, and it is usually the one nobody owns**, because it belongs to no team: the AI team shipped it, but the receiving process still works the old way. Chapter 12's example (a predictive-maintenance model that never fires because scheduling is still calendar-based) is the canonical version of this failure.

**The funding clause deserves emphasis.** "Sustained funding tied to results, not projects." Project funding rewards starting projects; outcome funding rewards finishing them. A company that funds *projects* will have a portfolio of started things and almost no portfolio of finished things.

---

### 7. Tech platforms are strategic assets — invest in them that way

**Platforms determine a company's execution speed, drive down its unit costs through reuse, get technology and data into the hands of the people that need them, and enable AI to scale, responsibly.**

Leading companies manage their platforms strategically with **dedicated teams, roadmaps, budget, target service levels, and users whose needs shape how the platform evolves.** As a senior executive, **understanding your technical architecture, the latitude it gives you, and how it drives competitive differentiation is now as essential to leading a modern company as knowing your P&L.** **[Section Four]**

> **Are platforms discussed as strategic assets — and are they holding you back?**

**The asset/liability test.** A platform is a strategic asset when:
- **Every new workflow gets faster** because the platform already solved the common parts (this is the reuse dividend, and it's why the second workflow is always cheaper than the first)
- **Unit cost falls with volume** rather than rising
- **The people who need it can get it themselves**, without a ticket to a central team
- **Its roadmap is set by user need**, not by the platform team's taste

A platform is a **liability** when it is a project people must fight, when every new team rebuilds what already exists, or when its roadmap serves the platform team rather than the business.

**Why this is a Section Four question for C-suite.** The platform team's cost is visible and its value is deferred. Left alone, every platform gets cut. The **explicit job of the C-suite is to protect the reuse dividend** — which means saying "no" to a new bespoke build even when the bespoke build is faster *this quarter*. That's a business trade, made at the business level. It cannot be delegated to the platform team, who will always prefer to be agreeable.

**The "latitude" point is the non-obvious one.** Architectural decisions made now constrain what you can build for the next three years. That is a strategic decision wearing an engineering costume, and it belongs in a board discussion, not a design review.

---

### 8. Make data easy to consume — and enrich it for advantage

As David Baker, the 2024 Nobel Prize winner in chemistry, observed when reflecting on recent breakthroughs:

> *"AI needs masses of high-quality data to be useful … ."*

**Without good data, AI breakthroughs are impossible.** Yet in most organizations, **data often still acts as the constraining factor.**

**Scaling AI starts by productizing data** — making it easy to discover, access, and consume across many AI-powered applications. That requires investments in building **data products**. Over time, the game shifts to **data enrichment**, deepening its quality, context, and uniqueness for sustained performance gains with AI.

**In rewired organizations, data is a business-owned performance asset.** **[Section Five]**

> **Can your teams easily consume data — or are they still wrangling it?**

**"Business-owned" is the load-bearing phrase, and it is the governance decision.** Federated governance — business accountability for data, enterprise-wide consistency — is the model that makes this work. Centralized ownership produces data that is well-governed and irrelevant; business ownership with federated standards produces data that is relevant and consistent. Neither alone works.

**"Still wrangling it" is the tell.** If a team building an AI application spends more time on data plumbing than on the application, you do not have a data platform — you have a data warehouse with a help desk. The measure is **time-to-first-value for a new AI workflow**, and the target is days, not quarters.

**Enrichment is the compounding part.** A data product that is *consumed* stays accurate, because consumption is a feedback signal. A data product that is *published and forgotten* decays. And the enrichment that matters most for AI is not "more data" — it's **more context**: the structured relationships, the policy versions, the prior decisions. That is what separates a system that can answer from one that can *reason*.

---

### 9. Design for adoption and build for scale

**AI systems create value only when they are adopted and scaled.** That may sound obvious, yet it remains one of the hardest challenges.

**Adoption often fails because adjacent upstream and downstream processes are left unchanged.** An AI solution may predict equipment failures days in advance, but **if maintenance still follows calendar-based scheduling, nothing happens.**

**Scaling is a different, but equally difficult, challenge.** Expanding AI solutions quickly and economically across markets, factories, customer segments, or product lines requires **modular solution architectures** and a **well-choreographed "dance" between central teams and the receiving units.** These considerations — including required investments and run costs — **must be addressed up front, not retrofitted later.** **[Section Six]**

> **Can your organization repeatedly adopt and scale AI? Or are you still relying on isolated heroics?**

**The upstream/downstream insight is the one most organizations have never been told.** The AI project succeeds and the business outcome is zero, because the workflow on either side of it did not change. Chapter 13 is the whole of Section Six's adoption argument in practice: **the SLA, the escalation threshold, the QA model, the compensation** — the rules, not the model.

**"Isolated heroics" is the failure state.** When scaling depends on a particular person who knows how to make it work, you have not built a capability — you have built a dependency that will leave. The rewired org scales because the *template* scales: Chapter 16's "the second workflow is faster than the first" is the same idea as the platform's reuse dividend, applied to delivery.

**"Addressed up front, not retrofitted later"** is where the modular architecture earns its keep. A solution built for one market, with the market's specifics hard-coded, cannot be reused. A solution built as a configurable module with a thin market-specific adapter can. The difference is a few weeks of design effort versus a rewrite per market — which is the difference between 3:1 and 1:1 on the ledger.

---

### 10. No trust, no right to deploy AI

**When AI systems fail, they challenge trust** with customers, regulators, employees, partners, and society at large. **Digital trust is gained when stakeholders have confidence that as an organization you protect consumer data, enact effective cybersecurity, offer trustworthy AI-powered products and services, and provide transparency around AI and data usage.**

**The challenges are only increasing with the expansion of agentic technologies.** This requires **spending much more time testing agentic systems and automating risk controls in the flow of use.** It's a fast-moving space, and **the excitement for agentic AI may be getting ahead of companies' ability to manage the more complex risks** associated with the technology. **[Section Six]**

> **Would your AI deployments withstand public, regulatory, and customer scrutiny today?**

**The specific agentic risk change.** A chatbot that says something wrong is a reputational incident. An agent that acts on a wrong answer is a **transaction** — it moved money, changed a record, filed a form, sent a message to a customer. The controls have to move from *reviewing the output* to **governing the action**: what the agent is permitted to do, with what authority, at what value threshold, with what approval, and with what reversibility.

**This is a Section Six problem, not a Section Four problem.** Engineering can build the guardrails. But deciding **which actions require human approval** is a business risk decision — a balance of exposure against throughput — and it belongs to the accountable executive.

**A concrete trust artifact to have ready before you need it:** for each agentic deployment, can you produce, on request, a complete reconstructable record — inputs, retrieved context, model and version, prompt version, tool calls, decisions, and the human disposition — for any decision the system made in the last 12 months? If not, you do not have the right to deploy agentic AI in any regulated context. This is the Chapter 12 audit trail, and it is a *precondition*, not a nice-to-have.

---

### 11. Agentic engineering is the next capability to master

**Foundation models are now capable of sustained, autonomous work over long periods, making it possible to build complex agentic workflows.** Nowhere is this more evident than in software development, where **the productivity gains have been remarkable.**

Leading companies are moving quickly to master agentic engineering. They are:
- **ingesting unstructured data**
- **extending their AI platforms with agentic capabilities**
- **automating guardrails and controls**
- **rapidly experimenting to codify what works into a repeatable agentic playbook**

**We've seen this pattern before. Rewired leaders consistently absorb new technologies faster because they've built the underlying capabilities to do so. The others need a serious catch-up plan.** **[Section Four]**

> **Will agentic workflows be your next engineering advantage — or your next catch-up problem?**

**The 20× software number, made concrete.** This is the S-curve claim in the Introduction, and it is worth being precise about what it means. It does **not** mean every team ships 20× more code. It means **the cost of producing a working software increment falls so far that entirely new categories of product become economic** — internal tools nobody could justify before, per-customer variants previously impossible, business models where software was previously the bottleneck rather than a cost.

**Why this changes the competitive question.** If software output is 20× cheaper, then **software stops being a scarce input and becomes a nearly-free input.** The scarce things become: data, distribution, trust, and the ability to reimagine the business. Which is exactly why *Rewired* is about capabilities and not tools.

**"Codify what works into a repeatable agentic playbook"** is the underrated clause. The leading companies are not building one great agent; they are building **a way of building agents** — the pattern, the guardrail library, the eval harness, the templates. That is the same reuse dividend as the platform, applied to the new thing. The moment agentic patterns stop being codified, every new agentic workflow becomes a bespoke research project, and speed collapses.

**The catch-up plan for everyone else.** It is unglamorous and specific: (1) get unstructured data ingested and accessible; (2) extend your platform with agentic primitives rather than bolting agents on; (3) automate guardrails in the flow of use; (4) codify patterns into a playbook; (5) put it in the hands of domain teams with the six roles of Chapter 6.

---

### 12. (Re)learn like your business depends on it

**One of the reasons we love working in this space is it's constantly changing.** The **half-life of knowledge and skills is shortening** as innovation accelerates. The organizations that **learn, unlearn, and relearn fastest have the advantage.**

**Taking your leadership team on learning journeys is the most important thing a CEO can do** to effectively accelerate business transformation with AI. Through these journeys — as we have observed numerous times — **the top team will reach the point of conviction when both the strategic opportunity and how to transform become clear.** At that point, every C-suite leader understands their role and the transformation truly accelerates. **[Section One]**

> **Becoming a successful leader in this era starts with committing to continuous learning — are you personally investing enough in your own learning?**

**Why this is #1 for a CEO and not a nice-to-have.** Every other theme in this manifesto is *delegable* — you can appoint someone to own the platform, the data strategy, the talent bench. This one cannot. A CEO who does not personally understand what agentic AI can and cannot do cannot judge the proposals arriving in their inbox, and will either rubber-stamp a bad plan or block a good one for the wrong reason.

**"Point of conviction" is the operative phrase.** Not agreement — conviction. A leadership team that *agrees* about AI in the abstract will not change any rules, because nothing is at stake. A team that has *seen* what it looks like in their own company — visited a rewired operation, watched an agent handle a real case, seen the P&L line move — will. **Conviction is built by exposure to reality, not by reading about it.** This is why the learning journey must be a *journey* and not a webinar: the point is to see the thing working, in your own context, with your own people.

**The unlearn step is the hard one.** Learning is comfortable. Unlearning is not — it requires sitting with "the thing I was confident about for twenty years is now wrong," and most leadership teams skip it because it feels like weakness in the room. Organizations that skip it are the ones still running Era 1 practices in an Era 3 world.

**A concrete format that works:** a leadership off-site where each C-suite member owns one business domain, spends a day with the team that has already rewired a workflow in that domain, and then presents what changed — the metrics, the rules that were rewritten, and the one thing they'd do differently. The presentation is the proof of learning. Then the top team decides which domains to rewire next, which is the Section One roadmap decision, now made by people who have seen it happen.

---

### THEORY: The manifesto as a diagnostic

Twelve themes, each with a diagnostic question. Rate each 0–3 (not done / partially / mostly / done), then read the pattern.

| # | Theme | Score | The section that develops it |
|---|---|---|---|
| 1 | Enduring capabilities, not one-off solutions | | Section 1 |
| 2 | Focus on economic leverage points | | Section 1 |
| 3 | Value that moves the business (3:1, 20% EBITDA) | | Section 1 |
| 4 | Tech-capable senior business leaders | | Section 2 |
| 5 | Talent density (the 70% shifts) | | Section 2 |
| 6 | Speed / metabolic rate | | Section 3 |
| 7 | Platforms as strategic assets | | Section 4 |
| 8 | Data as a productized, enriched, business-owned asset | | Section 5 |
| 9 | Design for adoption, build for scale | | Section 6 |
| 10 | Digital trust engineered into AI systems | | Section 6 |
| 11 | Agentic engineering | | Section 4 |
| 12 | (Re)learn — leadership learning journeys | | Section 1 |

**How to read the result:**
- **Themes 1–3 (Section 1)** score low → you have an AI program, not a transformation. Start here.
- **Themes 4–5 (Section 2)** score low → your leadership team cannot steer the tech agenda; the business will own the outcomes regardless of what IT builds.
- **Theme 6 low** → speed is your binding constraint, and it is an operating model problem, not a technology problem.
- **Themes 7–8 low** → you will build every AI workflow from scratch, and never reach the reuse dividend.
- **Theme 9 low** → you will ship pilots that never change a business outcome. See Chapter 13.
- **Theme 12 low** → everything else is capped, because conviction is what converts capability into motion.

**One caution on the aggregate.** Don't average the twelve. A rewired company is not one that scores 2.5 on everything; it's one that is **strong on a few and explicitly weak on the rest, in a way it knows about**. Average the *spread*, not the level. **The highest-leverage thing you can do is identify your lowest-scoring theme and fix that one in the next quarter.**

---

## Chapter 2: The Economics of Tech & AI Transformations

### THEORY: The softball question

Take the story of two global automotive OEMs. Company A's Tech & AI transformation has delivered more than **20% bottom-line improvement in three years**, while Company B's has delivered just **1–2%** in the same time frame. Both companies are happy with their plans.

Which company is really transforming?

That's what we'd call a "softball" question, because the answer is obvious. But this scenario highlights a core challenge when pursuing a Tech & AI transformation: **figuring out what's possible in the next three years and whether the effort is worth it.** This is absolutely crucial for a few reasons:

- **No conviction, no commitment.** There is growing and generally healthy skepticism about the potential of artificial intelligence in companies. Without a belief that there is meaningful and achievable value at stake, there will be no conviction about the value of AI. And without conviction, the commitment to change slowly evaporates.
- **No payback, no investments.** While the transformation will not be complete in three years, it had better deliver meaningful results in that time frame. It's hard for any management team to sustain years of high-level investments without results.
- **No business case, no alignment.** Quantifying and articulating the value in a business case — and the trade-offs required — help leaders align on where to invest and whom to hold accountable. Without this, the company starts investing in too many places without sufficient weight and leadership alignment behind anything.

Our experience and analysis show that **an overwhelming number of companies are getting unimpressive returns from their AI investments.** The math is unforgiving and it underscores the skepticism that many boards and top teams have in making the level of investment necessary for successful Tech & AI transformations.

A small number of companies, however, have shown it is worth it. **We studied 20 of them in depth** to unpack the specifics of what economic success looks like and what drives it. We've gone into detail with four of them — Toyota Motor North America, Freeport-McMoRan, LATAM Airlines, and DBS Bank — as case studies in Section Seven, and have featured many of the rest as case examples throughout the book.

For each of these companies, we reviewed their transformation roadmap and financial outcomes. We also interviewed select executives to gather additional details and insights. This analysis has helped us answer six important questions we are frequently asked about the economics of (successful) Tech & AI transformations.

```mermaid
flowchart TB
    Q1["<b>Q1</b> Can it materially improve<br/>my bottom line?"] --> A1["<b>Yes — 10–30% EBITDA uplift</b><br/>average 20%"]
    Q2["<b>Q2</b> What was the composition<br/>of these benefits?"] --> A2["<b>Three domains or fewer</b><br/>delivered most of it"]
    Q3["<b>Q3</b> How long to become<br/>cash accretive?"] --> A3["<b>One to two years</b><br/>on average"]
    Q4["<b>Q4</b> What is the<br/>return on investment?"] --> A4["<b>3× cash-on-cash</b><br/>$1 in → $3 EBITDA"]
    Q5["<b>Q5</b> How long will the<br/>transformation take?"] --> A5["<b>Two to four years</b><br/>then business-as-usual<br/><i>— and then it never ends</i>"]
    Q6["<b>Q6</b> Do these leaders outperform<br/>their industry peers?"] --> A6["<b>Yes — materially</b><br/>across many industries"]

    style A1 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style A2 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style A3 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style A4 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style A5 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style A6 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

> **Note on provenance.** This chapter's structure, questions, and headline findings follow the published second edition. The supporting figures (Company A vs. B, the 20-company study) are the book's own. Where this manuscript adds operational interpretation — the ledger method, the stage-gate mechanics, the diagnostic tables — those are mine, and they are marked as such.

---

### THEORY: Q1 — Can a Tech & AI transformation materially improve my bottom line?

**Yes.** We looked at the **steady-state EBITDA** achieved by these transformations after three years as a percentage of the EBITDA of the company. If the transformation was focused on a particular division or business unit, we focused our analysis at that level.

**The companies in our sample improved their EBITDA by 10–30%, with an average of 20%.**

> **EXHIBIT 2.1 — The economics of Tech & AI transformations across 20 companies.** Three bar charts: EBITDA uplift, time to cash-accretive, and cash-on-cash return, each with benchmark notes.

**The critical detail is "steady state after three years."** This is not a three-year peak. It is the run-rate once the transformation has absorbed the org and the new way of working is business as usual. The 1–2% company in the softball question is not slow — they are measuring at the wrong moment, or they are measuring a company that never actually changed.

**What "10–30%" means as a target.** If your company runs at 20% EBITDA margin, a 20% EBITDA *uplift* means margin goes to roughly 24% — not that you add 20 points. The uplift is measured against your own baseline, which is the only comparison that means anything.

---

### THEORY: Q2 — What was the composition of these benefits?

**Two-thirds of the companies achieved this level of impact focusing on three business domains or less.**

This finding is critically important. **Focusing on the domains with the most potential and investing behind them pays off.** A domain is a complete end-to-end business process — not a function, not a task, not a use case.

Take the example of Toyota. Their focus on the end-to-end supply chain led them to develop AI models to optimize many interrelated business decisions — from demand forecasting to inventory management to promotional programs — driving **30% improvements in profits**.

**The leading companies we analyzed never approach these domain transformations by pushing a single technology lever.** They start by **defining the problem to be solved**, and from there they design solutions and select the best underlying technologies.

| What Toyota used | What it did in the domain |
|---|---|
| **ML engines** to optimize forecasting | Better demand signal |
| **AI agents embedded in discrete workflows** | Simplified and augmented the planners' job |
| **Digital workflows** | Supply chain transparency to the dealer network and customers |

**Three technologies, one domain.** That is the shape of the thing. Note what it is *not*: three technologies deployed across three departments.

> **Why the single-lever trap is so seductive.** A tech leader can deliver a single lever *well*. Defining a domain and reinventing it end to end requires a business leader, because it crosses functional boundaries and changes how several teams work. If your transformation is owned by tech, it will look like the left column of the table above. If it's owned by the business, it looks like all three.

---

### THEORY: Q3 — How long does it take to be cash accretive?

**Companies we analyzed became cash positive in one to two years on average.**

Those that achieved faster cash breakeven points **focused on one or a few high-potential domains.** Those that had a longer payback period took more of an enterprise-wide approach.

Take the example of Freeport-McMoRan, which applied AI to a well-known economic leverage point in mining operations: **improving yield and throughput in their copper concentrators.** The payback on their initial investment was **less than 12 months.** This gave the mining company the confidence and investment capacity to further invest in their transformation.

**The companies with faster payback periods build fit-for-purpose tech, data, and talent capabilities.** In other words, they don't need all their data to be AI-ready — they need **the data to improve yield and throughput**, as in the case of Freeport-McMoRan. A thoughtful roadmap **sequences initiatives to capture value early**, **scopes work to ensure capabilities are available when needed**, and **identifies dependencies to minimize their potential impact.**

**This is the argument against enterprise-wide-first.** It is not that enterprise-wide is wrong. It is that enterprise-wide *first* means your first value arrives after the last thing is done, and you will never get there.

> **The stage-gating insight.** Unlike the significant upfront investments required in implementing a new ERP or CRM system, the investments in a Tech & AI transformation are **driven by impact milestones.** Instead of writing one big check, you will be writing many smaller checks as your transformation progresses. **This stage-gating mechanism reduces risk by tying investments to outcomes.**

```mermaid
flowchart LR
    subgraph GATED["✅ STAGE-GATED — many small checks, tied to outcomes"]
        G1["Stage 1<br/>fund"] --> G2["Stage 1<br/><b>measure vs.<br/>pre-agreed<br/>business metric</b>"] --> G3{"Hit<br/>the gate?"}
        G3 -->|Yes| G4["Release Stage 2<br/>funding"]
        G3 -->|No| G5["⛔ Kill or<br/>re-scope"]
    end
    subgraph BIGCHECK["❌ THE ERP MODEL — one big check, up front"]
        B1["Big check"] --> B2["18 months<br/>of building"] --> B3["Value arrives<br/><b>at the end</b>"] --> B4["No way to stop"]
    end

    style GATED fill:#f6fdf8,stroke:#1e8449,color:#145a32
    style BIGCHECK fill:#fafafa,stroke:#999,color:#555
    style G5 fill:#fdecec,stroke:#c0392b,color:#7b241c
    style G2 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style B3 fill:#fdecec,stroke:#c0392b,color:#7b241c
```

**This is the deepest structural difference between a Tech & AI transformation and an ERP program**, and it has a governance consequence most boards miss: *you can stop.* Under the ERP model, the decision to continue is sunk and nobody has the standing to make it. Under the stage-gated model, every quarter has a legitimate kill decision — and the cost of a wrong bet is one quarter, not three years.

---

### THEORY: Q4 — What is the return on investment?

We measured the cash-on-cash return as **annual incremental EBITDA divided by one-time cash investments**.

**On average, the cash-on-cash return was 3×.** This means that on average, for every $1 of investment, these companies got **$3 of additional EBITDA.**

**Read the denominator carefully.** "One-time cash investments" is a deliberately narrow definition, and it is where most published AI ROI claims cheat. The $1 includes: the technology, the data engineering, the domain experts' protected time, the evaluation harness, the rule rewrites, the incentive changes, the training, and the change management. If you omit the operating cost of running the new process — the human review that persists at rung 3, the data freshness SLA, the ongoing model maintenance — your ROI is a fiction.

| Often omitted from "one-time investment" | Why it's real |
|---|---|
| Domain expert time (20–30% protected) | Without it you cannot define "correct" |
| Evaluation harness build | Without it you cannot know if it worked |
| Data pipeline + freshness SLA | Stale context silently destroys accuracy |
| Rule rewrites, SOP changes, comp changes | This is the adoption cost, and it's the largest |
| Change management and training | The most commonly skipped line item |
| Ongoing supervision at the chosen rung | Recurring, but it is the cost of the current rung |

> **The honest version of the $3.** Chapter 14's full-ledger method is how you compute this rather than a flattering variant of it. The companies that hit 3:1 did **not** skip the ledger — they did it, and they still cleared the bar.

---

### THEORY: Q5 — How long will the transformation take?

**This is a trick question. There is no "end."**

All the successful companies we analyzed are still on their journey to improve their business with technology. Having said that, there is a moment when there is a **transition from a "transformation program" to "business as usual."** At that point, improving your business with technology becomes part of running the day-to-day business.

**The core of the transformation typically happens in two to four years.** At that point, talent, ways of working, data, tech, and culture have sufficiently matured.

**There will be transformation pushes (or waves) after that on an ongoing basis** as opportunities and priorities emerge. In the case of DBS, they went through a big digital transformation, followed by a data push, an AI push, and more recently a GenAI push — creating **waves of transformation that build on each other.**

```mermaid
flowchart LR
    W1["<b>Wave 1</b><br/>Digital<br/>transformation"]
    W2["<b>Wave 2</b><br/>Data push"]
    W3["<b>Wave 3</b><br/>AI push"]
    W4["<b>Wave 4</b><br/>GenAI push"]
    W5["<b>Wave N+1</b><br/>…"]

    W1 --> W2 --> W3 --> W4 --> W5
    W1 -.->|"each wave builds on<br/>the capability the last<br/>one left behind"| W2

    style W1 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style W2 fill:#b8cde0,stroke:#1f3a5f,color:#1f3a5f
    style W3 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style W4 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style W5 fill:#f5f5f5,stroke:#999,color:#555
```

**Tech & AI leaders are forever transformers.**

**What "waves" means mechanically.** Each wave reuses the last wave's capability. The data push made the data usable; the AI push made the data *actionable*; the GenAI push made the action *conversational and open-ended*. A company that starts a GenAI wave without the data wave is reinventing the data wave badly and expensively, and it will show up as a 1–2% result.

> **RULE OF THUMB — The economic portrait of successful Tech & AI transformers:**
> - **20%** EBITDA improvement on average
> - **Three business domains or fewer** delivered most of the impact
> - **One to two years** to become cash positive
> - **$3 of incremental EBITDA for every $1** of one-time investment
> - Transformations typically last **two to four years** before reaching a "business-as-usual" rhythm, accompanied by additional transformation "pushes"

---

### THEORY: Q6 — Do Tech & AI leaders outperform their industry peers?

**In general, they do.** But this is always difficult to prove empirically, because so many things can have an impact on company performance — being in the right high-growth segments of an industry, making a large acquisition, going through a reputational crisis.

We conducted broad-based research by industry, **correlating Tech & AI maturity to total shareholder returns (TSR) over a five-year period.** We saw **strong correlations across many industries** including banking, insurance, consumer, energy, and materials.¹

When we conducted an in-depth analysis in banking, looking into the operational KPIs and underlying Tech & AI practices, we found a **strong causal effect (not just a correlation)** between Tech & AI maturity and TSR.

> **EXHIBIT 2.2 — Companies leading in tech and AI outperform financially.** A bar chart showing tech leaders significantly beating laggards in 2018–2022 CAGR for insurance, banking, CPG, and energy.

**The results achieved by these successful transformers are remarkable. Our small sample is specifically focused on those that have been successful, providing us with a clear set of patterns for what good should look like.**

> **The correlation-to-causation move is the methodologically interesting part.** Correlating maturity with TSR is weak evidence — plenty of things correlate with TSR. So the authors went and looked inside a single industry at the *operational KPIs* and the *underlying practices* that distinguish leaders. That converts a "hmm" into a mechanism: you can now argue that specific practices cause specific operational outcomes, which cause the returns. **Your board will ask this.** Bring the causal chain, not the correlation.

**A solid, horizontal dark blue bar.**

> **For every successful company, there are 10 or 20 others that do not succeed.** It's not easy to transform an established company. That's why we wrote this book.
>
> **There is no magic.** The kind of financial outcomes described in this chapter don't happen without **strategic focus, smart and often significant investments, organizational capability building, and top team commitment.**

### PLAYBOOK: Using these numbers without overclaiming

The temptation on reading this chapter is to put "20% EBITDA" on a slide. Don't. These are **population statistics of a success-selected sample**, and a board that catches you citing them as a forecast will never trust your next number.

| Use | Don't use |
|---|---|
| As a **benchmark shape**: "successful transformers concentrate effort in ≤3 domains and get to cash-positive in 1–2 years" — that's a design constraint on your roadmap | As a **forecast**: "our plan will deliver 20% EBITDA" |
| As a **gate calibration**: "if our stage gate hasn't moved the business metric by month 18, we're on the enterprise-wide-failure path" | As a **guarantee**: presenting the average as the floor |
| As a **vocabulary for alignment**: "cash-on-cash return" forces the board to ask about the denominator | As a **marketing number**: "AI will give us 3× ROI" |

**The four questions to bring to your next investment committee meeting:**

1. **Which domain is this, and is it one of our ≤3?** If we can't name the end-to-end process, we don't have a domain.
2. **When does this go cash-positive, and what is the stage gate before then?** No gate, no release.
3. **What is the one-time cash investment, fully loaded** — including domain expert time, ledger, and change management?
4. **What would have to be true for us to kill this?** If nobody can answer, the stage gate is decorative.

**Notes**

1. Bryce Hall, Eric Lamarre, Rob Levin, Johannes-Tobias Lorenz, and Pamela Simon, "Rewired and running ahead: Digital and AI leaders are leaving the rest behind," McKinsey, January 12, 2024.
2. Lamarre et al., "The value of digital transformation," *Harvard Business Review*, July 31, 2023.

---

---

## Chapter 3: What "Rewired" Actually Means

### THEORY

The first edition of *Rewired* made a single argument: **the arrival of general-purpose AI in 2023 did not primarily change what work gets done, it changed the shape of the organization that gets the work done.** Most companies responded by bolting AI onto the org chart they already had — a chatbot here, a copilot there, a pilot fund in the middle. *Rewired* was the argument that this fails, and that you have to rewire the organization's operating model itself.

The second edition keeps that spine but adds what the intervening years taught: the interesting work is no longer *whether* to adopt AI but **how to survive the second-order effects** of adoption. When a tool is good enough to do 40% of a knowledge task, the org chart that was designed to coordinate humans doing 100% of that task is suddenly the constraint. You can hire the best AI engineers in the world and ship nothing, because the organization around them is built for a world where the bottleneck is human labor and scarce manager attention.

So "rewired" means three specific things:

1. **The unit of work changed.** From tasks assigned to humans, to *outcomes* that a human-plus-agent team delivers. The output of the org is not "a support ticket escalated." It is "a support issue resolved, or correctly handed off with full context."
2. **The cost of coordination collapsed.** AI made coordination between people cheap. Coordination used to be the reason you needed hierarchy, specializations, and hand-off rituals. Now a five-person team with strong agents can cover the surface area of a fifty-person team — but only if you remove the hand-offs.
3. **Judgment moved up, not down.** The scarce resource is no longer production capacity. It is **knowing what to produce**. So authority must flow toward judgment: the people closest to the customer decide, and the machine handles the throughput.

### WHY IT BREAKS

The three ways organizations get this wrong:

**Wrong #1: Automating the old org chart.** You map each job to its AI tasks and then still need the same managers, same reporting lines, same approvals — you just made each department faster at producing work that nobody needs. The org chart was a *solution to a coordination problem*. If you remove the coordination problem, you are keeping a solution to a problem you no longer have.

**Wrong #2: Building a Central AI Lab.** The lab builds tools; the business has no mandate, no incentive, and no workflow change, so adoption plateaus at "a few enthusiastic individuals." The lab's output is a platform nobody is compelled to use. You cannot will adoption into existence. You must change the work itself so that the new tool is *the path of least resistance*.

**Wrong #3: Treating it as a cost-reduction program.** If the CFO's ask is "headcount reduction," you will get a battle with every employee and a procurement process that optimizes for the cheapest vendor rather than the best workflow. If the ask is "expand what we can do at the same headcount," you get volunteers. **Same technology, opposite politics.**

### PLAYBOOK

Rewiring is a sequence, and the order matters more than the individual moves.

| # | Step | Artifact produced | Typical horizon |
|---|---|---|---|
| 0 | Pick a **narrow, high-frequency, expensive** problem | Problem statement with a baseline number | 1 week |
| 1 | Map the **workflow**, not the org chart | Current-state workflow map with handoffs | 1–2 weeks |
| 2 | Instrument the **baseline** | Cost/latency/quality baseline per workflow | 1 week |
| 3 | Design the **target loop** (human+agent) | Target-state map with explicit decision points | 1 week |
| 4 | Ship **one** vertical slice end-to-end | Working slice + eval set | 4–8 weeks |
| 5 | Prove the number | Before/after dashboard | 2 weeks |
| 6 | Rewrite **the rules** (roles, SLAs, incentives, QA) | Updated SOPs, updated KPIs | 2–4 weeks |
| 7 | **Scale the pattern**, not the pilot | Repeatable playbook + internal enablement | 1–2 quarters |

Step 0 is where most companies fail, and it fails quietly — they skip to step 4 and ship something impressive that nobody needed.

**How to choose the right problem (step 0).** Score candidate workflows on three axes:

- **Frequency** — how many times per week does this happen? If it's less than ~20×/week, an agentic system will not amortize its maintenance.
- **Expensiveness** — what does one instance cost today in money *and* in attention from senior people?
- **Tractability** — is there ground truth you can check? If you cannot tell whether an output is correct, you cannot evaluate an agent, and without evaluation you cannot improve one.

Pick the workflow that is **high-frequency, moderately expensive, and highly tractable.** Deliberately avoid the maximally expensive one. The $10M-per-year contract review is tempting but the output is legally nuanced and the ground truth is ambiguous — you will spend a year and learn nothing. The 4,000/week inbound support ticket is boring, unglamorous, *and* it has labeled examples and a clear metric (time-to-resolution, escalation rate). Ship that one. Learn on it.

### EXAMPLE

**The scenario.** A mid-market financial services firm (≈900 employees) had run a 2024 "GenAI innovation lab." Eighteen months in, it had built a chat assistant with 200 internal users and a document-summarization tool used by 3 teams. Both were demo-able and neither had moved a business metric. Meanwhile, the Head of Customer Operations was spending her Fridays in a spreadsheet reconciling escalations.

**Why the lab failed.** The lab's charter was "explore the possibilities." The business's charter was "handle escalations faster." Nobody had connected those two sentences, so nobody had redesigned the escalation workflow. Adoption was optional; optional things get used at the bottom of the org's priority stack.

**What rewiring looked like.** Instead of a new tool, they changed the *work*:

- Mapped the escalation workflow end-to-end and found **11 handoffs** and **4 re-entries** (a case that bounced between teams was being re-entered as a fresh item each time, so historical context was lost and time was re-spent).
- Injected an agent at three specific points: intake classification, evidence gathering (pulling the last 6 months of the customer's transactions into a structured brief), and draft response composition.
- **Changed the SLA** from "respond in 5 business days" to "first substantive response in 4 hours, human review only for anything above a $50k exposure."
- Rewrote the QA team's role from *checking responses* to *checking the exception queue*. This is the step most companies skip, and skipping it is why adoption dies.

**The result (measured, 3 quarters post-launch):**
- Median time-to-resolution: **9.4 days → 1.6 days**
- Escalations requiring a senior human: **31% → 9%**
- QA headcount: **unchanged**, but their work moved from 100% of responses to 100% of exceptions (~5% of volume)
- Agents caught the escalation loop defect within 6 weeks — something the manual process had lived with for years

**The lesson.** The win was not the model. The win was the SLA change and the QA role change. The AI was the enabling mechanism; the *rules rewrite* was the transformation.

---

## Chapter 4: What We Mean by "Tech & AI Transformation"

This chapter exists because "AI transformation" has been diluted into a phrase that means nothing. This chapter defines it precisely, breaks the definition into its five load-bearing words, shows what each one excludes, and then walks through a real transformation end-to-end so you can see what the definition looks like when it is actually operating.

### THEORY: The Definition

> **Tech & AI transformation is a continuous process for developing organizational capabilities that improve customer experience, lower unit costs, and sustain competitive advantage.**

Five phrases in that sentence are doing all the work. Each one rules something out. A definition is only useful if it excludes, so each phrase below gets: what it means, what it rules out, and how it fails in practice.

| # | Phrase | What it means | What it rules out |
|---|---|---|---|
| 1 | **a process** | An owned, ongoing, CEO-sponsored mechanism with a cadence | A project with an end date, a lab, a strategy deck |
| 2 | **developing capabilities** | The unit of investment is a *capability* the org can repeatedly apply | A specific tool, a model, a platform, a pilot |
| 3 | **improve customer experience** | A demand-side outcome the customer feels | Internal efficiency with no customer-visible effect |
| 4 | **lower unit costs** | A supply-side outcome, measured per unit of output | Total spend reduction via headcount cuts and service degradation |
| 5 | **sustain competitive advantage** | The finality: the capability must outlast the current technology | A one-time efficiency gain that a competitor can copy next year |

### THEORY: The Infographic, Expanded

Most versions of this definition appear as an infographic with five highlighted words. Here is what each highlight means when you actually have to defend it.

**"Process" — and it is led by the CEO.**

Not "sponsored." *Led.* This is the single most consequential word in the definition, and it is the one organizations most often quietly violate.

Why the CEO specifically? Because transformation is fundamentally about **changing who has authority and who bears the cost**. The decisions that make AI transformation work — rewriting an SLA, deleting an approval step, moving an escalation threshold, changing a compensation plan, retiring a role — all sit above the level where a program manager or a CTO can push them. A CIO can own the *technology*. Only the CEO can own the *redistribution of decision rights* that the technology requires.

What this looks like concretely: the CEO chairs the portfolio review, the outcome owners report business metrics (not adoption) into it, and **the CEO personally owns the decision rights** that get in the way. If the CEO is not visibly making those calls, the transformation is a technology project wearing a transformation's vocabulary.

What it rules out: a "Chief AI Officer" silo. A CAIO can be a powerful operator, but if the CEO is not chairing the room where rule changes get approved, the CAIO will spend their career fighting an org that hasn't agreed to change.

**"Capabilities" — because capabilities are the source of advantage.**

This is the strategic core of the definition. A **capability** is the organization's *ability to repeatedly do something*, and it is different from the asset that produces it:

| | Capability | Asset |
|---|---|---|
| Example | The ability to resolve customer cases end-to-end without a human in the loop | A particular agent, model, or vendor contract |
| Transfers to the next tech? | Yes — a rewire survives the next model release | No — obsolete when the model changes |
| Compounds? | Yes — each rewire makes the next one faster | No — you rebuild from zero |
| Can be copied by a competitor? | Only slowly, and by learning your *method*, not buying your tool | Immediately |

The test: **if your advantage evaporates when the vendor changes pricing or the next model release, you did not build a capability — you rented one.** Renting is fine and often sensible. But rented advantages are not competitive advantage, because your competitor can rent the same thing on the same day.

This is why "developing" appears before "capabilities." A capability is *developed*, like a muscle, through repetition. It is not purchased, not selected, not launched. The unit of investment in a real transformation is therefore **the rewired workflow** — including its rule changes — and not the tool.

**"Continuously improve" — because it is never done.**

Three implications, and the third is the one people resist.

1. **There is no completion date.** If you can point to the day the transformation finished, you didn't do a transformation; you ran a project. Every company that declared victory has been overtaken by the next platform shift.

2. **The measure is the rate, not the state.** "We have AI in production" is a state — and a stale one. The metric that matters is **how many workflows did we rewire last quarter**, and whether that number is rising. A company that rewired 40 workflows last year and 2 this quarter has lost its transformation, even though nothing changed.

3. **The last 10% is the hard 90%, forever.** As workflows get rewired, the remaining ones are the hardest: the ambiguous ones, the regulated ones, the ones where the human genuinely needs to be in the loop. The work gets harder, not easier, as you go. Organizations that planned for a "phase 2" that would be easier quit at exactly the point where the remaining value is concentrated. Plan for the value curve to flatten, not to keep compounding.

**"Customer experience and unit costs" — because both matter, and they trade off.**

This is where most transformations go wrong, and it goes wrong in one of two directions.

The failure on the **experience** side: you improve unit cost by making the interaction worse. Automated away the part customers actually valued; kept the part that was cheap to produce. Unit cost falls, customer experience falls, and revenue follows experience down — so the cost saving is fictional at the P&L level.

The failure on the **cost** side: you improve customer experience by spending more. "Add an AI agent that gives instant, always-on, personalized support" sounds like an experience win, and if each interaction now costs $0.09 in inference plus review, but the previous channel cost $0.42 — you've improved both. But if the agent costs $0.55 per contact and the human cost $0.42, you have improved experience by *worse* unit economics. **Both must move, or one of them is eating the other.**

The operational rule that follows: **never trade one for the other without an explicit board-level decision.** If you are improving experience at the cost of unit economics, that is a strategic choice — make it deliberately, with the CFO in the room, and label it as a growth investment. If you are improving unit cost at the cost of experience, that is almost always a mistake, because the experience loss shows up in revenue with a lag and will be misattributed.

The pairing in the definition is deliberate: **experience and cost sit in the same clause because they are two constraints on the same optimization.** You are not optimizing either one alone. You are searching for the workflow that improves both — and when you can't find one, you are making a trade-off, and it deserves to be named as one.

**"Competitive advantage" — because it is the finality.**

The word's job is to answer: *why do this at all, and how do we know when to stop?*

- **Why:** because advantage erodes. If the transformation only produces parity with what competitors can buy, it was an efficiency exercise, not a strategy. The test for whether you built advantage: *would a well-funded competitor, using the same models and the same vendors, be able to replicate your result in a year?* If yes, you built a capability but not yet an advantage — and the difference is usually **data, feedback loops, and the speed at which you rewire**.
- **When to stop:** never — but the *scope* changes. Advantage is not "having AI." It is **rewiring faster than your competitors can copy**. This converts the transformation from a program into a competitive capability: the org's rate of redesigning work is the metric that determines whether the advantage is real.

**The full definition, annotated:**

```mermaid
flowchart TB
    A["<b>A PROCESS</b><br/>led by the CEO"]
    B["for <b>DEVELOPING CAPABILITIES</b><br/>the source of advantage"]
    C["to <b>CONTINUOUSLY IMPROVE</b><br/>never done"]
    D["<b>CUSTOMER EXPERIENCE</b> and <b>UNIT COSTS</b><br/>both matter — they trade off"]
    E["to sustain <b>COMPETITIVE ADVANTAGE</b><br/>the finality"]

    A --> B --> C --> D --> E

    style A fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style B fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style C fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style D fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style E fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

**Each highlighted phrase, and what it rules out:**

```mermaid
flowchart LR
    P["<b>PROCESS</b>"] -->|rules out| P1["A project with an end date"]
    C["<b>CAPABILITIES</b>"] -->|rules out| C1["A tool, model, or pilot"]
    I["<b>CONTINUOUSLY IMPROVE</b>"] -->|rules out| I1["A phase-2 completion date"]
    X["<b>EXPERIENCE + UNIT COST</b>"] -->|rules out| X1["Optimizing one at the other's expense"]
    V["<b>COMPETITIVE ADVANTAGE</b>"] -->|rules out| V1["Parity a competitor can copy next year"]

    style P fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style C fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style I fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style X fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style V fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style P1 fill:#f5f5f5,stroke:#999,color:#555
    style C1 fill:#f5f5f5,stroke:#999,color:#555
    style I1 fill:#f5f5f5,stroke:#999,color:#555
    style X1 fill:#f5f5f5,stroke:#999,color:#555
    style V1 fill:#f5f5f5,stroke:#999,color:#555
```

### WHY IT BREAKS: Five Ways Organizations Contradict Their Own Definition

| The definition says | Organizations do this | The tell | The fix |
|---|---|---|---|
| **Process**, CEO-led | A CTO owns a lab; the CEO mentions AI at the all-hands | No CEO-chaired review where outcome owners report metrics | Move the portfolio review to the CEO's agenda; make outcome owners report business metrics |
| **Capabilities** | They buy tools and count them | "We have 14 AI tools in production" | Change the unit of investment to rewired workflows |
| **Continuously improve** | They declare victory and move on | A "completion" announcement | Track rewires-per-quarter; if it's falling, the transformation stalled |
| **Experience and unit cost** | They cut cost by degrading service | Cost down, CSAT down, churn up a quarter later | Pair both metrics; never trade one silently |
| **Competitive advantage** | They optimize for internal efficiency only | Savings are real, but so is every competitor's | Ask the replication test; if a competitor could copy it in a year, you have parity, not advantage |

### EXAMPLE: One Transformation, End to End

This is the definition operating. A mid-market **online pharmacy** (600 employees, ~1.1M orders/year) — real-shaped scenario, reconstructed specifics, real mechanisms.

**Starting position (January):** A subscription medication service. Customer support handles 28,000 contacts/month across phone, email, and chat. Industry benchmark: each contact costs **$6.40**; median resolution **2.8 days**; CSAT **74%**. The company had no AI in production. A prior attempt — a "smart FAQ" on the website — had deflected 4% of contacts and customers were *more* frustrated afterward (CSAT on deflected contacts: 51%). **That failure is the most instructive part of this example: they automated the wrong thing.**

**Why the FAQ failed, precisely.** They automated *answering questions*. But medication questions were not the problem — 71% of contacts were not questions at all. They were **status requests** ("where is my order?"), **refund and return requests**, **address changes**, and **clinical escalation requests** (a pharmacist must answer those, legally). The FAQ deflected the 4% of contacts that were *easy to deflect and cheap to serve*, and made them worse. Classic: it improved neither metric it targeted, because it never touched the volume or the value.

**The rewiring (this is what the definition asks for):**

| Dimension | Before | After | What changed |
|---|---|---|---|
| **Capability built** | (none) | Order-status resolution workflow; returns/refunds workflow; pharmacist escalation | Workflows, not tools |
| **Experience metric** | CSAT 74%, resolution 2.8 days | CSAT **81%**, median resolution **11 minutes** | Status and returns resolved instantly, 24/7 |
| **Unit cost** | $6.40/contact | **$1.28/contact** (−80%) | Volume moved to self-serve; humans kept for clinical work |
| **Process** | Ad-hoc | CEO-chaired portfolio review, monthly; 6 outcome owners reporting business metrics | Rules rewritten, not just code shipped |
| **Continuously improve** | n/a | 5 workflows rewired in year 1, 9 in year 2, 3.1 rewires/month by month 18 | The rate is the metric |

**The steps, and why each mattered:**

1. **CEO-led process.** The CEO ran the first portfolio review personally. The first decision was not "which vendor" — it was **"the CEO overruled the CFO's proposed 15% support headcount reduction"** and instead said: *cost comes from volume, not headcount; we will not cut people before we have rewired the work.* That single decision is why the transformation worked: the teams had an incentive to cooperate rather than protect their own headcount.

2. **Capabilities, not tools.** They built two capabilities (status resolution, returns/refunds) and left clinical escalation to humans permanently. The capability was reusable: when they added the same agent to a **prescriptions team** workflow in month 7, it took **3 weeks**, versus 14 weeks for the first workflow — the learning curve, from the template.

3. **Experience and cost, together.** They refused to ship the returns agent because it made CSAT worse in pilot, even though it cut cost. They changed the workflow (agent now proposes, human confirms on refunds over $200 — a threshold rewrite, not a title rewrite) and shipped only then. Result: cost fell *and* CSAT rose.

4. **The hard 10%.** Status and returns were the easy 80% of volume. The last 20% — **clinical escalations** — was deliberately *not* automated, and they stopped trying. Instead they rewired it: the agent now handles intake, triage, and evidence gathering (pulling medication history, interaction checks, prescriber details), so the pharmacist spends their time on judgment rather than on context assembly. Pharmacist time per clinical escalation fell 55% — and this was the **hardest, most valuable** part of the work, exactly as the theory predicts.

5. **Competitive advantage.** The replication test: could a competitor buy the same vendor and match this in a year? **Partly — and that's the interesting part.** Their *order-status capability* was copyable in about four months. Their advantage was not the tool; it was (a) the **clean order-event data pipeline** they built to make the agent reliable, (b) the **rewrite of their support policy rules**, and (c) the fact that they rewired 9 workflows in year 2 while a competitor who copied the first workflow was still arguing about whether to ship it. **The advantage was the rate, not the asset.** That is exactly what the "competitive advantage / finality" clause is pointing at.

**What it cost, in full ledger** (the honest version, from Chapter 14's frame):

| Line | Annual cost |
|---|---|
| Platform + model inference | $186K |
| Eval + expert time (0.5 FTE pharmacist + 0.3 FTE analyst) | $124K |
| Agent supervision + exception review (0.6 FTE) | $78K |
| Integration + policy rewrite (one-time, amortized) | $41K |
| Ongoing maintenance (0.4 FTE) | $54K |
| **Total annual cost of the capability** | **$483K** |

| Line | Annual benefit |
|---|---|
| Contacts avoided (51,000/month fewer human contacts × $6.40) | $3.92M |
| Faster resolution → churn reduction (CSAT 74%→81%, 1.4% churn improvement) | $610K |
| **Total annual benefit** | **$4.53M** |

Net: **$4.05M/yr on $483K** — about **8.4×**, with CSAT *up* 7 points and resolution time down from 2.8 days to 11 minutes.

**Why this is a transformation and not a project.** Four months after launch, a new contact type appeared (a pharmacy-chain partnership, adding a new order type and a new exception rule). The old company would have opened a ticket. The rewired company added the rule to the rubric, ran it against the golden set, noticed the error-cluster, and shipped the fix in **nine days** — and nobody had to authorize it, because the loop was the capability. That is what "continuously improve" buys in practice, and it is the difference between having AI and being rewired.

### PLAYBOOK: Diagnosing Whether You Have a Transformation

Run this against your current state. Score 0 = not true, 1 = partially, 2 = fully.

| # | Statement | Score |
|---|---|---|
| 1 | The CEO personally chairs a portfolio review where outcome owners report **business** metrics | |
| 2 | The unit of investment is a **rewired workflow** (including rule changes), not a tool | |
| 3 | We can name the capabilities we are building and, for each, what would count as *repeatable* use | |
| 4 | We report rewires-per-quarter, and it is **rising** | |
| 5 | Every rewired workflow has a paired **experience metric and unit-cost metric** that both moved | |
| 6 | We have never cut headcount in a workflow before rewiring it | |
| 7 | The CEO has personally made at least one decision that **redistributed decision rights** to unblock a rewire | |
| 8 | A competitor using the same vendors could not replicate our results within a year | |
| 9 | There is no "phase 2 completion" date anywhere in our plan | |
| 10 | We could name our top-3 workflows and describe what each will *become* | |

**Interpretation (14-statement scale, max 28):**
- **0–8:** You have an AI program, not a transformation.
- **9–15:** You have a transformation with an unfinished middle. The likely failure is #4 or #5.
- **16–20:** You are rewired. Protect the rate; kill the ceremony.

**Interpretation (capability scale, max 20):** Score each of the ten capability statements 0–2.
- **0–6:** Era 1 — you have point solutions and are building capability.
- **7–13:** Era 2 — you are reinventing domains but the operating model hasn't caught up.
- **14–20:** Era 3 — AI is embedded in the operating fabric. Your next job is protecting the rate.

**Read the two scales together.** A high operating-reality score with a low capability score means you are **doing a transformation without the capabilities to sustain it** — which is exactly how you land in Era 3 thinking with Era 1 machinery and conclude the technology doesn't work. That combination is the most dangerous state in the book, and it is more common than anyone admits.

**The two highest-leverage first moves**, if you're under 8:
1. **Move the portfolio review to the CEO.** Nothing else unlocks this. One hour a month, business metrics only.
2. **Pick one workflow and rewrite its rules fully** — SLA, escalation threshold, QA model, expert job description — before adding any new tool to it. If you can complete one full rewire, you have the template; if you can't, you have a pilot.

---

## Chapter 5: The Two Theories You Need Before You Touch Technology

This book is built on two frameworks. If you internalize nothing else, internalize these — they will let you diagnose any AI org problem on sight.

### THEORY 1: The Coordination Theory

**Besser's *Rewired* draws on Alfred Chandler's *The Visible Hand* (1977).** Chandler's thesis: firms grow by replacing market coordination (price, spot contracts) with managerial coordination (hierarchy, planning, budgets) — and that the *managerial* enterprise only works when the information flows and decision rights are arranged so that authority sits with the people who actually hold the relevant knowledge. Chandler's "the hand that moulds the clay is the hand that rules."

Strip this to a usable formula:

> **Coordination cost = (Number of parties) × (Cost of one handoff) × (Rate of divergence between parties' information)**

Three levers, and this is the key insight for the AI era:

1. **Reduce the number of parties.** Fewer people and fewer systems involved in a workflow means fewer handoffs. AI collapses this dramatically.
2. **Reduce the cost of one handoff.** This is what AI does best: context transfer. A handoff used to mean "summarize what happened, paste it into a ticket, hope the next person reads it." Now a sub-agent can carry the full structured state.
3. **Reduce the divergence of information.** If two parties hold different beliefs about the state of the world, coordination is expensive regardless of tooling. AI helps here too, because a single source of truth can be *derived* rather than *reported*.

**The AI-era corollary, and this is the load-bearing insight of the whole book:**

> When AI drives the cost of a handoff toward zero, **the org chart stops being justified by coordination cost**. Which means you are free — and required — to reorganize around *judgment* instead.

That is the whole rewire thesis in one line. The hierarchy existed to solve a routing problem. AI solves the routing problem. Therefore the hierarchy must be re-derived from first principles around what only humans can judge: *what is worth doing, what is correct, what is acceptable risk, what the customer actually wanted.*

### THEORY 2: The Level-By-Level Rewrite

You cannot transform an org top-down in one move, and you cannot run a pilot and call it a transformation. The transformation happens *per level*, and there is a dependency order — you have to rewire the **bottom** level first, because it is what produces the evidence the middle and top levels need.

| Level | What it is | Rewire at this level | Timebox |
|---|---|---|---|
| **L4 — Task** | An individual doing one thing | Agent replaces the task | Weeks |
| **L3 — Workflow** | A sequence of tasks with handoffs | Agent replaces the workflow | 1–2 quarters |
| **L2 — Team/Process** | A group owning an outcome | Team redefines the outcome & operating cadence | 2–3 quarters |
| **L1 — Org/Structure** | Reporting lines, functions, governance | Structure and decision rights change | 1–2 years |
| **L0 — Strategy/Vision** | What the firm believes it is | The firm's identity and narrative | Continuous |

**The dependency rule:** L4 enables L3. L3 enables L2. L2 enables L1. L1 informs L0.

```mermaid
flowchart BT
    L4["<b>L4 — TASK</b><br/>An individual doing one thing<br/><i>Agent replaces the task</i><br/>Weeks"]
    L3["<b>L3 — WORKFLOW</b><br/>Tasks with handoffs<br/><i>Agent replaces the workflow</i><br/>1–2 quarters"]
    L2["<b>L2 — TEAM / PROCESS</b><br/>A group owning an outcome<br/><i>Team redefines outcome &amp; cadence</i><br/>2–3 quarters"]
    L1["<b>L1 — ORG / STRUCTURE</b><br/>Reporting lines, governance<br/><i>Structure &amp; decision rights change</i><br/>1–2 years"]
    L0["<b>L0 — STRATEGY / VISION</b><br/>What the firm believes it is<br/><i>The firm's identity &amp; narrative</i><br/>Continuous"]

    L4 -->|"enables"| L3
    L3 -->|"enables"| L2
    L2 -->|"enables"| L1
    L1 -->|"informs"| L0

    style L4 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style L3 fill:#b8cde0,stroke:#1f3a5f,color:#1f3a5f
    style L2 fill:#8fb0cc,stroke:#1f3a5f,color:#fff
    style L1 fill:#4a7599,stroke:#1f3a5f,color:#fff
    style L0 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

**Start at the bottom. Evidence flows up; restructuring flows down.**

```mermaid
flowchart LR
    subgraph CORRECT["✅ CORRECT ORDER — build up"]
        A1["L4 pilot<br/><b>produces evidence</b>"] --> A2["L3 workflow<br/>rewire"] --> A3["L2 team<br/>redefine"] --> A4["L1 org<br/>restructure"]
    end
    subgraph WRONG["❌ INVERTED — the common failure"]
        B1["L1 restructure<br/><b>new 'AI org'</b>"] --> B2["L2 relabel"] --> B3["L3 manual work<br/>in new boxes"] --> B4["L4 still manual"]
    end

    style CORRECT fill:#eaf7ef,stroke:#1e8449
    style WRONG fill:#fdecec,stroke:#c0392b
    style A1 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style B1 fill:#f5c6cb,stroke:#c0392b,color:#7b241c
```

The failure mode is inverted: companies do L1 (restructure, new "AI org") while L4 is still manual. You get a beautiful org chart with manual work in it. **Evidence flows upward, restructuring flows downward.** This is why your L4 pilot is not "a pilot" — it is the *first load-bearing wall* of the new building, and the rest of the building cannot be certified until it holds.

### PLAYBOOK: Diagnosing Your Current Level

Before choosing your first move, identify which level your organization is *actually* stuck at, because the intervention differs radically.

**Diagnostic questions** (answer honestly for your target workflow):

| If this is true… | You are stuck at | Your first move |
|---|---|---|
| "People don't use the tool even though it works" | L2 (no team owns the outcome) | Redesign the team cadence & KPIs |
| "The agent works but the handoffs kill it" | L3 (workflow not redesigned) | Map and remove handoffs |
| "The model is only 60% accurate" | L4 (task-level capability) | Improve retrieval, evals, tooling |
| "Nobody can decide who owns AI" | L1 (decision rights) | Assign decision rights explicitly |
| "Leadership says AI but the plan says cost cuts" | L0 (strategic incoherence) | Fix the narrative and the budget |

### EXAMPLE

**The scenario.** A 3,000-employee logistics company had a working L4 agent (an LLM that drafted customs documentation, 87% field-level accuracy) and a stalled transformation. The board asked why the ROI was zero.

**The diagnosis.** They were stuck at **L2**. The agent worked. But customs clearance still had 5 checkpoints, each owned by a different team, each with its own queue and its own SLA, and each queue was sized for manual review. The agent's output entered a manual system that was designed around human throughput. **They had automated a step inside an un-rewired workflow.** A 3× faster document step inside a process with 5 sequential human queues produces roughly a 1.1× end-to-end speedup. Amdahl's Law applied to org design.

**What they did.** Mapped the clearance workflow and found that 3 of the 5 checkpoints existed to catch errors that a well-built validation layer catches better and cheaper. They rebuilt the checkpoints as a *validation stage* (automated checks + a single sampled-audit queue) rather than 5 sequential human reviews. This was an L2/L3 move, and it only became possible *after* the L4 agent existed and produced evidence.

**The result:** end-to-end clearance time dropped **4.2 days → 11 hours**, and the automation of the task (which had been 3× on its own) translated into a **9× end-to-end** improvement once the workflow was rewired. Two thirds of the value came from the organizational change, not the technical change.

**The lesson.** This is the single most important practical point in the book: **the value of AI is realized at the workflow level, not the task level.** Optimizing tasks inside an un-rewired process yields a fraction of the available value. Optimizing the workflow yields multiples.

---

## Chapter 6: The Operating Model — Six Roles, Not One AI Team

### THEORY

When AI enters an org, the temptation is a single central team. The 2nd edition's position is stronger and more specific: **you need six distinct roles, and collapsing them into one is the most common structural mistake.** They fail for opposite reasons — the platform engineer fails because there's no business problem, and the product manager fails because there's no platform.

| Role | Owns | Succeeds when | Typical failure |
|---|---|---|---|
| **1. Platform / Infra Engineer** | The substrate: models, eval harness, vector store, auth, cost controls, CI for prompts | Teams build on it in days, not weeks | Builds a platform nobody uses; optimizes for elegance |
| **2. Product Manager (AI)** | The workflow: what the outcome is, who owns it, what "better" means | The KPI moves and stays moved | Ships features nobody needed |
| **3. AI Engineer** | The agent: retrieval, tools, orchestration, prompt architecture | The agent is reliable at its job | Over-engineers agents for tasks that needed a script |
| **4. Data Engineer** | The context: pipelines, freshness, schemas, semantic layer | The agent reads current, well-structured data | Data is stale; nobody owns freshness |
| **5. Domain Expert / Ops Lead** | The judgment: what good looks like, edge cases, escalation criteria | They can express "good" as a rubric | Becomes a bottleneck reviewing every output |
| **6. Change / Adoption Lead** | The people: training, incentive alignment, SOP rewrite, feedback loop | New behavior is the path of least resistance | Ignored; adoption dies at 15% |

The two roles that get under-resourced are **#4 and #6**, and both are load-bearing:

- Without a **Data Engineer**, the agent is confidently wrong about anything that changed after training. RAG masks this but doesn't fix it — retrieval over stale data returns stale answers more confidently.
- Without a **Change Lead**, the agent is technically excellent and operationally ignored. No amount of accuracy fixes a workflow where adopting the tool is *additional* work.

### THEORY: The Two-Loop Operating Cadence

A rewired org runs two loops running at different speeds, and confusing them is another common failure:

**Fast loop — the workflow loop (daily/weekly).** Ingest → retrieve → reason → act → validate → learn. This is where the agent lives. Cadence: continuous, with human review sampled at a rate set by risk. Owner: the team that owns the outcome.

**Slow loop — the learning loop (monthly/quarterly).** Analyze failures → find the *pattern* in failures → decide what to fix at the **process, model, context, or rules** level → change it → verify the metric moved. Cadence: monthly. Owner: the AI PM plus the domain expert.

```mermaid
flowchart TB
    subgraph FAST["⚡ FAST LOOP — the workflow loop · daily/weekly · owner: the outcome team"]
        direction LR
        F1["Ingest"] --> F2["Retrieve"] --> F3["Reason"] --> F4["Act"] --> F5["Validate"] --> F6["Learn"]
    end

    subgraph SLOW["🔭 SLOW LOOP — the learning loop · monthly/quarterly · owner: AI PM + domain expert"]
        direction LR
        S1["Analyze<br/>failures"] --> S2["Find the<br/><b>pattern</b>"] --> S3["Decide the<br/><b>level</b>:<br/>process · model<br/>context · rules"] --> S4["Change it"] --> S5["Verify the<br/><b>metric moved</b>"]
    end

    F6 -.->|"failure<br/>samples<br/>flow up"| S1
    S4 -.->|"new context,<br/>new rules,<br/>new process flow<br/>back down"| F1
    S5 -->|"pattern found →<br/>it was a workflow<br/>problem, not a<br/>prompt problem"| F1

    style FAST fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style SLOW fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style S2 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style S5 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

**The critical insight:** most teams only run the fast loop. They fix individual failures ("the agent got this case wrong, let me add a rule") and never aggregate. After 200 individual fixes you have a brittle system with no knowledge of its own failure distribution. The slow loop is what converts a pile of individual errors into a *system property* — "our failures cluster on multi-entity cases" → that's a workflow segmentation problem, not a prompt problem.

### PLAYBOOK: Standing Up the Six Roles

| Step | Action | Artifact | Time |
|---|---|---|---|
| 1 | Name one **outcome owner** per rewired workflow — a person, not a committee | Outcome charter | Week 1 |
| 2 | Stand up a **thin platform** (not a platform team): model access, eval runner, prompt/agent registry, cost dashboard | Platform in a repo | Weeks 2–6 |
| 3 | Assign a **domain expert** with *protected time* (20–30%, not "when there's time") | Named expert + calendar | Week 2 |
| 4 | Attach a **data engineer** to fix the specific context gaps the workflow hits | Freshness SLA per table | Weeks 2–8 |
| 5 | Run the **slow loop** on a schedule: monthly failure review, quarterly process change | Failure taxonomy | Month 1 onward |
| 6 | Put a **change lead** on the outcome's team, not on the central team | Adoption plan per team | Week 4 |
| 7 | Rewrite **incentives**: tie a share of team comp to the workflow KPI | Updated comp | Before scale |

**Step 3 is the one that gets botched.** "The domain expert will help when needed" means the expert helps never. Budget 20–30% of their time. If you can't protect that time, don't start the workflow — you will build an agent nobody can evaluate, and you'll discover the failure three months in.

### EXAMPLE

**The scenario.** A healthtech company (payment reconciliation) hired a Head of AI, gave them a team of 4 engineers, and pointed them at "make the reconciliation faster." Eight months later, a working demo of an agent that reconciled 80% of claims — and a business that had not changed a single process.

**What was missing.** Four of the six roles. Specifically:

- **No domain expert with protected time.** The Head of AI had been reverse-engineering what "correct reconciliation" meant from ticket comments, and was slowly becoming a worse version of the person they should have been talking to.
- **No data engineer.** Claims data was 6 days stale on average with no freshness SLA, so every "agent works great in the demo" result was measured against last week's numbers.
- **No change lead.** The ops team had to *add* a new review step to their day, with no change to their throughput quota and no upside for them. Rational behavior: they didn't adopt it.
- **No outcome owner.** The Head of AI reported to the CTO. The ops team reported to the COO. Nobody in either line owned the *outcome* of faster reconciliation.

**The fix (one quarter):**
- The COO and CTO jointly named a **single accountable outcome owner** — a Director of Revenue Integrity — with authority over both the ops team's process and the AI roadmap for this workflow. This was an **L1 change**: it redrew a decision right.
- The Director blocked 20% of one domain expert's calendar for reconciliation rules and published a **rubric of 40 reconciliation scenarios** as the eval set.
- A data engineer fixed the freshness gap: the claims pipeline went from 6-day-stale batch to **15-minute streaming**, with an alert on partition lag.
- The ops team's **quota changed** from "reconciliations processed per day" to "reconciliations resolved without rework," and 10% of their variable comp moved onto the second. Adoption went from 22% to 91% in six weeks. **This was the change, not the model.**
- The agent's autonomous share went from 0% → 68% of non-exception claims over the following two quarters.

**The lesson.** Eight months of engineering produced 80% accuracy. Four months of *organizational* work produced the business result. The second is not optional garnish on the first — it *is* the work.

---

## Chapter 7: The Feedback Loop — Why Your AI Strategy Is Failing Quietly

### THEORY

The 2nd edition puts a mechanism at the center that the first edition mentioned only in passing: **the feedback loop between AI capability and organizational design is bidirectional, and most orgs only notice one direction.**

The forward direction: better AI → more work becomes automatable → org design must change.

The backward direction, which is the underrated one: **org design → better data and better feedback → better AI.** An org structured to produce handoffs produces handoffs, and handoffs produce the *error-prone, context-poor* interaction that makes both humans and agents worse. But an org designed for a single agent to own an outcome end-to-end produces **clean, continuous, structured state** — which is exactly the substrate that makes the next agent better.

Concretely: if one agent owns the reconciliation end-to-end, it needs the claim, the policy version, the prior decisions, and the exception history in one structured context. Building that context *is* building the data foundation. The org redesign and the data foundation are the same project.

**Three feedback loops, and their failure modes:**

| Loop | Healthy form | Broken form |
|---|---|---|
| **Model ↔ Workflow** | Workflow failures produce eval cases → eval cases improve the model → model handles more → workflow absorbs it | Model improves in the lab, workflow unchanged, no transfer |
| **Human ↔ Agent** | Human corrections become training/eval signal | Humans correct silently, signal never captured, agent never improves |
| **Outcome ↔ Incentive** | Team comp tied to the outcome metric → behavior changes | Comp tied to activity → behavior unchanged, tool used ceremonially |

### THEORY: The Three Bottleneck Rules

Everything about *how* you deploy AI resolves into three bottlenecks. Know which one you're hitting, because the fix differs completely:

**Rule 1 — The Hot Path Bottleneck.** Something inside the workflow takes 90% of the time and is human-bottlenecked. *Fix:* put the agent exactly there. Don't redesign the workflow yet.

**Rule 2 — The Cold Start Bottleneck.** Nobody has ever done this workflow with AI, so you have no baseline and no intuition for what good looks like. *Fix:* run it human-first for two weeks and *measure* it. You cannot evaluate what you haven't defined. This is the most-skipped step and it is why so many AI projects fail on "it felt worse."

**Rule 3 — The Unblocking Bottleneck.** The AI works fine but the workflow is blocked by something else — a data pipeline that's down, a legal review, a change-management hold, an approval chain. *Fix:* do not touch the model. Unblock the non-AI thing.

> **Diagnostic rule:** if you cannot state in one sentence which of the three bottlenecks you're hitting, you are not ready to act, and acting will waste a quarter.

### PLAYBOOK: Building the Feedback Loop for Real

**Step 1 — Capture human corrections as structured signal.** The most valuable and most commonly wasted asset in any AI deployment is the corrections your domain experts already make. But they're usually made in email, Slack, or a Jira comment and evaporate.

Implementation: every human override of an agent output is logged with:
- the agent output
- the correction
- the **reason category** (from a fixed taxonomy, e.g. `wrong_policy_version`, `missing_context`, `ambiguous_request`, `edge_case`)
- the **cost** of the correction (minutes)

> Without the reason category you have a pile of examples. With it, you have a failure distribution — and a failure distribution tells you where to spend the next month. With 30% of overrides categorized as `wrong_policy_version`, your next month is a data-freshness project, not a prompt project. That's the whole game.

**Step 2 — Run the slow loop on a fixed cadence.** Monthly, 60 minutes, same attendees, same artifact.

```
1. Pull the last month's override log         (10 min)
2. Cluster by reason category                (10 min)   → failure distribution
3. For each cluster: pick ONE root cause
   and ONE layer to fix                        (15 min)
4. Assign an owner + a date                   (10 min)
5. Write the decision to a shared log         (5 min)
6. Sanity check: is the cluster big enough to
   be worth fixing this month?                (10 min)
```

**Step 3 — Change exactly one layer at a time.** When a cluster of failures appears, resist the urge to fix it with a prompt tweak. Diagnose the layer first:

| Layer | Symptom | Fix |
|---|---|---|
| **Model capability** | Reasoning is wrong on a clear, well-specified task | Better model / better decomposition / tool use |
| **Context / retrieval** | Right reasoning, wrong facts, stale facts | Retrieval tuning, chunking, freshness SLA, semantic layer |
| **Workflow** | Right facts, wrong process, output unusable in the next step | Change the downstream process to accept machine output |
| **Rules / policy** | Technically fine, policy forbids it | Change the policy — this is an L1/L2 change |
| **Judgment** | Genuinely ambiguous cases | Escalate; accept that some human work remains |

**Step 4 — Verify the metric moved.** A fix that doesn't move the workflow metric was not a fix. Close the loop: after each change, re-run the eval set and confirm the *business* metric (not just accuracy) improved.

### EXAMPLE

**The scenario.** A SaaS company built a support agent. Accuracy on their eval set was 88%. But support CSAT was *falling*, and the team was convinced the agent was bad.

**What was actually happening.** They had run the fast loop constantly (fixing individual bad responses) and the slow loop never (no monthly failure review). When they finally ran it, the failure distribution was:

| Category | Share of overrides | Actual root cause |
|---|---|---|
| `wrong_policy_version` | 31% | Ticket macros were versioned manually; agent read last week's policy |
| `missing_context` | 24% | Account history was in a separate tool the agent couldn't call |
| `ambiguous_request` | 18% | Genuinely ambiguous — needed escalation criteria, which didn't exist |
| `tone` | 14% | Different from human tone, but customers rated it *higher* |
| `actual_wrong_answer` | 13% | True reasoning errors — the only bucket prompting work would have fixed |

**The insight.** Only 13% of failures were "the model is bad." 31% was a data-freshness problem they had assumed was a model problem for four months. And 14% — the "tone" failures — were actually *customer preferences* the agent was already winning. The team had been burning engineering time optimizing the wrong bucket and had no idea.

**What they changed:** automated the policy-version pipeline (macro changes now publish to the retrieval index within minutes), gave the agent read access to account history, and — importantly — wrote **escalation criteria** for the `ambiguous_request` bucket. No model change was needed for 55% of the failures.

**The result:** accuracy 88% → 91% (small!), but CSAT turned from falling to **rising**, because the human agents were now handing off *fewer* surprises and handling *fewer* rework loops. The business metric moved; the accuracy metric barely did.

**The lesson, and it's the one to carry out of this book:** in production AI, the metric you optimize and the metric the business feels are often different. Always confirm your improvement lands in the business metric. And always, *always* run the slow loop before deciding the model is the problem.

---

# Part II — The Operational Playbooks

## SECTION ONE — Creating the Transformation Roadmap

*A business-led roadmap is the blueprint for a successful Tech & AI transformation.*

## Chapter 8: The Five Sins — Why Transformations Stall Before They Start

### THEORY: The scene

Imagine yourself sitting at the executive C-suite table of a large company.

The CEO turns to their CIO and asks, **"How is our digital transformation going?"**

The CIO proudly responds, **"We have implemented 55 use cases and are working on 18 more!"**

The CFO appears slightly ticked off and retorts, **"We have been investing a fair amount in this, and while I know digital is important, I don't see the returns."**

The business unit leaders don't say anything. They are too far removed from the use cases in their business, and their body language clearly says, *"Another IT project that won't deliver any business value."*

The CEO continues, **"What about AI? Should we not be investing more in it? The board keeps asking me about this."**

The CIO jumps in again: **"Sure, but first we need our data to be in good shape; that's why I am proposing investments in a data cleaning effort."**

**"How long will that take?"** the CEO probes. After a short pause, the CIO responds, **"Our estimate is that it will take a few years to complete."**

More eyes roll. The CEO is thinking, *"Maybe I need to hire a chief AI officer?"*

### THEORY: The five sins

Variations of this conversation happen frequently across C-suites. And they reflect **five major Tech & AI transformation "sins."**

| # | Sin | What it looks like | Why it happens |
|---|---|---|---|
| 1 | **Business leaders aren't leading it** | The CEO thinks it's the CIO's (or CDO's, or CAIO's) job to take them into the AI age | A larger pattern of delegating the job of *reimagining their business with technology* |
| 2 | **A use-case implementation race** | "The more the merrier" — a profusion of undirected, often low-value activity | This issue has been playing out again with GenAI |
| 3 | **Benefits aren't meaningful — or aren't tracked** | Incremental improvements with impact not well measured; the CFO can't see what's reaching the bottom line | Business leaders don't feel confident signing up for big change, so they default to small |
| 4 | **No shared understanding of what to do** | Executives talk past each other, misunderstand goals, fail to progress as a team | Never had to articulate it, because it was never theirs to articulate |
| 5 | **Treated as an IT project** | Ignored or paid lip service to the range of capabilities — talent, operating model, data management — that make transformations succeed | The transformation was funded as a project and staffed as a project |

**The two overarching causes.** These symptoms are often the product of exactly two issues: **misaligned leadership** and **insufficient planning**. If you don't address them at the strategic planning stage, you can **virtually guarantee muddled execution** down the road.

### THEORY: Why this scene is so common — and so costly

Notice that **every party in the room is behaving rationally given what they know**. The CIO is reporting activity because activity is what's visible and countable. The CFO is asking about returns because he has no instrument to see them. The BU leaders are silent because the use cases aren't theirs. The CEO is reaching for a new hire because the accountability gap is real and hiring is the fastest available fix.

**The scene is not a failure of intelligence. It's a failure of structure.** And that matters enormously, because structural failures are cheap to fix — but only if you diagnose them as structural rather than as a people problem. A CEO who concludes "my CIO isn't performing" hires a chief AI officer, and 18 months later has the same conversation with a worse budget.

> **The one diagnostic question that unlocks the whole thing:** *In this organization, does the person who owns the business outcome also own the technology that serves it?* If the answer is no — if a CIO owns the technology and a business leader owns the outcome — then sins 1, 3, 4, and 5 are structural, not behavioral, and no amount of exhortation will fix them.

### PLAYBOOK: The time-out

**If any of these issues is affecting your company, call a time-out.** No matter where a business is on its transformation journey, **it's never too late to reset.** By clarifying what you want to achieve and aligning around a plan to do it, you can create tremendous excitement and conviction about the journey ahead.

A time-out is a specific thing, and it is not a strategy session:

| Element | What it is | Time |
|---|---|---|
| **The five sins walk-through** | Name which sins are present, in the room, with the CEO present | 30 min |
| **The outcome-owner map** | For each candidate domain: who owns the business outcome, who owns the tech? Mark every gap | 45 min |
| **The economic ambition** | What return is required to justify the investment? (See Chapter 2 for the six questions, and Chapter 14 for the ledger) | 30 min |
| **The domain shortlist** | 1–3 domains, by economic leverage point — not a list of 55 use cases | 45 min |
| **The explicit commitment** | Each C-suite member states what they will personally do differently | 30 min |
| **The cadence** | When does this room reconvene, and on what metric | 15 min |

**Total: roughly half a day, and the CEO's presence is non-negotiable.** A time-out without the CEO in the room produces a document. A time-out with the CEO in the room produces the thing the manifesto's theme 4 calls *conviction*.

### EXAMPLE: What a time-out looks like when it works

**The scenario.** A $4B industrial distributor. 24 months into "AI transformation." The board had asked for AI progress twice; the CEO had responded with a use-case count. Then the CEO's board chair said something that landed: *"If you told me what would change in this business in two years, and I asked how we'd get there, could anyone in that room answer?"* Nobody could. Not because they lacked ideas — because **nobody owned the business outcome that the ideas would move.**

**The time-out.** Four hours, CEO present, and one rule: no use cases could be named until the domain and the outcome owner were.

The room produced three things in that session:

1. **The outcome-owner map, which was damning.** Of 22 use cases in flight, **19 had no business owner who could name the metric** — the technology owner had it, but not the outcome owner. Two use cases had *two* owners, which is worse than none, because no one could be held accountable for a shared metric.

2. **The domain shortlist, which was not what anyone expected.** The CEO had assumed "customer service" would be the domain. It wasn't. The room worked backwards from P&L and found **inventory allocation** was the economic leverage point — a distributor's margin is set by working capital turns, and the AI opportunity wasn't to serve customers better but to **decide which stock goes to which customer faster**. Three use cases had already been built in customer service (a chatbot, a summarizer, a sentiment tool). **None touched working capital.**

3. **The explicit commitment, which was the part that actually changed things.** The CFO committed to moving from use-case funding to **domain funding with a business P&L metric** — and to killing three use cases with no owner. The CIO committed to **embedding, not staffing**: one engineer per domain team, no central AI delivery org. The CEO committed to chairing the domain review monthly with **the domain owners presenting outcomes, not the CIO presenting activity.**

**The result (18 months later).** Inventory turns improved **11%**; the three orphaned use cases were retired; the domain review became the forum where the CFO and CIO stopped talking past each other. The use-case count *fell* — from 22 to 9 — while value rose.

**The lesson.** The time-out didn't produce a strategy. It produced **a decision to stop three things, a change in how money was allocated, and a monthly forum with the right people in it.** That's what fixing sins 1–5 looks like in practice, and notice: **not one of the five interventions was technical.**

---

### THEORY: How Section One is organized

The real book's Section One is seven chapters, and they run in a deliberate order — from *people and alignment* through *economics* and *focus* to *execution mechanics* and *capability*. Here is how that maps onto this manuscript:

| Real book Ch | Title | Where it lives here |
|---|---|---|
| **1** | Inspired, aligned, and ready to go: working with your top team | **Ch. 9** (learning journeys, vision, four leader traits) + **Ch. 1 themes 4, 5, 12** (leadership capability, talent density, learning journeys) + **Ch. 16** (rotating people through the loop) |
| **2** | The economics of Tech & AI transformations | **Ch. 2** (the six questions, 20% EBITDA, ≤3 domains, 3× cash-on-cash, stage-gating, waves) + **Ch. 14** (the full ledger, $3:1 discipline, holdout counterfactual) |
| **3** | Focus on business domains, not use cases | **Ch. 10** (the seven-step workflow hunt, domain selection) |
| **4** | Have business leaders lead the reimagination of their domain | **Ch. 6** (the six roles, the outcome owner) + **Ch. 13** (rules of work) |
| **5** | Reimagining workflows with agentic AI | **Ch. 12** (the deployment ladder, error-cost economics) + **Ch. 11** (eval harness) |
| **6** | You're only as good as the capabilities you build | **Ch. 5** (the two theories, level-by-level rewrite) + the **Introduction** (six capabilities, three eras) |
| **7** | The ultimate corporate team sport | **Ch. 1** (the manifesto's 12 themes) + **Ch. 15** (eight ways to fail) + **Ch. 17** (the 90-day plan) |

**The through-line of Section One is a single argument: *the roadmap is a business artifact, not a technology artifact*.** Every one of the seven chapters is a different way of saying that the transformation's plan has to be written, owned, and funded by the business — with the technology as the enabling instrument, not the protagonist.

> **"How" beats "what."** Real book Chapter 6 is the compressed version of the entire book's thesis: two companies can buy the identical model, on the identical date, for the identical price, and one of them will outperform — because of *how* they built the capabilities around it. If your roadmap reads like a list of what you'll buy, it's already wrong.

---

## Chapter 9: Inspired, Aligned, and Ready to Go — Working With Your Top Team

### THEORY: Who is in charge?

**Who's in charge of your Tech & AI transformation?** If your answer is just one person, that's a telling sign — and not a good one. In our experience, it means the top leadership team isn't taking responsibility for harnessing technology to drive business innovation. Without aligned business leaders working in concert, **your transformation is DOA.**

The truth is, each of your top leaders must become skilled at leading their organization in this Tech & AI age, aligned on a vision of what they're trying to accomplish together, and committed to lead differently.

**Note the plurality.** "One person in charge" is the failure state — a CIO with a mandate and no coalition. The healthy state is a *team* in concert. Chapter 8's scene showed why: a single owner (the CIO) can only report activity, because activity is all one person can see.

---

### THEORY: Building up tech-savvy senior executives

It's not unusual for leaders to be misaligned when it comes to their Tech & AI transformation. Executives on the leadership team often approach this effort with different priorities and perspectives because they often lack **both a common understanding of technology and the pattern recognition of how technology opens up business possibilities.**

Does that mean they need to know how to code in Python? **Of course not.** But it does mean they need to understand basic concepts such as: *What is an agentic workflow? What does a data engineer do? Why does cloud architecture matter?*

**Leadership teams must develop a common language when discussing Tech & AI, and a shared understanding of what it means.** This knowledge foundation is critical for building up a personal conviction for the potential at stake, and what it will take to capture it.

**The evidence that this matters is strong.** This is what Peter Weill and his colleagues at MIT refer to as being *digital savvy* (understanding how to use technology), and it matters.¹ Their study found that as the percentage of top management teams with digital savvy increases, performance increases for net margin, revenue growth, and valuation:

| Finding | Number |
|---|---|
| Outperformance on revenue growth and valuation for digitally savvy leadership teams | **over 48%** |
| Share of large companies with digitally savvy top management teams | **only 7%** |

Seven percent. That shortfall is still all too common, and it explains a great deal of the gap between companies that get value from AI and companies that don't.

**These findings confirm our own experience on the ground.** Too many leaders shortchange their efforts to build their tech knowledge, leaning instead on buzzwords and superficial levels of understanding. **That won't do.**

> **¹** Weill, Woerner, and Shah, "Does your C-suite have enough digital smarts?" *MIT Sloan Management Review*, March 3, 2011. Weill's team defined digital savvy as having "an understanding, developed through experience and education, of the impact that emerging technologies will have on a business's success over the next decade."

### THEORY: The learning journey — "going slow to go fast"

In many ways, leaders should be embarking on **lifelong learning journeys** — something we get into in more detail in Section Two. But for now, to get your transformation started (or restarted) on the right foot, building a tech-savvy leadership team requires investing time in digging into technologies and their implications, and learning from other companies that are further along on their journey.

In our experience, **a leadership learning journey is the most important thing a CEO can do** to effectively launch or accelerate a Tech & AI transformation. We call this **"going slow to go fast"** — and this initial investment greatly accelerates progress.

**Typical elements of a Tech & AI learning journey for top teams:**

| Element | What it is | What it produces |
|---|---|---|
| **Executive upskilling** | Learn the basics about technology, how it applies to their business, and what organizational capabilities are needed to take advantage of it | A shared vocabulary (fixes sin 4) |
| **Go-and-see visits** | Visits to innovative companies — **including those outside your peer set** — to be inspired by what's possible and build pattern recognition | Conviction (fixes sins 1, 3) |
| **Art-of-the-possible workshops** | Build pattern recognition and conviction on how Tech & AI can transform *specific* business domains | Domain selection (fixes sin 2) |

Some CEOs prefer to take their team offsite for an intense three-day program where they learn together (Exhibit 1.1). Others prefer organizing a set of learning sessions over a period of three to four months. A representative three-day program:

| Day | Focus |
|---|---|
| **Day 1** | Foundations, agentic workflows, and value |
| **Day 2** | Talent, data, and tech platforms |
| **Day 3** | Management agendas and leading change |

> **EXHIBIT 1.1 — A three-day top-team program.** *Day 1 covers foundations, agentic workflows, and value. Day 2 focuses on talent, data, and tech platforms. Day 3 details management agendas and leading change.*

> **RULE OF THUMB — A minimum of 20 hours of learning.** Plan on having each top executive invest a minimum of 20 hours of learning — and generally more than that — before they can effectively lead a tech-enabled business transformation with their colleagues.

**Why 20 hours is a floor and not a target.** It is roughly the threshold at which an executive stops needing a translator to understand a proposal and can evaluate it directly. Below that threshold, every AI proposal routes through the CIO or a vendor, and the leadership team is managing *reports about technology* rather than making decisions about the business. Above it, the top team can interrogate a plan on its merits — which is the entire point.

**The "outside your peer set" instruction is deliberate and the most-skipped part.** Visiting a bank to learn about banking teaches you what your competitors do, which is usually nothing new. Visiting a company from a completely different industry teaches you *what is possible*, which is the thing a leadership team actually lacks. Pattern recognition for how technology opens up business possibilities does not transfer from within your peer set.

---

### THEORY: Aligning on a vision

As the top team goes through this learning journey, **a vision will start to emerge.** We say "emerge" because this vision will become refined and more precise over time. This vision then acts as the company's **North Star**, providing a clear destination for how their business could be transformed with technology.

**This is a key point.** We don't care about implementing AI for AI's sake. It's also not a GenAI push. **We don't care which technology gets deployed in the end — we only care about the business performance improvement it creates.** We embrace any technology and nontechnology approaches that will help achieve the business outcome. **The vision, therefore, should not be just about technology.**

> **It's a business transformation enabled by Tech & AI, not an AI transformation.** This may seem a matter of semantics, but it's a fundamentally different mindset for how you approach change.

**Strong visions have some common ingredients: an aspiration, often anchored around the customer, as well as expected economic value.** The vision should also specify which business domains would be reimagined, and it should articulate the new capabilities required to deliver. Exhibit 1.2 shows what this kind of vision was for a global consumer packaged goods (CPG) company.

> **EXHIBIT 1.2 — Anatomy of a vision (global CPG company).** The vision has three stacked layers, and it reads **top-down from aspiration to delivery capability**:
>
> | Layer | Contents |
> |---|---|
> | **Aspiration** | Growth and EBIT goals, anchored around the customer |
> | **Reimagined business** | The customer journey and the supply chain |
> | **New capabilities** | Talent, tech, and data assets |

**Read Exhibit 1.2 from the bottom up, and it becomes an execution plan.** "Talent, tech, and data assets" are the *deliverables* — they are what the transformation must build. "Reimagined business" is the *target* — the customer journey and supply chain, redesigned. "Growth and EBIT goals" are the *scoreboard*. Most visions get this backwards and lead with the technology layer, which produces a document that describes what to buy. **A vision written top-down from aspiration produces a business case; a vision written bottom-up from capabilities produces a plan.** Both are needed, and the order is what tells you whether the team has thought about delivery.

**The vision should be anchored in the overall business strategy of the company.** You know you're on the right track if your vision incorporates these four elements:

| # | Ingredient | What it means | The failure it prevents |
|---|---|---|---|
| 1 | **Industry context** | Start with the major trends — particularly technological ones — shaping your industry. In the CPG example, **direct-to-consumer marketing** is one such trend, and it's changing how CPGs build their brands and generate consumer demand. Be deliberate about whether your vision sufficiently integrates fundamental trends | Building a plan that will be obsolete in 24 months, because the market moved |
| 2 | **Business model leverage points** | A handful of key customer and economic leverage points. In CPG: pricing, promotion, distribution, and assortment. In mining: yield and throughput. In insurance: underwriting and claims management. **Your vision should hinge on activating a core leverage point** — that's how the transformation creates the most value | Diffuse effort across 55 use cases (sin 2) |
| 3 | **Competitive advantages** | **Amplification** of existing advantages with technology. Walmart's e-commerce strategy is built around its store network, large customer base, and brand | Trying to build a new advantage from zero, which no transformation can fund |
| 4 | **Strategic flywheel** | Harnessing Tech & AI capabilities to create **reinforcing loops** that build ever more value over time | A one-time gain that decays — no compounding |

**On the flywheel.** Companies create strategic distance over their rivals by harnessing Tech & AI capabilities to create reinforcing mechanisms that build ever more value over time. This dynamic is captured in a strategic flywheel (Exhibit 1.3), which shows causal relationships in the form of reinforcing loops.

Flywheels tend to be **industry specific.** In our example, the global CPG company has well-known brands that generate rich, first-party consumer data that can be used to drive better consumer activation, product innovation, and merchandising insights for its retail partners.

> **EXHIBIT 1.3 — The CPG strategic flywheel.** Consumer and retailer data drives forecasting, personalization, and innovation, which leads to better sales and stronger retail partnerships, which generate more data.

```mermaid
flowchart TB
    DATA["<b>Rich first-party<br/>consumer data</b>"]
    ACT["Better consumer activation,<br/>innovation, merchandising"]
    SALES["<b>More sales &amp;<br/>stronger retail<br/>partnerships</b>"]

    DATA -->|"drives"| ACT
    ACT -->|"drives"| SALES
    SALES -->|"generates<br/>more data"| DATA

    style DATA fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style SALES fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style ACT fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
```

**How to read it.** The loop is closed and *reinforcing*: each turn around the flywheel produces more value **and** more capability. Break any link and it becomes a one-time gain that decays — which is the failure mode listed above.

> **A flywheel you can't describe is a slogan.** If you can't draw the loop and name what feeds back into what, you don't have a flywheel. The test: *"more of this produces more of that, which produces more of this."*

**Having clarity on your strategic flywheel will help you stay the course** and focus your efforts on what matters. It will also sharpen your communications about *why* it's so important to invest in and focus on this Tech & AI–enabled business transformation.

**Creating a good vision is hard work.** It won't come overnight, and you should expect to iterate as you progress on the journey.

> **Why the flywheel matters more than the aspiration.** A vision without a flywheel is a one-time target, and one-time targets get met and then the transformation "completes." A vision *with* a flywheel describes a mechanism that gets stronger with use — and that is the same reason Chapter 16's "the second workflow is faster than the first" is the real measure of capability. Both are the same idea: **compounding beats targets.**

---

### THEORY: Committing to lead differently

A Tech & AI transformation is different from a large cost reduction program or a big ERP implementation in many ways, but especially in what it requires from the top team. While the specifics of your transformation may not yet be clear at this stage, **the leadership mindset should be.**

These four questions calibrate whether your top team is ready:

| Question | What a "yes" looks like in practice |
|---|---|
| **Are your business leaders crystal clear that this is about business innovation and therefore they must lead it?** | Rolling up their sleeves to do the hard work of reimagining the business with technology. If they lead a priority area, they should expect to invest **20–40% of their time** in it |
| **Is your top team ready to work together as a unit?** | Unlike a cost transformation where each executive is assigned a target, a Tech & AI transformation requires much more collaboration. Successful top teams have a **shared sense of accountability** for meeting the transformation's objectives |
| **Are your ambitions for the next three to five years truly game changing?** | The job of the top team is to create big improvements in business performance, not incremental ones. **Aim for more than 20% bottom-line improvement** through better customer satisfaction, unit cost improvements, or by offering new products and services |
| **Has each of you committed to investing in your own learning journey?** | Serious time set aside to learn from other companies, read about technology, engage with tech leaders in the organization, attend seminars, complete a university course, and hunt for diverse perspectives |

> Take the list above into your next top management meeting and ask the question: **"Are we leading this transformation with the right mindset?"**

**The 20–40% number is the one to check against reality.** It is the difference between "supporting" and "leading." A business leader who is genuinely leading a domain transformation is spending roughly a day a week on it — which, in most organizations, means **their day has to be structurally different**, because the calendar of a senior executive is fully allocated to the existing business. If nobody's calendar changed, the transformation has no chance. That is Chapter 8's sin 5 in its most concrete form.

---

### THEORY: What it takes to lead a rewired organization

This chapter has laid out some of the key requirements of the leadership team. However, when we work with leaders, one of their most frequent questions is: **"What does this all mean for me?"**

That's not necessarily an easy question to answer. Strong rewired leaders need to navigate fundamental change that far outpaces anything they've seen before and lead teams on initiatives that they themselves have never undertaken.

Through our work, we've observed that the best leaders are **conviction forgers, fearless learners, organizational architects, and forever transformers.**

#### Conviction forgers

Many senior leaders are hesitant to make significant commitments of time and money to AI. That's often because they just don't have the conviction that a Tech & AI transformation is essential to the healthy growth of the business.

**Rewired leaders understand that having true conviction is not a matter of being bold or having blind courage.** It's the outcome of a deliberate and intentional process to answer the strategic "why."

**This process of building conviction — and it is a process, taking months sometimes —** entails developing a vision and proof points anchored in value creation, often informed by successful examples from other companies or internal experimentation, and shaped by a willingness to appropriately challenge established orthodoxies. This process helps leaders avoid transformation traps, like settling for incremental improvements or backing down from the necessary commitments when they run into inevitable barriers and challenges.

**A worked example.** At Freeport-McMoRan, a global mining company, it was the head of North American operations, the CTO, and the CIO who were open to understanding how AI could be applied to improve their mining operations. They built conviction **when they saw the value created during an at-scale test at one of Freeport's major production facilities.** This success convinced them to align the leadership team around the effort and scale it across the company. The rest is history. Freeport created game-changing value with AI and continues to lead the industry in operational performance (see the case study in Chapter 38 of the published book).

> **The mechanism to copy.** Conviction did not come from a strategy document or a vendor pitch. It came from **seeing an at-scale proof point in their own operation.** Note the sequence: three named executives were *open* enough to look; a test was run at real scale (not a pilot); the value was observed directly; and only then did the wider team align. This is why Chapter 8's time-out and this chapter's learning journey have to happen *before* the domain selection — you cannot build conviction for a domain you have not seen work.

#### Fearless learners

The reality of our technology-infused world is that the **"half-life" of relevant skills is shrinking.** The faster tech advances, the faster our skills become irrelevant.

Rewired leaders know that **learning, adapting, and questioning are not just the key to effective leadership but also personal growth.**

This level of learning is much more than reading extensively and taking the occasional class on coding. Rewired learners are **driven by curiosity and obsessed with new ideas, how things really work, and what the second-order implications are** — they don't just ask "What does this do?" but also **"How does this affect the things we already do?"**

One marker of the rewired learner is that they **look outside the traditional boundaries of their business or sector** to see what's happening in other fields, and what that might mean for their own business.

#### Organizational architects

At the heart of every Tech & AI transformation is a people transformation — a fact we often hammer home. There is no way to successfully rewire an organization without getting the people side of the equation right (we address this in more detail in Sections Two and Three).

Rewired leaders take this reality to heart by **typically spending most of their time on people questions** — recruiting to upskilling to operating models to culture. They are present and visible, often providing the connective tissue for the organization. They **actively influence the composition of the top 300 leaders** by bringing in new talent, making unconventional promotions, and removing blockers. They understand how talent drives organizational speed and business innovation.

Rewired leaders take on the role of **organizational architects for the age of AI.** They roll up their sleeves to tackle knotty operating model questions — cross-functional constructs, incentive structures, and governance — that lie at the heart of whether transformations succeed or flounder.

**This all-in commitment to talent is often one of the biggest challenges for executives** because it takes them out of their traditional organizational constructs into designing operating models for speed and innovation.

#### Forever transformers

At the beginning of this book, we stated that **leaders will be rewiring their businesses for the rest of their professional lives.**

Rewired leaders embody the idea that **a Tech & AI transformation isn't a project to be completed but a new way of running the company** — fast, data-driven, constantly innovating and scaling.

They exhibit real **"stick-to-it-iveness."** You can tell who they are. One or two years into the transformation, they still show up for — and participate in — the key meetings; they **actively resolve issues (and don't wait for them to grow into big hairy problems)**; they celebrate wins and give their teams moments to shine; and they are always thinking **six to 18 months ahead**.

**This forever transformer focus is most notable in how they dedicate real time to adoption and scaling questions.** Yes, they come to the "fun" meetings to develop strategies or demo a new product. But they also show up for the meetings that look at the **upstream and downstream dependencies** of an initiative and tackle the corresponding issues.

And as the transformation progresses, rewired leaders **constantly push to evolve the roadmap to deliver more impact.** In fact, **they think of themselves as the owner of the roadmap.** Without that focus, Tech & AI transformations slow down and stall out.

### EXAMPLE: The four traits, and how you spot them in 90 days

**The scenario.** A consumer bank. Over 14 months, the top team had gone through two AI programs. Both had stalled. The board was asking the CEO for the third plan. Before starting it, the CEO did something unusual: she asked each of her nine direct reports to name the four traits, and to identify which of them — in her — the team saw most clearly.

The results were uncomfortable and useful.

| Trait | What she expected to hear | What she actually heard |
|---|---|---|
| **Conviction forger** | "You're our champion, you've been clear" | **"You say AI is essential but you cancel the weekly when there's a sales issue."** Conviction was present in words, absent in calendar |
| **Fearless learner** | "You've been to conferences" | **"You ask good questions but you don't go to the sessions. The CIO does."** Learning was delegated, not done |
| **Organizational architect** | "You've restructured the digital org" | **"You approved the reorg. You didn't design it. And the operating model is still the old one."** Architecture was approved, not authored |
| **Forever transformer** | "You're driving the roadmap" | **"You chair the review. You leave after the demo slot and the dependency discussion happens without you."** Presence was ceremonial, not structural |

**The 90-day intervention** was four changes, one per trait:

1. **Conviction:** the weekly AI review moved to the CEO's first slot of the day, permanently. If it slipped for two weeks, it was escalated to her CEO. Her calendar was restructured, not her words. *(Fixes the gap between claimed conviction and scheduled conviction.)*
2. **Learning:** the top team each completed the 20 hours — and the CEO went first, sitting in on a bank's day-1 session with another CEO. She then assigned each direct report a domain to learn deeply and present on. **The learning produced the domain shortlist for free**, because each exec found the domain where the value was most visible from the front line.
3. **Architecture:** the CEO took the operating-model design away from the CIO and did it with the CFO and the Chief Customer Officer, working through cross-functional constructs, incentive structures, and governance. Three months of work; the operating model changed materially.
4. **Forever transformer:** the review's agenda was restructured so the **dependency discussion came first and the demo last** — demos moved to a separate monthly forum. The point: in the original agenda, the demo always ran long and the dependency discussion never happened. This is the cheapest and most consequential change on the list.

**The result (four quarters later):** the third program shipped its first domain transformation, the use-case count fell from 61 to 19, and — the metric the CFO cared about — **cost-to-serve fell 14% with CSAT up 3 points.** The board stopped asking for a plan.

**The lesson.** Every one of the four interventions was a **schedule or structure change**, not a coaching or exhortation change. That is the pattern: rewired leadership is not a disposition you hope for, it is a set of calendar, agenda, and authority choices that either exist or don't. **If you can't point to the meeting on the calendar, the trait isn't there yet.**

### PLAYBOOK: The leadership readiness check

Run this with your top team. Score 0–2 per line. Any line scoring 0 is a blocker, not a gap.

| # | Statement | Score |
|---|---|---|
| 1 | The CEO chairs a standing review where **outcome owners** present business metrics, and it is the first meeting of their day | |
| 2 | Every top executive has completed **≥20 hours** of structured learning in the last 6 months | |
| 3 | At least one member of the top team has visited a company **outside our peer set** in the last 6 months | |
| 4 | We have a **written vision** that names business domains, expected economic value, and required capabilities — and contains no technology names | |
| 5 | Our vision names our **business model leverage points** and our **strategic flywheel** | |
| 6 | At least one priority-domain leader is spending **20–40%** of their time on the transformation | |
| 7 | The top team has **shared accountability** for the transformation objectives, not individually assigned targets | |
| 8 | Our stated ambition is **>20% bottom-line improvement**, with the mechanism named | |
| 9 | The review agenda puts **dependencies and adoption first, demos last** | |
| 10 | Someone is explicitly the **owner of the roadmap**, and it evolves monthly | |
| 11 | We have named our **conviction forger**, **fearless learner**, **organizational architect**, and **forever transformer** — with evidence for each | |
| 12 | We have a **flywheel** we can describe as a reinforcing loop, not a slogan | |

**Interpretation:**
- **0–8:** The transformation is being led by one person, or by nobody. Start with items 1, 2, and 4.
- **9–16:** Aligned but not yet operationalized. The likely gap is 6 and 9 — the commitment is in words, not in the calendar.
- **17–24:** Leading in concert. Your next job is to make it survivable — see Chapter 16 on rotating people through the loop, because conviction decays when the founding team moves on.

> **The exercise.** Take out a sheet of paper. Write down the four leadership traits, and reflect on which leaders in your company exemplify them. Then assess yourself, and be intentional about shaping your personal development plan.

---

## Chapter 10: Playbook 1 — Finding the Workflow to Rewire

### THEORY

The first edition's most quoted idea is that **AI should not be aimed at tasks, it should be aimed at workflows.** A task is atomic and contextless ("summarize this contract"). A workflow is a sequence with judgment points and handoffs ("resolve a dispute from intake to written decision"). Tasks are easy to demo and easy to fail at scale; workflows are where value lives.

The distinction maps directly onto a budget of effort:

| | Task-level | Workflow-level |
|---|---|---|
| Time to first value | Days | Weeks |
| Ceiling on value | Low (local speedup) | High (end-to-end rewrite) |
| Org change required | None | Substantial |
| Where the win comes from | Speed | Removal of coordination cost |

### PLAYBOOK: A Seven-Step Workflow Hunt

**Step 1 — Collect candidate workflows from three sources, not one.**
- The **complaint list**: what do people escalate, redo, or hand off most? (Ask: "What does everyone in this company complain about?")
- The **cost list**: which line items are large and growing? (Finance data)
- The **cycle-time list**: which queues have the longest wait states? (Look for the *wait*, not the *work* — waits are coordination costs wearing a disguise)

Most companies only look at the cost list, which is why they pick the most expensive and hardest workflow. The complaint list usually contains the best candidates.

**Step 2 — Score on frequency × tractability, and filter hard.**

```
Score = (weekly volume) × (tractionability of evaluation)

Reject if:
  - weekly volume < 20          (won't amortize maintenance)
  - no way to check correctness  (can't evaluate → can't improve)
  - requires a legal/clinical judgment you can't delegate
  - the "correct" answer changes weekly by policy
```

**Step 3 — Map the workflow exactly as it is today.** Not the org chart. The *actual* path of a real case, including the re-entries and the side-channel emails. This mapping is where you find the gold.

**Step 4 — Count the handoffs and classify each.**

| Handoff type | Cost | AI-reducible? |
|---|---|---|
| Context transfer (A → B needs to know state) | High | **Yes, entirely** |
| Judgment gate (B must approve A's output) | Medium | Partially — narrow the exception criteria |
| Queue/approval for capacity (waiting for a human to have time) | High | **Yes** — this is pure coordination cost |
| Genuine expertise (B knows something A cannot express) | Low (necessary) | **No** — leave it |
| Legal/compliance sign-off | Variable | **No** — leave it, automate the prep |

**Step 5 — Find the *re-entry* loops.** A case that comes back to a step it already passed means work was done twice and context was lost. These are almost always free wins and they are invisible in org charts. Look for: "re-opened," "returned to," "sent back," "escalated and re-assigned."

**Step 6 — Draw the target-state loop.** For each step, one of four labels:
- **Agent does it** (fully automatable)
- **Agent drafts, human approves** (judgment gate)
- **Human does it** (genuine expertise)
- **Delete it** (this is the step most companies won't draw)

> **"Delete it" is the most valuable label and the most likely to be skipped.** A re-approval step that existed to catch a modeling error can simply be deleted once the modeling error can't happen. Draw the step in the target state first, then justify its existence — not the other way around.

**Step 7 — Write the target-state metric and the baseline.** One number, measured today, with a date.

### EXAMPLE

**The scenario.** A property management company (1,200 employees, 40,000 units) wanted to "use AI for tenant communications." Vague. Step 1 forced them to enumerate candidates, and the winner was not "communications" at all — it was **maintenance request triage**, which was 6,200 requests/week at ~$34 fully-loaded handling cost, and had a clean ground truth (work order type and urgency are known from the completed job).

Their handoff map for the triage workflow:

```mermaid
flowchart TB
    T["<b>Tenant submits request</b>"]
    S1["<b>1</b> Intake form + photos<br/><i>tenant</i>"]
    S2["<b>2</b> Categorization &amp; urgency<br/><i>staff · 3 min each</i><br/>🤖 AGENT"]
    S3["<b>3</b> Vendor assignment<br/><i>staff · manual</i><br/>🤖 AGENT"]
    S4["<b>4</b> Approval that budget covers cost<br/><i>manager</i><br/>🤖 Agent drafts / auto if &lt; $200"]
    S5["<b>5</b> Vendor scheduling<br/><i>vendor</i><br/>👤 Human · external party"]
    S6["<b>6</b> Quality check after completion<br/><i>staff</i><br/>🔍 Sampled audit only"]

    T --> S1 --> S2 --> S3 --> S4 --> S5 --> S6

    S2 -.->|"⚠️ 18% mis-categorized<br/>→ sent back to tenant<br/>→ re-enters as NEW request"| T

    style T fill:#f5f5f5,stroke:#999,color:#555
    style S1 fill:#f5f5f5,stroke:#999,color:#555
    style S2 fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style S3 fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style S4 fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style S5 fill:#f5f5f5,stroke:#999,color:#555
    style S6 fill:#f5f5f5,stroke:#999,color:#555
```

```mermaid
flowchart LR
    subgraph NOW["AS-IS — 6 steps · 1.5-day manager queue · $34/request"]
        N1["Intake"] --> N2["Categorize<br/>3 min"] --> N3["Assign"] --> N4["⛔ Approve<br/><i>manager wait</i>"] --> N5["Schedule"] --> N6["QC audit"]
    end
    subgraph TARGET["TO-BE — approval deleted, re-entry killed · $11/request"]
        T1["Intake"] --> T2["🤖 Categorize<br/><b>+ ask 1 clarifying<br/>question at source</b>"] --> T3["🤖 Assign"] --> T4["🤖 Auto-approve<br/><b>under threshold</b>"] --> T5["👤 Schedule"] --> T6["🔍 Audit"]
    end

    style N4 fill:#fdecec,stroke:#c0392b,color:#7b241c
    style N2 fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style T2 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style T4 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style NOW fill:#fafafa,stroke:#999,color:#555
    style TARGET fill:#f6fdf8,stroke:#1e8449,color:#145a32
```

Handoff analysis found two structural defects:

- **Step 2 re-entry:** ~18% of requests were mis-categorized, sent back to the tenant ("which kind of leak is this?"), and re-entered as a new request — 22% of total intake volume was re-entries of work already done.
- **Step 4 was pure queue cost:** a manager approving a $150 repair was a 1.5-day wait, and it wasn't a judgment — it was a policy threshold that nobody had automated. The *judgment* only existed above ~$2,000.

Target-state fix: agent categorizes (with a "ask one clarifying question" path that resolves the ambiguity *at the source*, killing the re-entry loop), auto-approves under policy threshold, and escalates only above it. **The manager queue was deleted, not automated** — it became a threshold instead of a role.

**The result:** intake volume fell 22% (re-entries eliminated), median time-to-vendor-assignment **2.3 days → 3.1 hours**, and manager approval queue went from 1.5 days to zero for 94% of requests. Total cost per request fell from $34 to $11.

**The lesson.** The best step was not adding AI to a step — it was **deleting** step 4 and **eliminating the re-entry loop**. Both were workflow fixes found by mapping, not by modeling. The model was table stakes.

---

## Chapter 11: Playbook 2 — Building the Evaluation Harness

### THEORY

If there is one technical discipline that separates organizations that ship reliable AI from those that ship demos, it is **evaluation**. And it is the discipline most likely to be skipped, because it produces no demos.

The core problem: **you cannot improve what you cannot measure, and the usual accuracy metric is not the business metric.**

Three distinct things need measuring, and they are frequently conflated:

| Layer | Metric | Who cares | Example |
|---|---|---|---|
| **Component** | Is the retrieval right? Is the tool call right? | AI engineer | Recall@10 = 0.83 |
| **Task** | Is the output correct? | Domain expert | Exact match / rubric score = 0.91 |
| **Outcome** | Did the business metric move? | Outcome owner | Time-to-resolution −62% |

A system can be 91% accurate at the task layer and fail at the outcome layer, because the 9% of errors land on the *hardest, highest-value* cases. This is not a bug — it's usually an artifact of how the eval set was sampled (easiest cases first).

> **The sampling trap.** Eval sets are usually built from the easy cases that are easy to label. The production distribution is the opposite. A system that scores 91% on a curated eval set and 60% on production is not surprising — it's expected. **Build the eval set from the real distribution, including the ugly tail.**

### THEORY: The Three Eval Kinds

**1. Golden set** — hand-labeled, fixed, versioned. Your regression suite. Target: 100–500 carefully-chosen cases covering the *real* distribution, including the tail. Built by the domain expert, not the engineer. This is the single most important artifact in the whole project and it is routinely skipped because "we need to start building."

**2. Live traffic eval** — run on production traffic, scored asynchronously by a judge (an LLM with a rubric, or a model of the outcome). This is how you detect drift. Golden sets go stale; live traffic tells you the world moved.

**3. Adversarial set** — deliberately constructed cases designed to break the system: injection attempts, ambiguous inputs, out-of-scope requests, conflicting instructions, edge cases in policy. Built by the domain expert who knows where the bodies are buried.

### PLAYBOOK: Standing Up Evaluation

**Step 1 — Write the rubric before the prompt.** The domain expert writes what a good output looks like. Not "is it correct" but a scored checklist. This must exist before any engineering on the task.

> **Rubric example (reconciliation agent):**
> - Correct policy version identified — 2 pts
> - All required evidence fields present — 2 pts
> - Recommendation consistent with policy — 3 pts
> - Exception flagged where uncertainty > threshold — 2 pts
> - Explanation readable by a non-expert — 1 pt
>
> *Score is out of 10. Auto-approve if ≥ 9 AND exposure < $50k. Human review otherwise.*

**Step 2 — Build the golden set from real cases, including the tail.** Do not hand-write hypothetical cases; pull real historical cases. Pull in the cases where the human process *escalated*, *took longest*, or *was overturned*. Those are your edge cases, and they're the ones your eval set needs.

**Step 3 — Wire the eval into CI.** A prompt change that drops golden-set score by more than your threshold does not merge. This single practice prevents the most common production regression in AI systems.

**Step 4 — Add a live-traffic judge.** Score a sample of production outputs daily with an LLM judge using the same rubric, plus deterministic checks where possible. Track score *distribution*, not just mean — the mean hides the tail.

**Step 5 — Build the adversarial set and run it weekly.** Ask the domain expert: "how would someone break this?" Then write those cases.

**Step 6 — Close the loop to the business metric.** Weekly, check: did the task-layer metric move *and* did the outcome metric move? If task improved and outcome didn't, you optimized the wrong thing — go find out why. This is usually because the improvement happened on the easy cases, or because a downstream process can't consume machine output well.

### EXAMPLE

**The scenario.** An insurance company automated claims triage (first-pass assessment). Their agent hit 94% agreement with human assessors on their eval set, and they were about to go live company-wide.

**What the eval set was.** 300 cases, written by the AI team, in the two months before launch. Distribution: mostly straightforward claims, because those were the ones the team could label quickly. They had 12 claims in the golden set.

**What a real distribution looked like.** When they sampled 500 claims from the previous 90 days, they found:

| Claim type | % of volume | Labeling time | In eval set |
|---|---|---|---|
| Standard auto-renewable | 61% | 2 min | 68% ✓ |
| Multi-policy / overlapping coverage | 14% | 45 min | 3% ✗ |
| Pending prior claim | 9% | 30 min | 6% ✗ |
| Litigation-flagged | 3% | 2+ hours | 0% ✗ |
| Total-loss / disputed | 8% | 25 min | 9% ✗ |
| Fraud-indicators | 5% | 60 min | 0% ✗ |

The three hardest buckets — 11% of volume, and disproportionately the *high-dollar* cases — were essentially absent from the eval set. Their 94% agreement was computed on the easy 89% of the world.

**They found this before launch** by sampling the real distribution in week 3 and asking the domain expert "label 25 of these." The domain expert took nine days and said, "this is why you can't do this in an afternoon." That nine days was the single highest-leverage nine days in the project.

**After re-balancing the eval set** to match the real distribution: measured agreement dropped to **81%**. Which was the *correct number*. The 94% had been an artifact of the sampling, and shipping on 94% would have meant shipping something that quietly failed on the claims that mattered most — exactly the ones involving litigation and fraud indicators.

**They shipped at 81% task-layer agreement with a deterministic escalation rule**: any claim above $50k, any litigation flag, any fraud indicator → human. Result: **94% of volume auto-triaged, 6% escalated** — and the escalated 6% was the right 6%.

**The lesson.** Your eval set is a *sample of the world*, and a biased sample produces a fake number that feels great until it doesn't. **Always sample the real distribution before you trust a metric.** The uncomfortable gap between eval-set accuracy and real-world accuracy is not a modeling problem; it's a measurement design problem.

---

## Chapter 12: Playbook 3 — The Deployment Ladder

### THEORY

Most AI projects attempt a **big-bang launch**: the agent does the whole workflow, humans supervise. It fails, because the failure rate of an agent across a long workflow is multiplicative.

If each step in a 5-step workflow succeeds at 90%, end-to-end reliability is `0.9⁵ ≈ 59%`. If each step is 97%, end-to-end is `0.97⁵ ≈ 86%`. **This is why end-to-end agents feel unreliable even when every component is good** — and it means the correct strategy is to *reduce the number of steps the agent must complete*, not to make each step marginally better.

This is the theoretical justification for a deployment ladder: **move the agent's scope forward only as far as the current reliability supports.**

### THEORY: The Ladder

| Rung | Name | Human role | Agent scope | Autonomy |
|---|---|---|---|---|
| 0 | **Shadow** | Agent output never reaches the user | Full workflow, logged | 0% |
| 1 | **Suggest** | Human copies/adopts or ignores | Full workflow, proposes | ~0% |
| 2 | **Assist** | Human edits before sending | Full workflow, drafts | ~30% |
| 3 | **Auto within bounds** | Human reviews exceptions only | Full workflow, auto-executes in scope | 60–90% |
| 4 | **Auto with monitoring** | Human reviews a sampled audit | Full workflow, auto-executes | ~95% |
| 5 | **Full auto + escalation** | Human handles only edge cases | Full workflow, escalates out-of-scope | ~99% |

```mermaid
flowchart LR
    R0["<b>0 — SHADOW</b><br/>Nothing reaches the user<br/><i>0% autonomy</i><br/><br/>Measures the real<br/>distribution + error<br/>profile"]
    R1["<b>1 — SUGGEST</b><br/>Human adopts or ignores<br/><i>~0%</i>"]
    R2["<b>2 — ASSIST</b><br/>Human edits before sending<br/><i>~30%</i>"]
    R3["<b>3 — AUTO WITHIN BOUNDS</b><br/>Human reviews exceptions only<br/><i>60–90%</i>"]
    R4["<b>4 — AUTO + MONITORING</b><br/>Human reviews a sampled audit<br/><i>~95%</i>"]
    R5["<b>5 — FULL AUTO<br/>+ ESCALATION</b><br/>Human handles edge cases only<br/><i>~99%</i>"]

    R0 --> R1 --> R2 --> R3 --> R4 --> R5

    style R0 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style R1 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style R2 fill:#dbe7f0,stroke:#1f3a5f,color:#1f3a5f
    style R3 fill:#b8cde0,stroke:#1f3a5f,color:#1f3a5f
    style R4 fill:#8fb0cc,stroke:#1f3a5f,color:#fff
    style R5 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
```

**The shape of the curve matters more than the rungs.** Most of the value arrives between rung 2 and rung 3 — that is where the workflow stops being a human process with an assistant and becomes an automated process with exceptions. **That transition is an organizational change, not a technical one**, which is why the ladder is gated on rule rewrites rather than on accuracy.

```mermaid
flowchart TB
    GATE["<b>GATE — climb one rung only when BOTH are true</b>"]
    G1["1. Measured error rate is acceptable<br/>FOR THE COST OF THE ERROR"]
    G2["2. The business has rewritten the rules<br/>at this rung"]
    G0["⛔ Never climb two rungs at once"]

    GATE --> G1 --> GATE2{"Both?"}
    GATE --> G2 --> GATE2
    GATE2 -->|Yes| CLIMB["Climb"]
    GATE2 -->|No| HOLD["Hold and fix"]
    G0 -.-> HOLD

    style GATE fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style G1 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style G2 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style G0 fill:#fdecec,stroke:#c0392b,color:#7b241c
    style CLIMB fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style HOLD fill:#fdf3d8,stroke:#b8860b,color:#5a4000
```


**The rule for the metric:** at rung 3+, the metric that matters is not accuracy — it's **cost of error vs. cost of human review**. A 5% error rate is fine if errors cost $0.40 and each human review costs $22. A 1% error rate is not fine if errors cost $40,000 and trigger a regulatory filing.

> **Error-cost asymmetry is the whole decision.** The optimal rung is not the most autonomous rung you *can* reach; it is the most autonomous rung where `P(error) × cost(error) < human_review_cost`. This calculation should be written down and approved, not vibes-based.

### PLAYBOOK: Climbing the Ladder

**Step 1 — Start at rung 0 (Shadow).** Run the agent on live traffic, log everything, send nothing. Duration: 2–4 weeks minimum. Non-negotiable, because it produces the *real distribution* needed for the golden set and the baseline.

**Step 2 — Instrument error severity, not just error rate.** Classify every shadow-mode error by cost: cosmetic, rework-required, wrong-decision, financial, regulatory. Now compute expected cost per 1,000 cases at each rung.

**Step 3 — Climb to rung 1 or 2.** Pick the rung where the error-cost math clears, not the rung that demos best.

**Step 4 — Rewrite the rules at the rung you're at.** Specifically: what does the human now review? What triggers escalation? What changed in the SLA? What changed in the QA policy? **Do not climb without this.**

**Step 5 — Institutionalize the audit trail.** Every agent decision needs to be reconstructable: inputs, retrieved context, model, prompt version, tool calls, output, and the human disposition if any. This is a prerequisite for the *next* rung and for regulatory review.

**Step 6 — Climb one rung, hold for 2–4 weeks, measure.** Then climb again.

### EXAMPLE

**The scenario.** A bank's treasury team automated FX trade reconciliation. The naive plan was to go straight to autonomous reconciliation with human exception handling.

**Shadow mode (rung 0), weeks 1–6.** The agent was run on 40,000 historical + live reconciliations. Findings:

| Error type | Share | Cost per instance |
|---|---|---|
| Rounding/precision in FX conversion | 41% | $0.20 |
| Missing cross-reference to prior day | 22% | $3.50 |
| Wrong trade-type classification | 19% | $45 |
| Missed duplicate detection | 11% | **$1,800** |
| Regulatory-reporting mis-mapping | 7% | **$38,000** |

The last two categories — 18% of errors — carried **97% of the cost**. This is the payoff of shadow mode: the team's *instinct* was that the model was fine and the hard part was everything else. The data said the opposite.

**Climbing.** With the error economics in hand:

- **Rung 1–2 (assist):** errors of all types acceptable as drafts; a human edits before booking. Error cost per instance falls to near-zero because a human catches everything. Shipped.
- **Rung 3 (auto within bounds):** auto-reconcile only when (a) no duplicate-match ambiguity, (b) no regulatory-reporting mapping, (c) magnitude < $250k. Anything else → human. Because duplicate-miss ($1,800) and reg-mis-mapping ($38,000) were excluded, **auto-mode error cost per instance dropped to ~$4.20**, versus ~$26 for human review. The math cleared decisively.
- **Rung 4 (sampled audit):** added a 2% random audit of auto-reconciliations. Audit found a **duplicate-detection regression** in week 2 — a data-pipeline change dropped a field the detector depended on. Caught by the audit; rolled back the pipeline change; added the field to a pipeline contract test.
- **Rung 5:** reached 89% autonomous at quarter two, with the escalation surface being the 11% of cases that hit a named boundary condition.

**The result:** reconciliation throughput **+340%**, cost per reconciliation **$26.10 → $4.90**, and — the number the CFO cared about — **zero regulatory mis-mappings across 210,000 auto-reconciliations**, because that category was never allowed into auto mode.

**The lesson.** The team's instinct was to reach for rung 5 and fix accuracy. The data said: **reach for rung 3, and define the boundary precisely.** The competitive advantage was in *knowing where not to automate*, which is a workflow-design insight that shadow mode surfaced and intuition would not have.

---

## Chapter 13: Playbook 4 — Changing the Rules of Work

### THEORY

Everything so far has been about how AI works. This chapter is about the part that determines whether any of it survives contact with the organization: **the rules.**

Rules are the things people are actually rewarded and evaluated against. Job descriptions, SLAs, QA policies, escalation matrices, comp plans, org charts, meeting cadences. If a rule doesn't change, the behavior doesn't change, no matter how good the tool is.

The hard truth, and it is the source of most AI-transformation failure:

> **Adoption is a rational response to incentives, not a matter of employee goodwill.** If the human path is faster, better-paid, and lower-risk, the human path wins — and it should. Your job is to change the rules so the AI path *is* the better path for the humans, not to ask people to be less rational.

### THEORY: The Six Rules That Must Change

| # | Rule | Before | After |
|---|---|---|---|
| 1 | **Unit of work** | Task done | Outcome owned |
| 2 | **SLA** | Human response time | End-to-end resolution time |
| 3 | **QA model** | 100% review | Risk-tiered review + sampled audit |
| 4 | **Escalation** | Escalate to a person | Escalate to a *policy threshold*, not a title |
| 5 | **Expert's job** | Do the work | Define "good", handle exceptions, improve the system |
| 6 | **Compensation** | Throughput / activity | Outcome / quality / leverage |

**Rule 2 is the one that surprises people.** If the SLA still measures "time for a human to respond," every agent-generated improvement is invisible to the system and therefore invisible to people's incentives. Change the SLA to measure the outcome the business actually wants — end-to-end resolution — and the AI's contribution becomes visible. *You cannot adopt what you cannot measure, and you cannot measure what you don't make the metric.*

**Rule 4 deserves special attention.** Thresholds beat titles. "Escalate to a senior reviewer" is a queue that fills with senior people's time and grows with volume. "Escalate if exposure > $50k" is a rule that scales perfectly, needs no headcount, and lets the human's time go to the cases that genuinely need judgment. This single rewrite is often the difference between a system that scales and one that plateaus at a fixed human ceiling.

### PLAYBOOK: The Rule Rewrite

**Step 1 — Inventory the rules that touch the workflow.** Every policy, SLA, KPI, job description, escalation matrix, QA checklist, comp plan, and approval chain that mentions this workflow. Owners in parentheses.

**Step 2 — Mark each rule: keep / change / delete.** The "delete" option must be genuinely available and used. Most rule sets contain rules that exist only because of a historical constraint that no longer holds.

**Step 3 — Write the new SLA in outcome terms.** Not "the human reviews within 2 hours" but "the customer receives a resolution within 4 hours." The first measures a step; the second measures the value.

**Step 4 — Replace title-escalation with threshold-escalation.** Every "escalate to X" becomes "escalate if [measurable condition]." For each, verify the condition is actually computable at runtime.

**Step 5 — Change the QA model to risk-tiered.** Set the tiers explicitly:

| Tier | Criteria | Review |
|---|---|---|
| Low | Low value, low reversibility | Sampled (1–2%) |
| Medium | Moderate value or moderate uncertainty | 100% by agent, sampled by human |
| High | High value, regulated, irreversible, novel | 100% human, pre-execution |

**Step 6 — Redefine the expert's role, in writing.** The single most effective change-lead move: give the domain expert a new job description that says what they now do — define the rubric, own the exception queue, run the monthly failure review, approve changes to the rubric. If you don't do this, the expert is doing the old job *and* the new one, and the new one dies.

**Step 7 — Move a slice of compensation.** Even 5–10% of variable comp tied to the outcome metric (plus a quality guardrail) shifts behavior. Bigger than 25% and you create gaming pressure — people optimize the metric rather than the work.

**Step 8 — Publish the change, don't sneak it.** A memo to the affected team explaining what changed, what their new job is, and what happens to the old parts. Ambiguity here is where resistance forms.

### EXAMPLE

**The scenario.** A 600-person BPO handling customer-service escalations for a bank's client. The bank's client cared about cost-per-contact and resolution rate.

**Rules before:**
- Escalations went to a "Tier 2 specialist" (title).
- QA reviewed 100% of responses.
- SLA: "first response within 24 hours" (human response).
- Agent comp: "contacts handled per day."
- Senior specialists: reviewed escalations, no ownership of quality standards.

**The rewrites:**

| Rule | Before | After |
|---|---|---|
| Escalation | → Tier 2 specialist (title) | → if (fraud signal OR balance-dispute OR legal mention) OR (confidence < 0.82) |
| QA | 100% review | 100% of Tier-1 auto, 100% of Tier-3 auto, 5% sampled of Tier-2 |
| SLA | First response 24h | Customer resolution < 6h |
| Compensation | Contacts handled/day | 50% resolution rate, 30% quality score, 20% throughput |
| Specialist job | Review escalations | Own exception queue + own the quality rubric + co-own monthly failure review |

**The insight in the escalation rule.** "Confidence < 0.82" sounds like an AI detail; it's actually a *rule* that had to be written by the business. The business chose 0.82 by looking at the cost curve: below 0.82, the expected cost of an unreviewed error exceeded the review cost. The threshold was a business decision that happened to be informed by model confidence — and it was explicitly reviewed monthly as the model changed.

**The result (two quarters):**
- Cost per contact: **$4.85 → $1.72**
- SLA attainment (resolution < 6h): **61% → 89%**
- Specialist headcount: **flat** — but they now handled 4× the exception volume because 87% of routine escalations never became escalations
- Quality (QA score, sampled): **unchanged at 94%** — the critical fact, and the one the QA model rewrite was designed to protect

**The lesson.** Throughput up 3× with quality flat. That combination is only achievable if the *rules* change — specifically if QA stops being a 100% tax on the workflow and specialists stop being a title-based queue. The model alone would have produced a throughput gain and a quality collapse, and the quality collapse would have ended the program.

---

## Chapter 14: Playbook 5 — Measuring the Outcome and Defending the Investment

### THEORY

The 2nd edition is blunt about the metrics question: **most AI programs cannot defend their continuation because they measure the wrong thing.**

Three metrics get confused, and confusion between them is the root of most failed AI business cases:

| Metric | What it measures | The trap |
|---|---|---|
| **Usage** | How many people use the tool | The vanity metric. High usage can mean people are *forced* to use a mediocre tool |
| **Task efficiency** | Speed/accuracy on the automated task | Overstates value when the workflow has other bottlenecks |
| **Business outcome** | Time-to-resolution, cost-per-case, revenue, risk | The only one that defends the investment |

A common failure: a team reports "adoption at 70%, task time down 85%," and the CFO asks "so what changed?" — and the honest answer is "we don't know, because we never measured the end-to-end metric." The program then gets defunded not because it failed but because it *couldn't prove it hadn't*.

> **The measurement rule:** instrument the **end-to-end outcome metric and its baseline** *before* you launch, and never change the definition mid-flight. A metric whose definition changed between baseline and result is not a measurement, it is a story.

### PLAYBOOK: A Defensible Measurement Frame

**Step 1 — Define the outcome metric before launch.** One primary metric (end-to-end), 2–4 guardrails (quality, cost, risk, customer satisfaction). Write definitions and measurement methods into a one-page "measurement charter," and have someone other than the program's champion sign off on it.

**Step 2 — Capture the baseline honestly.** Include *everything* in the unit cost: the human time, the rework, the wait time, the context-transfer overhead, and the supervision cost of the new system. A common omission is **supervision and evaluation cost** — an agent that needs a human to review 30% of its output has not saved 70% of the labor; it has moved it.

**Step 3 — Build a counterfactual.** Best: a **holdout group.** Keep a random 5–10% of volume on the old process for at least one quarter, and measure both arms. This is the single most persuasive artifact you can produce, and it is worth the discomfort of leaving some people on the old way.

**Step 4 — Report the full ledger.** Value = (old unit cost − new unit cost) × volume. Then subtract: platform cost, model inference cost, eval cost, supervision cost, and **the cost of the changes you made to get there** (SLA rewrite, training, QA redesign, integration work). Most AI business cases that look bad are actually fine — they just never subtracted the last line.

**Step 5 — Report the distributional effect.** Who got better off, who got worse off? If your productivity gain came from working 40% harder, that's not a gain, it's a transfer, and it's unsustainable. Report hours saved per role, not just in aggregate.

**Step 6 — Tie it to P&L.** If you can't state the annualized dollar impact and the mechanism by which it reaches the P&L, you don't have a case, you have an anecdote.

### EXAMPLE

**The scenario.** A 2,400-employee subscription company built an AI support agent. Six months in, the VP of Support presented to the board: "adoption is 78%, and the agent resolves 52% of tickets without human involvement." The CFO asked: "What did that do to our cost per ticket?" Support had a rough number. It was **worse** than before the agent launched.

**Why it was worse.** Nobody had built the full ledger. When it was built, the numbers were:

| Line | Before | After | Δ |
|---|---|---|---|
| Agent resolution rate | 0% | 52% | — |
| Cost per ticket (modeled as if each avoided ticket = $3.10 saved) | $3.10 | $3.10 | — |
| **Actual:** model inference cost | — | $0.28/ticket | −$0.28 |
| **Actual:** human review of agent's 14% uncertain cases | — | $0.44/ticket | −$0.44 |
| **Actual:** QA sampling (5%, incl. reviewer time) | $0.11 | $0.19 | −$0.08 |
| **Actual:** agent/prompt maintenance (0.5 FTE amortized) | — | $0.11 | −$0.11 |
| **Actual:** supervisor time for escalation triage | — | $0.06 | −$0.06 |
| **Actual:** ramp/retraining of new hires on the new flow | $0.00 | $0.09 | −$0.09 |
| **Actual:** tickets that were *mis-resolved* and bounced to human | $0.00 | $0.21 | −$0.21 |
| **Net cost per ticket** | **$3.10** | **$3.28** | **+$0.18 worse** |

But the ledger was also hiding the biggest number, because it was never measured: **the tickets that were mis-resolved and bounced.** That cost $0.21/ticket. And it was almost entirely concentrated in one category — **billing disputes**, which the agent confidently handled but consistently got wrong because the policy had 14 exceptions and the agent saw only the general rule. 14% of billing disputes bounced, each costing a senior agent 25 minutes.

**Two decisions came out of this:**

1. **Billing disputes were carved out of autonomous scope entirely** and put on a threshold-escalation path. Cost went *up* per billing ticket (human time) but cost went *down* overall, because the bounce cost was eliminated. **The right decision was to make the metric worse to make the business better.**
2. **A holdout group was created** — 8% of tickets stayed on the old process for a quarter, and the difference between arms was measured. This gave the CFO a defensible number instead of a model: on like-for-like comparison, cost per ticket fell from $3.10 to $2.34 (a 24.5% reduction) *after* all the overheads, and CSAT was flat-to-up.

**The lesson, and it is the most practically important idea in this chapter:**

> **A metric can improve while the business gets worse.** Your job is to measure the *right* thing, and to be willing to make a headline metric worse when the business metric is what matters. The billing-dispute carve-out made the "autonomous resolution rate" go from 52% to 44% and made the company substantially more profitable. Anyone optimizing the headline metric would have fought that decision.

---

# Part III — Anti-Patterns, the Long Game, and Getting Started

## Chapter 15: Eight Ways to Fail

Each anti-pattern below is written as: what it looks like → why it's tempting → the tell → the fix.

**1. The Chatbot Graveyard.** *Looks like:* a company-wide assistant with a 6% monthly active rate. *Tempting because:* it's a visible deliverable for a summit. *Tell:* usage concentrated in one team, and questions like "what can it do?" dominating. *Fix:* never build a general assistant before a workflow. General assistants are a *distribution* strategy for a capability you already trust; they are not a starting point.

**2. The Demo-to-Production Cliff.** *Looks like:* a stunning demo, then a 5-month delay to production. *Tempting because:* the demo is a better story than an SLA change. *Tell:* the demo was built on data that didn't exist in production. *Fix:* demo on production data from day one. The demo's job is to de-risk, not to dazzle.

**3. The Shadow AI Policy.** *Looks like:* an official policy banning unofficial AI use. *Tempting because:* it feels like control. *Tell:* the policy was written by legal, not by the people doing the work. *Fix:* you cannot ban shadow AI — you can only offer a better, approved alternative. Shadow usage is a *demand signal*: if people are pasting your data into consumer chatbots, they're telling you the sanctioned tool doesn't work.

**4. Centralizing All AI Talent.** *Looks like:* every AI engineer in one team. *Tempting because:* it feels like efficiency and preserves craft. *Tell:* the business teams say "AI isn't helping us." *Fix:* keep a thin platform team and embed AI engineers in outcome teams. **Craft lives in the team that owns the outcome**, not in a central org.

**5. The Vendor Lock.** *Looks like:* a multi-year enterprise agreement signed before any workflow was validated. *Tempting because:* it "de-risks" procurement. *Tell:* the contract is longer than the time it takes to be wrong. *Fix:* validate on the workflow first, buy second. Make sure your architecture keeps a documented exit path (model portability, exportable evals, exportable logs).

**6. The Accuracy Cult.** *Looks like:* 99% accuracy on a benchmark, no business metric. *Tempting because:* accuracy is legible and reassuring. *Tell:* nobody can say what happens when it's wrong. *Fix:* replace "accuracy" with the error-cost curve and the business metric.

**7. The Reorg Before the Evidence.** *Looks like:* a new "AI org" announced with a leadership diagram. *Tempting because:* it signals seriousness to the board. *Tell:* no workflow has actually changed; the handoffs are the same. *Fix:* the org chart follows the evidence, never the reverse. Remember the dependency: **evidence flows up, restructuring flows down.**

**8. Forgetting the Humans.** *Looks like:* an automation program with no change plan, no training, no rationale shared with the people affected. *Tempting because:* it's the fastest path to a spreadsheet of savings. *Tell:* the people affected find out from a rumor, or from a customer telling them. *Fix:* the people whose work is changing are the *input* to the design, not the output of it. The person who is about to lose their task to an agent should be in the room designing the agent — and be given a genuinely better job, not a transition plan.

---

## Chapter 16: The Long Game — Building the Reflex

### THEORY

The 2nd edition ends not with a checklist but with a claim about what durable advantage looks like.

**AI advantage is not a portfolio of pilots. It is an organizational reflex.** Companies that win the next several years are the ones where *every team*, without asking permission, can (a) identify whether AI applies to their workflow, (b) evaluate an AI system competently, and (c) change their own rules when the tool changes the economics of their work.

That reflex is not installed by a strategy. It is installed by **repetition of the full loop** — workflow → baseline → target state → build → eval → change the rules → measure. Once a team has run that loop end-to-end even twice, they own the capability. You don't need to scale pilots; you need to scale *the loop*.

**The three-stage maturity trajectory:**

| Stage | The company's posture | The tell | What to do |
|---|---|---|---|
| **1. Experimenting** | "Where's the value in AI?" | A portfolio of pilots, few in production | Pick 3 workflows, run the full loop, don't start new pilots |
| **2. Operationalizing** | "How do we make this repeatable?" | Production systems with evals and SLAs | Build the platform, the rubric process, the rule-rewrite checklist |
| **3. Rewired** | "What does this workflow become?" | Teams redesign workflows by default | Protect the reflex: rotate people, keep the loop, retire the ceremony |

**Stage 3 is what "rewired" actually means.** Not "we have AI." Not "we did a transformation program." **Stage 3 is: the organization natively redesigns work around what is now cheap, and treats doing so as ordinary operations rather than a special project.**

### PLAYBOOK: Becoming Stage 3

**Step 1 — Make the loop the unit of investment.** Fund *workflow rewires*, not *AI projects*. A workflow rewire includes the rule changes. A project that doesn't change the rules is a prototype.

**Step 2 — Publish the loop as a template.** The seven-step workflow rewire, the eval harness, the rule-rewrite checklist, the shadow-mode measurement plan — make them copy-paste artifacts, not tribal knowledge.

**Step 3 — Rotate people through it.** Every domain expert should do one workflow rewire themselves. This is the highest-leverage training you can buy, and it's cheap. It converts "AI is a thing that happens to me" into "AI is a thing I do."

**Step 4 — Retire the program.** The AI program should shrink as teams absorb the capability. If your headcount in the central AI org grows every year, you are building a dependency, not a capability. **The goal of a central AI team is to become unnecessary in the workflows it started.** That's the paradox every successful transformation has to resolve.

**Step 5 — Keep a small "what's next" portfolio.** Even at Stage 3, keep 3–5 experiments running. Rewiring is not a one-time event — the technology keeps moving, and each move re-opens the design question.

### EXAMPLE

**The scenario.** Two companies started their AI transformations in the same quarter, with similar headcount and budget.

**Company A** — built a strong central AI org: 14 engineers, 3 PMs, a head of platform, a beautiful eval infrastructure, three flagship demos that appeared on stage. Adoption: 8% of the company. 22 months later, the central team was 40 people, the program had a 3-person steering committee to justify continued funding, and each business team was running its own shadow AI experiments in parallel — with no shared evaluation, no shared platform, and duplicated effort.

**Company B** — started with one workflow. Shipped it, wrote the rules, measured the outcome, and published the loop as a template. Then did it again in a different business unit, then a third. 22 months later:

- 31 workflows rewired, spanning 9 business units
- Central team: 11 people — a platform team (5) and a small enablement group (6), deliberately flat
- Estimated annualized impact: **$14M**, from workflows with median ~$450K each
- Adoption: **74% of eligible workflow volume** running through an agent at rung 3+
- Time to rewire the 31st workflow: **9 weeks**, versus **~30 weeks** for the first one — the learning curve was real and compounding

**The difference was not talent, budget, or model quality.** Both companies used the same models. Company B simply ran the *full* loop, repeatedly, and changed the rules each time. Company A kept running *projects*.

**The lesson.** Rewiring is a **repetitive practice**, not an event. The second workflow is always faster than the first, and the tenth is faster than the second — but only if you actually rewired the workflow rather than shipping an AI tool into it. Company B's compounding came from the template, not from better models.

---

## Chapter 17: A 90-Day Starter Plan

For a team starting from zero. Assume one workflow, 3–5 people, and a workflow with an owner who has authority over the process.

### Days 1–30 — Understand and choose

| Week | Action | Output |
|---|---|---|
| 1 | Enumerate candidate workflows (complaints, cost, cycle time) | 8–12 candidates |
| 1–2 | Score on frequency × tractability; reject hard | **1 chosen workflow** |
| 2 | Map the current workflow exactly; count handoffs; find re-entries | Workflow map |
| 3 | Instrument the baseline (end-to-end metric + full cost ledger) | Baseline dashboard |
| 4 | Write the rubric with the domain expert; pull 100 real cases | **Eval set + rubric** |
| 4 | Name the outcome owner; block 25% of the domain expert's time | Ownership + calendar |

### Days 31–60 — Build in shadow

| Week | Action | Output |
|---|---|---|
| 5 | Build the agent (start with one workflow segment, not the whole) | Working agent |
| 5–6 | Wire evals into CI; build the golden set to 200+ real cases | Regression protection |
| 6 | **Shadow mode on live traffic** | Failure log |
| 7 | Run the first failure review; categorize errors by cost | **Failure distribution** |
| 8 | Fix the top failure at the correct layer (usually context/data) | One real fix |

### Days 61–90 — Ship and rewrite the rules

| Week | Action | Output |
|---|---|---|
| 9 | Ship at rung 1–2 (suggest/assist). Measure the business metric | First real result |
| 9–10 | **Rewrite the rules:** SLA, escalation threshold, QA model, expert job description | New rules in writing |
| 10 | Create the holdout group (5–10%) | Counterfactual ready |
| 11 | Move to rung 3 within a defined scope (threshold-bounded) | Bounded autonomy |
| 11–12 | Set up the monthly slow loop; assign the change lead; write the next workflow's plan | **The loop begins** |

**The stage gate.** Before you leave day 90, write one sentence: *"If the business metric has not moved by [date], we will [stop / re-scope / extend], and [named person] will make that call."* This is Chapter 2's stage-gating model applied to a single workflow, and it is the difference between a 90-day plan and a three-year pilot. A gate without a named decision-maker is a date, not a gate.

**The three things most likely to be skipped, in order of damage:**
1. **The rubric and eval set (weeks 3–4).** Skipping this means you cannot tell whether anything works, and you will discover it in production.
2. **The rule rewrite (weeks 9–10).** Skipping this means adoption dies at ~15% and you'll conclude the technology doesn't work.
3. **The baseline (week 3).** Skipping this means you can never prove value, and the program gets defunded for lack of evidence rather than lack of results.

---

## Appendix A: The Diagnostic in One Page

**Score your organization (0–2 per line).** 0 = not true · 1 = partially · 2 = fully.

| # | Statement | Score |
|---|---|---|
| 1 | Our AI programs have clear, named business outcomes with accountable owners | |
| 2 | We have a baseline metric captured *before* launch for every production AI workflow | |
| 3 | Every production AI workflow has an eval set built from real production distribution | |
| 4 | We can state the error-cost curve for each AI workflow and the rung it operates at | |
| 5 | Our SLAs measure end-to-end outcome, not human response time | |
| 6 | Escalation is triggered by measurable thresholds, not job titles | |
| 7 | QA is risk-tiered with a sampled audit, not 100% review | |
| 8 | Domain experts have protected time and an updated job description | |
| 9 | We run a monthly failure review with a failure *taxonomy* | |
| 10 | Our data has freshness SLAs owned by named engineers | |
| 11 | Some of our metrics went *down* to make the business better, and we defended that choice | |
| 12 | We hold out a small control group to measure against | |
| 13 | Our central AI team has shrunk relative to the number of workflows in production | |
| 14 | Teams redesign workflows routinely without asking a central team for permission | |
| 15 | Every transformation initiative has a stage gate with a pre-agreed business metric and a named kill authority | |
| 16 | We can state the fully-loaded one-time cash investment, including domain expert time and change management | |
| 17 | We can name our ≤3 domains and defend why the others are not in scope | |

**And the six capabilities (0–2 each).** This is the framework-level view; the 14 above are the operating-reality view.

| Capability | Statement | Score |
|---|---|---|
| **Value alignment & roadmap** | We have focused on 1–3 economic leverage points, with CEO-sponsored domain transformations | |
| **Talent bench** | Our senior business leaders (1–3 levels below CEO) actively own the tech agenda | |
| **Talent bench** | We clear the 70% shifts: 70%+ in-house, 70%+ doers, 70%+ high-skill | |
| **Operating model** | We redeploy resources to opportunities faster than competitors | |
| **Technology & data platforms** | Platforms are managed as strategic assets with dedicated teams and roadmaps | |
| **Embedding data everywhere** | Teams can consume data without wrangling it; data is business-owned | |
| **Adoption & scaling** | We have repeatedly adopted and scaled AI across markets/factories | |
| **Adoption & scaling** | Our AI deployments would withstand public, regulatory, and customer scrutiny | |
| **Agentic engineering** | We have a codified, repeatable agentic playbook | |
| **Continuous learning** | Our leadership team has been on learning journeys and reached conviction | |

**Interpretation** (first table, 17 statements — max 34):
- **0–11:** Experimenting. Stop starting pilots; run one full loop.
- **12–22:** Operationalizing. The loop works but isn't institutionalized.
- **23–34:** Rewired. Protect the reflex; retire the ceremony.

**Interpretation** (capability table, 10 statements — max 20):
- **0–6:** Not built. Capabilities are being rented, not owned.
- **7–13:** Partial. Some capabilities compound; the rest are re-bought each cycle.
- **14–20:** Built. The advantage survives the next model release.

---

## Appendix B: Glossary

**Adoption** — The degree to which the new workflow is actually used in production, measured as eligible volume running through the new path, not seat count.

**Agent** — An LLM-driven system that plans and takes multi-step actions toward an outcome. Distinct from a single LLM call.

**Agentic engineering** — The practice of building systems that perform sustained autonomous work over long periods: agentic workflows, unstructured-data ingestion, automated guardrails, and codified agentic patterns.

**Capability** — The organization's repeatable *ability* to do something, as distinct from the tool that currently does it. Capabilities transfer across technology generations and compound with use; tools do neither.

**Digital trust** — Stakeholder confidence that the organization protects consumer data, practices effective cybersecurity, offers trustworthy AI-powered products, and is transparent about AI and data usage.

**Digital savvy** — Weill, Woerner, and Shah's (MIT Sloan Management Review, 2011) term for a leadership team's understanding, developed through experience and education, of how emerging technologies will affect business success over the next decade. Organizations with digitally savvy leadership teams outperformed peers on revenue growth and valuation by over 48%; only 7% of large companies met the bar.

**Strategic flywheel** — A diagram of reinforcing causal loops by which Tech & AI capabilities compound value over time: more capability produces more data, which produces better decisions, which produces more value, which funds more capability. Industry specific, and the mechanism that separates a compounding advantage from a one-time gain.

**Economic leverage point** — The few structural points in a business model where a small change in a rate produces a large change in profit — e.g. process yield and throughput in mining, supply-chain integration in automotive.

**Era 1 / 2 / 3** — The three stages of AI capability evolution: *early wins* (point solutions), *scaling value* (priority domains reinvented end to end), and *AI enterprise* (AI embedded in the operating fabric). Companies can accelerate through an era but not skip it.

**Error-cost curve** — The relationship between the probability of an error and the cost of that error, used to decide how much human review a workflow needs.

**Cash-on-cash return** — Annual incremental EBITDA divided by one-time cash investment. The successful-transformer benchmark is 3×. The denominator must be fully loaded — including domain expert time, the evaluation harness, data pipelines, rule rewrites, and change management — or the ratio is a fiction.

**Cash accretive** — The point at which a transformation generates more cash annually than it consumes to run. Successful transformers reach this in one to two years; the speed is a function of focusing on one or a few high-potential domains rather than an enterprise-wide approach.

**Golden set** — A fixed, versioned, hand-labeled evaluation set used as a regression suite.

**Holdout group** — A random sample of volume kept on the old process to enable a counterfactual comparison.

**Metabolic rate** — Organizational throughput per unit of organizational mass. The measure of how fast an enterprise converts insight into shipped change, independent of headcount.

**Outcome owner** — The single person accountable for a workflow's business result, with authority over both the process and the technology serving it.

**Reuse dividend** — The compounding return from building common capability once on a platform and reusing it, which is why the second workflow is always cheaper and faster than the first.

**Rung** — A level on the deployment ladder, from shadow (0) to full autonomy with escalation (5).

**Shadow mode** — Running an AI system on live traffic without its output reaching the user, to observe the real distribution and error profile.

**Slow loop** — The monthly, aggregate review of failures that converts individual errors into system-level changes.

**Stage-gated investment** — Funding released against a pre-agreed business metric at each stage, rather than funding projects to completion. Prevents the perpetual pilot.

**Steady-state EBITDA** — The run-rate EBITDA a transformation sustains *after* it has absorbed the organization and the new way of working is business as usual — not a three-year peak. The successful-transformer benchmark is a 10–30% uplift, averaging 20%.

**Task vs. workflow** — A task is an atomic, contextless unit of work; a workflow is a sequence of tasks with judgment points and handoffs. Value is realized at the workflow level.

**Thin platform** — The minimum shared substrate (model access, eval runner, registry, cost dashboard) that lets many teams build independently.

**Talent density** — The concentration of capable people in a team, raised via the 70% shifts: 70%+ in-house, 70%+ doer engineers, 70%+ at higher skill levels.

**Transformation wave** — A successive push (digital → data → AI → GenAI) that builds on the capabilities the previous wave left behind. A company that starts a later wave without the earlier ones is reinventing them badly and expensively.

**Warm loop / fast loop** — The continuous ingest→reason→act→validate→learn cycle where the agent operates.

**Rewired company** — An organization that has built durable capabilities for absorbing any technology and converting it into business value at speed — making the capability itself the competitive advantage.

---

*End of manuscript. Every number attributed to a specific scenario in this book is either measured and stated as such, or explicitly marked as reconstructed/composite. Where a scenario is a composite, it is built from patterns and public reporting; treat the mechanisms as real and the specifics as illustrative.*
