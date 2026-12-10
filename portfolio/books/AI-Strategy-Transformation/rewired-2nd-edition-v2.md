# Rewired (2nd Edition) — A Working Playbook for AI Transformation

### How to actually rewire a company for AI: the theory, the operating model, the step-by-step, and the receipts

This manuscript is a working interpretation and extension of the framework in McKinsey's *Rewired* (2nd ed., Lamarre, Smaje, Levin, Singla, Sukharevsky). It uses the book's published architecture — the six core capabilities, the three eras of capability evolution, and the seven-section structure — and then adds operational depth, step-by-step playbooks, and worked examples. The company case studies referenced in the real book (DBS Bank, Freeport-McMoRan, LATAM Airlines, Toyota Motor North America) are not reproduced here; Section 7 is represented by composite scenarios, clearly labelled as such, rather than by summary of a copyrighted account.

---

## How to Use This Book

Each chapter argues a point, then shows the mechanism, then ends in a worked example — usually a company that did the thing badly first and then did it well. If you are here to act, read the example and the steps that follow it. If you are here to understand, read straight through. If you are building an internal deck or defending a proposal, the worked examples are written to be lifted directly.

Every number attributed to a scenario in this book is either measured and stated as such, or explicitly marked as reconstructed or composite. Where a scenario is a composite, it is built from patterns and public reporting; treat the mechanisms as real and the specifics as illustrative. A book that lies to you once will lose you in a boardroom.

Four entry points, depending on who you are:

| If you are... | Start here | Why |
|---|---|---|
| A **CEO / C-suite** with 12 months and a mandate | Ch. 9, The Five Sins → Ch. 10, Working With Your Top Team → Ch. 1, the Transformation Manifesto → the diagnostic at the end of it | The five sins tell you what's structurally broken; the twelve themes tell you what to do about it |
| A **CFO / board member** asked to approve the investment | Ch. 2, The Economics of Tech & AI Transformations → Ch. 15, Measuring the Outcome and Defending the Investment | The six questions boards actually ask, then the ledger that answers them honestly |
| A **business or domain leader** who has to deliver | Ch. 3, Focus on Business Domains → Ch. 11, Finding the Workflow to Rewire → Ch. 12 → Ch. 13 → Ch. 14 | The spine: pick the domain, find the workflow, evaluate it, ship it, change the rules, prove it |
| A **technology leader** building the platform | Ch. 7, the six roles → Ch. 12, the evaluation harness → Ch. 13, the deployment ladder | The platform is worthless without the operating model around it |

---

## Table of Contents

**Part I — The Premise & The Manifesto**

| Ch | Title | What you get |
|---|---|---|
| — | **Introduction: Your Guide to Rewired** | Why the 2E exists · the six core capabilities (Exhibit I.1) · the three eras (Exhibit I.2) · what the book is and isn't |
| 1 | **Your Transformation Manifesto** | The 12 defining themes with diagnostic questions and mechanisms · the 12-point self-assessment |
| 2 | **The Economics of Tech & AI Transformations** | The six questions boards ask · 20% EBITDA · ≤3 domains · 3× cash-on-cash · stage-gated investment · transformation waves |
| 3 | **Focus on Business Domains, Not Use Cases** | Why the unit of transformation is the domain · the three benefits of depth · the value-feasibility matrix · the new-business funnel |
| 4 | **What "Rewired" Actually Means** | The core thesis: the org chart changes, not just the tooling |
| 5 | **What We Mean by "Tech & AI Transformation"** | The definition, phrase by phrase, with what each one rules out · a worked transformation with a full ledger |
| 6 | **The Two Theories You Need Before You Touch Technology** | Coordination-cost theory · the level-by-level rewrite (L4→L0) · diagnostic for where you're stuck |

**Part II — The Operational Playbooks**

| Ch | Title | What you get |
|---|---|---|
| 7 | **The Operating Model — Six Roles, Not One AI Team** | Platform, AI PM, AI engineer, data engineer, domain expert, change lead · the two-loop cadence |
| 8 | **The Feedback Loop — Why Your AI Strategy Is Failing Quietly** | Fast loop vs. slow loop · the three bottleneck rules · the failure-taxonomy monthly review |

**Section One — Creating the Transformation Roadmap**

| Ch | Title | What you get |
|---|---|---|
| 9 | **The Five Sins — Why Transformations Stall Before They Start** | The C-suite scene, verbatim in structure · the five sins · the two root causes · the time-out playbook |
| 10 | **Inspired, Aligned, and Ready to Go — Working With Your Top Team** | Digital savvy (MIT: 48% outperformance, only 7% compliant) · learning journeys & the 20-hour rule · the four vision ingredients · the four rewired leader traits |

**Part II — The Operational Playbooks**

| Ch | Title | What you get |
|---|---|---|
| 11 | **Playbook 1 — Finding the Workflow to Rewire** | The seven-step workflow hunt · handoff classification · the "delete it" label |
| 12 | **Playbook 2 — Building the Evaluation Harness** | Rubric → golden set → CI → live judge → adversarial set · the sampling trap |
| 13 | **Playbook 3 — The Deployment Ladder** | Shadow → suggest → assist → auto-within-bounds → sampled audit → full auto · error-cost economics |
| 14 | **Playbook 4 — Changing the Rules of Work** | The six rules that must change: unit of work, SLA, QA, escalation, expert role, comp |
| 15 | **Playbook 5 — Measuring the Outcome and Defending the Investment** | The full ledger · the counterfactual holdout · when a headline metric should get worse |

**Part III — Anti-Patterns, the Long Game, and Getting Started**

| Ch | Title | What you get |
|---|---|---|
| 16 | **Eight Ways to Fail** | The chatbot graveyard · the demo-to-prod cliff · the shadow AI policy · and six more, each with the tell and the fix |
| 17 | **The Long Game — Building the Reflex** | The three-stage maturity trajectory · why the central team must shrink · rotating people through the loop |
| 18 | **A 90-Day Starter Plan** | Week-by-week plan · the three things most likely to be skipped |
| A | **Appendix A — Diagnostic in One Page** | 17 statements + 10 capability statements, scored |
| B | **Appendix B — Glossary** | The terms used throughout |

---

# Part I — The Premise & The Manifesto

## Introduction: Your Guide to Rewired

When we wrote the first edition, GenAI had just broken into the public consciousness and agentic AI was a glimmer in someone's eye. These technologies have roared to the top of the corporate agenda since then, forcing companies to come to terms with a fresh wave of change.

That was the opening of the first edition. It has aged well, but it now reads as a description of where the market was three years ago rather than where it is.

### Why this second edition exists

Two forces drove the update.

Force one: agentic AI introduced new capability requirements. The first edition assumed AI would largely support work at the margins — assist a decision, draft a document, summarize a report. Agentic AI changes the unit of work. When a system can plan, call tools, read unstructured input, and act across systems, the capability requirements shift from "use AI" to "build and operate agentic workflows," and from "structured data" to "unstructured data integration." These are not incremental upgrades to existing practices; they are new practices.

Force two: managerial expectations moved. Leaders are now expected to be able to reimagine the business with technology, not merely sponsor it. And the depth of organizational change demanded has increased, because faster innovation cycles require faster decision-making, which requires an operating model that can move. A leadership team that could in 2022 approve a transformation program now has to run one.

All told, in the real book 40% of the second edition is entirely new and another 25% substantially expanded. The field moved that fast in three years.

### What the book is not about

Three exclusions, stated early because they determine everything that follows.

It is not about tool adoption. Rewired is not about the broad adoption of AI tools in employees' day-to-day work. That is important, and it quickly becomes table stakes. Tool adoption is a hygiene factor: necessary, cheap to copy, and worth nothing as a differentiator.

It is not about technology for technology's sake. We deliberately spend little time describing specific tools or algorithms. The subject is how technology, particularly AI, gets applied to create meaningful performance improvement.

It is not a catalog of use cases. The question is not "what can AI do?" It is "where do leaders decide to apply technology for maximum value, and how do they build, scale, and sustain those solutions so the value actually shows up in performance?"

And the boundary of the whole enterprise is set by one distinction: competitive advantage comes from reimagining core business processes, products, and services end to end with AI systems developed and embedded at the core. Not from adopting tools.

### The Rewired enterprise: six core capabilities

The first edition described six core capabilities required for enterprises to outcompete in a Tech & AI world (Exhibit I.1). That insight is unchanged. Companies must be strong across all six to win. What has changed is what "good" looks like within each, which is the "timely" half of "timeless and timely."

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

Read it this way. Value alignment sits on top because it decides where to play. The other three are the delivery capacity, and you need all four. A company strong in only one has a specific, diagnosable failure: strong value alignment without delivery capability produces good plans that never ship, and strong delivery without value alignment produces impressive capability pointed at the wrong problem.

The six capabilities, and the six sections of the real book that develop them:

| # | Capability | What it must master | Book section |
|---|---|---|---|
| 1 | **Value alignment & roadmap** | Inspiring and aligning the top team; focusing investment on a small number of high-impact business domains; keeping domain reimagination in senior business leaders' hands | **Section 1** — Creating the Transformation Roadmap |
| 2 | **Talent bench** | Attracting and growing tech talent; building tech-capable senior business leaders; transforming IT talent; skills-based talent systems; human–agent collaboration | **Section 2** — Building Your Talent Bench |
| 3 | **Operating model** | Structure (who owns what), management systems (how decisions are made), processes (how work flows), talent (which skills go where), culture (what guides behavior) | **Section 3** — An Operating Model That Outruns the Competition |
| 4 | **Technology & data platforms** | Platform architecture, modern engineering practices, build-once-reuse, the shift from copilots to autonomous agent factories, building agentic systems | **Section 4** — Technology for Speed and Distributed Innovation |
| 5 | **Data everywhere** | Modern data architecture, productization of data, federated governance, unstructured data for GenAI/agentic, automated data protection in an LLM world, data as a strategic asset class | **Section 5** — Embedding Data Everywhere |
| 6 | **Adoption & scaling** | Adoption at domain level (end users in solution design, reconfiguring surrounding processes), scaling at enterprise level (modular architecture, field deployment), engineering digital trust, course-correcting stalled momentum | **Section 6** — Adoption and Scaling — Your Force Multipliers |

Why the framework endures: the six capabilities describe what an organization must master to absorb any new technology and consistently turn it into business value. That is a statement about organizational structure, not about any particular technology, which is why it survived three years of radical change in what the technology can do. Companies that historically led their industries in the strategic use of technology tend to lead again in the AI era, because they are the ones with the capabilities to absorb it fastest.

### Evolution of Rewired capabilities: three eras

What evolves is not the framework but the frontier of best practice within each capability (Exhibit I.2).

| Era | What it is | The dominant practice | Status |
|---|---|---|---|
| **1. Early wins** | Established companies experiment with modern tech and deliver initial point-solution successes | Bolt AI onto existing workflows | Well understood; where most companies are |
| **2. Scaling value** | Realizing full Tech & AI potential by reinventing a **small number of priority business domains end to end** | Rebuild the domain, not the task | Practices well understood, **far from widely mastered** |
| **3. AI enterprise** | AI embedded in the operating fabric of the enterprise — synchronized across functions, systems, and time horizons | Redesign the operating model itself | Only beginning to take shape; **no organization has fully realized it yet** |

The rule that matters: companies can accelerate their way through an era but not skip over it.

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

Why skipping is the most common failure: the three eras are a prerequisite stack, not a menu. Era 1 capabilities, experimenting and delivering point solutions, build on Era 2 capabilities, reinventing domains end to end, which build on Era 3 capabilities, running an AI-native enterprise. A company that jumps from Era 1 straight to attempting Era 3 does not accelerate; it breaks. And because the failure looks like a technology failure rather than a sequencing failure, the organization draws the wrong conclusion and stops.

The compounding mechanism is the same idea seen from the other side. Each era's capability stack is the prerequisite for the next, so the value of time spent in an era is not linear; it is the thing that makes the next era faster. This is why companies that historically led their industries in the strategic use of technology tend to lead again in the AI era: they are not smarter about AI, they are faster at absorbing it, because they already have the capabilities that make absorption cheap.

| Capability | Era 1: Early wins | Era 2: Scaling value | Era 3: AI enterprise |
|---|---|---|---|
| **Roadmap** | Ad hoc use-case scanning | Portfolio of domain transformations, CEO-sponsored | Domains reimagined continuously, not in programs |
| **Talent** | Hiring AI specialists | Tech-capable business leaders at scale | Human–agent teams as the default unit of delivery |
| **Operating model** | Central AI team, additive to the org | Dedicated domain teams owning end-to-end outcomes | Dynamic, continuously reallocated across domains |
| **Technology & data** | Copilots and assistants | Agentic workflows in production | Agent factories; software output up ~20× for same budget |
| **Data** | Dashboards and self-serve BI | Productized, discoverable, governed data products | Data as a continuously enriched strategic asset class |
| **Adoption & scaling** | Pilot-to-prod in one domain | Replicating across markets/factories | Embedded in the operating fabric, self-scaling |

**The opening thesis of the second edition, made concrete.** Consider the difference between *assist* and *embed*:

- Assist: AI supports work at the margins. A planner gets a suggestion, a nurse gets a summary. The workflow is unchanged; a tool sits beside it.
- Embed: planning, execution, exception handling, and operational decision-making are continuously synchronized across functions, systems, and time horizons. This is not science fiction. It is the emerging reality in hospitals, airlines, banks, manufacturing plants, and retail networks.

And the second-order effect is what makes the S-curve argument concrete: imagine what becomes possible with twenty times more software development output for the same budget. Digital products, services, and business models that were once uneconomical, or simply impossible, suddenly come within reach. That is not a linear improvement in efficiency; it is a change in the frontier of what the business can be.

### About this second edition

Rewired was intended from the outset as a living, open-source book, periodically updated as the field evolves. The second edition was an unusual exercise: the field changed faster than the drafting cycle could absorb.

The evidence base also expanded. Over the past three years, continued methodological study drew on experience from roughly 200 companies, with deep dives into about 20 across industries that are world-class at generating game-changing value with AI. Those companies define the current frontier of best practice.

What this book is: a working manual of the tools leaders actually use. Decision frameworks, operating model designs, technology and data architectures, checklists, and resourcing models drawn from real transformations.

Who it is for: leaders accountable for results. CEOs and C-suite executives, whose active leadership is essential; business and functional leaders turning technology into measurable performance gains; and executives and board directors who feel the weight of responsibility but not yet the comfort of fluency with technology. It does not aim to turn leaders into technologists. It equips them to ask the right questions, make the right trade-offs, and lead with conviction in an AI-driven world.

How to use it: it follows the natural arc of a Tech & AI transformation, from setting direction to scaling impact. Each section is also self-contained, so readers can return to the capabilities most relevant to their role or challenge. This is a book to be used, not just read.

### The closing note

How companies harness technology to create sustainable competitive advantage is one of the defining leadership challenges of our time. It's not a program with an end date. It is a permanent shift in how value is created, how work gets done, and how organizations learn and adapt.

Accepting that reality changes the nature of leadership: from overseeing projects to continuously shaping an enterprise for speed, scale, and reinvention.

To borrow Jeff Bezos's phrase — it is still day one for your Tech & AI transformation. The opportunity is vast. So is the responsibility.

### How this manuscript maps onto the book's six sections

This manuscript develops the six capabilities in a different order and at a different depth than the published book. Here is the mapping, so you can navigate to the part you need:

| Real book section | This manuscript | Depth here |
|---|---|---|
| — | **Introduction: Your Guide to Rewired** | The framing: why the 2E exists, the six capabilities (Exhibit I.1), the three eras (Exhibit I.2) |
| — | **Ch. 1 — Your Transformation Manifesto** | The 12 defining themes, each with its diagnostic question and the mechanism behind it |
| — | **Ch. 2 — The Economics of Tech & AI Transformations** | The six questions boards ask · 20% EBITDA · ≤3 domains · 3× cash-on-cash · stage-gated investment · transformation waves · TSR outperformance |
| **Section 1** — Transformation Roadmap | **Ch. 9** (five sins, time-out), **Ch. 10** (top team: learning journeys, vision, four traits), **Ch. 2** (economics), **Ch. 3** (domains, not use cases), **Ch. 5** (definition), **Ch. 6** (two theories), **Ch. 11** (finding the workflow) | Deep — includes domain selection, workflow selection criteria for agentic automation |
| **Section 2** — Talent Bench | **Ch. 1** (themes 4–5: leadership capability, 70% shifts), **Ch. 7** (six roles) | Moderate — the manifesto carries the thesis; full talent-bench mechanics (hiring, skills-based systems) are not developed |
| **Section 3** — Operating Model | **Ch. 6** (level-by-level rewrite), **Ch. 7** (six roles), **Ch. 14** (rules of work) | Deep — this is the manuscript's strongest section |
| **Section 4** — Technology & Data Platforms | **Ch. 1** (themes 7, 11), **Ch. 12** (eval harness), **Ch. 13** (deployment ladder) | Moderate — covers agentic construction and platform-as-asset; full platform architecture not developed |
| **Section 5** — Embedding Data Everywhere | **Ch. 1** (theme 8), **Ch. 8** (feedback loop) | Thin — data architecture, productization, and federated governance are not developed |
| **Section 6** — Adoption & Scaling | **Ch. 1** (themes 9, 10), **Ch. 13** (ladder), **Ch. 14** (rules), **Ch. 15** (measurement) | Deep |
| **Section 7** — Journey Stories | Composite scenarios throughout | Not reproduced — see provenance note |

---

## Chapter 1: Your Transformation Manifesto

*A letter to CEOs, senior executives, technology and AI practitioners, business leaders, and board directors.*

The companies that are truly innovating with AI are doing something very different: they conceptualize and develop AI systems that reshape their products, services, core business processes, and organizational systems. In doing so, they create competitive advantage.

These leading companies — many profiled in the second edition of *Rewired* — are already realizing game-changing results. Their advantage does not come from the tech they use; those tools are broadly available. Their advantage comes from how, and how fast, they apply technology to solving real business problems at scale.

This chapter is the Transformation Manifesto: the defining themes that separate companies successfully transforming their business with technology and AI from the rest. Each theme ends with a question — because a theme you can't answer is a theme you haven't decided.

---

### Technology alone doesn't create advantage

Who are the early winners at AI? The same companies that have been winning before, by building capabilities that allow them to harness any technology effectively. We call them rewired companies. When these new capabilities are built — and they take time to build — the company accelerates its business transformation with technology and outperforms. The capabilities become the competitive advantage. (Section One)

Are you building enduring capabilities for the journey — or merely delivering one-off solutions?

The mechanism is simple. Technology is a rental. Capabilities are an asset. A rental stops paying the moment a competitor rents the same thing on the same day. This is the difference between an AI program and a transformation, and it is why the six-capability framework in the Introduction endures while the technology beneath it changes every eighteen months.

This compounds, because each era's capabilities are the prerequisite for the next (see the three eras table above). A company with Era 1 capabilities can absorb a new platform quickly — that is why historically tech-strong companies lead again in the AI era. A company without them does not just fall behind; it concludes the technology doesn't work, because it tried to skip an era.

In practice, the rewired company doesn't ask "what should we use AI for?" It asks "which capability, if we had it, would change our business model?" — and then builds the capability.

---

### Focus on your economic leverage points

Economic leverage points are your best focal points. Any business model has a few key economic leverage points that provide the biggest impact when improved with AI. In mining, process yield and throughput is a key economic leverage point — and that's where Freeport-McMoRan achieved game-changing impact. In automotive, supply-chain integration is a key leverage point — and that's where Toyota Motor North America had its AI breakthrough.

Most companies have long lists of scattered use cases. Successful ones focus on achieving deep business transformation in the few areas that strategically matter. That's where they double down to build AI systems. (Section One)

Have you disproportionately focused your AI efforts on your economic leverage points?

To find yours, look for the places where a small change in a rate produces a large change in profit. These levers are structural, not functional. Yield is one, and it shows up in mining, manufacturing, and pharma: AI on process data finds the conditions that produce good output and the ones that waste it. Throughput is another, showing up in logistics, plants, and service operations, where AI removes the coordination waits — the gap between work finished and work done. Supply-chain integration appears in automotive, retail, and electronics, where AI closes the loop between demand signal and replenishment decision. Asset utilization is the airline, hospital, and fleet lever, where AI matches capacity to demand in real time instead of forecasting it. And cycle time is the banking, insurance, and claims lever, where AI collapses the approval chain (see Chapter 14).

The discipline matters as much as the identification. A long use-case list is a symptom of not having chosen. The rewired company picks one to three domains and reinvents them end to end. A use-case list of 40 items is not a portfolio; it's a way of avoiding a decision.

---

### If the value doesn't move the business, you're getting it wrong

We studied the impact achieved by 20 companies across industries that have proven themselves to be leaders in AI. On average, their technology- and AI-driven business transformations delivered a 20% EBITDA uplift, reached breakeven in 1–2 years, and generated $3 of incremental EBITDA for every $1 invested.

These companies concentrated their efforts on one to three business domains, deeply reinventing them with AI. That required creative problem solving, coordinated use of tech and non-tech levers, maniacal focus on the customers/users, and clear accountability for the business KPIs that mattered most. They made substantial, stage-gated investments and still continue to improve and stay ahead. (Section One)

Will your business transformation plan result in game-changing value — or will the wins be incremental?

Read the $3:1 carefully. It is a return figure, which means it already nets out the costs that usually get omitted — the eval effort, the supervision, the integration work, the rule rewrites, the time to build the capability. Chapter 15's full-ledger method is how you compute the $3 rather than a flattering variant of it. The companies that hit 3:1 did not skip the ledger; they did it and still cleared the bar.

"Stage-gated" is doing real work in that sentence. Not "funded indefinitely." Not "funded until proven." Stage-gated means: fund a stage, measure against a pre-agreed business metric, and release the next stage's money or kill it. The failure mode this prevents is the pilot that runs for three years because nobody was ever going to say no.

