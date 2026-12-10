#!/usr/bin/env python3
"""Style linter for rewired-2nd-edition-v2.md.

Enforces the real book's house style:
  - no mid-paragraph bold runs
  - no > callout blocks
  - no THEORY/PLAYBOOK/EXAMPLE section headers
  - tables only where the real book has an exhibit
  - bullets should not start with a bold label
"""
import re
import sys

PATH = "rewired-2nd-edition-v2.md"

# Bold allowed for: table cell emphasis, the whole paragraph being a lead-in,
# and a heading. Everything else is noise.
ALLOW_BOLD_ALL = re.compile(r"^\*\*[^*]+\*\*\s*$")       # paragraph is entirely bold
ALLOW_HEADING = re.compile(r"^#{1,6} ")                   # headings may contain bold
ALLOW_TABLE = re.compile(r"^\|")                          # table rows may contain bold
ALLOW_RULE = re.compile(r"^>\s*\*\*")                    # rule-of-thumb style lines (legacy)
EXHIBIT_CAPTION = re.compile(r"^>\s*\*\*(EXHIBIT|Exhibit)\s")

BANNED_HEADERS = re.compile(
    r"^#{2,4}\s*(THEORY|PLAYBOOK|EXAMPLE|WHY IT BREAKS|THEORY:|PLAYBOOK:|EXAMPLE:)",
    re.I,
)
BANNED_HEADER_ANY = re.compile(r"\b(THEORY|PLAYBOOK|EXAMPLE|WHY IT BREAKS)\s*[:—]", re.I)


def main(path=PATH):
    text = open(path).read()
    lines = text.split("\n")
    issues = []

    in_mermaid = False
    in_table = False

    for i, ln in enumerate(lines, 1):
        stripped = ln.strip()

        if stripped.startswith("```"):
            in_mermaid = not in_mermaid
            continue
        if in_mermaid:
            continue

        if stripped.startswith("|"):
            in_table = True
            continue
        in_table = False

        # 1. banned headers
        if BANNED_HEADERS.match(stripped):
            issues.append((i, "BANNED_HEADER", stripped[:90]))

        # 2. callout blocks (exhibit captions are the book's own convention)
        if stripped.startswith(">") and not EXHIBIT_CAPTION.match(stripped):
            issues.append((i, "CALLOUT", stripped[:90]))

        # 3. mid-paragraph bold
        if (
            stripped
            and not stripped.startswith(("#", "|", "-", "*", ">", "1.", "2.", "3."))
            and not ALLOW_BOLD_ALL.match(stripped)
            and "**" in stripped
        ):
            # count bold spans
            spans = re.findall(r"\*\*[^*]+\*\*", stripped)
            if spans:
                issues.append((i, "MID_BOLD", f"{len(spans)} span(s): {stripped[:80]}"))

        # 4. bullets starting with a bold label
        if re.match(r"^\s*[-*]\s+\*\*", ln):
            issues.append((i, "BOLD_BULLET", stripped[:90]))

    # 5. header style check: any heading containing a banned word
    for i, ln in enumerate(lines, 1):
        if ln.startswith("#") and BANNED_HEADER_ANY.search(ln):
            issues.append((i, "BANNED_WORD_IN_HEADING", ln[:90]))

    by_kind = {}
    for i, kind, msg in issues:
        by_kind.setdefault(kind, []).append((i, msg))

    print(f"File: {path}")
    print(f"Lines: {len(lines)}  |  Issues: {len(issues)}\n")
    for kind in sorted(by_kind):
        rows = by_kind[kind]
        print(f"{kind}: {len(rows)}")
        for i, msg in rows[:12]:
            print(f"   L{i}: {msg}")
        if len(rows) > 12:
            print(f"   ... and {len(rows)-12} more")
        print()

    return len(issues)


if __name__ == "__main__":
    sys.exit(0 if main(*sys.argv[1:]) == 0 else 1)
