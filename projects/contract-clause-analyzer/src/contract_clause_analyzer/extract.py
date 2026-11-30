"""
extract.py -- find the clauses in a contract.

The unit of work is a **clause**, not a sentence. A contract is a
tree: numbered headings, sub-headings, and paragraphs underneath
them. The finding you want to report is the whole of clause 9.2,
because the liability cap in 9.2 is meaningless without the sentence
before it that says what is being capped.

So the extraction works in two steps:

1. **Split the contract into clauses.** A heading starts a clause; the
   clause runs until the next heading of the same or higher level.
   Paragraphs under a heading belong to it.
2. **Match each clause against the playbook.** A pattern fires when
   all of its keywords appear in the clause.

The second step matters as much as the first. Matching on a single
keyword finds every sentence that mentions liability, which is
mostly the definitions section. Requiring *all* the keywords of a
pattern means the pattern has to describe the clause it is looking
for.
"""

from __future__ import annotations

import re

from .model import ClausePattern, ClauseType, Match, Playbook

#: A heading with a title: "9.2 Limitation of Liability", "1.
#: Definitions", "Article 9 Term and Termination".
#:
#: The number is followed by whitespace and then a title that starts
#: with a capital letter. Requiring the title is what stops a
#: numbered *paragraph* ("7. The Supplier shall...") being mistaken
#: for a heading -- a numbered paragraph starts with a capital letter
#: too, so the test that separates them is whether the line is short
#: and has no sentence punctuation at the end.
TITLED_HEADING_RE = re.compile(
    r"^\s*((?:article|section|clause)\s+[\dIVX]+|\d+(?:\.\d+)*\.?|[IVXLC]+\.?)"
    r"[ \t]+([A-Z][^\n]{0,80})$",
    re.IGNORECASE,
)

#: A heading with no title: "9." on a line of its own, or "IV."
BARE_HEADING_RE = re.compile(
    r"^\s*((?:article|section|clause)\s+[\dIVX]+|\d+(?:\.\d+)*\.?|[IVXLC]+\.?)\s*$",
    re.IGNORECASE,
)

#: A line that ends like a sentence, which is what a numbered
#: paragraph looks like rather than a heading.
_SENTENCE_END_RE = re.compile(r"[.;:,]$")