The range of 1–2 years to breakeven is a signal in both directions. Faster implies the investment was too small to matter or the scope was trivial. Slower implies the domain wasn't actually reinvented. If you can't name the stage gates and their business metrics, you don't have a transformation plan — you have a wish.

Go deeper. These four numbers are the headline, not the argument. Chapter 2 works through the six questions behind them — the composition of the benefit (three domains or fewer), the return measurement (cash-on-cash, and what the denominator must include), the transformation waves, and why the stage-gated investment model is the structural difference between a Tech & AI transformation and an ERP program.

---

### Build the Tech & AI muscle of your senior business leaders

Building the Tech & AI muscle of your senior business leaders should be a top priority. We don't have a single success story where senior business leaders were not in the driver's seat. IT leaders can support, of course, but it is business leaders who need to drive the transformation.

At leading companies, they actively own the tech agenda — from defining how the business will be reimagined with technology, to steering solution development, to ensuring value delivery. These leaders — usually one to three levels below the CEO — combine deep business domain expertise with technology, data, and AI know-how that makes them formidable business transformers. (Section Two)

Are your senior business leaders tech- and AI-capable?

The CEO cannot delegate this. The rewiring decisions — rewriting an SLA, deleting an approval step, moving an escalation threshold, changing a comp plan, retiring a role — redistribute authority and cost. A CEO can delegate the building. They cannot delegate the decision rights. But they can delegate the muscle, and they must.

"Tech-capable" needs a testable definition, since "AI literate" is not a testable thing. Ask a senior leader to explain what the model can and cannot do in their domain without hype, and the answer will reveal whether they can describe where their agent will fail. Ask them to name the economic leverage point in their function, and where a 1% rate change hits the P&L. Ask them to push back on a business case built on adoption metrics — "what if the agent is 91% accurate — what happens to our cost?" Ask what they would enrich and why, and you learn whether they reason about data as an asset rather than a pipe. Ask them to judge whether a proposal is a capability or a tool — "would this survive the next model release?" And ask them to make a trade-off call between experience and unit cost, naming the decision they'd make and who would own it.

The deeper mechanism is that human roles shift up the value stack. As AI agents take on more of the coordination, execution, and routine decision-making work, engineers spend less time on routine coding and more on designing architecture, workflows, constraints, and quality controls. Business and solution leaders focus less on task management and more on setting objectives, defining success metrics, and making trade-offs.

The result is fewer people doing higher-leverage work, with clearer accountability and faster learning loops. That is what we're observing in the first agentic deployments. How quickly this transition happens remains uncertain. But one thing is becoming clear: your talent density matters.

---

### Talent density and the 70% shifts

Every Tech & AI transformation is a people transformation. Leading companies increase their tech talent density by following what we call the 70% shifts: 70% or more of talent should be in-house; 70% or more of them should be "doer" engineers who build great software-based solutions; and 70% or more of them should be at higher skill levels, competent or expert.

This produces small, highly skilled teams that outperform large armies of lower-skilled staff.

On the business side, leaders evolve into domain and solution owners, accountable for outcomes and leading cross-functional agile teams. Leading companies have largely completed this transition, which results in higher talent density and much tighter business ownership.

Do you have enough talent density to pull off this transition to a Tech & AI–capable company?

The three 70% shifts are a diagnostic, not an aspiration — measure each today. For the in-house shift, count the share of tech capability delivered by employees rather than by contractors and SIs; 40–60% in-house is typical at most large firms, and a large offshore or consultancy dependency is the tell. For the doer shift, ask what share of technical headcount actually ships rather than manages, architects, or staff-engineers; often it is 30–50%, with the rest overhead. For the high-skill shift, look at the shape of the pyramid: a wide junior base is a cost structure, not a capability.

Small and skilled beats large and mediocre, and not for cost reasons. They are about decision latency. A small senior team with clear ownership resolves disagreements in hours; a large junior-heavy team resolves them in quarters. Chapter 6's coordination-cost formula makes the same point from the other direction: every additional party multiplies the handoff cost.

Watch for the retention trap along the way. "Doer" is a label that flatters on an org chart and ranks below management in most promotion ladders. If doer engineers can't advance without becoming managers, the 70% shift is a headcount plan, not a career path — and the best people leave. This is a compensation-structure problem, and it is the most common way the 70% shifts quietly fail.

---

### Speed is the defining organizational advantage

We are in an innovation race among companies with access to the same technologies. Companies win that race when their operating model redeploys resources more rapidly to important opportunities, empowers teams to act without excessive dependencies, and reduces the latency from insight to decision, and from decision to action.

Speed requires embedding engineering and other functional talent directly in the business, maximizing technology and data reuse through platforms, and governing with clear business outcomes and sustained funding tied to results, not projects.

This shortens cycle times dramatically. Without it, no company can truly innovate with Tech & AI at scale; they will simply be too slow. (Section Three)

What are you doing to increase the metabolic rate of your organization?

"Metabolic rate" is the right metaphor. Not size, not headcount — throughput per unit of organizational mass. Two organizations with identical headcount and budget can differ 10× in how fast they convert insight into shipped change. The difference is structural, and it is entirely a Section Three (operating model) question.

Most leaders measure cycle time as development cycle time. The real latency is upstream of that. Getting from an insight to a decision being made takes weeks to months, and the fix is decision rights (Chapter 6, Chapter 14). Getting from a decision to released funding takes weeks to months, and the fix is stage gates tied to business metrics. Getting from funding to an empowered team takes months, and the fix is to embed rather than staff (Chapter 7). Getting from a team to its first shipped increment takes days to weeks, and the fix is platform reuse (Section 4). And getting from shipped to adopted takes weeks to months, and the fix is adjacent process reconfiguration (Chapter 14).

Notice that last step. The final step is usually the longest, and it is usually the one nobody owns, because it belongs to no team: the AI team shipped it, but the receiving process still works the old way. Chapter 13's example — a predictive-maintenance model that never fires because scheduling is still calendar-based — is the canonical version of this failure.

The funding clause deserves emphasis. "Sustained funding tied to results, not projects." Project funding rewards starting projects; outcome funding rewards finishing them. A company that funds projects will have a portfolio of started things and almost no portfolio of finished things.

---

### Tech platforms are strategic assets

Platforms determine a company's execution speed, drive down its unit costs through reuse, get technology and data into the hands of the people that need them, and enable AI to scale, responsibly.

Leading companies manage their platforms strategically with dedicated teams, roadmaps, budget, target service levels, and users whose needs shape how the platform evolves. As a senior executive, understanding your technical architecture, the latitude it gives you, and how it drives competitive differentiation is now as essential to leading a modern company as knowing your P&L. (Section Four)

Are platforms discussed as strategic assets — and are they holding you back?

A platform is a strategic asset when every new workflow gets faster because the platform already solved the common parts — the reuse dividend, and the reason the second workflow is always cheaper than the first — when unit cost falls with volume rather than rising, when the people who need the platform can get it themselves without a ticket to a central team, and when its roadmap is set by user need rather than by the platform team's taste. A platform is a liability when it is a project people must fight, when every new team rebuilds what already exists, or when its roadmap serves the platform team rather than the business.

This is a Section Four question for the C-suite. The platform team's cost is visible and its value is deferred. Left alone, every platform gets cut. The explicit job of the C-suite is to protect the reuse dividend — which means saying "no" to a new bespoke build even when the bespoke build is faster this quarter. That's a business trade, made at the business level. It cannot be delegated to the platform team, who will always prefer to be agreeable.

The point about latitude is the non-obvious one. Architectural decisions made now constrain what you can build for the next three years. That is a strategic decision wearing an engineering costume, and it belongs in a board discussion, not a design review.

---

### Make data easy to consume, and enrich it for advantage

As David Baker, the 2024 Nobel Prize winner in chemistry, observed when reflecting on recent breakthroughs: "AI needs masses of high-quality data to be useful … ."

Without good data, AI breakthroughs are impossible. Yet in most organizations, data often still acts as the constraining factor.

Scaling AI starts by productizing data — making it easy to discover, access, and consume across many AI-powered applications. That requires investments in building data products. Over time, the game shifts to data enrichment, deepening its quality, context, and uniqueness for sustained performance gains with AI.

In rewired organizations, data is a business-owned performance asset. (Section Five)

Can your teams easily consume data — or are they still wrangling it?

"Business-owned" is the load-bearing phrase, and it is the governance decision. Federated governance — business accountability for data, enterprise-wide consistency — is the model that makes this work. Centralized ownership produces data that is well-governed and irrelevant; business ownership with federated standards produces data that is relevant and consistent. Neither alone works.

"Still wrangling it" is the tell. If a team building an AI application spends more time on data plumbing than on the application, you do not have a data platform — you have a data warehouse with a help desk. The measure is time-to-first-value for a new AI workflow, and the target is days, not quarters.

Enrichment is the compounding part. A data product that is consumed stays accurate, because consumption is a feedback signal. A data product that is published and forgotten decays. And the enrichment that matters most for AI is not "more data" — it's more context: the structured relationships, the policy versions, the prior decisions. That is what separates a system that can answer from one that can reason.

---

### Design for adoption and build for scale

AI systems create value only when they are adopted and scaled. That may sound obvious, yet it remains one of the hardest challenges.

Adoption often fails because adjacent upstream and downstream processes are left unchanged. An AI solution may predict equipment failures days in advance, but if maintenance still follows calendar-based scheduling, nothing happens.

Scaling is a different, but equally difficult, challenge. Expanding AI solutions quickly and economically across markets, factories, customer segments, or product lines requires modular solution architectures and a well-choreographed "dance" between central teams and the receiving units. These considerations — including required investments and run costs — must be addressed up front, not retrofitted later. (Section Six)

Can your organization repeatedly adopt and scale AI? Or are you still relying on isolated heroics?

The upstream/downstream insight is the one most organizations have never been told. The AI project succeeds and the business outcome is zero, because the workflow on either side of it did not change. Chapter 14 is the whole of Section Six's adoption argument in practice: the SLA, the escalation threshold, the QA model, the compensation — the rules, not the model.

"Isolated heroics" is the failure state. When scaling depends on a particular person who knows how to make it work, you have not built a capability — you have built a dependency that will leave. The rewired org scales because the template scales: Chapter 17's "the second workflow is faster than the first" is the same idea as the platform's reuse dividend, applied to delivery.

"Addressed up front, not retrofitted later" is where the modular architecture earns its keep. A solution built for one market, with the market's specifics hard-coded, cannot be reused. A solution built as a configurable module with a thin market-specific adapter can. The difference is a few weeks of design effort versus a rewrite per market — which is the difference between 3:1 and 1:1 on the ledger.

---

### No trust, no right to deploy AI

When AI systems fail, they challenge trust with customers, regulators, employees, partners, and society at large. Digital trust is gained when stakeholders have confidence that as an organization you protect consumer data, enact effective cybersecurity, offer trustworthy AI-powered products and services, and provide transparency around AI and data usage.

The challenges are only increasing with the expansion of agentic technologies. This requires spending much more time testing agentic systems and automating risk controls in the flow of use. It's a fast-moving space, and the excitement for agentic AI may be getting ahead of companies' ability to manage the more complex risks associated with the technology. (Section Six)

Would your AI deployments withstand public, regulatory, and customer scrutiny today?

The specific agentic risk change is worth naming. A chatbot that says something wrong is a reputational incident. An agent that acts on a wrong answer is a transaction — it moved money, changed a record, filed a form, sent a message to a customer. The controls have to move from reviewing the output to governing the action: what the agent is permitted to do, with what authority, at what value threshold, with what approval, and with what reversibility.

This is a Section Six problem, not a Section Four problem. Engineering can build the guardrails. But deciding which actions require human approval is a business risk decision — a balance of exposure against throughput — and it belongs to the accountable executive.

Have one concrete trust artifact ready before you need it: for each agentic deployment, can you produce, on request, a complete reconstructable record — inputs, retrieved context, model and version, prompt version, tool calls, decisions, and the human disposition — for any decision the system made in the last 12 months? If not, you do not have the right to deploy agentic AI in any regulated context. This is the Chapter 13 audit trail, and it is a precondition, not a nice-to-have.

---

### Agentic engineering is the next capability to master

Foundation models are now capable of sustained, autonomous work over long periods, making it possible to build complex agentic workflows. Nowhere is this more evident than in software development, where the productivity gains have been remarkable.

Leading companies are moving quickly to master agentic engineering. They are ingesting unstructured data, extending their AI platforms with agentic capabilities, automating guardrails and controls, and rapidly experimenting to codify what works into a repeatable agentic playbook.

We've seen this pattern before. Rewired leaders consistently absorb new technologies faster because they've built the underlying capabilities to do so. The others need a serious catch-up plan. (Section Four)

Will agentic workflows be your next engineering advantage — or your next catch-up problem?

The 20× software number is worth being precise about. It does not mean every team ships 20× more code. It means the cost of producing a working software increment falls so far that entirely new categories of product become economic — internal tools nobody could justify before, per-customer variants previously impossible, business models where software was previously the bottleneck rather than a cost.

This changes the competitive question. If software output is 20× cheaper, then software stops being a scarce input and becomes a nearly-free input. The scarce things become: data, distribution, trust, and the ability to reimagine the business. Which is exactly why *Rewired* is about capabilities and not tools.

"Codify what works into a repeatable agentic playbook" is the underrated clause. The leading companies are not building one great agent; they are building a way of building agents — the pattern, the guardrail library, the eval harness, the templates. That is the same reuse dividend as the platform, applied to the new thing. The moment agentic patterns stop being codified, every new agentic workflow becomes a bespoke research project, and speed collapses.

The catch-up plan for everyone else is unglamorous and specific: get unstructured data ingested and accessible; extend your platform with agentic primitives rather than bolting agents on; automate guardrails in the flow of use; codify patterns into a playbook; and put it in the hands of domain teams with the six roles of Chapter 7.

---

### Relearn like your business depends on it

One of the reasons we love working in this space is it's constantly changing. The half-life of knowledge and skills is shortening as innovation accelerates. The organizations that learn, unlearn, and relearn fastest have the advantage.

Taking your leadership team on learning journeys is the most important thing a CEO can do to effectively accelerate business transformation with AI. Through these journeys — as we have observed numerous times — the top team will reach the point of conviction when both the strategic opportunity and how to transform become clear. At that point, every C-suite leader understands their role and the transformation truly accelerates. (Section One)

Becoming a successful leader in this era starts with committing to continuous learning — are you personally investing enough in your own learning?

This is the one theme in the manifesto that cannot be delegated. Every other theme can be assigned to someone — you can appoint an owner for the platform, the data strategy, the talent bench. This one cannot. A CEO who does not personally understand what agentic AI can and cannot do cannot judge the proposals arriving in their inbox, and will either rubber-stamp a bad plan or block a good one for the wrong reason.

"Point of conviction" is the operative phrase. Not agreement — conviction. A leadership team that agrees about AI in the abstract will not change any rules, because nothing is at stake. A team that has seen what it looks like in their own company — visited a rewired operation, watched an agent handle a real case, seen the P&L line move — will. Conviction is built by exposure to reality, not by reading about it. This is why the learning journey must be a journey and not a webinar: the point is to see the thing working, in your own context, with your own people.

The unlearn step is the hard one. Learning is comfortable. Unlearning is not — it requires sitting with "the thing I was confident about for twenty years is now wrong," and most leadership teams skip it because it feels like weakness in the room. Organizations that skip it are the ones still running Era 1 practices in an Era 3 world.

One concrete format works well: a leadership off-site where each C-suite member owns one business domain, spends a day with the team that has already rewired a workflow in that domain, and then presents what changed — the metrics, the rules that were rewritten, and the one thing they'd do differently. The presentation is the proof of learning. Then the top team decides which domains to rewire next, which is the Section One roadmap decision, now made by people who have seen it happen.

---

### Using the manifesto as a diagnostic

Twelve themes, each with a diagnostic question. Rate each 0–3 (not done / partially / mostly / done), then read the pattern.

The themes run in a specific order, and each maps to a section of the book that develops it further. Theme one is enduring capabilities, not one-off solutions, in Section 1. Theme two is focus on economic leverage points, also in Section 1. Theme three is value that moves the business — the 3:1 return and the 20% EBITDA uplift — again in Section 1. Theme four is tech-capable senior business leaders, in Section 2, and theme five is talent density and the 70% shifts, also in Section 2. Theme six is speed and metabolic rate, in Section 3. Theme seven is platforms as strategic assets, in Section 4, and theme eight is data as a productized, enriched, business-owned asset, in Section 5. Theme nine is design for adoption and build for scale, in Section 6, and theme ten is digital trust engineered into AI systems, also in Section 6. Theme eleven is agentic engineering, in Section 4. Theme twelve is (re)learn — leadership learning journeys — back in Section 1.

How to read the result. If themes one through three score low, you have an AI program rather than a transformation, and that is where to start. If themes four and five score low, your leadership team cannot steer the tech agenda, and the business will own the outcomes regardless of what IT builds. If theme six is low, speed is your binding constraint, and it is an operating model problem rather than a technology problem. If themes seven and eight are low, you will build every AI workflow from scratch and never reach the reuse dividend. If theme nine is low, you will ship pilots that never change a business outcome; see Chapter 14. And if theme twelve is low, everything else is capped, because conviction is what converts capability into motion.

One caution on the aggregate. Don't average the twelve. A rewired company is not one that scores 2.5 on everything; it's one that is strong on a few and explicitly weak on the rest, in a way it knows about. Average the spread, not the level. The highest-leverage thing you can do is identify your lowest-scoring theme and fix that one in the next quarter.

---

## Chapter 2: The Economics of Tech & AI Transformations

### The softball question

Take the story of two global automotive OEMs. Company A's Tech & AI transformation has delivered more than 20% bottom-line improvement in three years, while Company B's has delivered just 1–2% in the same time frame. Both companies are happy with their plans.

Which company is really transforming?

That's what we'd call a "softball" question, because the answer is obvious. But this scenario highlights a core challenge when pursuing a Tech & AI transformation: figuring out what's possible in the next three years and whether the effort is worth it. This is absolutely crucial for a few reasons.

First, no conviction means no commitment. There is growing and generally healthy skepticism about the potential of artificial intelligence in companies. Without a belief that there is meaningful and achievable value at stake, there will be no conviction about the value of AI. And without conviction, the commitment to change slowly evaporates.

Second, no payback means no investments. While the transformation will not be complete in three years, it had better deliver meaningful results in that time frame. It's hard for any management team to sustain years of high-level investments without results.

Third, no business case means no alignment. Quantifying and articulating the value in a business case — and the trade-offs required — help leaders align on where to invest and whom to hold accountable. Without this, the company starts investing in too many places without sufficient weight and leadership alignment behind anything.

Our experience and analysis show that an overwhelming number of companies are getting unimpressive returns from their AI investments. The math is unforgiving and it underscores the skepticism that many boards and top teams have in making the level of investment necessary for successful Tech & AI transformations.

A small number of companies, however, have shown it is worth it. We studied 20 of them in depth to unpack the specifics of what economic success looks like and what drives it. We've gone into detail with four of them — Toyota Motor North America, Freeport-McMoRan, LATAM Airlines, and DBS Bank — as case studies in Section Seven, and have featured many of the rest as case examples throughout the book.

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

**Note on provenance.** This chapter's structure, questions, and headline findings follow the published second edition. The supporting figures (Company A vs. B, the 20-company study) are the book's own. Where this manuscript adds operational interpretation — the ledger method, the stage-gate mechanics, the diagnostic tables — those are mine, and they are marked as such.

---

### Can a Tech & AI transformation materially improve my bottom line?

Yes. We looked at the steady-state EBITDA achieved by these transformations after three years as a percentage of the EBITDA of the company. If the transformation was focused on a particular division or business unit, we focused our analysis at that level.

The companies in our sample improved their EBITDA by 10–30%, with an average of 20%.

**EXHIBIT 2.1 — The economics of Tech & AI transformations across 20 companies.** Three bar charts: EBITDA uplift, time to cash-accretive, and cash-on-cash return, each with benchmark notes.

The critical detail is "steady state after three years." This is not a three-year peak. It is the run-rate once the transformation has absorbed the org and the new way of working is business as usual. The 1–2% company in the softball question is not slow — they are measuring at the wrong moment, or they are measuring a company that never actually changed.

What "10–30%" means as a target is worth being precise about. If your company runs at 20% EBITDA margin, a 20% EBITDA uplift means margin goes to roughly 24% — not that you add 20 points. The uplift is measured against your own baseline, which is the only comparison that means anything.

---

### What was the composition of these benefits?

Two-thirds of the companies achieved this level of impact focusing on three business domains or less.

This finding is critically important. Focusing on the domains with the most potential and investing behind them pays off. A domain is a complete end-to-end business process — not a function, not a task, not a use case.

Take the example of Toyota. Their focus on the end-to-end supply chain led them to develop AI models to optimize many interrelated business decisions — from demand forecasting to inventory management to promotional programs — driving 30% improvements in profits.

The leading companies we analyzed never approach these domain transformations by pushing a single technology lever. They start by defining the problem to be solved, and from there they design solutions and select the best underlying technologies.

Toyota's supply chain shows the shape of it. ML engines to optimize forecasting gave them a better demand signal. AI agents embedded in discrete workflows simplified and augmented the planners' job. Digital workflows brought supply chain transparency to the dealer network and to customers. Three technologies, one domain. That is the shape of the thing. Note what it is not: three technologies deployed across three departments.

The single-lever trap is seductive for a reason. A tech leader can deliver a single lever well. Defining a domain and reinventing it end to end requires a business leader, because it crosses functional boundaries and changes how several teams work. If your transformation is owned by tech, it will look like the first technology alone. If it's owned by the business, it looks like all three.

---

### How long does it take to be cash accretive?

Companies we analyzed became cash positive in one to two years on average.

Those that achieved faster cash breakeven points focused on one or a few high-potential domains. Those that had a longer payback period took more of an enterprise-wide approach.

