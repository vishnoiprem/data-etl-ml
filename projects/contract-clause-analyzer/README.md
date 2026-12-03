# Contract Clause Analyzer

Read a contract against the positions you actually hold, and find the
clauses that would hurt you.

## The problem this solves

Most contract review tools produce a wall of findings. Every clause
gets a comment. The one clause that would actually have cost you the
contract is buried in the same list as the interest clause.

That happens because the hard part of contract review is not finding
clauses. It is knowing which ones matter, and the answer depends on
which side of the contract you are on:

- **An uncapped liability clause is critical for the supplier and
  informational for the customer.** The customer is the one who wants
  it. A tool that reports it as a critical risk for the customer is
  telling them to push back on the thing they asked for.
- **A twelve-month rolling liability cap is the market standard.** It
  is worth knowing it is there. It is not worth an afternoon of
  negotiating. The tool distinguishes the standard position from a
  longer roll.
- **Mutual confidentiality protects both sides.** It should never
  appear as a red line to either party.
- **"work made for hire" and "work made for hire" are the same
  clause.** A keyword matcher that only fires on the exact wording
  misses the real contract and reports the clause as absent.

This one reads a contract from your side of it.

## Usage

```python
from contract_clause_analyzer import run, supplier_playbook, render_report

with open("msa.txt") as fh:
    contract = fh.read()

review = run(contract, supplier_playbook())
print(render_report(review))
```

`supplier_playbook()` reads the contract as a supplier. `customer_playbook()`
reads the same contract as a customer. The two reviews of the same
document are different documents.

## What the report gives you

**The findings, worst first.** Every clause that matched a rule, with
the consequence in plain words and what to ask for instead.

```
CRITICAL  (6)
------------------------------------------------------------------------------
  [CRITICAL  ] Uncapped liability
      in 7. Limitation of Liability
      "7.2 The Customer's aggregate liability arising out of this Agreement shall not be limited..."
      why: Liability is not capped. A single claim can exceed the entire value of the contract...
      ask for: Cap aggregate liability at the fees paid in the preceding twelve months.
```

**The deviations.** Where the contract departs from your standard
position, with the standard shown next to it.

```
      your standard: Termination on thirty days notice, with a cure period for breach.
      this deviates from it.
```

**The clause types not found.** A contract with no assignment clause
and no force majeure clause is missing two things you will want. A
contract with no non-solicit clause is not a problem, so that one is
not flagged.

**The issues.** The red lines, at the end, in one line, so a summary
does not have to read the whole report.

## How it reads a contract

**Clauses, not paragraphs.** The document is split on headings and
numbered sub-clauses, so a rule that fires on a liability clause does
not fire on a liability clause that happens to be in the same section
as a confidentiality clause.

**Rules, not keywords.** A pattern fires only when *all* of its
keywords appear. A rule that fires on one common word finds everything.
Where a clause can be written several ways, the rule lists the
alternative phrasings and needs one of them *and* the keywords — so a
rule covers the wording in the contract in front of it without
loosening until it matches everything.

**Risk is relative to you.** Each rule says whether it flips for the
other side of the contract. An uncapped liability flips. Mutual
confidentiality does not. Where a rule does not flip, the clause reads
the same from both sides, because it is the same for both.

**Severity follows risk.** Severity is not a separate judgement — it is
the risk made concrete. Deriving it means a finding can never read
"critical" next to "favourable".

**Absence is a finding.** Some clauses are dangerous to leave out. The
rule fires only if the contract really does lack the cure period, and
it checks for the cure period before saying so.

## Things it gets right that are easy to get wrong

- **"thirty-six" is thirty-six, not thirty and six.** A hyphen is a
  word boundary, so a naive matcher read a thirty-six month cap as a
  six month one.
- **Clause references are not amounts.** "Clause 6 (data protection)"
  does not mean the contract has a cap of 6.
- **"Work made for hire" matches "works made for hire".** Contracts
  inflect, and a rule that only fires on one spelling misses the real
  wording and reports the clause as absent.
- **An apostrophe is not a quote.** Treating "party's" as the start of
  a quoted string ate the clause up to the next apostrophe, and the
  clause stopped containing its own keywords.
- **A sub-heading is not a clause.** It is reported once, inside its
  parent, not twice.
- **A suppressed finding still means the clause is present.** The rule
  not applying is not the clause being absent.
- **Severity cannot contradict risk.** Severity is derived from the
  risk, so a finding can never read "critical" next to "favourable".
- **The flip is per rule, not per clause type.** An uncapped
  liability is bad for the supplier and good for the customer. Mutual
  confidentiality is good for both. Two rules in the same clause type
  can read differently from each side.

## Running it

```bash
make test    # run the tests
make demo    # run the demo
```

## Layout

| File | What it does |
|---|---|
| `src/contract_clause_analyzer/model.py` | The data: clause types, rules, findings, the review |
| `src/contract_clause_analyzer/extract.py` | Splits a contract into clauses and sub-clauses |
| `src/contract_clause_analyzer/playbook.py` | The rules, written from the supplier's side |
| `src/contract_clause_analyzer/analyse.py` | Matches the clauses to the rules and works out the risk |
| `src/contract_clause_analyzer/report.py` | Renders the report |
| `src/contract_clause_analyzer/pipeline.py` | Runs it all together |
| `scripts/run_demo.py` | A worked example, read from both sides |
| `tests/` | 83 tests |