def _is_heading(line: str) -> tuple[bool, str, int]:
    """Whether a line is a heading, its title, and its level.

    Returns ``(False, "", 0)`` for a body line.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return False, "", 0

    bare = BARE_HEADING_RE.match(line)
    if bare:
        return True, "", _heading_level(stripped)

    titled = TITLED_HEADING_RE.match(line)
    if titled:
        title = titled.group(2).strip()
        # "7. The Supplier shall not..." is a numbered paragraph,
        # not a heading. A heading is a short label: no full stop,
        # and it does not run on.
        if _SENTENCE_END_RE.search(title):
            return False, "", 0
        if len(title.split()) > 8:
            return False, "", 0
        return True, title, _heading_level(stripped)

    return False, "", 0


def _heading_level(text: str) -> int:
    """How deep a heading is. "9." is 1, "9.2" is 2, "9.2.1" is 3.

    The level is what decides whether a heading ends the clause
    above it. A sub-heading (9.2) is *inside* clause 9, so it does
    not end it -- but 10. does.
    """
    stripped = text.strip().rstrip(".")
    if not stripped:
        return 0
    match = re.match(r"^(\d+(?:\.\d+)*)", stripped)
    if match:
        return match.group(1).count(".") + 1
    return 1


def split_clauses(text: str) -> list[tuple[str, int, int]]:
    """Split a contract into clauses.

    Returns a list of ``(clause_text, start, end)``. The heading is
    included in the clause text, because a finding needs to say which
    clause it came from.

    A paragraph before any heading is returned as its own clause, so
    no text is silently dropped.
    """
    clauses: list[tuple[str, int, int]] = []
    lines = text.splitlines(keepends=True)

    offsets: list[int] = []
    position = 0
    for line in lines:
        offsets.append(position)
        position += len(line)

    # Find the heading lines and their levels.
    headings: list[tuple[int, int, int]] = []  # (line index, level, end offset)
    titles: dict[int, str] = {}
    for index, line in enumerate(lines):
        is_heading, title, level = _is_heading(line)
        if not is_heading:
            continue
        headings.append((index, level, offsets[index] + len(line)))
        if title:
            titles[index] = title

    if not headings:
        whole = text.strip()
        if whole:
            clauses.append((whole, 0, len(text)))
        return clauses

    # Anything before the first heading is a preamble.
    first_line, _, first_end = headings[0]
    preamble_end = offsets[first_line]
    preamble = text[:preamble_end].strip()
    if preamble:
        clauses.append((preamble, 0, preamble_end))

    # A heading only starts a clause if it is not a sub-heading of
    # the clause above it. "1. First" starts a clause; "1.1 Sub" is
    # part of it. Without this the sub-heading was emitted twice --
    # once inside its parent's clause and once on its own.
    #
    # A heading is a sub-heading when some earlier heading is at a
    # shallower level and no heading between them is at the same
    # level as this one.
    starts_clause: list[bool] = []
    for position_index, (_, level, _) in enumerate(headings):
        is_sub = False
        for earlier_index in range(position_index - 1, -1, -1):
            earlier_level = headings[earlier_index][1]
            if earlier_level < level:
                is_sub = True
                break
            if earlier_level == level:
                break
        starts_clause.append(not is_sub)

    for position_index, (line_index, level, end_offset) in enumerate(headings):
        if not starts_clause[position_index]:
            continue

        # The clause runs until the next heading that starts a clause.
        stop = len(text)
        for later_index in range(position_index + 1, len(headings)):
            if starts_clause[later_index]:
                stop = offsets[headings[later_index][0]]
                break

        body = text[offsets[line_index] : stop].rstrip()
        if body:
            clauses.append((body, offsets[line_index], offsets[line_index] + len(body)))

    return clauses


def _normalise(text: str) -> str:
    """Lowercase, collapse whitespace, so keywords match reliably."""
    return re.sub(r"\s+", " ", text.lower()).strip()


def _stem(word: str) -> str:
    """A rough stem for a keyword word.

    Contracts inflect. "works made for hire" is the same clause as
    "work made for hire", and matching the keyword exactly meant the
    rule never fired on the real wording. This is deliberately
    shallow -- it removes the endings that turn one word into
    another word of the same shape, and nothing else.
    """
    word = word.lower()
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _stem_phrase(phrase: str) -> str:
    """The stemmed form of a phrase, word by word."""
    return " ".join(_stem(word) for word in _normalise(phrase).split())


def pattern_matches(pattern: ClausePattern, clause_text: str) -> bool:
    """Whether a pattern fires on a clause.

    Every keyword must appear. A rule that fires on one common word
    finds the definitions section and calls it a liability clause.

    Quoted text does not count. A definitions clause that says the
    word "terminate" means the term is defined there, not that the
    contract terminates anything.
    """
    haystack = _normalise(_strip_quotes(clause_text))
    stemmed = " ".join(_stem(word) for word in haystack.split())

    # The keywords all have to be there.
    keywords_match = all(_normalise(keyword) in haystack for keyword in pattern.keywords)
    if not keywords_match:
        # Fall back to a stemmed match, so "work made for hire" still
        # finds "works made for hire".
        stemmed = " ".join(_stem(word) for word in haystack.split())
        keywords_match = all(_stem_phrase(keyword) in stemmed for keyword in pattern.keywords)
    if not keywords_match:
        return False

    if not pattern.alternatives:
        return True

    # The alternatives say which phrasing it is, and the keywords
    # say what else has to be there. A rule with alternatives needs
    # both: making them either/or let a rule with the keyword
    # "days" fire on any clause that mentioned days.
    if any(_normalise(alt) in haystack for alt in pattern.alternatives):
        return True
    stemmed = " ".join(_stem(word) for word in haystack.split())
    return any(_stem_phrase(alt) in stemmed for alt in pattern.alternatives)


#: A quoted phrase. The closing quote must be on the same line, and
#: an opening quote that follows a letter is an apostrophe -- as in
#: "party's" -- not the start of a quote.
QUOTED_RE = re.compile(r"""(?<![A-Za-z])["'][^"'\n]*["']""")


def _strip_quotes(text: str) -> str:
    """Remove quoted phrases from a clause.

    The apostrophe in "party's" is not a quote. A naive pattern took
    "party's" as the start of a quoted string and ate everything up
    to the next apostrophe, which meant the clause no longer
    contained its own keywords.
    """
    return QUOTED_RE.sub(" ", text)


def _quote(clause_text: str, limit: int = 320) -> str:
    """A readable excerpt of a clause."""
    collapsed = re.sub(r"\s+", " ", clause_text).strip()
    if len(collapsed) <= limit:
        return collapsed
    cut = collapsed[:limit]
    space = cut.rfind(" ")
    if space > limit * 0.6:
        cut = cut[:space]
    return cut.rstrip(",;.") + "..."


#: The label a numbered paragraph starts with: "2.3 ", "4.1\t".
#: This is what starts a new sub-clause.
SUBCLAUSE_LABEL_RE = re.compile(r"^\s*(\d+(?:\.\d+)+)\.?\s+\S")


def split_subclauses(clause_text: str) -> list[str]:
    """Split a clause into its numbered sub-clauses.

    A section heading with numbered paragraphs underneath is really
    several clauses that happen to share a heading. "2. Term and
    Termination" holds a convenience termination *and* a breach
    termination with a cure period, and a rule about either one has
    to be able to see only its own wording.

    The split is on the numbering -- "2.3", "2.4" -- because those
    are what number the paragraphs. Splitting on headings alone
    would not work: a numbered paragraph is not a heading, it ends
    with a full stop and runs on for several lines.

    The heading and the preamble stay with the first sub-clause, so
    nothing is lost and the first part still names the section.

    Returns the sub-clauses. A clause with no numbered paragraphs
    returns itself, unchanged.
    """
    lines = clause_text.splitlines(keepends=True)
    parts: list[str] = []
    current: list[str] = []

    for line in lines:
        if current and SUBCLAUSE_LABEL_RE.match(line):
            body = "".join(current).strip()
            if body:
                parts.append(body)
            current = [line]
            continue
        current.append(line)

    body = "".join(current).strip()
    if body:
        parts.append(body)

    return parts


def find_matches(
    text: str,
    playbook: Playbook,
) -> list[Match]:
    """Every clause in the text that a pattern in the playbook fires on.

    A clause that two patterns both match produces two matches -- one
    per rule. They are different rules and they say different things,
    and merging them loses one of the two findings.

    The match is made against the sub-clause, not the whole section,
    so that a rule can be precise about its own wording. The section
    heading is kept on the match so the finding can be found again.
    """
    matches: list[Match] = []
    clauses = split_clauses(text)

    for clause_text, start, end in clauses:
        section = _section_heading(clause_text)
        for part in split_subclauses(clause_text):
            for pattern in playbook.patterns:
                if pattern_matches(pattern, part):
                    matches.append(
                        Match(
                            clause_type=pattern.clause_type,
                            pattern=pattern,
                            text=part,
                            start=start,
                            end=end,
                            section=section,
                        )
                    )

    return matches


def _section_heading(clause_text: str) -> str:
    """The heading of a clause, for labelling a finding.

    A clause may include sub-headings. The *first* line is the
    heading it hangs under, which is the one worth naming.
    """
    for line in clause_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        is_heading, title, _ = _is_heading(line)
        if is_heading:
            if title:
                return f"{stripped.split()[0]} {title}"
            return stripped
        # The first non-heading line is the start of the body, so
        # there is no heading for this clause.
        return ""

    return ""