Take the example of Freeport-McMoRan, which applied AI to a well-known economic leverage point in mining operations: improving yield and throughput in their copper concentrators. The payback on their initial investment was less than 12 months. This gave the mining company the confidence and investment capacity to further invest in their transformation.

The companies with faster payback periods build fit-for-purpose tech, data, and talent capabilities. In other words, they don't need all their data to be AI-ready — they need the data to improve yield and throughput, as in the case of Freeport-McMoRan. A thoughtful roadmap sequences initiatives to capture value early, scopes work to ensure capabilities are available when needed, and identifies dependencies to minimize their potential impact.

This is the argument against enterprise-wide-first. It is not that enterprise-wide is wrong. It is that enterprise-wide first means your first value arrives after the last thing is done, and you will never get there.

The stage-gating insight follows from this. Unlike the significant upfront investments required in implementing a new ERP or CRM system, the investments in a Tech & AI transformation are driven by impact milestones. Instead of writing one big check, you will be writing many smaller checks as your transformation progresses. This stage-gating mechanism reduces risk by tying investments to outcomes.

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

This is the deepest structural difference between a Tech & AI transformation and an ERP program, and it has a governance consequence most boards miss: you can stop. Under the ERP model, the decision to continue is sunk and nobody has the standing to make it. Under the stage-gated model, every quarter has a legitimate kill decision — and the cost of a wrong bet is one quarter, not three years.

---

### What is the return on investment?

We measured the cash-on-cash return as annual incremental EBITDA divided by one-time cash investments.

On average, the cash-on-cash return was 3×. This means that on average, for every $1 of investment, these companies got $3 of additional EBITDA.

Read the denominator carefully. "One-time cash investments" is a deliberately narrow definition, and it is where most published AI ROI claims cheat. The $1 includes the technology, the data engineering, the domain experts' protected time, the evaluation harness, the rule rewrites, the incentive changes, the training, and the change management. Domain expert time — 20% to 30% protected — is real because without it you cannot define "correct." The evaluation harness is real because without it you cannot know if the work succeeded. The data pipeline and its freshness SLA are real because stale context silently destroys accuracy. Rule rewrites, SOP changes, and comp changes are the adoption cost, and they are the largest single item. Change management and training are real, and are the most commonly skipped line item. And ongoing supervision at the chosen rung is real, even though it is recurring — it is the cost of the current rung. If you omit the operating cost of running the new process — the human review that persists at rung 3, the data freshness SLA, the ongoing model maintenance — your ROI is a fiction.

The honest version of the $3 is Chapter 15's full-ledger method, which is how you compute this rather than a flattering variant of it. The companies that hit 3:1 did not skip the ledger — they did it, and they still cleared the bar.

---

### How long will the transformation take?

This is a trick question. There is no "end."

All the successful companies we analyzed are still on their journey to improve their business with technology. Having said that, there is a moment when there is a transition from a "transformation program" to "business as usual." At that point, improving your business with technology becomes part of running the day-to-day business.

The core of the transformation typically happens in two to four years. At that point, talent, ways of working, data, tech, and culture have sufficiently matured.

There will be transformation pushes (or waves) after that on an ongoing basis as opportunities and priorities emerge. In the case of DBS, they went through a big digital transformation, followed by a data push, an AI push, and more recently a GenAI push — creating waves of transformation that build on each other.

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

Tech & AI leaders are forever transformers.

Waves is a mechanical idea, not a slogan. Each wave reuses the last wave's capability. The data push made the data usable; the AI push made the data actionable; the GenAI push made the action conversational and open-ended. A company that starts a GenAI wave without the data wave is reinventing the data wave badly and expensively, and it will show up as a 1–2% result.

Taken together, the economic portrait of a successful Tech & AI transformer reads like this: a 20% EBITDA improvement on average; three business domains or fewer delivering most of the impact; one to two years to become cash positive; $3 of incremental EBITDA for every $1 of one-time investment; and transformations typically lasting two to four years before reaching a "business-as-usual" rhythm, accompanied by additional transformation pushes.

---

### Do Tech & AI leaders outperform their industry peers?

In general, they do. But this is always difficult to prove empirically, because so many things can have an impact on company performance — being in the right high-growth segments of an industry, making a large acquisition, going through a reputational crisis.

We conducted broad-based research by industry, correlating Tech & AI maturity to total shareholder returns (TSR) over a five-year period. We saw strong correlations across many industries including banking, insurance, consumer, energy, and materials.¹

When we conducted an in-depth analysis in banking, looking into the operational KPIs and underlying Tech & AI practices, we found a strong causal effect (not just a correlation) between Tech & AI maturity and TSR.

**EXHIBIT 2.2 — Companies leading in tech and AI outperform financially.** A bar chart showing tech leaders significantly beating laggards in 2018–2022 CAGR for insurance, banking, CPG, and energy.

The results achieved by these successful transformers are remarkable. Our small sample is specifically focused on those that have been successful, providing us with a clear set of patterns for what good should look like.

The move from correlation to causation is the methodologically interesting part. Correlating maturity with TSR is weak evidence — plenty of things correlate with TSR. So the authors went and looked inside a single industry at the operational KPIs and the underlying practices that distinguish leaders. That converts a "hmm" into a mechanism: you can now argue that specific practices cause specific operational outcomes, which cause the returns. Your board will ask this. Bring the causal chain, not the correlation.

A solid, horizontal dark blue bar.

Two closing reminders. For every successful company, there are 10 or 20 others that do not succeed. It's not easy to transform an established company. That's why we wrote this book. And there is no magic. The kind of financial outcomes described in this chapter don't happen without strategic focus, smart and often significant investments, organizational capability building, and top team commitment.

---

### Using these numbers without overclaiming

The temptation on reading this chapter is to put "20% EBITDA" on a slide. Don't. These are population statistics of a success-selected sample, and a board that catches you citing them as a forecast will never trust your next number.

Use them as a benchmark shape: successful transformers concentrate effort in three domains or fewer and get to cash-positive in one to two years, and that is a design constraint on your roadmap. Use them as a gate calibration: if our stage gate hasn't moved the business metric by month 18, we're on the enterprise-wide-failure path. Use them as a vocabulary for alignment: "cash-on-cash return" forces the board to ask about the denominator.

Do not use them as a forecast — "our plan will deliver 20% EBITDA." Do not use them as a guarantee, presenting the average as the floor. And do not use them as a marketing number: "AI will give us 3× ROI."

Bring four questions to your next investment committee meeting. Which domain is this, and is it one of our three or fewer? If we can't name the end-to-end process, we don't have a domain. When does this go cash-positive, and what is the stage gate before then? No gate, no release. What is the one-time cash investment, fully loaded — including domain expert time, ledger, and change management? And what would have to be true for us to kill this? If nobody can answer, the stage gate is decorative.

**Notes**

1. Bryce Hall, Eric Lamarre, Rob Levin, Johannes-Tobias Lorenz, and Pamela Simon, "Rewired and running ahead: Digital and AI leaders are leaving the rest behind," McKinsey, January 12, 2024.
2. Lamarre et al., "The value of digital transformation," *Harvard Business Review*, July 31, 2023.

---

---

## Chapter 3: Focus on Business Domains, Not Use Cases

You won't get far increasing a home's value by simply repainting the living room. You need to take on something much more substantial, like remodeling the kitchen.

The same is true for companies. Point solutions or one-off experiments won't make much of a difference to your bottom line. You need to take on something much more substantial, like a core business process such as R&D, manufacturing, or sales, and transform it end to end.

When you transform your business with technology and AI, the unit of transformation is the domain, not the use cases.

Most companies we have studied derive the majority of their benefits from a few deeply transformed domains. At Freeport-McMoRan, those domains have been production yield and throughput. At Toyota Motor North America, it's been supply chain. At LATAM Airlines, it was passenger experience.

Getting the scope of a Tech & AI transformation right is fundamental to its success. In our research on how to fix struggling Tech & AI transformations, re-anchoring the scope of the transformation on a well-defined domain was one of the most successful interventions.¹

### Domains or products or journeys or value streams?

Different industries use different terms to describe a domain. Software companies call them "product units," and they can include products such as Excel or PowerPoint. Financial services companies often call them "customer journeys," which can be activities such as account opening or bill payment. And industrial companies call them "value streams," which can be a production process.

It's confusing, we know. For this book, we'll stick with "domains" as a term that covers them all and represents an end-to-end process.

The vocabulary is a symptom of the real problem. Each industry developed its own word because each does structure its business around end-to-end chains. But "product unit" sounds like a thing, and "customer journey" sounds like a touchpoint, and both invite you to enumerate artifacts rather than processes. That is precisely the mistake this chapter exists to prevent.

It helps to keep three levels distinct. A domain is an end-to-end business process with a P&L consequence; it typically contains five to fifteen interrelated use cases. A use case is a specific capability inside the domain, composed of models and datasets. A task is an atomic, contextless unit of work — "summarize this contract" — which is easy to demo and nearly impossible to scale into value.

### The value of a domain-based approach

A business domain is an end-to-end business process. Some may call them value streams or customer journeys. We call them domains. The key is to define domains so they are large enough to deliver meaningful impact once improved, but small enough to be transformed without undue dependencies with other parts of the business.

Each domain typically requires 5–15 interrelated use cases to be transformed. Exhibit 3.1 shows five use cases as part of the revenue management domain for a CPG company. These use cases would be logically sequenced as part of an overall domain transformation roadmap.

> **EXHIBIT 3.1 — Defining domains.** Business domains categorized into front of house, operations, and support functions. Revenue management links to five specific optimizer use cases.

```mermaid
flowchart TB
    subgraph FRONT["FRONT OF HOUSE"]
        F1["Customer<br/>acquisition"]
        F2["<b>Revenue<br/>management</b>"]
        F3["Customer<br/>retention"]
    end
    subgraph OPS["OPERATIONS"]
        O1["Supply<br/>chain"]
        O2["Manufacturing"]
        O3["Service<br/>delivery"]
    end
    subgraph SUP["SUPPORT FUNCTIONS"]
        S1["Finance"]
        S2["People"]
        S3["IT"]
    end

    F2 -.-> U1["1 · Price<br/>optimizer"]
    F2 -.-> U2["2 · Promotion<br/>optimizer"]
    F2 -.-> U3["3 · Trade spend<br/>optimizer"]
    F2 -.-> U4["4 · Assortment<br/>optimizer"]
    F2 -.-> U5["5 · Media mix<br/>optimizer"]

    style FRONT fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style OPS fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style SUP fill:#f5f5f5,stroke:#999,color:#555
    style F2 fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style U1 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style U2 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style U3 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style U4 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style U5 fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
```

The value in Tech & AI transformations scales by essentially going deeper in realizing the full potential of a given domain or by adding new domains to exploit.

There are three major benefits to a domain-based approach. Let's use our revenue management example highlighted in Exhibit 3.1 to exemplify them. Let's assume that our CPG company has the capacity to develop five use cases. Why would they choose to develop all five use cases in a single domain, versus spreading across, say, five domains?

### Problem is solved end to end

When using a domain-based approach, you address all aspects of an end-to-end process to improve performance. In doing so, you avoid the pitfall of developing a point solution that cannot deliver impact because other dependencies stand in the way. For example, it is difficult to improve pricing without having an integrated view into promotions and trade spend. These levers impact each other and must be solved together.

### Assets are reused

The use cases in a given domain tend to be interrelated. This means that the data, technology, and talent capabilities can be reused. For example, a pricing engine would require building a specific dataset of historical prices, promotions, and volumes by SKU and by point of sale. The same dataset could be used for developing the promotion engine and the assortment optimizer, thus maximizing investment reuse and speed to impact.

This is the benefit that compounds. The hardest part of a pricing engine — assembling the historical dataset, keeping it fresh, securing access to it — is already done when the promotion engine starts. The second use case in a domain is therefore not merely cheaper; it is a different kind of project, and it arrives sooner.

### Change management is done once

By concentrating on a domain, you only need to do the change management efforts once for all the use cases in that domain, though bear in mind that change management is an iterative process of testing and improving over time.

In our example, imagine that the pricing engine is developed this year and requires field training to ensure adoption. The following year, the promotion engine is developed and it also requires training of the same users. A piecemeal approach to change management overwhelms and frustrates the field organization.

### The elements of a domain transformation

Let's take a timeout to quickly define the terms in a domain transformation.

At the highest level, the value levers are the core business KPIs that the domain transformation is seeking to improve. These are things like attracting new customers, reducing churn, lowering cost to serve, improving customer satisfaction scores. For the personalized marketing domain in our example, we want to drive more sales per marketing dollar and reduce the cost of generating marketing content.

The level below are the Tech & AI solutions. These are the things that people or systems use to improve the value levers. Our first solution in Exhibit 3.2 is a sales opportunity identifier, which helps target the highest opportunity sales for each target customer.

Each solution is composed of use cases, or models, or data. These are the set of new capabilities needed to build the solution. In the case of our sales opportunity identifier, we will need a customer 360 dataset containing customer emails, socio-demographics, and previous online interactions. We will also need a look-alike model to cluster customers for whom we have an email address but not their online history. And finally, we will require a propensity-to-buy model to estimate likely customer responses.

The base layers of the transformation architecture, the bottom two rows in the exhibit, are made up of the data and technology platforms that the use cases need to perform. Domain transformations typically require some investments in the data and technology layers.

> **EXHIBIT 3.2 — Domain transformation architecture.** Personalized marketing branching into value levers, solutions, use cases, and supporting data and technology lists.

```mermaid
flowchart TB
    VL["<b>VALUE LEVERS</b><br/>Sales per marketing dollar<br/>Cost to generate marketing content"]
    SOL["<b>TECH & AI SOLUTIONS</b><br/>Sales opportunity identifier<br/><i>targets the highest-opportunity sales per customer</i>"]
    UC["<b>USE CASES</b><br/>Customer 360 dataset<br/>Look-alike model<br/>Propensity-to-buy model"]
    DT["<b>DATA & TECHNOLOGY PLATFORMS</b><br/>Identity resolution · Feature store<br/>Cloud warehouse · MLOps"]

    VL --> SOL --> UC --> DT

    style VL fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style SOL fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style UC fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style DT fill:#f5f5f5,stroke:#999,color:#555
```

The exhibit reads top-down, and that order is the discipline. You cannot build a use case without knowing which value lever it moves, and you cannot pick a value lever without knowing what the domain's P&L consequence is. The common failure is to invert this — build a use case because the technology is available, then go looking for a business metric to attach to it. That is how a company ends up with 55 use cases and no domain.

### Prioritizing domains

Prioritizing which domains to go after requires an assessment along two dimensions: value potential and feasibility. Executives will recognize this simple way of prioritizing opportunities, but they should pay attention to the criteria that drive the assessment.

> **EXHIBIT 3.3 — Value versus feasibility.** A matrix plotting CPG domains by value and feasibility. High-value, high-feasibility domains like procurement and personalized marketing are prioritized in a shaded quadrant.

```mermaid
flowchart TB
    subgraph PRIOR["PRIORITIZE"]
        direction LR
        HV1["Procurement"]
        HV2["Personalized<br/>marketing"]
    end
    subgraph NEXT["CONSIDER — sequence later"]
        direction LR
        N1["Demand planning"]
        N2["Trade promotion"]
    end
    subgraph LATER["DEFER"]
        direction LR
        LV1["Legacy<br/>reporting"]
        LV2["Internal<br/>tools"]
    end

    style PRIOR fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style NEXT fill:#fdf3d8,stroke:#b8860b,color:#5a4000
    style LATER fill:#f5f5f5,stroke:#999,color:#555
    style HV1 fill:#d5f5e3,stroke:#1e8449,color:#145a32
    style HV2 fill:#d5f5e3,stroke:#1e8449,color:#145a32
```

At this stage, a high-level estimate of the value potential based on a combination of outside-in analysis and discussions with industry experts will suffice. Most companies struggle with this kind of estimation because they lack pattern recognition. For example, how much revenue-per-customer improvement can be achieved with cross-selling? Consider using benchmarks from successful companies, even outside of your sector, to get a sense of the potential improvement range.

As we said earlier, one helpful way to go about selecting the right domains is to be clear on the key economic leverage points in your business. That's usually where AI will have the most disruptive potential. For most sectors, many of those domains are not too hard to figure out. A few, nonexhaustive, examples include:

- Insurance: underwriting, claims, distribution enablement
- Mining: exploration, process yield and throughput, equipment uptime
- Consumer packaged goods: revenue growth management, marketing, supply chain
- Retail: merchandising, store operations, inventory management
- Banking: credit risks, fraud, cost to serve
- Automotive: supply chain, pricing and promotions, product quality

To develop a clearer view of the value per domain, consider the following factors.

Customer experience. Benchmark current customer experience against competitors, and project how much it could improve once transformed. This could be measured with improvement in customer satisfaction, customer growth, or net value per customer.

Financial benefits. Estimate financial benefits by focusing on improvements in key performance indicators such as new customer growth, reduction in churn, increased value per customer, improvement in process yield, or reduction in cost to serve. Rough estimates will do, since this is only for prioritization purposes.

Speed to value. Speed to value is often an important consideration, because early benefits help build confidence and help fund the transformation. In certain cases, it might make more sense to aim at smaller value domains if they can be captured more quickly for these reasons.

In assessing feasibility, the most important considerations are these.

Strong executive sponsorship. You need to be clear whether the executives leading the domain are fully on board. If there are competing priorities, such as implementing a new IT system or completing a major compliance remediation effort, it might not be the right time to transform that domain.

Data and technology readiness. Assess the quality of the required underlying data and the ease of moving it to the cloud. On the tech side, evaluate the quality of the cloud architecture, the performance of the underlying core systems, and the ease of accessing data and applications with application programming interfaces. At this stage, a cursory analysis is sufficient.

Ease of adoption. Put yourself in the shoes of your users and assess the challenge involved with getting them to adopt the new solutions. How many users will be affected by the change, and are they ready for it? How many of them will need training? How much will their job change? Will negotiations with unions be required?

Ease of scaling. Assess how easy it will be to scale across the enterprise. How much will the solution need to be adapted for different markets? How many different data environments will the solution operate in? Will regulatory issues need to be addressed?

The output of this value-feasibility analysis should highlight two to five domains. You are not looking for precision at this point. View this value-feasibility framing as a way to structure the conversation with the top management team. Refining these estimates will happen afterwards, as part of reimagining the domain.

### New business building: a special class of business domains

Great business opportunities sometimes lie outside the core business. As you prioritize business domains for transformation, consider whether there might be an attractive new digital or AI-based business adjacent to your core.

Doing this well requires both strategic discipline and creative freedom. Success lies in reframing the company's assets, customers, and capabilities through new lenses. Rather than ask "How do we digitize what we already do?" ask instead, "What could we create if we weren't constrained by the existing business model?"

Assessing the potential for building a new business starts with a structured exploration across four vectors of opportunity: strategic fit, including technological discontinuities and emerging ecosystems; customer need; existing advantage, such as underleveraged assets; and feasibility. The goal is to uncover white spaces — untapped markets or needs that the company is uniquely positioned to serve.

The exploration is a mix of both top-down strategic scans, including horizon scanning, adjacencies analysis, and ecosystem mapping, and bottom-up discovery, such as rapid ethnographic research and problem-framing workshops. True breakout ideas emerge at the intersection of assets and unmet needs, where the company's distinctive capabilities meet new customer or societal problems.

Once a portfolio of potential ideas emerges, the next step is to rapidly validate them. Here, you must resist the instinct to overanalyze. Instead, adopt a venture-style test-and-learn rhythm: create lightweight hypotheses, run small experiments, and let real-world data kill or confirm ideas quickly.

The best business-building efforts are built around portfolios, not one-offs. If the mandate is to move the needle, say, 10% of revenue from new businesses within five years, you can't bet on a single idea to reach that goal.

Go in with a view that you'll want to launch multiple new businesses. That's because, out of roughly 100 ideas, 20 will qualify to invest in developing their blueprints, and of those, only six will merit being built out, three will prove themselves at scale over about three years, and one will become a home run. Those pass-through rates are consistent with what we see across corporate builders and the venture market.

> **EXHIBIT 3.5 — A four-year stage-gate funnel for new businesses.** Ideas 100+, blueprint 20, build 6, scale 3, home run 1, with pass-through rates and timelines.

```mermaid
flowchart TB
    I["<b>IDEAS</b><br/>100+<br/><i>exploration</i>"]
    B["<b>BLUEPRINT</b><br/>20<br/><i>~20% pass-through</i>"]
    L["<b>BUILD</b><br/>6<br/><i>~30% pass-through</i>"]
    S["<b>SCALE</b><br/>3<br/><i>~50% pass-through</i>"]
    H["<b>HOME RUN</b><br/>1<br/><i>~33% pass-through</i>"]

    I -->|"test & learn"| B -->|"prototype"| L -->|"3 years to prove"| S --> H

    style I fill:#e8eef5,stroke:#1f3a5f,color:#1f3a5f
    style B fill:#b8cde0,stroke:#1f3a5f,color:#1f3a5f
    style L fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style S fill:#1f3a5f,stroke:#1f3a5f,color:#fff
    style H fill:#d5f5e3,stroke:#1e8449,color:#145a32
```

Companies that are good at this build a venture engine that can effectively support this pipeline of stage-gated opportunities. This engine would typically provide access to serial business builders who know how to stand up and scale a business; operational know-how in design, engineering, product, data science, and brand or market activation, to prototype, launch, and iterate quickly; and tech and data infrastructure, meaning secure approved platforms, APIs, and curated data products that speed access to corporate systems.

Those companies that master this rhythm of combining creative exploration with disciplined portfolio management can move from sporadic innovation to systematic new-business creation, consistently seeding tomorrow's growth engines.

### What the analysis is actually for

Determining transformation scope might not sound like the most exciting part of a transformation, but it may be one of the most consequential ones. The domain is your sweet spot for impact — large enough to be meaningful, small enough to minimize dependencies. How well you identify and target your domains will go a long way to setting your company up to thrive.

