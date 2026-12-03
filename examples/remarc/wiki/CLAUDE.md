# CLAUDE.md

Guidance for Claude Code (and any agent) when working in this wiki.

## What this repository is

A **Karpathy-style LLM wiki** of the BBC RemArc archive processed by
FrameSense. The wiki holds **synthesis**: item pages, people, events,
themes, decades. Raw sources (generated per item by
`../scripts/04_export_wiki_raw.py`) go in `raw/sources/` and are immutable
after ingest. **No media, ever** (BBC licence) — text only, links out.

**Read `AGENTS.md` before doing any work in this repo.** It is the complete
operating manual (hard rules, ingest, query, lint, RemArc workflows).
This file is only a pointer plus a cheat sheet.

## Repository structure

```
raw/sources/          One file per RemArc item (generated; never edited)
entities/             items/  people/  places/  events/
concepts/             themes/  decades/
comparisons/          Decade-vs-decade, theme-vs-theme analyses
queries/              Filed investigations and clip-curation requests
decisions/            ADRs and other recorded decisions
templates/            Page skeletons (item: templates/entity-item.md)

SCHEMA.md             Conventions, closed tag taxonomy, page rules
index.md              Full catalog — start here
log.md                Append-only action history
AGENTS.md             Operating manual (mandatory reading)
```

## Before any write

Read, in order: `SCHEMA.md` → `index.md` → last 20–30 entries of `log.md`.

## Hard rules (summary — full text in AGENTS.md)

1. `raw/` is immutable; no media files, ever.
2. Every page has frontmatter, is listed in `index.md`, and every action
   is in `log.md`.
3. The tag taxonomy is closed — add to `SCHEMA.md` first.
4. Bump `updated:` when the body changes.
5. At least 2 outbound `[[wikilinks]]` per page.
6. BBC metadata is the ground truth; VLM answers are predictions and must
   be kept distinct (frontmatter `decade:` vs `vlc_decade:`).
7. Do not invent facts; use `confidence: low` / `contested: true`.

## Git workflow

Commit after each significant operation, `<verb>: <subject>`:

```
ingest: 5 raw sources → item pages + themes
update: concepts/themes/sport with 1960s items
lint: fix broken wikilinks and stale dates
```
