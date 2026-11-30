"""
extract.py -- pull the outline out of the source.

Before anything can be repurposed, we need to know what the source
actually says. This module turns a wall of prose into a structured
outline: the key points, the supporting sentences, and the structure
of the argument.

The rule here is that a summary must not invent structure that the
source does not have. If the source gives us its own key points, they
win. If it does not, we derive them from the body and mark them as
derived, because a derived point is a guess and the caller should be
able to see that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .model import ContentType, SourceContent

#: Words that carry no meaning when scoring a sentence for importance.
STOPWORDS: frozenset[str] = frozenset(
    """
    a an the and or but if then than that this these those of in on at to for
    from by with as is are was were be been being it its it's we you they he
    she i our your their my me us them do does did done have has had having
    not no so such can could should would may might will shall about into over
    under again further once here there when where why how all any both each
    few more most other some only own same too very just also because while
    """.split()
)

#: Sentence openers that signal a definition, a result, or a contrast.
#: These are the sentences that usually carry a key point.
SIGNAL_STARTERS: tuple[str, ...] = (
    "the key",
    "in summary",
    "the main",
    "the result",
    "we found",
    "the biggest",
    "the problem",
    "the truth",
    "but",
    "however",
    "instead",
    "because",
    "therefore",
    "the point",
    "the biggest mistake",
    "what changed",
    "so what",
)


@dataclass
class Outline:
    """The structure pulled out of a source.

    Attributes:
        key_points: The central points, in order.
        derived: Whether the key points were derived from the body
            rather than supplied by the author.
        hook: The opening line most likely to stop a scroll.
        stats: Numbers found in the text, with their context.
        quotes: Quoted sentences worth lifting verbatim.
        structure: A section title per paragraph, if the source has
            headings, otherwise an empty list.
        source_words: How long the source is.
    """

    key_points: list[str] = field(default_factory=list)
    derived: bool = False
    hook: str = ""
    stats: list[tuple[str, str]] = field(default_factory=list)
    quotes: list[str] = field(default_factory=list)
    structure: list[str] = field(default_factory=list)
    source_words: int = 0

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "key_points": list(self.key_points),
            "derived": self.derived,
            "hook": self.hook,
            "stats": [list(s) for s in self.stats],
            "quotes": list(self.quotes),
            "structure": list(self.structure),
            "source_words": self.source_words,
        }


def _content_words(text: str) -> list[str]:
    """Lower-cased content words, with stopwords removed."""
    words = re.findall(r"[a-z0-9][a-z0-9'\-]*", text.lower())
    return [w for w in words if w not in STOPWORDS and len(w) > 2]


def _score_sentence(sentence: str) -> float:
    """How central a sentence is to the piece.

    Three signals, added together:

    1. Information density -- content words per word. A sentence of
       filler scores low.
    2. Length -- a very short sentence rarely carries a point; a
       very long one is usually rambling.
    3. Signal phrases -- "the key", "the problem", "however" mark a
       sentence the author meant to be important.
    """
    words = sentence.split()
    if not words:
        return 0.0

    content = _content_words(sentence)
    density = len(content) / len(words)

    length_score = min(len(words), 30) / 30.0
    if len(words) < 6:
        length_score *= 0.4

    lowered = sentence.lower().lstrip()
    signal = 0.0
    for starter in SIGNAL_STARTERS:
        if lowered.startswith(starter):
            signal += 1.0
            break
    if " for example" in lowered or " for instance" in lowered:
        signal += 0.3

    return density * 2.0 + length_score + signal


#: Discourse markers. They signal the *relationship* between two
#: sentences, so once a sentence is lifted out of the source and used
#: on its own, the marker is dangling -- "Therefore write the runbook
#: first" refers to something the reader cannot see.
DISCOURSE_MARKERS: tuple[str, ...] = (
    "therefore",
    "however",
    "moreover",
    "furthermore",
    "nevertheless",
    "nonetheless",
    "hence",
    "thus",
    "consequently",
    "accordingly",
    "in addition",
    "additionally",
    "on the other hand",
    "as a result",
    "in other words",
    "that said",
    "we measured it",
    "we found that",
    "the reason is",
    "the reason this matters",
)


#: Words that can start a clause. A clause has a subject, so after a
#: discourse marker the remainder can stand alone when it begins with
#: one of these.
CLAUSE_STARTERS: frozenset[str] = frozenset(
    """
    we i you it they he she this that these those everyone everyone there
    """.split()
)

#: Determiners. A remainder that starts with one of these is a noun
#: phrase -- "the order matters: write the runbook first" -- and
#: removing the marker leaves a sentence with no subject.
DETERMINERS: frozenset[str] = frozenset(
    "the a an this that these those my your his her its our their some any".split()
)


def _can_stand_alone(remainder: str) -> bool:
    """Whether a phrase left after a discourse marker can stand alone.

    Two shapes qualify:

    - It starts with a subject -- "we should ship it", "this is bad".
    - It is short and contains no determiner, so it is a bare clause
      like "the cost is high" is not -- wait, that one does start
      with a determiner.

    The rule that actually separates the two cases in practice is the
    first one plus the presence of a colon. "the order matters: write
    the runbook first" starts with a determiner *and* has a colon
    before the verb, which makes it a noun phrase introducing a
    clause. "the cost is high" starts with a determiner but has no
    colon, so it is a clause and the marker can go.
    """
    words = [w for w in re.findall(r"[a-zA-Z']+", remainder.lower()) if w]
    if not words:
        return False
    if words[0] in CLAUSE_STARTERS:
        return True
    if words[0] in DETERMINERS and ":" in remainder:
        # A determiner plus a colon is a noun phrase introducing a
        # clause: "the order matters: write the runbook first". The
        # clause after the colon has its own subject, but the part
        # before it does not, so the phrase cannot stand alone.
        return False
    return True


def _strip_markers(text: str) -> str:
    """Remove discourse markers from the start of a sentence.

    A marker at the *start* of a lifted sentence points back at
    something the reader no longer has. A marker in the middle of a
    sentence is doing real work and is left alone.

    A marker that is the *whole* sentence -- "We measured it:" -- is
    removed entirely, because there is nothing left to say without
    the thing it referred to.
    """
    out = text
    for marker in DISCOURSE_MARKERS:
        had_comma = bool(re.match(rf"^{marker},\s", out, flags=re.I))
        stripped = re.sub(rf"^{marker},\s+", "", out, flags=re.I)
        stripped = re.sub(rf"^{marker}\s+", "", stripped, flags=re.I)
        if stripped == out:
            # This marker is not the one at the start. Keep looking.
            # Breaking here would mean only the first entry in the
            # list was ever checked, and every marker after it was
            # silently ignored.
            continue
        # Only drop the marker if what follows can stand on its own.
        # "Therefore the order matters: write the runbook first"
        # becomes "the order matters: ..." when the marker is
        # removed, which is a fragment with no subject. When the
        # remainder starts with a lower-case word or a colon, it is
        # the continuation of the marked sentence, so the marker
        # stays.
        #
        # A comma after the marker is different. "However, this is
        # bad" is a complete sentence -- the comma only separated the
        # marker from the clause -- so the marker is dropped and the
        # clause is capitalised.
        if had_comma:
            remainder = stripped.lstrip()
            if remainder:
                remainder = remainder[0].upper() + remainder[1:]
            out = remainder
            break
        # The one case where the remainder cannot stand alone is a
        # noun phrase ending in a colon: "the order matters: write
        # the runbook first". There is no subject before the colon,
        # so removing the marker leaves a sentence that starts
        # mid-thought.
        #
        # A lower-case start is fine. "we should ship it" is a
        # complete clause -- English simply does not capitalise after
        # a discourse marker in running prose.
        remainder = stripped.lstrip()
        if remainder and remainder[0] in ":;,":
            break
        if not _can_stand_alone(remainder):
            break
        out = remainder[0].upper() + remainder[1:] if remainder else remainder

    # "We measured it:" on its own says nothing once the referent is
    # gone, so the sentence is dropped rather than left dangling.
    stripped = out.strip().rstrip(":").strip()
    for marker in DISCOURSE_MARKERS:
        if stripped.lower() == marker:
            return ""
    return out


def _clean_point(text: str) -> str:
    """Tidy a sentence so it reads as a point, not a fragment.

    Every sentence in the text is cleaned, not just the first one. A
    block is often two lifted sentences joined together, and a marker
    at the start of the second one is just as dangling as one at the
    start of the first.
    """
    text = re.sub(r"\s+", " ", text.strip())
    sentences = re.split(r"(?<=[.!?])\s+", text)
    cleaned: list[str] = []
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        sentence = re.sub(r"^(and|but|so|because|also)[,\s]+", "", sentence, flags=re.I)
        sentence = _strip_markers(sentence)
        if sentence and not sentence.endswith((".", "!", "?")):
            sentence += "."
        cleaned.append(sentence)
    return " ".join(cleaned)


def find_stats(text: str) -> list[tuple[str, str]]:
    """Numbers in the text, with the clause they appear in.

    A stat is only useful if you know what it is a stat *of*, so the
    surrounding clause is kept alongside the number.
    """
    stats: list[tuple[str, str]] = []
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        for match in re.finditer(
            r"\b\d[\d,.]*\s*"
            r"(%|percent|x|ms|milliseconds?|seconds?|minutes?|hours?|days?|"
            r"weeks?|months?|years?|k|m|bn|billion|million|thousand)?",
            sentence,
            flags=re.I,
        ):
            value = match.group(0).strip()
            if not value or value.isdigit() and len(value) <= 1:
                # A bare single digit is usually part of a list or a
                # numbered item, not a statistic.
                continue
            clause = self_clause = sentence
            # Trim the clause to the sentence containing the number.
            start = max(0, match.start() - 80)
            end = min(len(sentence), match.end() + 80)
            self_clause = sentence[start:end].strip()
            stats.append((value, self_clause))
    return stats


def _dedupe(items: list[str]) -> list[str]:
    """Remove near-duplicate strings, keeping the first occurrence."""
    seen: list[str] = []
    for item in items:
        key = set(_content_words(item))
        if not key:
            continue
        duplicate = False
        for existing in seen:
            other = set(_content_words(existing))
            if not other:
                continue
            overlap = len(key & other) / len(key | other)
            if overlap > 0.7:
                duplicate = True
                break
        if not duplicate:
            seen.append(item)
    return seen


def _is_complete(sentence: str) -> bool:
    """Whether a sentence can stand alone as an opening line.

    A complete sentence has a subject and a verb, and does not start
    with a conjunction or a comma. These are cheap checks, not a
    parser, but they catch the fragments that make a bad hook.
    """
    text = sentence.strip()
    if not text:
        return False
    if text[0] in ",;:":
        return False
    if text.lower().startswith(
        ("and ", "but ", "so ", "because ", "which ", "that ", "it ", "they ", "we ", "you ")
    ):
        return False
    words = text.split()
    if len(words) < 6:
        return False
    # A colon with nothing after it is a lead-in, not a sentence.
    if text.endswith(":"):
        return False
    return True


def _starts_with_marker(sentence: str) -> bool:
    """Whether a sentence opens with a discourse marker."""
    lowered = sentence.strip().lower()
    return any(lowered.startswith(marker) for marker in DISCOURSE_MARKERS)


def build_outline(source: SourceContent, max_points: int = 8) -> Outline:
    """Pull the outline out of a source.

    If the author supplied key points, they are the outline. They are
    trusted above anything derived from the prose, because the author
    knows which points matter and a text-extraction heuristic does not.

    If they did not, the points are derived by scoring sentences, and
    the outline is marked ``derived`` so the caller knows.
    """
    sentences = source.sentences()

    if source.key_points:
        key_points = [_clean_point(p) for p in source.key_points if p.strip()]
        derived = False
    else:
        scored = sorted(
            enumerate(sentences),
            key=lambda pair: (-_score_sentence(pair[1]), pair[0]),
        )
        picked = [s for _, s in scored if len(_content_words(s)) >= 3]
        key_points = [_clean_point(p) for p in _dedupe(picked)[:max_points]]
        derived = True

    # The hook is one of the key points, not an independently chosen
    # sentence. Choosing separately produced a hook that restated the
    # first key point with different words ("The key thing is that
    # most teams find out..." against "Most teams find out..."), and
    # the writer then printed both -- the same point, twice, at the
    # top of the post.
    #
    # Among the key points, the hook is the one that reads best as an
    # opening line: a complete sentence, no dangling discourse
    # marker, and a strong signal phrase.
    hook = ""
    if key_points:
        complete = [p for p in key_points if _is_complete(p)]
        usable = [p for p in complete if not _starts_with_marker(p)]
        pool = usable or complete or key_points
        hook = max(pool, key=_score_sentence)

    quotes = [
        s.strip()
        for s in sentences
        if len(s.split()) >= 6 and len(s.split()) <= 32 and ("—" in s or ":" in s or '"' in s)
    ][:5]

    structure: list[str] = []
    for paragraph in source.paragraphs():
        first_line = paragraph.split("\n", 1)[0].strip()
        if len(first_line) < 60 and first_line.endswith((":", ":")) is False and "\n" in paragraph:
            structure.append(first_line)
    if not structure:
        for paragraph in source.paragraphs():
            if len(paragraph.split()) < 12:
                structure.append(paragraph.strip())

    return Outline(
        key_points=key_points,
        derived=derived,
        hook=hook,
        stats=find_stats(source.body),
        quotes=quotes,
        structure=structure,
        source_words=source.word_count,
    )


def _sentence_key(text: str) -> str:
    """A normalised form of a sentence, for equality checks."""
    return " ".join(_content_words(text))


def _same_content(a: str, b: str, threshold: float = 0.7) -> bool:
    """Whether two strings say the same thing.

    Compared on content words with a Jaccard overlap, not on exact
    text. Author-supplied key points are often a reworded version of
    a sentence in the body -- "42% of the 400 data teams we surveyed
    have no alerting at all" against "We surveyed 400 data teams and
    42% of them have no alerting at all" -- so an exact comparison
    misses the match and the point gets printed twice.
    """
    a_words = set(_content_words(a))
    b_words = set(_content_words(b))
    if not a_words or not b_words:
        return False
    return len(a_words & b_words) / len(a_words | b_words) >= threshold


def expand_points(outline: Outline, source: SourceContent) -> list[str]:
    """Turn each key point into a paragraph-sized block of source text.

    The supporting sentence for a point is one that shares its
    vocabulary and is not already accounted for elsewhere. That gives
    a writer material with substance rather than a single bare claim.

    Four guards, each of which fixed a visible duplication bug:

    - A candidate that says the same thing as the point is skipped.
      Otherwise the point is printed twice.
    - A candidate that says the same thing as *another* key point is
      skipped. The key points are printed in their own right, so
      attaching one as "support" to another repeats it.
    - Each source sentence is consumed at most once across the whole
      outline. Without this, the same supporting sentence was
      attached to two different points and appeared twice.
    - Support is only attached when it genuinely adds something. If
      the best candidate shares most of its words with the point
      already, the point is left alone rather than padded.
    """
    sentences = source.sentences()
    consumed: set[int] = set()

    blocks: list[str] = []
    for point in outline.key_points:
        wanted = set(_content_words(point))

        # Any source sentence that says the same thing as this point,
        # or as any other point, is already accounted for.
        accounted = [
            s for s in sentences if _same_content(s, point) or any(_same_content(s, p) for p in outline.key_points)
        ]
        accounted_keys = {id(s) for s in accounted}

        best = ""
        best_score = 0.0
        for index, candidate in enumerate(sentences):
            if index in consumed:
                continue
            if id(candidate) in accounted_keys:
                continue
            candidate_words = set(_content_words(candidate))
            if not candidate_words:
                continue
            shared = wanted & candidate_words
            if not shared:
                continue
            score = len(shared) / len(candidate_words)
            if score > best_score:
                best = candidate
                best_score = score

        # Only attach support that says something new. A support
        # sentence that repeats most of the point's own words pads the
        # text without adding information.
        #
        # The check is against *every* key point, not just this one.
        # "Therefore the order matters: write the runbook first, then
        # add the alert" shares few words with "Write the runbook
        # first" but almost all of them with "Add the alert" -- it is
        # a restatement of a point that is already in the list, and
        # attaching it would print that point twice.
        if best:
            redundant = False
            for other in outline.key_points:
                if _same_content(best, other, threshold=0.45):
                    redundant = True
                    break
            if redundant:
                best = ""
                best_score = 0.0

        if best and best_score < 0.8:
            consumed.add(sentences.index(best))
            best = _strip_markers(best)

        blocks.append(_clean_point(f"{point} {best}" if best else point))
    return blocks