The two questions that separate a domain from a list of use cases are worth sitting with. First, if you did every item on your list perfectly, would the business result actually change? If the honest answer is "some of it, but not much," you have a use-case list. Second, can you decompose the candidate into five to fifteen interrelated use cases? If you cannot, the candidate is either too big — it carries dependencies you cannot manage — or it is not really a process at all. Either way it will fail quietly, and it will fail after the money is spent.

There is a third habit worth resisting. The instinct to nail the number before committing is what kills domain programs. A rough range — "this domain is worth twenty to forty million and we could start inside a year" — is enough to fund the next phase, because the decision being made here is which domain, not which use cases. Precision arrives later, during the domain reimagining, and only for the one or two domains you actually pursue.

### A worked example

A mid-size CPG company ran the value-feasibility exercise and produced a shortlist of five domains. Two had high value and high feasibility. The third had the highest value of all: demand planning and supply chain, at thirty to fifty million dollars.

They started there. Two years in, they had built a forecasting model and a planner-assist agent, and the business result was around four million dollars — a fraction of the range, and mostly from better spreadsheet work rather than a transformed process.

The mistake was that they had treated a function as a domain. Demand planning was a step inside a supply-chain domain that also included inbound logistics, plant scheduling, and dealer replenishment. They had never touched those, and the remaining dependencies stood exactly in the way. It is difficult to improve pricing without an integrated view into promotions and trade spend; it is equally difficult to improve forecasting without an integrated view into the logistics that determine what the forecast is for.

So they re-scoped to revenue management — a smaller number, but genuinely end to end. Along the way they noticed that standalone trade promotion management was not a domain at all. It sat inside revenue management. Building it separately would have meant building a promotion engine with no pricing context, and then rebuilding it in year two.

In revenue management they sequenced the work as Exhibit 3.1 suggests. The price optimizer came first, built on the shared historical dataset of prices, promotions, and volumes by SKU and point of sale. The promotion optimizer followed on that same dataset. The trade spend optimizer then used that dataset plus the price and promotion models as inputs, the assortment optimizer added demand signal from the first three, and the media mix optimizer added a new dimension, channel. One field-training cycle rather than five: the pricing engine's rollout trained the field organization on the new way of working, and the promotion engine the following year reused that trained population with a delta session.

The result, two and a half years later, was $31 million in annualized EBITDA and 13 months to cash-accretive. It also produced a shared pricing, promotions, trade spend, and assortment dataset that the demand planning domain — the one they should have started with — later consumed to rebuild its own forecasting.

The lesson is that the number on the value axis is a hypothesis, while the shape of the domain is a fact. Get the shape right and the number becomes easier to hit. Get it wrong and no amount of good engineering closes the gap, because the missing value is sitting in the dependencies you never touched.

---

¹ Fountaine et al., "Getting AI to scale," *Harvard Business Review*, May–June 2021.

---

## Chapter 4: What "Rewired" Actually Means

### What the second edition adds to the argument

The first edition of *Rewired* made a single argument: the arrival of general-purpose AI in 2023 did not primarily change what work gets done, it changed the shape of the organization that gets the work done. Most companies responded by bolting AI onto the org chart they already had — a chatbot here, a copilot there, a pilot fund in the middle. *Rewired* was the argument that this fails, and that you have to rewire the organization's operating model itself.

The second edition keeps that spine but adds what the intervening years taught: the interesting work is no longer whether to adopt AI but how to survive the second-order effects of adoption. When a tool is good enough to do 40% of a knowledge task, the org chart that was designed to coordinate humans doing 100% of that task is suddenly the constraint. You can hire the best AI engineers in the world and ship nothing, because the organization around them is built for a world where the bottleneck is human labor and scarce manager attention.

So "rewired" means three specific things.

The unit of work changed. It moved from tasks assigned to humans to outcomes that a human-plus-agent team delivers. The output of the org is no longer "a support ticket escalated." It is "a support issue resolved, or correctly handed off with full context."

The cost of coordination collapsed. AI made coordination between people cheap. Coordination used to be the reason you needed hierarchy, specializations, and hand-off rituals. Now a five-person team with strong agents can cover the surface area of a fifty-person team — but only if you remove the hand-offs.

Judgment moved up, not down. The scarce resource is no longer production capacity. It is knowing what to produce. So authority must flow toward judgment: the people closest to the customer decide, and the machine handles the throughput.

### Three ways organizations get this wrong

The first mistake is automating the old org chart. You map each job to its AI tasks and then still need the same managers, same reporting lines, same approvals — you just made each department faster at producing work that nobody needs. The org chart was a solution to a coordination problem. If you remove the coordination problem, you are keeping a solution to a problem you no longer have.

The second mistake is building a central AI lab. The lab builds tools; the business has no mandate, no incentive, and no workflow change, so adoption plateaus at "a few enthusiastic individuals." The lab's output is a platform nobody is compelled to use. You cannot will adoption into existence. You must change the work itself so that the new tool is the path of least resistance.

The third mistake is treating it as a cost-reduction program. If the CFO's ask is "headcount reduction," you will get a battle with every employee and a procurement process that optimizes for the cheapest vendor rather than the best workflow. If the ask is "expand what we can do at the same headcount," you get volunteers. Same technology, opposite politics.

### The sequence of a rewire

Rewiring is a sequence, and the order matters more than the individual moves. Step zero is picking a narrow, high-frequency, expensive problem, and the artifact it produces is a problem statement carrying a baseline number; it takes a week. Step one maps the workflow rather than the org chart, producing a current-state workflow map with its handoffs over one to two weeks. Step two instruments the baseline, giving a cost, latency, and quality baseline per workflow in a week. Step three designs the target loop for a human-plus-agent pair, producing a target-state map with explicit decision points, again in a week. Step four ships one vertical slice end to end, yielding a working slice and an eval set over four to eight weeks. Step five proves the number with a before-and-after dashboard in two weeks. Step six rewrites the rules — roles, SLAs, incentives, QA — producing updated SOPs and updated KPIs over two to four weeks. Step seven scales the pattern rather than the pilot, yielding a repeatable playbook and internal enablement over one to two quarters.

Step zero is where most companies fail, and it fails quietly — they skip to step four and ship something impressive that nobody needed.

Choosing that first problem means scoring candidate workflows on three axes. Frequency asks how many times per week this happens; if it is less than roughly twenty times a week, an agentic system will not amortize its maintenance. Expensiveness asks what one instance costs today in money and in attention from senior people. Tractability asks whether there is ground truth you can check, because if you cannot tell whether an output is correct, you cannot evaluate an agent, and without evaluation you cannot improve one.

Pick the workflow that is high-frequency, moderately expensive, and highly tractable. Deliberately avoid the maximally expensive one. The $10M-per-year contract review is tempting but the output is legally nuanced and the ground truth is ambiguous — you will spend a year and learn nothing. The 4,000/week inbound support ticket is boring, unglamorous, and it has labeled examples and a clear metric in time-to-resolution and escalation rate. Ship that one. Learn on it.

### A mid-market financial services firm

A mid-market financial services firm of roughly 900 employees had run a 2024 "GenAI innovation lab." Eighteen months in, it had built a chat assistant with 200 internal users and a document-summarization tool used by three teams. Both were demo-able and neither had moved a business metric. Meanwhile, the Head of Customer Operations was spending her Fridays in a spreadsheet reconciling escalations.

The lab failed for a reason that is easy to miss. The lab's charter was "explore the possibilities." The business's charter was "handle escalations faster." Nobody had connected those two sentences, so nobody had redesigned the escalation workflow. Adoption was optional, and optional things get used at the bottom of the org's priority stack.

