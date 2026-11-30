# Content Repurposer

Turn one document into channel-ready posts — and tell you what you lost
on the way.

## The problem this solves

You have a 2,000-word article. You need a LinkedIn post, an X post, a
six-part thread, a newsletter, a blog summary, podcast notes, a video
script and an email.

Doing that by hand takes an hour and produces something you have to
read every line of, because the failure mode is quiet: a post that
drops your strongest argument still looks finished. Nothing tells you
the argument is gone.

This tool does the mechanical part and then **reports what it dropped**.

## What it does

1. **Extracts an outline.** If the author supplied key points, those
   are the outline — the author knows which points matter and a text
   heuristic does not. If not, the outline is derived from the prose
   and marked `derived`, so the caller can see it was a guess.

2. **Writes each channel.** Every channel has a voice, a shape and a
   character budget. The writer applies the voice, opens with a hook,
   and fits the piece to the limit by dropping whole sentences — never
   by cutting a word in half.

3. **Reports coverage.** Every key point is checked against every
   output. The result is a coverage percentage and a list of the points
   that reached nothing.

## The part that matters

```
Coverage    : 100% of key points

ISSUES
  - x item 0: trimmed to fit 280 characters
  - threads item 3: shorter than the 120-character minimum for threads
```

Coverage is computed on content words, not on exact text. An output
rephrases a point, adds an opener and changes the case, so a naive
substring check reports near-total miss on a piece that is actually
fine.

## Usage

```python
from content_repurposer import SourceContent, run, render_report

source = SourceContent(
    title="Write the runbook before the alert",
    body=article_text,
    key_points=(
        "Most teams find out about a broken pipeline from a customer.",
        "Write the runbook first, then add the alert.",
    ),
    tags=("DataOps", "Alerting"),
)

result = run(source)
print(render_report(result))
print(result.coverage)      # 1.0
print(result.missing_points)  # []
```

Pick the channels you want:

```python
from content_repurposer import ChannelSpec, Channel, run

specs = tuple(
    ChannelSpec(channel=Channel.X, max_length=280, min_length=80, voice=Voice.PLAYFUL)
)
result = run(source, specs=specs)
```

## Channels

| Channel | Max chars | Items | Voice | Hook | Hashtags |
|---|---|---|---|---|---|
| LinkedIn | 2800 | 1 | authoritative | yes | 4 |
| X | 280 | 1 | playful | yes | 2 |
| Threads | 280 | 6 | conversational | yes | 1 |
| Newsletter | 12000 | 1 | conversational | yes | 0 |
| Blog summary | 2500 | 1 | plain | no | 0 |
| Podcast notes | 6000 | 1 | conversational | no | 0 |
| Video script | 8000 | 1 | plain | yes | 0 |
| Email | 4000 | 1 | plain | no | 0 |

## Running it

```bash
cd projects/content-repurposer

make test    # 37 tests
make demo    # repurpose one article into every channel
```

## Design notes

**The hook is one of the key points.** Choosing the hook separately
produced a hook that restated the first key point in different words,
and the writer then printed both — the same point twice, at the top of
the post.

**Support sentences are consumed once.** The same source sentence was
being attached to two different points and appearing twice. Each
sentence is used as support at most once, and a candidate that
restates *any* key point is rejected.

**Discourse markers are stripped.** "Therefore the order matters: ..."
points back at a sentence the reader no longer has. The marker is
removed — unless the remainder is a noun phrase with no subject, in
which case removing it would leave the sentence starting mid-thought.

**A thread is not padded.** A thread with six posts where four say
the same thing is worse than a thread of three. When the points run
out, the remaining items are dropped and reported.

**Length minimums are relative.** A 200-word article cannot fill a
1,200-character newsletter. The minimum is only reported as an issue
when the source could have supplied more.

## Layout

```
src/content_repurposer/
  model.py      channels, voices, source and output types
  extract.py    outline, key points, stats, support sentences
  write.py      per-channel writers, hooks, limits, hashtags
  pipeline.py   orchestration and the coverage report
  report.py     text rendering
tests/          37 tests
```