What rewiring looked like was not a new tool but a change to the work itself. The firm mapped the escalation workflow end to end and found eleven handoffs and four re-entries — a case that bounced between teams was being re-entered as a fresh item each time, so historical context was lost and time was re-spent. It then injected an agent at three specific points: intake classification, evidence gathering (pulling the last six months of the customer's transactions into a structured brief), and draft response composition. It changed the SLA from "respond in 5 business days" to "first substantive response in 4 hours, human review only for anything above a $50k exposure." And it rewrote the QA team's role from checking responses to checking the exception queue. That last step is the one most companies skip, and skipping it is why adoption dies.

Three quarters after launch, the measured results were these. Median time-to-resolution fell from 9.4 days to 1.6 days. Escalations requiring a senior human fell from 31% to 9%. QA headcount was unchanged, but their work moved from 100% of responses to 100% of exceptions, which is roughly 5% of volume. And the agents caught the escalation loop defect within six weeks — something the manual process had lived with for years.

The lesson is that the win was not the model. The win was the SLA change and the QA role change. The AI was the enabling mechanism; the rules rewrite was the transformation.

---

## Chapter 5: What We Mean by "Tech & AI Transformation"

This chapter exists because "AI transformation" has been diluted into a phrase that means nothing. This chapter defines it precisely, breaks the definition into its five load-bearing words, shows what each one excludes, and then walks through a real transformation end-to-end so you can see what the definition looks like when it is actually operating.

### The definition

Our definition: Tech & AI transformation is a continuous process for developing organizational capabilities that improve customer experience, lower unit costs, and sustain competitive advantage.

Five phrases in that sentence are doing all the work. Each one rules something out. A definition is only useful if it excludes, so each phrase below gets: what it means, what it rules out, and how it fails in practice.

The first phrase is a process: an owned, ongoing, CEO-sponsored mechanism with a cadence. What it rules out is a project with an end date, a lab, or a strategy deck.

The second is developing capabilities, where the unit of investment is a capability the organization can repeatedly apply. What it rules out is a specific tool, a model, a platform, or a pilot.

The third is to improve customer experience, a demand-side outcome the customer feels. What it rules out is internal efficiency with no customer-visible effect.

The fourth is to lower unit costs, a supply-side outcome measured per unit of output. What it rules out is total spend reduction via headcount cuts and service degradation.

The fifth is to sustain competitive advantage, which supplies the finality: the capability must outlast the current technology. What it rules out is a one-time efficiency gain that a competitor can copy next year.

### What each highlighted phrase commits you to

Most versions of this definition appear as an infographic with five highlighted words. Here is what each highlight means when you actually have to defend it.

Take "process" first, and note that it is led by the CEO, not merely sponsored by them. This is the single most consequential word in the definition, and it is the one organizations most often quietly violate. The reason is the CEO specifically: transformation is fundamentally about changing who has authority and who bears the cost. The decisions that make AI transformation work — rewriting an SLA, deleting an approval step, moving an escalation threshold, changing a compensation plan, retiring a role — all sit above the level where a program manager or a CTO can push them. A CIO can own the technology. Only the CEO can own the redistribution of decision rights that the technology requires.

Concretely, that means the CEO chairs the portfolio review, the outcome owners report business metrics rather than adoption into it, and the CEO personally owns the decision rights that get in the way. If the CEO is not visibly making those calls, the transformation is a technology project wearing a transformation's vocabulary. What this rules out is a "Chief AI Officer" silo. A CAIO can be a powerful operator, but if the CEO is not chairing the room where rule changes get approved, the CAIO will spend their career fighting an org that hasn't agreed to change.

"Capabilities" comes next, because capabilities are the source of advantage. This is the strategic core of the definition. A capability is the organization's ability to repeatedly do something, and it is different from the asset that produces it. Consider the example: the ability to resolve customer cases end-to-end without a human in the loop is a capability, while a particular agent, model, or vendor contract is an asset. A capability transfers to the next technology, since a rewire survives the next model release; an asset does not, because it is obsolete when the model changes. A capability compounds, because each rewire makes the next one faster; an asset does not, because you rebuild from zero. And a capability can be copied by a competitor only slowly, and only by learning your method rather than buying your tool, whereas an asset can be copied immediately.

The test: if your advantage evaporates when the vendor changes pricing or the next model release, you did not build a capability — you rented one. Renting is fine and often sensible. But rented advantages are not competitive advantage, because your competitor can rent the same thing on the same day.

This is why "developing" appears before "capabilities." A capability is developed, like a muscle, through repetition. It is not purchased, not selected, not launched. The unit of investment in a real transformation is therefore the rewired workflow — including its rule changes — and not the tool.

"Continuously improve" is there because it is never done, and that carries three implications, the third of which is the one people resist.

There is no completion date. If you can point to the day the transformation finished, you didn't do a transformation; you ran a project. Every company that declared victory has been overtaken by the next platform shift.

The measure is the rate, not the state. "We have AI in production" is a state, and a stale one. The metric that matters is how many workflows did we rewire last quarter, and whether that number is rising. A company that rewired 40 workflows last year and 2 this quarter has lost its transformation, even though nothing changed.

The last 10% is the hard 90%, forever. As workflows get rewired, the remaining ones are the hardest: the ambiguous ones, the regulated ones, the ones where the human genuinely needs to be in the loop. The work gets harder, not easier, as you go. Organizations that planned for a "phase 2" that would be easier quit at exactly the point where the remaining value is concentrated. Plan for the value curve to flatten, not to keep compounding.

"Customer experience and unit costs" come as a pair because both matter and they trade off. This is where most transformations go wrong, and they go wrong in one of two directions.

The failure on the experience side is that you improve unit cost by making the interaction worse. You automated away the part customers actually valued and kept the part that was cheap to produce. Unit cost falls, customer experience falls, and revenue follows experience down — so the cost saving is fictional at the P&L level.

The failure on the cost side is that you improve customer experience by spending more. "Add an AI agent that gives instant, always-on, personalized support" sounds like an experience win, and if each interaction now costs $0.09 in inference plus review against a previous channel cost of $0.42, you have improved both. But if the agent costs $0.55 per contact and the human cost $0.42, you have improved experience by worse unit economics. Both must move, or one of them is eating the other.

The operational rule that follows is to never trade one for the other without an explicit board-level decision. If you are improving experience at the cost of unit economics, that is a strategic choice — make it deliberately, with the CFO in the room, and label it as a growth investment. If you are improving unit cost at the cost of experience, that is almost always a mistake, because the experience loss shows up in revenue with a lag and will be misattributed.

The pairing in the definition is deliberate: experience and cost sit in the same clause because they are two constraints on the same optimization. You are not optimizing either one alone. You are searching for the workflow that improves both — and when you can't find one, you are making a trade-off, and it deserves to be named as one.

Finally, "competitive advantage" supplies the finality. The word's job is to answer two questions: why do this at all, and how do we know when to stop.

The answer to why is that advantage erodes. If the transformation only produces parity with what competitors can buy, it was an efficiency exercise, not a strategy. The test for whether you built advantage is this: would a well-funded competitor, using the same models and the same vendors, be able to replicate your result in a year? If yes, you built a capability but not yet an advantage — and the difference is usually data, feedback loops, and the speed at which you rewire.

The answer to when to stop is never, but the scope changes. Advantage is not "having AI." It is rewiring faster than your competitors can copy. This converts the transformation from a program into a competitive capability: the org's rate of redesigning work is the metric that determines whether the advantage is real.

> **EXHIBIT 5.1 — The definition, annotated.** Five load-bearing phrases in sequence: a process led by the CEO, for developing capabilities, to continuously improve, customer experience and unit costs, to sustain competitive advantage.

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

> **EXHIBIT 5.2 — What each phrase rules out.** Each highlighted phrase paired with the thing it excludes.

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

### Five ways organizations contradict their own definition

The most common contradictions are these. When the definition says process, CEO-led, organizations put a CTO in charge of a lab while the CEO mentions AI at the all-hands; the tell is that there is no CEO-chaired review where outcome owners report metrics, and the fix is to move the portfolio review onto the CEO's agenda and make outcome owners report business metrics. When the definition says capabilities, organizations buy tools and count them, announcing "we have 14 AI tools in production"; the fix is to change the unit of investment to rewired workflows. When the definition says continuously improve, organizations declare victory and move on, marked by a "completion" announcement; the fix is to track rewires per quarter, because if that number is falling, the transformation stalled. When the definition says experience and unit cost, organizations cut cost by degrading service, with cost down, CSAT down, and churn up a quarter later; the fix is to pair both metrics and never trade one silently. And when the definition says competitive advantage, organizations optimize for internal efficiency only, where the savings are real but so is every competitor's; the fix is to ask the replication test, because if a competitor could copy it in a year you have parity, not advantage.

### One transformation, end to end

This is the definition operating. A mid-market online pharmacy of 600 employees handling roughly 1.1 million orders a year — a real-shaped scenario with reconstructed specifics and real mechanisms.

Its starting position in January was a subscription medication service. Customer support handled 28,000 contacts a month across phone, email, and chat. Industry benchmark: each contact costs $6.40; median resolution 2.8 days; CSAT 74%. The company had no AI in production. A prior attempt — a "smart FAQ" on the website — had deflected 4% of contacts and customers were more frustrated afterward, with CSAT on deflected contacts at 51%. That failure is the most instructive part of this example: they automated the wrong thing.

Why the FAQ failed is precise. They automated answering questions. But medication questions were not the problem — 71% of contacts were not questions at all. They were status requests ("where is my order?"), refund and return requests, address changes, and clinical escalation requests, which a pharmacist must answer legally. The FAQ deflected the 4% of contacts that were easy to deflect and cheap to serve, and made them worse. It improved neither metric it targeted, because it never touched the volume or the value.

Here is what the rewiring changed, dimension by dimension. The capability built went from none at all to an order-status resolution workflow, a returns and refunds workflow, and a pharmacist escalation path — workflows, not tools. The experience metric moved from CSAT of 74% and 2.8-day resolution to CSAT of 81% and median resolution of 11 minutes, because status and returns were resolved instantly around the clock. Unit cost fell from $6.40 per contact to $1.28 per contact, a reduction of 80%, by moving volume to self-serve while keeping humans on clinical work. The process went from ad hoc to a CEO-chaired monthly portfolio review with six outcome owners reporting business metrics, meaning rules were rewritten and not just code shipped. And continuous improvement went from not applicable to five workflows rewired in year one and nine in year two, reaching 3.1 rewires per month by month eighteen, which made the rate the metric.

Five steps produced that, and each mattered.

The first was a CEO-led process. The CEO ran the first portfolio review personally. The first decision was not "which vendor" — it was the CEO overruling the CFO's proposed 15% support headcount reduction, on the reasoning that cost comes from volume rather than headcount, and that the company would not cut people before it had rewired the work. That single decision is why the transformation worked: the teams had an incentive to cooperate rather than protect their own headcount.

The second was capabilities rather than tools. They built two capabilities, status resolution and returns and refunds, and left clinical escalation to humans permanently. The capability was reusable: when they added the same agent to a prescriptions team workflow in month 7, it took three weeks, against fourteen weeks for the first workflow. That was the learning curve, from the template.

The third was moving experience and cost together. They refused to ship the returns agent because it made CSAT worse in the pilot, even though it cut cost. They changed the workflow — the agent now proposes, and a human confirms on refunds over $200, a threshold rewrite rather than a title rewrite — and shipped only then. Cost fell and CSAT rose.

The fourth was the hard 10%. Status and returns were the easy 80% of volume. The last 20%, clinical escalations, was deliberately not automated, and they stopped trying. Instead they rewired it: the agent now handles intake, triage, and evidence gathering, pulling medication history, interaction checks, and prescriber details, so the pharmacist spends their time on judgment rather than on context assembly. Pharmacist time per clinical escalation fell 55%, and this was the hardest and most valuable part of the work, exactly as the theory predicts.

The fifth was competitive advantage. Apply the replication test: could a competitor buy the same vendor and match this in a year? Partly — and that is the interesting part. Their order-status capability was copyable in about four months. Their advantage was not the tool; it was the clean order-event data pipeline they built to make the agent reliable, the rewrite of their support policy rules, and the fact that they rewired nine workflows in year two while a competitor who copied the first workflow was still arguing about whether to ship it. The advantage was the rate, not the asset. That is exactly what the competitive advantage clause is pointing at.

What it cost, in full ledger and in the honest version from Chapter 15's frame, comes to these annual lines. Platform and model inference was $186K. Evaluation and expert time — 0.5 FTE pharmacist plus 0.3 FTE analyst — was $124K. Agent supervision and exception review at 0.6 FTE was $78K. Integration and policy rewrite, one-time and amortized, was $41K. Ongoing maintenance at 0.4 FTE was $54K. The total annual cost of the capability was $483K.

Against that, the annual benefit came from two lines. Contacts avoided — 51,000 a month fewer human contacts at $6.40 each — was $3.92M. Faster resolution driving churn reduction, from CSAT 74% to 81% and a 1.4% churn improvement, was $610K. The total annual benefit was $4.53M.

Net, that is $4.05M a year on $483K, or about 8.4×, with CSAT up 7 points and resolution time down from 2.8 days to 11 minutes.

Why this is a transformation and not a project is best shown by what happened four months after launch. A new contact type appeared — a pharmacy-chain partnership, adding a new order type and a new exception rule. The old company would have opened a ticket. The rewired company added the rule to the rubric, ran it against the golden set, noticed the error cluster, and shipped the fix in nine days, and nobody had to authorize it, because the loop was the capability. That is what "continuously improve" buys in practice, and it is the difference between having AI and being rewired.

### Diagnosing whether you have a transformation

Run this against your current state, scoring 0 for not true, 1 for partially, and 2 for fully.

First, the CEO personally chairs a portfolio review where outcome owners report business metrics. Second, the unit of investment is a rewired workflow including rule changes, not a tool. Third, you can name the capabilities you are building and, for each, what would count as repeatable use. Fourth, you report rewires-per-quarter and it is rising. Fifth, every rewired workflow has a paired experience metric and unit-cost metric that both moved. Sixth, you have never cut headcount in a workflow before rewiring it. Seventh, the CEO has personally made at least one decision that redistributed decision rights to unblock a rewire. Eighth, a competitor using the same vendors could not replicate your results within a year. Ninth, there is no "phase 2 completion" date anywhere in your plan. Tenth, you could name your top three workflows and describe what each will become.

Read the totals against two scales. On the ten-statement scale, with a maximum of 20, a score of 0 to 6 puts you in Era 1 — you have point solutions and are building capability. A score of 7 to 13 puts you in Era 2 — you are reinventing domains but the operating model has not caught up. A score of 14 to 20 puts you in Era 3, where AI is embedded in the operating fabric and your next job is protecting the rate.

Read the two scales together, because they disagree in an instructive way. A high operating-reality score with a low capability score means you are doing a transformation without the capabilities to sustain it — which is exactly how you land in Era 3 thinking with Era 1 machinery and conclude that the technology doesn't work. That combination is the most dangerous state in the book, and it is more common than anyone admits.

If you are under 8, two moves carry the most leverage. The first is to move the portfolio review to the CEO. Nothing else unlocks this — one hour a month, business metrics only. The second is to pick one workflow and rewrite its rules fully — SLA, escalation threshold, QA model, expert job description — before adding any new tool to it. If you can complete one full rewire, you have the template; if you can't, you have a pilot.

---

## Chapter 6: The Two Theories You Need Before You Touch Technology

This book is built on two frameworks. If you internalize nothing else, internalize these — they will let you diagnose any AI org problem on sight.

### The coordination theory

*Besser's Rewired* draws on Alfred Chandler's *The Visible Hand* (1977). Chandler's thesis: firms grow by replacing market coordination (price, spot contracts) with managerial coordination (hierarchy, planning, budgets) — and that the managerial enterprise only works when the information flows and decision rights are arranged so that authority sits with the people who actually hold the relevant knowledge. Chandler's "the hand that moulds the clay is the hand that rules."

Strip this to a usable formula: coordination cost equals the number of parties, multiplied by the cost of one handoff, multiplied by the rate of divergence between parties' information.

Three levers follow, and this is the key insight for the AI era.

Reduce the number of parties. Fewer people and fewer systems involved in a workflow means fewer handoffs. AI collapses this dramatically.

Reduce the cost of one handoff. This is what AI does best: context transfer. A handoff used to mean "summarize what happened, paste it into a ticket, hope the next person reads it." Now a sub-agent can carry the full structured state.

Reduce the divergence of information. If two parties hold different beliefs about the state of the world, coordination is expensive regardless of tooling. AI helps here too, because a single source of truth can be derived rather than reported.

The AI-era corollary is the load-bearing insight of the whole book: when AI drives the cost of a handoff toward zero, the org chart stops being justified by coordination cost. Which means you are free — and required — to reorganize around judgment instead.

That is the whole rewire thesis in one line. The hierarchy existed to solve a routing problem. AI solves the routing problem. Therefore the hierarchy must be re-derived from first principles around what only humans can judge: what is worth doing, what is correct, what is acceptable risk, what the customer actually wanted.

### The level-by-level rewrite

You cannot transform an org top-down in one move, and you cannot run a pilot and call it a transformation. The transformation happens per level, and there is a dependency order — you have to rewire the bottom level first, because it is what produces the evidence the middle and top levels need.

Five levels make up the stack. L4 is the task level: an individual doing one thing, where an agent replaces the task, on a horizon of weeks. L3 is the workflow level: a sequence of tasks with handoffs, where an agent replaces the workflow, over one to two quarters. L2 is the team and process level: a group owning an outcome, where the team redefines the outcome and its operating cadence, over two to three quarters. L1 is the org and structure level: reporting lines, functions, and governance, where structure and decision rights change, over one to two years. L0 is strategy and vision: what the firm believes it is, where the firm's identity and narrative change, continuously.

The dependency rule runs upward from the bottom: L4 enables L3, L3 enables L2, L2 enables L1, and L1 informs L0.

> **EXHIBIT 6.1 — The five levels of rewiring.** Task, workflow, team and process, org and structure, and strategy and vision, with the rewire at each level and the timebox.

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

Start at the bottom. Evidence flows up; restructuring flows down.

> **EXHIBIT 6.2 — The correct order and the common inversion.** Building up from an L4 pilot produces evidence; restructuring first produces an "AI org" with manual work still inside it.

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

The failure mode is inverted: companies do L1 — restructure, new "AI org" — while L4 is still manual. You get a beautiful org chart with manual work in it. Evidence flows upward, restructuring flows downward. This is why your L4 pilot is not "a pilot" — it is the first load-bearing wall of the new building, and the rest of the building cannot be certified until it holds.

### Diagnosing your current level

Before choosing your first move, identify which level your organization is actually stuck at, because the intervention differs radically.

If people don't use the tool even though it works, you are stuck at L2, where no team owns the outcome, and your first move is to redesign the team cadence and KPIs. If the agent works but the handoffs kill it, you are stuck at L3, where the workflow has not been redesigned, and your first move is to map and remove handoffs. If the model is only 60% accurate, you are stuck at L4, in task-level capability, and your first move is to improve retrieval, evals, and tooling. If nobody can decide who owns AI, you are stuck at L1, in decision rights, and your first move is to assign decision rights explicitly. If leadership says AI but the plan says cost cuts, you are stuck at L0, in strategic incoherence, and your first move is to fix the narrative and the budget.

### A logistics company that had automated a step

A 3,000-employee logistics company had a working L4 agent — an LLM that drafted customs documentation, at 87% field-level accuracy — and a stalled transformation. The board asked why the ROI was zero.

They were stuck at L2. The agent worked. But customs clearance still had five checkpoints, each owned by a different team, each with its own queue and its own SLA, and each queue was sized for manual review. The agent's output entered a manual system that was designed around human throughput. They had automated a step inside an un-rewired workflow. A three-times-faster document step inside a process with five sequential human queues produces roughly a 1.1× end-to-end speedup. Amdahl's Law applied to org design.

What they did was map the clearance workflow and find that three of the five checkpoints existed to catch errors that a well-built validation layer catches better and cheaper. They rebuilt the checkpoints as a validation stage — automated checks plus a single sampled-audit queue — rather than five sequential human reviews. This was an L2/L3 move, and it only became possible after the L4 agent existed and produced evidence.

The result: end-to-end clearance time dropped from 4.2 days to 11 hours, and the automation of the task, which had been three-times on its own, translated into a 9× end-to-end improvement once the workflow was rewired. Two thirds of the value came from the organizational change, not the technical change.

The lesson is the single most important practical point in the book: the value of AI is realized at the workflow level, not the task level. Optimizing tasks inside an un-rewired process yields a fraction of the available value. Optimizing the workflow yields multiples.

---

## Chapter 7: The Operating Model — Six Roles, Not One AI Team

### Six distinct roles

When AI enters an org, the temptation is a single central team. The second edition's position is stronger and more specific: you need six distinct roles, and collapsing them into one is the most common structural mistake. They fail for opposite reasons — the platform engineer fails because there's no business problem, and the product manager fails because there's no platform.

The first role is the platform or infrastructure engineer, who owns the substrate: models, the eval harness, vector store, auth, cost controls, and CI for prompts. This person succeeds when teams build on it in days rather than weeks, and the typical failure is building a platform nobody uses while optimizing for elegance.

The second is the AI product manager, who owns the workflow: what the outcome is, who owns it, and what "better" means. This person succeeds when the KPI moves and stays moved, and the typical failure is shipping features nobody needed.

The third is the AI engineer, who owns the agent: retrieval, tools, orchestration, and prompt architecture. This person succeeds when the agent is reliable at its job, and the typical failure is over-engineering agents for tasks that needed a script.

The fourth is the data engineer, who owns the context: pipelines, freshness, schemas, and the semantic layer. This person succeeds when the agent reads current, well-structured data, and the typical failure is data that goes stale with nobody owning freshness.

The fifth is the domain expert or ops lead, who owns the judgment: what good looks like, edge cases, and escalation criteria. This person succeeds when they can express "good" as a rubric, and the typical failure is becoming a bottleneck reviewing every output.

The sixth is the change or adoption lead, who owns the people: training, incentive alignment, SOP rewrite, and the feedback loop. This person succeeds when new behavior is the path of least resistance, and the typical failure is being ignored, in which case adoption dies at 15%.

Two roles get systematically under-resourced — the fourth and the sixth — and both are load-bearing. Without a data engineer, the agent is confidently wrong about anything that changed after training. RAG masks this but doesn't fix it, because retrieval over stale data returns stale answers more confidently. Without a change lead, the agent is technically excellent and operationally ignored. No amount of accuracy fixes a workflow where adopting the tool is additional work.

### The two-loop operating cadence

A rewired org runs two loops at different speeds, and confusing them is another common failure.

The fast loop is the workflow loop, running daily or weekly. It goes: ingest, retrieve, reason, act, validate, learn. This is where the agent lives. The cadence is continuous, with human review sampled at a rate set by risk, and the owner is the team that owns the outcome.

The slow loop is the learning loop, running monthly or quarterly. It goes: analyze failures, find the pattern in failures, decide what to fix at the process, model, context, or rules level, change it, and verify the metric moved. Its cadence is monthly, and its owners are the AI PM plus the domain expert.

> **EXHIBIT 7.1 — The fast and slow loops.** The daily workflow loop owned by the outcome team, and the monthly learning loop owned by the AI PM and domain expert, with failure samples flowing up and new context, rules, and process flowing back down.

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

Most teams run only the fast loop. They fix individual failures — "the agent got this case wrong, let me add a rule" — and never aggregate. After 200 individual fixes you have a brittle system with no knowledge of its own failure distribution. The slow loop is what converts a pile of individual errors into a system property: "our failures cluster on multi-entity cases" is a workflow segmentation problem, not a prompt problem.

### Standing up the six roles

The sequence runs in seven steps, and it produces a specific artifact at each one.

The first step, in week 1, names one outcome owner per rewired workflow — a person, not a committee — and produces an outcome charter. The second, over weeks 2 to 6, stands up a thin platform rather than a platform team: model access, an eval runner, a prompt and agent registry, and a cost dashboard, delivered as a platform in a repo. The third, in week 2, assigns a domain expert with protected time — 20 to 30 percent, not "when there's time" — yielding a named expert and calendar. The fourth, over weeks 2 to 8, attaches a data engineer to fix the specific context gaps the workflow hits, producing a freshness SLA per table. The fifth, from month 1 onward, runs the slow loop on a schedule: a monthly failure review and a quarterly process change, yielding a failure taxonomy. The sixth, in week 4, puts a change lead on the outcome's team rather than the central team, producing an adoption plan per team. The seventh, before scale, rewrites incentives by tying a share of team compensation to the workflow KPI, yielding updated compensation.

Step 3 is the one that gets botched. "The domain expert will help when needed" means the expert helps never. Budget 20–30% of their time. If you can't protect that time, don't start the workflow — you will build an agent nobody can evaluate, and you'll discover the failure three months in.

### A healthtech company that had built the agent but not the org

A healthtech company working on payment reconciliation hired a Head of AI, gave them a team of four engineers, and pointed them at "make the reconciliation faster." Eight months later, they had a working demo of an agent that reconciled 80% of claims — and a business that had not changed a single process.

Four of the six roles were missing, and specifically these.

There was no domain expert with protected time. The Head of AI had been reverse-engineering what "correct reconciliation" meant from ticket comments, and was slowly becoming a worse version of the person they should have been talking to.

There was no data engineer. Claims data was six days stale on average with no freshness SLA, so every "agent works great in the demo" result was measured against last week's numbers.

There was no change lead. The ops team had to add a new review step to their day, with no change to their throughput quota and no upside for them. Rational behavior: they didn't adopt it.

And there was no outcome owner. The Head of AI reported to the CTO. The ops team reported to the COO. Nobody in either line owned the outcome of faster reconciliation.

The fix took one quarter. The COO and CTO jointly named a single accountable outcome owner — a Director of Revenue Integrity — with authority over both the ops team's process and the AI roadmap for this workflow. This was an L1 change: it redrew a decision right. The Director blocked 20% of one domain expert's calendar for reconciliation rules and published a rubric of 40 reconciliation scenarios as the eval set. A data engineer fixed the freshness gap, moving the claims pipeline from a six-day-stale batch to 15-minute streaming with an alert on partition lag. The ops team's quota changed from "reconciliations processed per day" to "reconciliations resolved without rework," and 10% of their variable compensation moved onto the second; adoption went from 22% to 91% in six weeks. This was the change, not the model. Over the following two quarters, the agent's autonomous share went from zero to 68% of non-exception claims.

The lesson is that eight months of engineering produced 80% accuracy, while four months of organizational work produced the business result. The second is not optional garnish on the first — it is the work.

---

## Chapter 8: The Feedback Loop — Why Your AI Strategy Is Failing Quietly

The second edition puts a mechanism at the center that the first edition mentioned only in passing. The feedback loop between AI capability and organizational design runs in both directions, and most organizations notice only one of them.

The forward direction is the obvious one: better AI means more work becomes automatable, which means the organization design has to change.

The backward direction is the underrated one. Organization design produces better data and better feedback, which produces better AI. An organization structured to produce handoffs produces handoffs, and handoffs produce the error-prone, context-poor interaction that makes both humans and agents worse. An organization designed so that a single agent owns an outcome end to end instead produces clean, continuous, structured state, which is exactly the substrate that makes the next agent better.

Concretely: if one agent owns the reconciliation end to end, it needs the claim, the policy version, the prior decisions, and the exception history in one structured context. Building that context is building the data foundation. The organization redesign and the data foundation are the same project.

### Three feedback loops, and how each one fails

Three loops run in every serious AI deployment, and each has a healthy form and a broken form.

The loop between model and workflow is healthy when workflow failures produce evaluation cases, evaluation cases improve the model, the model handles more, and the workflow absorbs the capability. It breaks when the model improves in the lab while the workflow stays unchanged and nothing transfers.

The loop between human and agent is healthy when human corrections become training and evaluation signal. It breaks when humans correct in silence, the signal is never captured, and the agent never improves.

The loop between outcome and incentive is healthy when team compensation is tied to the outcome metric, so behavior changes. It breaks when compensation is tied to activity, so behavior stays the same and the tool is used ceremonially.

### The three bottleneck rules

Everything about how you deploy AI resolves into three bottlenecks. Know which one you are hitting, because the fix differs completely.

The first is the hot path bottleneck. Something inside the workflow takes 90% of the time and is human-bottlenecked. Put the agent exactly there. Do not redesign the workflow yet.

The second is the cold start bottleneck. Nobody has ever done this workflow with AI, so you have no baseline and no intuition for what good looks like. Run it human-first for two weeks and measure it. You cannot evaluate what you have not defined. This is the most-skipped step, and it is why so many AI projects fail on "it felt worse."

The third is the unblocking bottleneck. The AI works fine, but the workflow is blocked by something else: a data pipeline that is down, a legal review, a change-management hold, an approval chain. Do not touch the model. Unblock the non-AI thing.

If you cannot state in one sentence which of the three bottlenecks you are hitting, you are not ready to act, and acting will waste a quarter.

### Capturing human corrections as structured signal

The most valuable and most commonly wasted asset in any AI deployment is the corrections your domain experts already make. They are usually made in email, Slack, or a Jira comment, and then they evaporate.

Every human override of an agent output should be logged with four things: the agent output, the correction, the reason category from a fixed taxonomy such as `wrong_policy_version`, `missing_context`, `ambiguous_request`, or `edge_case`, and the cost of the correction in minutes.

Without the reason category you have a pile of examples. With it, you have a failure distribution, and a failure distribution tells you where to spend the next month. If 30% of overrides are categorized as `wrong_policy_version`, your next month is a data-freshness project, not a prompt project. That is the whole game.

### Running the slow loop on a fixed cadence

Monthly, 60 minutes, same attendees, same artifact. The agenda itself is mechanical.

Pull the last month's override log, which takes 10 minutes. Cluster by reason category, another 10 minutes, which produces the failure distribution. For each cluster, pick one root cause and one layer to fix, which takes 15 minutes. Assign an owner and a date, 10 minutes. Write the decision to a shared log, 5 minutes. Then sanity-check whether the cluster is big enough to be worth fixing this month, 10 minutes.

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

### Changing one layer at a time

When a cluster of failures appears, resist the urge to fix it with a prompt tweak. Diagnose the layer first, because each layer has a different remedy.

If the reasoning is wrong on a clear, well-specified task, the layer is model capability, and the fix is a better model, better decomposition, or tool use. If the reasoning is right but the facts are wrong or stale, the layer is context and retrieval, and the fix is retrieval tuning, chunking, a freshness SLA, or a semantic layer. If the facts are right but the process is wrong and the output is unusable in the next step, the layer is the workflow, and the fix is to change the downstream process so it can accept machine output. If the output is technically fine but policy forbids it, the layer is rules and policy, and the fix is to change the policy, which is an L1 or L2 change. And if the cases are genuinely ambiguous, the layer is judgment, and the fix is to escalate, accepting that some human work remains.

Then verify the metric moved. A fix that does not move the workflow metric was not a fix. Close the loop: after each change, re-run the evaluation set and confirm that the business metric, not just accuracy, improved.

### When the model was never the problem

A SaaS company built a support agent. Accuracy on their evaluation set was 88%. But support CSAT was falling, and the team was convinced the agent was bad.

What was actually happening is that they had run the fast loop constantly, fixing individual bad responses, and the slow loop never. There was no monthly failure review. When they finally ran it, the failure distribution was stark.

By far the largest bucket was `wrong_policy_version` at 31%, because ticket macros were versioned manually and the agent read last week's policy. `missing_context` accounted for 24%, because account history lived in a separate tool the agent could not call. `ambiguous_request` was 18%, genuinely ambiguous cases that needed escalation criteria, which did not exist. `tone` was 14% — different from human tone, but customers rated it higher. And `actual_wrong_answer` was 13%, true reasoning errors and the only bucket that prompting work would have fixed.

The insight is uncomfortable. Only 13% of failures were "the model is bad." The 31% was a data-freshness problem the team had assumed was a model problem for four months. And the 14% of "tone" failures were actually customer preferences the agent was already winning. The team had been burning engineering time optimizing the wrong bucket without knowing it.

So they changed three things: they automated the policy-version pipeline, so macro changes now publish to the retrieval index within minutes; they gave the agent read access to account history; and they wrote escalation criteria for the `ambiguous_request` bucket, which sounds trivial and was not. No model change was needed for 55% of the failures.

The result was accuracy rising from 88% to 91% — a small move — while CSAT turned from falling to rising, because the human agents were now handing off fewer surprises and handling fewer rework loops. The business metric moved. The accuracy metric barely did.

The lesson is the one to carry out of this book. In production AI, the metric you optimize and the metric the business feels are often different. Always confirm your improvement lands in the business metric. And always run the slow loop before deciding that the model is the problem.

---

# Part II — The Operational Playbooks

## SECTION ONE — Creating the Transformation Roadmap

*A business-led roadmap is the blueprint for a successful Tech & AI transformation.*

## Chapter 9: The Five Sins — Why Transformations Stall Before They Start

Imagine yourself sitting at the executive C-suite table of a large company.

The CEO turns to their CIO and asks how the digital transformation is going.

The CIO proudly responds that the company has implemented 55 use cases and is working on 18 more.

The CFO appears slightly ticked off and retorts that they have been investing a fair amount in this, and while they know digital is important, they do not see the returns.

The business unit leaders do not say anything. They are too far removed from the use cases in their business, and their body language clearly says: another IT project that will not deliver any business value.

The CEO continues, asking what about AI. Should they not be investing more in it? The board keeps asking about this.

The CIO jumps in again, saying of course, but first they need the data in good shape, and that is why a data cleaning effort is being proposed.

The CEO probes how long that will take. After a short pause the CIO estimates a few years to complete.

More eyes roll. The CEO is thinking about hiring a chief AI officer.

### The five sins

Variations of this conversation happen frequently across C-suites, and they reflect five major Tech & AI transformation sins.

The first sin is that business leaders aren't leading it. The CEO thinks it is the CIO's, or the CDO's, or the CAIO's job to take the business into the AI age. This is usually a symptom of a larger pattern: delegating the job of reimagining the business with technology.

The second sin is a use-case implementation race. The motto is "the more the merrier," and the result is a profusion of undirected, often low-value activity. This issue has been playing out again with GenAI.

The third sin is that benefits aren't meaningful, or aren't tracked. You get incremental improvements whose impact is not well measured, so the CFO cannot see anything reaching the bottom line. This happens because business leaders don't feel confident signing up for big change, so they default to small.

The fourth sin is no shared understanding of what to do. Executives talk past each other, misunderstand goals, and fail to progress as a team. It never had to be articulated, because it was never theirs to articulate.

The fifth sin is treating the transformation as an IT project. The range of capabilities that make transformations succeed — talent, operating model, data management — is ignored or paid lip service to. The transformation was funded as a project and staffed as a project.

These symptoms are often the product of exactly two overarching causes: misaligned leadership and insufficient planning. If you do not address them at the strategic planning stage, you can virtually guarantee muddled execution down the road.

### Why this scene is so common, and so costly

Notice that every party in the room is behaving rationally given what they know. The CIO is reporting activity because activity is what is visible and countable. The CFO is asking about returns because he has no instrument to see them. The business unit leaders are silent because the use cases are not theirs. The CEO is reaching for a new hire because the accountability gap is real and hiring is the fastest available fix.

The scene is not a failure of intelligence. It is a failure of structure. And that matters enormously, because structural failures are cheap to fix — but only if you diagnose them as structural rather than as a people problem. A CEO who concludes "my CIO isn't performing" hires a chief AI officer, and 18 months later has the same conversation with a worse budget.

The one diagnostic question that unlocks the whole thing is this: in this organization, does the person who owns the business outcome also own the technology that serves it? If the answer is no — if a CIO owns the technology and a business leader owns the outcome — then sins 1, 3, 4, and 5 are structural, not behavioral, and no amount of exhortation will fix them.

### Calling a time-out

If any of these issues is affecting your company, call a time-out. No matter where a business is on its transformation journey, it is never too late to reset. By clarifying what you want to achieve and aligning around a plan to do it, you can create tremendous excitement and conviction about the journey ahead.

A time-out is a specific thing, and it is not a strategy session. It has six elements and takes roughly half a day.

The five sins walk-through comes first: name which sins are present, in the room, with the CEO present. That takes 30 minutes. Next is the outcome-owner map, where for each candidate domain you identify who owns the business outcome and who owns the tech, marking every gap; 45 minutes. Then the economic ambition — what return is required to justify the investment, informed by the six questions in Chapter 2 and the ledger in Chapter 15; 30 minutes. The domain shortlist follows, one to three domains selected by economic leverage point rather than a list of 55 use cases; 45 minutes. Then the explicit commitment, where each C-suite member states what they will personally do differently; 30 minutes. And finally the cadence: when does this room reconvene, and on what metric; 15 minutes.

The CEO's presence is non-negotiable. A time-out without the CEO in the room produces a document. A time-out with the CEO in the room produces the thing the manifesto's theme 4 calls conviction.

### What a time-out looks like when it works

Consider a $4B industrial distributor, 24 months into an "AI transformation." The board had asked for AI progress twice, and the CEO had responded with a use-case count. Then the CEO's board chair said something that landed: if you told me what would change in this business in two years, and I asked how we'd get there, could anyone in that room answer? Nobody could. Not because they lacked ideas, but because nobody owned the business outcome that the ideas would move.

The time-out ran for four hours with the CEO present and one rule: no use cases could be named until the domain and the outcome owner were.

The room produced three things in that session.

The outcome-owner map was damning. Of 22 use cases in flight, 19 had no business owner who could name the metric — the technology owner had it, but the outcome owner did not. Two use cases had two owners, which is worse than none, because no one could be held accountable for a shared metric.

The domain shortlist was not what anyone expected. The CEO had assumed customer service would be the domain. It wasn't. The room worked backwards from the P&L and found that inventory allocation was the economic leverage point, because a distributor's margin is set by working capital turns, and the AI opportunity was not to serve customers better but to decide which stock goes to which customer faster. Three use cases had already been built in customer service — a chatbot, a summarizer, a sentiment tool — and not one of them touched working capital.

The explicit commitment was the part that actually changed things. The CFO committed to moving from use-case funding to domain funding with a business P&L metric, and to killing three use cases with no owner. The CIO committed to embedding rather than staffing: one engineer per domain team, no central AI delivery organization. The CEO committed to chairing the domain review monthly, with the domain owners presenting outcomes rather than the CIO presenting activity.

Eighteen months later, inventory turns had improved 11%, the three orphaned use cases were retired, and the domain review had become the forum where the CFO and CIO stopped talking past each other. The use-case count fell, from 22 to 9, while value rose.

The lesson is that the time-out did not produce a strategy. It produced a decision to stop three things, a change in how money was allocated, and a monthly forum with the right people in it. That is what fixing sins 1 through 5 looks like in practice, and not one of the five interventions was technical.

---

### How Section One is organized

The real book's Section One is seven chapters, and they run in a deliberate order — from people and alignment through economics and focus to execution mechanics and capability. Here is how that maps onto this manuscript.

Real book Chapter 1, "Inspired, aligned, and ready to go: working with your top team," lives here in Chapter 10 (learning journeys, vision, four leader traits), in Chapter 1's themes 4, 5, and 12 (leadership capability, talent density, learning journeys), and in Chapter 17 (rotating people through the loop). Real book Chapter 2, "The economics of Tech & AI transformations," lives here in Chapter 2 (the six questions, 20% EBITDA, three domains or fewer, 3x cash-on-cash, stage-gating, waves) and Chapter 15 (the full ledger, the $3:1 discipline, the holdout counterfactual). Real book Chapter 3, "Focus on business domains, not use cases," lives here in Chapter 3 (domain versus use case versus task, the three benefits of depth, the value-feasibility matrix, the new-business funnel) and Chapter 11 (the seven-step workflow hunt, domain selection). Real book Chapter 4, "Have business leaders lead the reimagination of their domain," lives here in Chapter 7 (the six roles, the outcome owner) and Chapter 14 (rules of work). Real book Chapter 5, "Reimagining workflows with agentic AI," lives here in Chapter 13 (the deployment ladder, error-cost economics) and Chapter 12 (the eval harness). Real book Chapter 6, "You're only as good as the capabilities you build," lives here in Chapter 6 (the two theories, the level-by-level rewrite) and the Introduction (six capabilities, three eras). Real book Chapter 7, "The ultimate corporate team sport," lives here in Chapter 1 (the manifesto's 12 themes), Chapter 16 (eight ways to fail), and Chapter 18 (the 90-day plan).

The through-line of Section One is a single argument: the roadmap is a business artifact, not a technology artifact. Every one of the seven chapters is a different way of saying that the transformation's plan has to be written, owned, and funded by the business, with the technology as the enabling instrument rather than the protagonist.

"How" beats "what." Real book Chapter 6 is the compressed version of the entire book's thesis: two companies can buy the identical model, on the identical date, for the identical price, and one of them will outperform, because of how they built the capabilities around it. If your roadmap reads like a list of what you'll buy, it's already wrong.

---

## Chapter 10: Inspired, Aligned, and Ready to Go — Working With Your Top Team

### Who is in charge?

If your answer to "who's in charge of your Tech & AI transformation?" is just one person, that's a telling sign, and not a good one. In our experience, it means the top leadership team is not taking responsibility for harnessing technology to drive business innovation. Without aligned business leaders working in concert, your transformation is DOA.

The truth is that each of your top leaders must become skilled at leading their organization in this Tech & AI age, aligned on a vision of what they are trying to accomplish together, and committed to leading differently.

Note the plurality. "One person in charge" is the failure state — a CIO with a mandate and no coalition. The healthy state is a team in concert. Chapter 9's scene showed why: a single owner, the CIO, can only report activity, because activity is all one person can see.

### Building tech-savvy senior executives

It is not unusual for leaders to be misaligned when it comes to their Tech & AI transformation. Executives on the leadership team often approach this effort with different priorities and perspectives because they lack both a common understanding of technology and the pattern recognition of how technology opens up business possibilities.

Does that mean they need to know how to code in Python? Of course not. But it does mean they need to understand basic concepts: what is an agentic workflow, what does a data engineer do, why does cloud architecture matter?

Leadership teams must develop a common language when discussing Tech & AI, and a shared understanding of what it means. This knowledge foundation is critical for building personal conviction about the potential at stake and what it will take to capture it.

The evidence that this matters is strong. This is what Peter Weill and his colleagues at MIT refer to as being digital savvy, meaning understanding how to use technology. Their study found that as the percentage of top management teams with digital savvy increases, performance increases for net margin, revenue growth, and valuation: digitally savvy leadership teams outperformed on revenue growth and valuation by over 48%, while only 7% of large companies had digitally savvy top management teams.

Seven percent. That shortfall is still all too common, and it explains a great deal of the gap between companies that get value from AI and companies that don't.

These findings confirm our own experience on the ground. Too many leaders shortchange their efforts to build their tech knowledge, leaning instead on buzzwords and superficial levels of understanding. That won't do.

¹ Weill, Woerner, and Shah, "Does your C-suite have enough digital smarts?" *MIT Sloan Management Review*, March 3, 2011. Weill's team defined digital savvy as having "an understanding, developed through experience and education, of the impact that emerging technologies will have on a business's success over the next decade."

### The learning journey — going slow to go fast

In many ways, leaders should be embarking on lifelong learning journeys, which we take up in more detail in Section Two. But to get your transformation started, or restarted, on the right foot, building a tech-savvy leadership team requires investing time in digging into technologies and their implications, and learning from other companies that are further along on their journey.

In our experience, a leadership learning journey is the most important thing a CEO can do to effectively launch or accelerate a Tech & AI transformation. We call this "going slow to go fast," and this initial investment greatly accelerates progress.

A typical learning journey for top teams has three elements. Executive upskilling covers the basics about technology, how it applies to their business, and what organizational capabilities are needed to take advantage of it; it produces a shared vocabulary, which fixes sin 4. Go-and-see visits take the team to innovative companies, including those outside your peer set, to be inspired by what's possible and to build pattern recognition; they produce conviction, which fixes sins 1 and 3. Art-of-the-possible workshops build pattern recognition and conviction on how Tech & AI can transform specific business domains; they produce domain selection, which fixes sin 2.

Some CEOs prefer to take their team offsite for an intense three-day program where they learn together. Others prefer organizing a set of learning sessions over a period of three to four months. A representative three-day program starts with foundations, agentic workflows, and value on day 1; moves to talent, data, and tech platforms on day 2; and finishes with management agendas and leading change on day 3.

> **EXHIBIT 1.1 — A three-day top-team program.** *Day 1 covers foundations, agentic workflows, and value. Day 2 focuses on talent, data, and tech platforms. Day 3 details management agendas and leading change.*

The rule of thumb is a minimum of 20 hours of learning. Plan on having each top executive invest a minimum of 20 hours of learning, and generally more than that, before they can effectively lead a tech-enabled business transformation with their colleagues.

Twenty hours is a floor, not a target. It is roughly the threshold at which an executive stops needing a translator to understand a proposal and can evaluate it directly. Below that threshold, every AI proposal routes through the CIO or a vendor, and the leadership team is managing reports about technology rather than making decisions about the business. Above it, the top team can interrogate a plan on its merits, which is the entire point.

The instruction to visit companies "outside your peer set" is deliberate and the most-skipped part. Visiting a bank to learn about banking teaches you what your competitors do, which is usually nothing new. Visiting a company from a completely different industry teaches you what is possible, which is the thing a leadership team actually lacks. Pattern recognition for how technology opens up business possibilities does not transfer from within your peer set.

### Aligning on a vision

As the top team goes through this learning journey, a vision will start to emerge. We say "emerge" because this vision will become refined and more precise over time. It then acts as the company's North Star, providing a clear destination for how the business could be transformed with technology.

This is a key point. We don't care about implementing AI for AI's sake, and it is not a GenAI push. We don't care which technology gets deployed in the end — we only care about the business performance improvement it creates. We embrace any technology and nontechnology approach that helps achieve the business outcome. The vision, therefore, should not be just about technology.

It is a business transformation enabled by Tech & AI, not an AI transformation. This may seem a matter of semantics, but it is a fundamentally different mindset for how you approach change.

Strong visions have some common ingredients: an aspiration, often anchored around the customer, as well as expected economic value. The vision should also specify which business domains would be reimagined, and it should articulate the new capabilities required to deliver. Exhibit 1.2 shows what this kind of vision was for a global consumer packaged goods company.

> **EXHIBIT 1.2 — Anatomy of a vision (global CPG company).** The vision has three stacked layers, and it reads top-down from aspiration to delivery capability.

The three layers are stacked. Aspiration holds the growth and EBIT goals, anchored around the customer. Reimagined business holds the customer journey and the supply chain. New capabilities hold the talent, tech, and data assets.

Read Exhibit 1.2 from the bottom up, and it becomes an execution plan. "Talent, tech, and data assets" are the deliverables — they are what the transformation must build. "Reimagined business" is the target — the customer journey and supply chain, redesigned. "Growth and EBIT goals" are the scoreboard. Most visions get this backwards and lead with the technology layer, which produces a document that describes what to buy. A vision written top-down from aspiration produces a business case; a vision written bottom-up from capabilities produces a plan. Both are needed, and the order is what tells you whether the team has thought about delivery.

The vision should be anchored in the overall business strategy of the company. You know you are on the right track if it incorporates four ingredients.

The first is industry context. Start with the major trends, particularly technological ones, shaping your industry. In the CPG example, direct-to-consumer marketing is one such trend, and it is changing how CPGs build their brands and generate consumer demand. Be deliberate about whether your vision sufficiently integrates fundamental trends; failing here builds a plan that will be obsolete in 24 months, because the market moved.

The second is business model leverage points — a handful of key customer and economic leverage points. In CPG: pricing, promotion, distribution, and assortment. In mining: yield and throughput. In insurance: underwriting and claims management. Your vision should hinge on activating a core leverage point, because that is how the transformation creates the most value; failing here diffuses effort across 55 use cases, which is sin 2.

The third is competitive advantages, meaning amplification of existing advantages with technology. Walmart's e-commerce strategy is built around its store network, large customer base, and brand. Failing here means trying to build a new advantage from zero, which no transformation can fund.

The fourth is a strategic flywheel: harnessing Tech & AI capabilities to create reinforcing loops that build ever more value over time. Failing here produces a one-time gain that decays, with no compounding.

On the flywheel, companies create strategic distance over their rivals by harnessing Tech & AI capabilities to create reinforcing mechanisms that build ever more value over time. This dynamic is captured in a strategic flywheel (Exhibit 1.3), which shows causal relationships in the form of reinforcing loops.

Flywheels tend to be industry specific. In our example, the global CPG company has well-known brands that generate rich, first-party consumer data which can be used to drive better consumer activation, product innovation, and merchandising insights for its retail partners.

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

How to read it: the loop is closed and reinforcing. Each turn around the flywheel produces more value and more capability. Break any link and it becomes a one-time gain that decays, which is the failure mode listed above.

A flywheel you can't describe is a slogan. If you can't draw the loop and name what feeds back into what, you don't have a flywheel. The test is simple: more of this produces more of that, which produces more of this.

Having clarity on your strategic flywheel will help you stay the course and focus your efforts on what matters. It will also sharpen your communications about why it is so important to invest in and focus on this Tech & AI–enabled business transformation.

Creating a good vision is hard work. It won't come overnight, and you should expect to iterate as you progress on the journey.

The flywheel matters more than the aspiration. A vision without a flywheel is a one-time target, and one-time targets get met and then the transformation "completes." A vision with a flywheel describes a mechanism that gets stronger with use, and that is the same reason Chapter 17's claim that "the second workflow is faster than the first" is the real measure of capability. Both are the same idea: compounding beats targets.

### Committing to lead differently

A Tech & AI transformation is different from a large cost reduction program or a big ERP implementation in many ways, but especially in what it requires from the top team. While the specifics of your transformation may not yet be clear at this stage, the leadership mindset should be.

Four questions calibrate whether your top team is ready, and each has a "yes" that looks like something in practice.

Are your business leaders crystal clear that this is about business innovation and therefore they must lead it? A yes looks like rolling up their sleeves to do the hard work of reimagining the business with technology. If they lead a priority area, they should expect to invest 20% to 40% of their time in it.

Is your top team ready to work together as a unit? Unlike a cost transformation where each executive is assigned a target, a Tech & AI transformation requires much more collaboration. Successful top teams have a shared sense of accountability for meeting the transformation's objectives.

Are your ambitions for the next three to five years truly game changing? The job of the top team is to create big improvements in business performance, not incremental ones. Aim for more than 20% bottom-line improvement through better customer satisfaction, unit cost improvements, or by offering new products and services.

Has each of you committed to investing in your own learning journey? Serious time set aside to learn from other companies, read about technology, engage with tech leaders in the organization, attend seminars, complete a university course, and hunt for diverse perspectives.

Take the list above into your next top management meeting and ask the question: are we leading this transformation with the right mindset?

The 20% to 40% number is the one to check against reality. It is the difference between "supporting" and "leading." A business leader who is genuinely leading a domain transformation is spending roughly a day a week on it, which in most organizations means their day has to be structurally different, because the calendar of a senior executive is fully allocated to the existing business. If nobody's calendar changed, the transformation has no chance. That is Chapter 9's sin 5 in its most concrete form.

### What it takes to lead a rewired organization

This chapter has laid out some of the key requirements of the leadership team. However, when we work with leaders, one of their most frequent questions is: what does this all mean for me?

That's not necessarily an easy question to answer. Strong rewired leaders need to navigate fundamental change that far outpaces anything they've seen before, and lead teams on initiatives that they themselves have never undertaken.

Through our work, we've observed that the best leaders are conviction forgers, fearless learners, organizational architects, and forever transformers.

#### Conviction forgers

Many senior leaders are hesitant to make significant commitments of time and money to AI. That's often because they just don't have the conviction that a Tech & AI transformation is essential to the healthy growth of the business.

Rewired leaders understand that having true conviction is not a matter of being bold or having blind courage. It's the outcome of a deliberate and intentional process to answer the strategic "why."

This process of building conviction, and it is a process that takes months sometimes, entails developing a vision and proof points anchored in value creation, often informed by successful examples from other companies or internal experimentation, and shaped by a willingness to appropriately challenge established orthodoxies. This process helps leaders avoid transformation traps, like settling for incremental improvements or backing down from the necessary commitments when they run into inevitable barriers and challenges.

A worked example. At Freeport-McMoRan, a global mining company, it was the head of North American operations, the CTO, and the CIO who were open to understanding how AI could be applied to improve their mining operations. They built conviction when they saw the value created during an at-scale test at one of Freeport's major production facilities. That success convinced them to align the leadership team around the effort and scale it across the company. The rest is history. Freeport created game-changing value with AI and continues to lead the industry in operational performance (see the case study in Chapter 38 of the published book).

The mechanism to copy is worth noting. Conviction did not come from a strategy document or a vendor pitch. It came from seeing an at-scale proof point in their own operation. Note the sequence: three named executives were open enough to look; a test was run at real scale, not a pilot; the value was observed directly; and only then did the wider team align. This is why Chapter 9's time-out and this chapter's learning journey have to happen before the domain selection — you cannot build conviction for a domain you have not seen work.

#### Fearless learners

The reality of our technology-infused world is that the half-life of relevant skills is shrinking. The faster tech advances, the faster our skills become irrelevant.

Rewired leaders know that learning, adapting, and questioning are not just the key to effective leadership but also personal growth.

This level of learning is much more than reading extensively and taking the occasional class on coding. Rewired learners are driven by curiosity and obsessed with new ideas, how things really work, and what the second-order implications are — they don't just ask "what does this do?" but also "how does this affect the things we already do?"

One marker of the rewired learner is that they look outside the traditional boundaries of their business or sector to see what's happening in other fields, and what that might mean for their own business.

#### Organizational architects

At the heart of every Tech & AI transformation is a people transformation — a fact we often hammer home. There is no way to successfully rewire an organization without getting the people side of the equation right (we address this in more detail in Sections Two and Three).

Rewired leaders take this reality to heart by typically spending most of their time on people questions — recruiting to upskilling to operating models to culture. They are present and visible, often providing the connective tissue for the organization. They actively influence the composition of the top 300 leaders by bringing in new talent, making unconventional promotions, and removing blockers. They understand how talent drives organizational speed and business innovation.

Rewired leaders take on the role of organizational architects for the age of AI. They roll up their sleeves to tackle knotty operating model questions — cross-functional constructs, incentive structures, and governance — that lie at the heart of whether transformations succeed or flounder.

This all-in commitment to talent is often one of the biggest challenges for executives, because it takes them out of their traditional organizational constructs into designing operating models for speed and innovation.

#### Forever transformers

At the beginning of this book, we stated that leaders will be rewiring their businesses for the rest of their professional lives.

Rewired leaders embody the idea that a Tech & AI transformation isn't a project to be completed but a new way of running the company — fast, data-driven, constantly innovating and scaling.

They exhibit real "stick-to-it-iveness." You can tell who they are. One or two years into the transformation, they still show up for, and participate in, the key meetings; they actively resolve issues and don't wait for them to grow into big hairy problems; they celebrate wins and give their teams moments to shine; and they are always thinking six to 18 months ahead.

This forever transformer focus is most notable in how they dedicate real time to adoption and scaling questions. Yes, they come to the "fun" meetings to develop strategies or demo a new product. But they also show up for the meetings that look at the upstream and downstream dependencies of an initiative and tackle the corresponding issues.

And as the transformation progresses, rewired leaders constantly push to evolve the roadmap to deliver more impact. In fact, they think of themselves as the owner of the roadmap. Without that focus, Tech & AI transformations slow down and stall out.

### Spotting the four traits in ninety days

Consider a consumer bank. Over 14 months, the top team had gone through two AI programs, and both had stalled. The board was asking the CEO for the third plan. Before starting it, the CEO did something unusual: she asked each of her nine direct reports to name the four traits, and to identify which of them, in her, the team saw most clearly.

The results were uncomfortable and useful.

On conviction forger, she expected to hear "you're our champion, you've been clear." What she actually heard was "you say AI is essential but you cancel the weekly when there's a sales issue." Conviction was present in words, absent in calendar.

On fearless learner, she expected to hear "you've been to conferences." What she actually heard was "you ask good questions but you don't go to the sessions. The CIO does." Learning was delegated, not done.

On organizational architect, she expected to hear "you've restructured the digital org." What she actually heard was "you approved the reorg. You didn't design it. And the operating model is still the old one." Architecture was approved, not authored.

On forever transformer, she expected to hear "you're driving the roadmap." What she actually heard was "you chair the review. You leave after the demo slot and the dependency discussion happens without you." Presence was ceremonial, not structural.

The 90-day intervention was four changes, one per trait.

On conviction, the weekly AI review moved permanently to the CEO's first slot of the day. If it slipped for two weeks, it was escalated to her CEO. Her calendar was restructured, not her words. That fixes the gap between claimed conviction and scheduled conviction.

On learning, the top team each completed the 20 hours — and the CEO went first, sitting in on a bank's day-1 session with another CEO. She then assigned each direct report a domain to learn deeply and present on. The learning produced the domain shortlist for free, because each executive found the domain where the value was most visible from the front line.

On architecture, the CEO took the operating-model design away from the CIO and did it with the CFO and the Chief Customer Officer, working through cross-functional constructs, incentive structures, and governance. Three months of work, and the operating model changed materially.

On forever transformer, the review's agenda was restructured so the dependency discussion came first and the demo last. Demos moved to a separate monthly forum. The point: in the original agenda, the demo always ran long and the dependency discussion never happened. This is the cheapest and most consequential change on the list.

Four quarters later, the third program shipped its first domain transformation, the use-case count fell from 61 to 19, and — the metric the CFO cared about — cost-to-serve fell 14% with CSAT up 3 points. The board stopped asking for a plan.

The lesson is that every one of the four interventions was a schedule or structure change, not a coaching or exhortation change. That is the pattern: rewired leadership is not a disposition you hope for, it is a set of calendar, agenda, and authority choices that either exist or don't. If you can't point to the meeting on the calendar, the trait isn't there yet.

### The leadership readiness check

Run this with your top team, scoring 0 to 2 per line. Any line scoring 0 is a blocker, not a gap.

1. The CEO chairs a standing review where outcome owners present business metrics, and it is the first meeting of their day.
2. Every top executive has completed at least 20 hours of structured learning in the last 6 months.
3. At least one member of the top team has visited a company outside our peer set in the last 6 months.
4. We have a written vision that names business domains, expected economic value, and required capabilities — and contains no technology names.
5. Our vision names our business model leverage points and our strategic flywheel.
6. At least one priority-domain leader is spending 20% to 40% of their time on the transformation.
7. The top team has shared accountability for the transformation objectives, not individually assigned targets.
8. Our stated ambition is more than 20% bottom-line improvement, with the mechanism named.
9. The review agenda puts dependencies and adoption first, demos last.
10. Someone is explicitly the owner of the roadmap, and it evolves monthly.
11. We have named our conviction forger, fearless learner, organizational architect, and forever transformer — with evidence for each.
12. We have a flywheel we can describe as a reinforcing loop, not a slogan.

Interpretation runs in three bands. A score of 0 to 8 means the transformation is being led by one person, or by nobody; start with items 1, 2, and 4. A score of 9 to 16 means you are aligned but not yet operationalized, and the likely gap is 6 and 9 — the commitment is in words, not in the calendar. A score of 17 to 24 means you are leading in concert, and your next job is to make it survivable; see Chapter 17 on rotating people through the loop, because conviction decays when the founding team moves on.

The exercise is to take out a sheet of paper, write down the four leadership traits, and reflect on which leaders in your company exemplify them. Then assess yourself, and be intentional about shaping your personal development plan.

---

## Chapter 11: Playbook 1 — Finding the Workflow to Rewire

The first edition's most quoted idea is that AI should not be aimed at tasks, it should be aimed at workflows. A task is atomic and contextless — "summarize this contract." A workflow is a sequence with judgment points and handoffs — "resolve a dispute from intake to written decision." Tasks are easy to demo and easy to fail at scale; workflows are where value lives.

The distinction maps directly onto a budget of effort. At the task level, time to first value is days, the ceiling on value is low because you get a local speedup, and no organizational change is required; the win comes from speed. At the workflow level, time to first value is weeks, the ceiling on value is high because you get an end-to-end rewrite, and substantial organizational change is required; the win comes from the removal of coordination cost.

### A seven-step workflow hunt

Step one is to collect candidate workflows from three sources, not one. The complaint list asks what people escalate, redo, or hand off most — ask what everyone in this company complains about. The cost list asks which line items are large and growing, and comes from finance data. The cycle-time list asks which queues have the longest wait states, and you should look for the wait, not the work, because waits are coordination costs wearing a disguise.

Most companies only look at the cost list, which is why they pick the most expensive and hardest workflow. The complaint list usually contains the best candidates.

Step two is to score on frequency times tractability and filter hard:

```
Score = (weekly volume) × (tractionability of evaluation)

Reject if:
  - weekly volume < 20          (won't amortize maintenance)
  - no way to check correctness  (can't evaluate → can't improve)
  - requires a legal/clinical judgment you can't delegate
  - the "correct" answer changes weekly by policy
```

Step three is to map the workflow exactly as it is today. Not the org chart — the actual path of a real case, including the re-entries and the side-channel emails. This mapping is where you find the gold.

Step four is to count the handoffs and classify each. A context transfer, where B needs to know A's state, is high cost and entirely AI-reducible. A judgment gate, where B must approve A's output, is medium cost and only partially AI-reducible: narrow the exception criteria. A queue or approval for capacity, where you are waiting for a human to have time, is high cost and fully AI-reducible — this is pure coordination cost. Genuine expertise, where B knows something A cannot express, is low cost, necessary, and should be left alone. Legal and compliance sign-off is variable in cost and should be left alone too, though you can automate the prep.

Step five is to find the re-entry loops. A case that comes back to a step it already passed means work was done twice and context was lost. These are almost always free wins and they are invisible in org charts. Look for "re-opened," "returned to," "sent back," and "escalated and re-assigned."

Step six is to draw the target-state loop. For each step, one of four labels applies: the agent does it, meaning it is fully automatable; the agent drafts and a human approves, meaning it is a judgment gate; the human does it, meaning it is genuine expertise; or delete it, which is the step most companies won't draw.

"Delete it" is the most valuable label and the most likely to be skipped. A re-approval step that existed to catch a modeling error can simply be deleted once the modeling error can't happen. Draw the step in the target state first, then justify its existence — not the other way around.

Step seven is to write the target-state metric and the baseline: one number, measured today, with a date.

### A property manager's triage workflow

A property management company with 1,200 employees and 40,000 units wanted to "use AI for tenant communications." Vague. Step one forced them to enumerate candidates, and the winner was not communications at all. It was maintenance request triage, which was running at 6,200 requests a week at roughly $34 fully-loaded handling cost, and it had a clean ground truth, because work order type and urgency are known from the completed job.

Their handoff map for the triage workflow looked like this.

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

The handoff analysis found two structural defects.

The first was a step 2 re-entry problem. About 18% of requests were mis-categorized, sent back to the tenant — "which kind of leak is this?" — and re-entered as a new request. Twenty-two percent of total intake volume was re-entries of work already done.

The second was that step 4 was pure queue cost. A manager approving a $150 repair was a 1.5-day wait, and it wasn't a judgment — it was a policy threshold that nobody had automated. The judgment only existed above roughly $2,000.

The target-state fix was for the agent to categorize, with an "ask one clarifying question" path that resolves the ambiguity at the source and kills the re-entry loop; to auto-approve under the policy threshold; and to escalate only above it. The manager queue was deleted, not automated. It became a threshold instead of a role.

The results: intake volume fell 22% because re-entries were eliminated, median time-to-vendor-assignment went from 2.3 days to 3.1 hours, and the manager approval queue went from 1.5 days to zero for 94% of requests. Total cost per request fell from $34 to $11.

The best step was not adding AI to a step. It was deleting step 4 and eliminating the re-entry loop. Both were workflow fixes found by mapping, not by modeling. The model was table stakes.

---

## Chapter 12: Playbook 2 — Building the Evaluation Harness

If there is one technical discipline that separates organizations that ship reliable AI from those that ship demos, it is evaluation. And it is the discipline most likely to be skipped, because it produces no demos.

The core problem is simple: you cannot improve what you cannot measure, and the usual accuracy metric is not the business metric.

### Three layers of measurement

Three distinct things need measuring, and they are frequently conflated.

At the component layer, the question is whether the retrieval is right and whether the tool call is right. This is what the AI engineer cares about. A typical metric is recall@10 of 0.83.

At the task layer, the question is whether the output is correct. This is what the domain expert cares about. A typical metric is an exact match or a rubric score of 0.91.

At the outcome layer, the question is whether the business metric moved. This is what the outcome owner cares about. A typical metric is time-to-resolution down 62%.

A system can be 91% accurate at the task layer and fail at the outcome layer, because the 9% of errors land on the hardest, highest-value cases. This is not a bug; it's usually an artifact of how the evaluation set was sampled, easiest cases first.

The sampling trap is the thing to watch. Evaluation sets are usually built from the easy cases that are easy to label, while the production distribution is the opposite. A system that scores 91% on a curated evaluation set and 60% on production is not surprising — it's expected. Build the evaluation set from the real distribution, including the ugly tail.

### The three kinds of evaluation

The golden set is hand-labeled, fixed, and versioned. It is your regression suite, and the target is 100 to 500 carefully chosen cases covering the real distribution, including the tail. It is built by the domain expert, not the engineer. This is the single most important artifact in the whole project, and it is routinely skipped because "we need to start building."

Live traffic evaluation runs on production traffic and is scored asynchronously by a judge — an LLM with a rubric, or a model of the outcome. This is how you detect drift. Golden sets go stale; live traffic tells you the world moved.

The adversarial set is deliberately constructed cases designed to break the system: injection attempts, ambiguous inputs, out-of-scope requests, conflicting instructions, and edge cases in policy. It is built by the domain expert who knows where the bodies are buried.

### Standing up evaluation

Step one is to write the rubric before the prompt. The domain expert writes what a good output looks like — not "is it correct" but a scored checklist. This must exist before any engineering on the task. A rubric for a reconciliation agent might read like this:

- Correct policy version identified — 2 pts
- All required evidence fields present — 2 pts
- Recommendation consistent with policy — 3 pts
- Exception flagged where uncertainty > threshold — 2 pts
- Explanation readable by a non-expert — 1 pt

The score is out of 10. Auto-approve if it is 9 or above and exposure is under $50k. Human review otherwise.

Step two is to build the golden set from real cases, including the tail. Do not hand-write hypothetical cases; pull real historical cases. Pull in the cases where the human process escalated, took longest, or was overturned. Those are your edge cases, and they're the ones your evaluation set needs.

Step three is to wire the evaluation into CI. A prompt change that drops the golden-set score by more than your threshold does not merge. This single practice prevents the most common production regression in AI systems.

Step four is to add a live-traffic judge. Score a sample of production outputs daily with an LLM judge using the same rubric, plus deterministic checks where possible. Track the score distribution, not just the mean, because the mean hides the tail.

Step five is to build the adversarial set and run it weekly. Ask the domain expert: how would someone break this? Then write those cases.

Step six is to close the loop to the business metric. Weekly, check whether the task-layer metric moved and whether the outcome metric moved. If task improved and outcome didn't, you optimized the wrong thing — go find out why. This is usually because the improvement happened on the easy cases, or because a downstream process can't consume machine output well.

### An eval set that lied

An insurance company automated claims triage — first-pass assessment. Their agent hit 94% agreement with human assessors on their evaluation set, and they were about to go live company-wide.

What the evaluation set actually was: 300 cases, written by the AI team in the two months before launch, distributed mostly toward straightforward claims, because those were the ones the team could label quickly. They had 12 claims in the golden set.

What a real distribution looked like is where the trouble showed. When they sampled 500 claims from the previous 90 days, they found standard auto-renewable claims were 61% of volume with 2 minutes of labeling time, and 68% of that bucket was represented in the evaluation set. Multi-policy or overlapping coverage was 14% of volume with 45 minutes of labeling time, and only 3% of it was represented. Pending prior claims were 9% of volume at 30 minutes of labeling time, with 6% represented. Litigation-flagged claims were 3% of volume, took 2 or more hours to label, and had 0% representation. Total-loss and disputed claims were 8% of volume at 25 minutes of labeling time, with 9% represented. Fraud-indicators were 5% of volume at 60 minutes of labeling time, with 0% represented.

The three hardest buckets — 11% of volume, and disproportionately the high-dollar cases — were essentially absent from the evaluation set. Their 94% agreement was computed on the easy 89% of the world.

They found this before launch by sampling the real distribution in week 3 and asking the domain expert to "label 25 of these." The domain expert took nine days and said, "this is why you can't do this in an afternoon." That nine days was the single highest-leverage nine days in the project.

After re-balancing the evaluation set to match the real distribution, measured agreement dropped to 81%. Which was the correct number. The 94% had been an artifact of the sampling, and shipping on 94% would have meant shipping something that quietly failed on the claims that mattered most — exactly the ones involving litigation and fraud indicators.

They shipped at 81% task-layer agreement with a deterministic escalation rule: any claim above $50k, any litigation flag, and any fraud indicator went to a human. The result was 94% of volume auto-triaged and 6% escalated — and the escalated 6% was the right 6%.

Your evaluation set is a sample of the world, and a biased sample produces a fake number that feels great until it doesn't. Always sample the real distribution before you trust a metric. The uncomfortable gap between evaluation-set accuracy and real-world accuracy is not a modeling problem; it's a measurement design problem.

---

## Chapter 13: Playbook 3 — The Deployment Ladder

Most AI projects attempt a big-bang launch: the agent does the whole workflow and humans supervise. It fails, because the failure rate of an agent across a long workflow is multiplicative.

If each step in a five-step workflow succeeds at 90%, end-to-end reliability is 0.9⁵, or about 59%. If each step is 97%, end-to-end is 0.97⁵, or about 86%. This is why end-to-end agents feel unreliable even when every component is good, and it means the correct strategy is to reduce the number of steps the agent must complete, not to make each step marginally better.

This is the theoretical justification for a deployment ladder: move the agent's scope forward only as far as the current reliability supports.

### The six rungs

Rung 0 is Shadow. The agent's output never reaches the user; it runs the full workflow, logged, at 0% autonomy.

Rung 1 is Suggest. A human copies, adopts, or ignores; the agent runs the full workflow and proposes, at roughly 0% autonomy.

Rung 2 is Assist. A human edits before sending; the agent runs the full workflow and drafts, at roughly 30% autonomy.

Rung 3 is Auto within bounds. A human reviews exceptions only; the agent runs the full workflow and auto-executes within scope, at 60% to 90% autonomy.

Rung 4 is Auto with monitoring. A human reviews a sampled audit; the agent runs the full workflow and auto-executes, at roughly 95% autonomy.

Rung 5 is Full auto with escalation. A human handles only edge cases; the agent runs the full workflow and escalates out-of-scope cases, at roughly 99% autonomy.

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

The shape of the curve matters more than the rungs. Most of the value arrives between rung 2 and rung 3 — that is where the workflow stops being a human process with an assistant and becomes an automated process with exceptions. That transition is an organizational change, not a technical one, which is why the ladder is gated on rule rewrites rather than on accuracy.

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

The rule for the metric is this: at rung 3 and above, the metric that matters is not accuracy but cost of error versus cost of human review. A 5% error rate is fine if errors cost $0.40 and each human review costs $22. A 1% error rate is not fine if errors cost $40,000 and trigger a regulatory filing.

Error-cost asymmetry is the whole decision. The optimal rung is not the most autonomous rung you can reach; it is the most autonomous rung where the probability of an error times the cost of the error is less than the cost of human review. This calculation should be written down and approved, not vibes-based.

### Climbing the ladder

Step one is to start at rung 0, Shadow. Run the agent on live traffic, log everything, send nothing. Allow a minimum of two to four weeks. This is non-negotiable, because it produces the real distribution needed for the golden set and the baseline.

Step two is to instrument error severity, not just error rate. Classify every shadow-mode error by cost — cosmetic, rework-required, wrong-decision, financial, regulatory — and then compute expected cost per 1,000 cases at each rung.

Step three is to climb to rung 1 or 2. Pick the rung where the error-cost math clears, not the rung that demos best.

Step four is to rewrite the rules at the rung you're at. Specifically: what does the human now review, what triggers escalation, what changed in the SLA, and what changed in the QA policy? Do not climb without this.

Step five is to institutionalize the audit trail. Every agent decision needs to be reconstructable: inputs, retrieved context, model, prompt version, tool calls, output, and the human disposition if any. This is a prerequisite for the next rung and for regulatory review.

Step six is to climb one rung, hold for two to four weeks, measure, and then climb again.

### A bank's FX reconciliation

A bank's treasury team automated FX trade reconciliation. The naive plan was to go straight to autonomous reconciliation with human exception handling.

Shadow mode, rung 0, weeks 1 through 6: the agent was run on 40,000 historical and live reconciliations. The findings were not what anyone expected.

Rounding and precision errors in FX conversion were 41% of errors, costing $0.20 per instance. A missing cross-reference to the prior day was 22%, at $3.50 per instance. Wrong trade-type classification was 19%, at $45 per instance. Missed duplicate detection was 11%, at $1,800 per instance. Regulatory-reporting mis-mapping was 7%, at $38,000 per instance.

The last two categories — 18% of errors — carried 97% of the cost. This is the payoff of shadow mode: the team's instinct was that the model was fine and the hard part was everything else. The data said the opposite.

Climbing, with the error economics in hand, went like this.

At rungs 1 and 2, assist, errors of all types were acceptable as drafts because a human edits before booking. Error cost per instance fell to near-zero since a human catches everything. This shipped.

At rung 3, auto within bounds, the agent auto-reconciled only when there was no duplicate-match ambiguity, no regulatory-reporting mapping, and magnitude below $250k. Anything else went to a human. Because duplicate-miss at $1,800 and reg-mis-mapping at $38,000 were excluded, auto-mode error cost per instance dropped to roughly $4.20, versus roughly $26 for human review. The math cleared decisively.

At rung 4, sampled audit, they added a 2% random audit of auto-reconciliations. The audit found a duplicate-detection regression in week 2 — a data-pipeline change had dropped a field the detector depended on. The audit caught it, they rolled back the pipeline change, and added the field to a pipeline contract test.

At rung 5, they reached 89% autonomous at quarter two, with the escalation surface being the 11% of cases that hit a named boundary condition.

The result: reconciliation throughput up 340%, cost per reconciliation down from $26.10 to $4.90, and — the number the CFO cared about — zero regulatory mis-mappings across 210,000 auto-reconciliations, because that category was never allowed into auto mode.

The lesson is that the team's instinct was to reach for rung 5 and fix accuracy, and the data said to reach for rung 3 and define the boundary precisely. The competitive advantage was in knowing where not to automate, which is a workflow-design insight that shadow mode surfaced and intuition would not have.

---

## Chapter 14: Playbook 4 — Changing the Rules of Work

Everything so far has been about how AI works. This chapter is about the part that determines whether any of it survives contact with the organization: the rules.

Rules are the things people are actually rewarded and evaluated against. Job descriptions, SLAs, QA policies, escalation matrices, comp plans, org charts, meeting cadences. If a rule doesn't change, the behavior doesn't change, no matter how good the tool is.

The hard truth, and it is the source of most AI-transformation failure, is this: adoption is a rational response to incentives, not a matter of employee goodwill. If the human path is faster, better-paid, and lower-risk, the human path wins — and it should. Your job is to change the rules so the AI path is the better path for the humans, not to ask people to be less rational.

### The six rules that must change

The first rule is the unit of work. It moves from a task done to an outcome owned.

The second is the SLA. It moves from human response time to end-to-end resolution time.

The third is the QA model. It moves from 100% review to risk-tiered review plus a sampled audit.

The fourth is escalation. It moves from escalating to a person to escalating to a policy threshold, not a title.

The fifth is the expert's job. It moves from doing the work to defining what "good" looks like, handling exceptions, and improving the system.

The sixth is compensation. It moves from throughput and activity to outcome, quality, and leverage.

The SLA rule is the one that surprises people. If the SLA still measures the time for a human to respond, every agent-generated improvement is invisible to the system and therefore invisible to people's incentives. Change the SLA to measure the outcome the business actually wants — end-to-end resolution — and the AI's contribution becomes visible. You cannot adopt what you cannot measure, and you cannot measure what you don't make the metric.

The escalation rule deserves special attention, because thresholds beat titles. "Escalate to a senior reviewer" is a queue that fills with senior people's time and grows with volume. "Escalate if exposure exceeds $50k" is a rule that scales perfectly, needs no headcount, and lets the human's time go to the cases that genuinely need judgment. This single rewrite is often the difference between a system that scales and one that plateaus at a fixed human ceiling.

### The rule rewrite

The rewrite happens in eight steps.

Start by inventorying the rules that touch the workflow. Every policy, SLA, KPI, job description, escalation matrix, QA checklist, comp plan, and approval chain that mentions this workflow, with owners noted in parentheses.

Next, mark each rule as keep, change, or delete. The delete option must be genuinely available and used. Most rule sets contain rules that exist only because of a historical constraint that no longer holds.

Then write the new SLA in outcome terms. Not "the human reviews within 2 hours" but "the customer receives a resolution within 4 hours." The first measures a step; the second measures the value.

After that, replace title-escalation with threshold-escalation. Every "escalate to X" becomes "escalate if [measurable condition]." For each one, verify that the condition is actually computable at runtime.

Then change the QA model to risk-tiered, and set the tiers explicitly. Low tiers cover low value and low reversibility, and get sampled review at 1–2%. Medium tiers cover moderate value or moderate uncertainty, and get 100% review by the agent with sampled human review. High tiers cover high value, regulated, irreversible, or novel work, and get 100% human review before execution.

Then redefine the expert's role, in writing. This is the single most effective change-lead move: give the domain expert a new job description that says what they now do — define the rubric, own the exception queue, run the monthly failure review, approve changes to the rubric. If you don't do this, the expert ends up doing the old job and the new one, and the new one dies.

Then move a slice of compensation. Even 5–10% of variable comp tied to the outcome metric, plus a quality guardrail, shifts behavior. Bigger than 25% and you create gaming pressure — people optimize the metric rather than the work.

Finally, publish the change rather than sneaking it. Send a memo to the affected team explaining what changed, what their new job is, and what happens to the old parts. Ambiguity here is where resistance forms.

### A BPO that rewrote its escalation rules

A 600-person business process outsourcing company handled customer-service escalations for a bank's client. The bank's client cared about cost-per-contact and resolution rate.

The rules before the rewrite were these. Escalations went to a "Tier 2 specialist," which is a title. QA reviewed 100% of responses. The SLA read "first response within 24 hours," which measured human response. Agent compensation was based on contacts handled per day. Senior specialists reviewed escalations but had no ownership of quality standards.

The rewrites changed all five. Escalation moved from a Tier 2 specialist to a threshold: escalate if there is a fraud signal, or a balance dispute, or a legal mention, or if confidence falls below 0.82. QA moved from 100% review to 100% review of Tier-1 auto, 100% review of Tier-3 auto, and 5% sampled of Tier-2. The SLA moved from first response within 24 hours to customer resolution under 6 hours. Compensation moved from contacts handled per day to a mix: 50% resolution rate, 30% quality score, and 20% throughput. The specialist job moved from reviewing escalations to owning the exception queue, owning the quality rubric, and co-owning the monthly failure review.

The insight sits inside the escalation rule. "Confidence below 0.82" sounds like an AI detail, but it is actually a rule that had to be written by the business. The business chose 0.82 by looking at the cost curve: below 0.82, the expected cost of an unreviewed error exceeded the review cost. The threshold was a business decision that happened to be informed by model confidence — and it was explicitly reviewed monthly as the model changed.

Two quarters in, the results were these. Cost per contact fell from $4.85 to $1.72. SLA attainment on resolution under 6 hours rose from 61% to 89%. Specialist headcount was flat, but they now handled four times the exception volume, because 87% of routine escalations never became escalations at all. Quality, measured by sampled QA score, was unchanged at 94% — the critical fact, and the one the QA model rewrite was designed to protect.

The lesson is that throughput went up three times over with quality flat. That combination is only achievable if the rules change — specifically if QA stops being a 100% tax on the workflow and specialists stop being a title-based queue. The model alone would have produced a throughput gain and a quality collapse, and the quality collapse would have ended the program.

---
## Chapter 15: Playbook 5 — Measuring the Outcome and Defending the Investment

The second edition is blunt about the metrics question: most AI programs cannot defend their continuation because they measure the wrong thing.

Three metrics get confused, and confusion between them is the root of most failed AI business cases.

Usage measures how many people use the tool. This is the vanity metric. High usage can mean people are forced to use a mediocre tool.

Task efficiency measures speed and accuracy on the automated task. It overstates value when the workflow has other bottlenecks.

Business outcome measures time-to-resolution, cost-per-case, revenue, or risk. It is the only one of the three that defends the investment.

A common failure follows from this. A team reports "adoption at 70%, task time down 85%," and the CFO asks "so what changed?" — and the honest answer is "we don't know, because we never measured the end-to-end metric." The program then gets defunded not because it failed but because it couldn't prove it hadn't.

The measurement rule that follows is simple: instrument the end-to-end outcome metric and its baseline before you launch, and never change the definition mid-flight. A metric whose definition changed between baseline and result is not a measurement, it is a story.

### A defensible measurement frame

The frame has six parts.

Define the outcome metric before launch. Pick one primary metric that is end-to-end, and two to four guardrails covering quality, cost, risk, and customer satisfaction. Write the definitions and measurement methods into a one-page measurement charter, and have someone other than the program's champion sign off on it.

Capture the baseline honestly. Include everything in the unit cost: the human time, the rework, the wait time, the context-transfer overhead, and the supervision cost of the new system. A common omission is supervision and evaluation cost — an agent that needs a human to review 30% of its output has not saved 70% of the labor; it has moved it.

Build a counterfactual. The best version is a holdout group. Keep a random 5–10% of volume on the old process for at least one quarter, and measure both arms. This is the single most persuasive artifact you can produce, and it is worth the discomfort of leaving some people on the old way.

Report the full ledger. Value is (old unit cost − new unit cost) × volume. Then subtract platform cost, model inference cost, eval cost, supervision cost, and the cost of the changes you made to get there — the SLA rewrite, training, QA redesign, integration work. Most AI business cases that look bad are actually fine. They just never subtracted the last line.

Report the distributional effect. Who got better off, who got worse off? If your productivity gain came from working 40% harder, that's not a gain, it's a transfer, and it's unsustainable. Report hours saved per role, not just in aggregate.

Tie it to the P&L. If you can't state the annualized dollar impact and the mechanism by which it reaches the P&L, you don't have a case, you have an anecdote.

### The support agent that looked worse than before

A 2,400-employee subscription company built an AI support agent. Six months in, the VP of Support presented to the board: "adoption is 78%, and the agent resolves 52% of tickets without human involvement." The CFO asked: "What did that do to our cost per ticket?" Support had a rough number. It was worse than before the agent launched.

It was worse because nobody had built the full ledger. When the ledger was built, the picture looked like this. Agent resolution rate went from 0% to 52%. Cost per ticket, modeled on the assumption that each avoided ticket equals $3.10 saved, stayed at $3.10 on both sides of that assumption — the savings were entirely offset by everything below. Against that, the actual costs were: model inference at $0.28 per ticket; human review of the agent's 14% uncertain cases at $0.44 per ticket; QA sampling at 5%, including reviewer time, up from $0.11 to $0.19; agent and prompt maintenance at $0.11 per ticket, amortizing 0.5 FTE; supervisor time for escalation triage at $0.06 per ticket; and ramp and retraining of new hires on the new flow at $0.09 per ticket, up from $0.00. Tickets that were mis-resolved and bounced to a human cost $0.21 per ticket, up from $0.00. Net cost per ticket landed at $3.28 against a $3.10 baseline, which is $0.18 worse.

The ledger was also hiding the biggest number, because it had never been measured: the tickets that were mis-resolved and bounced. That cost $0.21 per ticket, and it was almost entirely concentrated in one category — billing disputes, which the agent confidently handled but consistently got wrong because the policy had 14 exceptions and the agent saw only the general rule. Fourteen percent of billing disputes bounced, each costing a senior agent 25 minutes.

Two decisions came out of this.

Billing disputes were carved out of autonomous scope entirely and put on a threshold-escalation path. Cost per billing ticket went up, because human time went into it, but cost went down overall, because the bounce cost was eliminated. The right decision was to make the metric worse in order to make the business better.

A holdout group was created. Eight percent of tickets stayed on the old process for a quarter, and the difference between the arms was measured. This gave the CFO a defensible number instead of a model: on a like-for-like comparison, cost per ticket fell from $3.10 to $2.34, a 24.5% reduction, after all the overheads, and CSAT was flat to up.

The lesson here is the most practically important idea in this chapter. A metric can improve while the business gets worse. Your job is to measure the right thing, and to be willing to make a headline metric worse when the business metric is what matters. The billing-dispute carve-out made the autonomous resolution rate go from 52% to 44% and made the company substantially more profitable. Anyone optimizing the headline metric would have fought that decision.

---
# Part III — Anti-Patterns, the Long Game, and Getting Started

## Chapter 16: Eight Ways to Fail

Every anti-pattern below fails in the same shape. It looks like one thing, it is tempting for a reason, it leaves a tell, and it has a fix. Learning to spot the tell is most of the skill.

### The chatbot graveyard

It looks like a company-wide assistant with a 6% monthly active rate. It is tempting because it is a visible deliverable for a summit — something you can put on a slide and a name you can announce.

The tell is that usage is concentrated in one team, and that questions like "what can it do?" dominate the logs.

The fix is to never build a general assistant before a workflow. General assistants are a distribution strategy for a capability you already trust; they are not a starting point.

### The demo-to-production cliff

It looks like a stunning demo, then a five-month delay to production. It is tempting because the demo is a better story than an SLA change — it has a finish line and an audience.

The tell is that the demo was built on data that didn't exist in production.

The fix is to demo on production data from day one. The demo's job is to de-risk, not to dazzle.

### The shadow AI policy

It looks like an official policy banning unofficial AI use. It is tempting because it feels like control.

The tell is that the policy was written by legal, not by the people doing the work.

The fix is that you cannot ban shadow AI — you can only offer a better, approved alternative. Shadow usage is a demand signal: if people are pasting your data into consumer chatbots, they're telling you the sanctioned tool doesn't work.

### Centralizing all AI talent

It looks like every AI engineer sitting in one team. It is tempting because it feels like efficiency and it preserves craft.

The tell is that the business teams say "AI isn't helping us."

The fix is to keep a thin platform team and embed AI engineers in outcome teams. Craft lives in the team that owns the outcome, not in a central org.

### The vendor lock

It looks like a multi-year enterprise agreement signed before any workflow was validated. It is tempting because it "de-risks" procurement.

The tell is that the contract is longer than the time it takes to be wrong.

The fix is to validate on the workflow first and buy second. Make sure your architecture keeps a documented exit path: model portability, exportable evals, exportable logs.

### The accuracy cult

It looks like 99% accuracy on a benchmark and no business metric. It is tempting because accuracy is legible and reassuring.

The tell is that nobody can say what happens when it's wrong.

The fix is to replace accuracy with the error-cost curve and the business metric.

### The reorg before the evidence

It looks like a new "AI org" announced with a leadership diagram. It is tempting because it signals seriousness to the board.

The tell is that no workflow has actually changed; the handoffs are the same.

The fix is that the org chart follows the evidence, never the reverse. Remember the dependency: evidence flows up, restructuring flows down.

### Forgetting the humans

It looks like an automation program with no change plan, no training, and no rationale shared with the people affected. It is tempting because it's the fastest path to a spreadsheet of savings.

The tell is that the people affected find out from a rumor, or from a customer telling them.

The fix is to treat the people whose work is changing as the input to the design, not the output of it. The person who is about to lose their task to an agent should be in the room designing the agent — and be given a genuinely better job, not a transition plan.

---
## Chapter 17: The Long Game — Building the Reflex

The second edition ends not with a checklist but with a claim about what durable advantage looks like.

AI advantage is not a portfolio of pilots. It is an organizational reflex. Companies that win the next several years are the ones where every team, without asking permission, can identify whether AI applies to their workflow, evaluate an AI system competently, and change their own rules when the tool changes the economics of their work.

That reflex is not installed by a strategy. It is installed by repetition of the full loop — workflow, baseline, target state, build, eval, change the rules, measure. Once a team has run that loop end to end even twice, they own the capability. You don't need to scale pilots; you need to scale the loop.

### The three-stage maturity trajectory

The first stage is experimenting, and the company's posture is "Where's the value in AI?" The tell is a portfolio of pilots, few in production. What to do is pick three workflows, run the full loop, and don't start new pilots.

The second stage is operationalizing, and the posture shifts to "How do we make this repeatable?" The tell is production systems with evals and SLAs. What to do is build the platform, the rubric process, and the rule-rewrite checklist.

The third stage is rewired, and the posture becomes "What does this workflow become?" The tell is that teams redesign workflows by default. What to do is protect the reflex: rotate people, keep the loop, retire the ceremony.

Stage 3 is what "rewired" actually means. Not "we have AI." Not "we did a transformation program." Stage 3 is this: the organization natively redesigns work around what is now cheap, and treats doing so as ordinary operations rather than a special project.

### Becoming Stage 3

Make the loop the unit of investment. Fund workflow rewires, not AI projects. A workflow rewire includes the rule changes. A project that doesn't change the rules is a prototype.

Publish the loop as a template. The seven-step workflow rewire, the eval harness, the rule-rewrite checklist, the shadow-mode measurement plan — make them copy-paste artifacts, not tribal knowledge.

Rotate people through it. Every domain expert should do one workflow rewire themselves. This is the highest-leverage training you can buy, and it's cheap. It converts "AI is a thing that happens to me" into "AI is a thing I do."

Retire the program. The AI program should shrink as teams absorb the capability. If your headcount in the central AI org grows every year, you are building a dependency, not a capability. The goal of a central AI team is to become unnecessary in the workflows it started. That's the paradox every successful transformation has to resolve.

Keep a small "what's next" portfolio. Even at Stage 3, keep three to five experiments running. Rewiring is not a one-time event — the technology keeps moving, and each move re-opens the design question.

### Two companies, one quarter apart

Two companies started their AI transformations in the same quarter, with similar headcount and budget.

Company A built a strong central AI org: 14 engineers, three PMs, a head of platform, beautiful eval infrastructure, and three flagship demos that appeared on stage. Adoption: 8% of the company. Twenty-two months later, the central team was 40 people, the program had a three-person steering committee to justify continued funding, and each business team was running its own shadow AI experiments in parallel — with no shared evaluation, no shared platform, and duplicated effort.

Company B started with one workflow. It shipped it, wrote the rules, measured the outcome, and published the loop as a template. Then it did it again in a different business unit, then a third. Twenty-two months later, the numbers were these. It had rewired 31 workflows spanning 9 business units. The central team was 11 people — a platform team of five and a small enablement group of six, deliberately flat. Estimated annualized impact was $14M, from workflows with a median of roughly $450K each. Adoption was 74% of eligible workflow volume running through an agent at rung 3 or above. And the time to rewire the 31st workflow was nine weeks, against roughly 30 weeks for the first one — the learning curve was real and compounding.

The difference was not talent, budget, or model quality. Both companies used the same models. Company B simply ran the full loop, repeatedly, and changed the rules each time. Company A kept running projects.

The lesson is that rewiring is a repetitive practice, not an event. The second workflow is always faster than the first, and the tenth is faster than the second — but only if you actually rewired the workflow rather than shipping an AI tool into it. Company B's compounding came from the template, not from better models.

---
## Chapter 18: A 90-Day Starter Plan

For a team starting from zero. Assume one workflow, three to five people, and a workflow with an owner who has authority over the process.

### Days 1–30 — Understand and choose

| Week | Action | Output |
|---|---|---|
| 1 | Enumerate candidate workflows (complaints, cost, cycle time) | 8–12 candidates |
| 1–2 | Score on frequency × tractability; reject hard | 1 chosen workflow |
| 2 | Map the current workflow exactly; count handoffs; find re-entries | Workflow map |
| 3 | Instrument the baseline (end-to-end metric + full cost ledger) | Baseline dashboard |
| 4 | Write the rubric with the domain expert; pull 100 real cases | Eval set + rubric |
| 4 | Name the outcome owner; block 25% of the domain expert's time | Ownership + calendar |

### Days 31–60 — Build in shadow

| Week | Action | Output |
|---|---|---|
| 5 | Build the agent (start with one workflow segment, not the whole) | Working agent |
| 5–6 | Wire evals into CI; build the golden set to 200+ real cases | Regression protection |
| 6 | Shadow mode on live traffic | Failure log |
| 7 | Run the first failure review; categorize errors by cost | Failure distribution |
| 8 | Fix the top failure at the correct layer (usually context/data) | One real fix |

### Days 61–90 — Ship and rewrite the rules

| Week | Action | Output |
|---|---|---|
| 9 | Ship at rung 1–2 (suggest/assist). Measure the business metric | First real result |
| 9–10 | Rewrite the rules: SLA, escalation threshold, QA model, expert job description | New rules in writing |
| 10 | Create the holdout group (5–10%) | Counterfactual ready |
| 11 | Move to rung 3 within a defined scope (threshold-bounded) | Bounded autonomy |
| 11–12 | Set up the monthly slow loop; assign the change lead; write the next workflow's plan | The loop begins |

### The stage gate

Before you leave day 90, write one sentence: "If the business metric has not moved by [date], we will [stop / re-scope / extend], and [named person] will make that call." This is Chapter 2's stage-gating model applied to a single workflow, and it is the difference between a 90-day plan and a three-year pilot. A gate without a named decision-maker is a date, not a gate.

### The three things most likely to be skipped

The first is the rubric and eval set, in weeks 3–4. Skipping this means you cannot tell whether anything works, and you will discover it in production.

The second is the rule rewrite, in weeks 9–10. Skipping this means adoption dies at around 15% and you'll conclude the technology doesn't work.

The third is the baseline, in week 3. Skipping this means you can never prove value, and the program gets defunded for lack of evidence rather than lack of results.

---
## Appendix A: The Diagnostic in One Page

Score your organization, zero to two per line. Zero means not true, one means partially, two means fully.

| # | Statement | Score |
|---|---|---|
| 1 | Our AI programs have clear, named business outcomes with accountable owners | |
| 2 | We have a baseline metric captured before launch for every production AI workflow | |
| 3 | Every production AI workflow has an eval set built from real production distribution | |
| 4 | We can state the error-cost curve for each AI workflow and the rung it operates at | |
| 5 | Our SLAs measure end-to-end outcome, not human response time | |
| 6 | Escalation is triggered by measurable thresholds, not job titles | |
| 7 | QA is risk-tiered with a sampled audit, not 100% review | |
| 8 | Domain experts have protected time and an updated job description | |
| 9 | We run a monthly failure review with a failure taxonomy | |
| 10 | Our data has freshness SLAs owned by named engineers | |
| 11 | Some of our metrics went down to make the business better, and we defended that choice | |
| 12 | We hold out a small control group to measure against | |
| 13 | Our central AI team has shrunk relative to the number of workflows in production | |
| 14 | Teams redesign workflows routinely without asking a central team for permission | |
| 15 | Every transformation initiative has a stage gate with a pre-agreed business metric and a named kill authority | |
| 16 | We can state the fully-loaded one-time cash investment, including domain expert time and change management | |
| 17 | We can name our three or fewer domains and defend why the others are not in scope | |

### The six capabilities

This is the framework-level view; the seventeen statements above are the operating-reality view. Score these zero to two each.

| Capability | Statement | Score |
|---|---|---|
| Value alignment & roadmap | We have focused on 1–3 economic leverage points, with CEO-sponsored domain transformations | |
| Talent bench | Our senior business leaders (1–3 levels below CEO) actively own the tech agenda | |
| Talent bench | We clear the 70% shifts: 70%+ in-house, 70%+ doers, 70%+ high-skill | |
| Operating model | We redeploy resources to opportunities faster than competitors | |
| Technology & data platforms | Platforms are managed as strategic assets with dedicated teams and roadmaps | |
| Embedding data everywhere | Teams can consume data without wrangling it; data is business-owned | |
| Adoption & scaling | We have repeatedly adopted and scaled AI across markets/factories | |
| Adoption & scaling | Our AI deployments would withstand public, regulatory, and customer scrutiny | |
| Agentic engineering | We have a codified, repeatable agentic playbook | |
| Continuous learning | Our leadership team has been on learning journeys and reached conviction | |

### Interpretation

On the first table, seventeen statements with a maximum of 34 points: zero to 11 means you are experimenting, so stop starting pilots and run one full loop. Twelve to 22 means you are operationalizing — the loop works but isn't institutionalized. Twenty-three to 34 means you are rewired, so protect the reflex and retire the ceremony.

On the capability table, ten statements with a maximum of 20 points: zero to 6 means not built, and your capabilities are being rented rather than owned. Seven to 13 means partial, with some capabilities compounding and the rest re-bought each cycle. Fourteen to 20 means built, and the advantage survives the next model release.

---
## Appendix B: Glossary

Adoption — The degree to which the new workflow is actually used in production, measured as eligible volume running through the new path, not seat count.

Agent — An LLM-driven system that plans and takes multi-step actions toward an outcome. Distinct from a single LLM call.

Agentic engineering — The practice of building systems that perform sustained autonomous work over long periods: agentic workflows, unstructured-data ingestion, automated guardrails, and codified agentic patterns.

Capability — The organization's repeatable ability to do something, as distinct from the tool that currently does it. Capabilities transfer across technology generations and compound with use; tools do neither.

Digital trust — Stakeholder confidence that the organization protects consumer data, practices effective cybersecurity, offers trustworthy AI-powered products, and is transparent about AI and data usage.

Digital savvy — Weill, Woerner, and Shah's (MIT Sloan Management Review, 2011) term for a leadership team's understanding, developed through experience and education, of how emerging technologies will affect business success over the next decade. Organizations with digitally savvy leadership teams outperformed peers on revenue growth and valuation by over 48%; only 7% of large companies met the bar.

Strategic flywheel — A diagram of reinforcing causal loops by which Tech & AI capabilities compound value over time: more capability produces more data, which produces better decisions, which produces more value, which funds more capability. Industry specific, and the mechanism that separates a compounding advantage from a one-time gain.

Economic leverage point — The few structural points in a business model where a small change in a rate produces a large change in profit — e.g. process yield and throughput in mining, supply-chain integration in automotive.

Era 1 / 2 / 3 — The three stages of AI capability evolution: early wins (point solutions), scaling value (priority domains reinvented end to end), and AI enterprise (AI embedded in the operating fabric). Companies can accelerate through an era but not skip it.

Error-cost curve — The relationship between the probability of an error and the cost of that error, used to decide how much human review a workflow needs.

Cash-on-cash return — Annual incremental EBITDA divided by one-time cash investment. The successful-transformer benchmark is 3×. The denominator must be fully loaded — including domain expert time, the evaluation harness, data pipelines, rule rewrites, and change management — or the ratio is a fiction.

Cash accretive — The point at which a transformation generates more cash annually than it consumes to run. Successful transformers reach this in one to two years; the speed is a function of focusing on one or a few high-potential domains rather than an enterprise-wide approach.

Golden set — A fixed, versioned, hand-labeled evaluation set used as a regression suite.

Holdout group — A random sample of volume kept on the old process to enable a counterfactual comparison.

Metabolic rate — Organizational throughput per unit of organizational mass. The measure of how fast an enterprise converts insight into shipped change, independent of headcount.

Outcome owner — The single person accountable for a workflow's business result, with authority over both the process and the technology serving it.

Reuse dividend — The compounding return from building common capability once on a platform and reusing it, which is why the second workflow is always cheaper and faster than the first.

Rung — A level on the deployment ladder, from shadow (0) to full autonomy with escalation (5).

Shadow mode — Running an AI system on live traffic without its output reaching the user, to observe the real distribution and error profile.

Slow loop — The monthly, aggregate review of failures that converts individual errors into system-level changes.

Stage-gated investment — Funding released against a pre-agreed business metric at each stage, rather than funding projects to completion. Prevents the perpetual pilot.

Steady-state EBITDA — The run-rate EBITDA a transformation sustains after it has absorbed the organization and the new way of working is business as usual — not a three-year peak. The successful-transformer benchmark is a 10–30% uplift, averaging 20%.

Task vs. workflow — A task is an atomic, contextless unit of work; a workflow is a sequence of tasks with judgment points and handoffs. Value is realized at the workflow level.

Thin platform — The minimum shared substrate (model access, eval runner, registry, cost dashboard) that lets many teams build independently.

Talent density — The concentration of capable people in a team, raised via the 70% shifts: 70%+ in-house, 70%+ doer engineers, 70%+ at higher skill levels.

Transformation wave — A successive push (digital → data → AI → GenAI) that builds on the capabilities the previous wave left behind. A company that starts a later wave without the earlier ones is reinventing them badly and expensively.

Warm loop / fast loop — The continuous ingest→reason→act→validate→learn cycle where the agent operates.

Rewired company — An organization that has built durable capabilities for absorbing any technology and converting it into business value at speed — making the capability itself the competitive advantage.

---
*End of manuscript. Every number attributed to a specific scenario in this book is either measured and stated as such, or explicitly marked as reconstructed/composite. Where a scenario is a composite, it is built from patterns and public reporting; treat the mechanisms as real and the specifics as illustrative.*
