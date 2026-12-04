# Wiki Log

> Chronological record of all wiki actions. Append-only.
> Format: `## [YYYY-MM-DD] action | subject`
> Actions: ingest, update, query, lint, create, archive, delete

## [2026-12-03] create | wiki initialised from llm-wiki-template, adapted to the BBC RemArc domain

## [2026-12-04] ingest | 5-item RemArc sample (frame-level, qwen3-vl:8b via Ollama, run 2026-12-03)

- created entities/items/1936-people-voiceofbritain-18.md
- created entities/items/19480820-sport-londonolympichorseriding.md
- created entities/items/19571211-events-gales-2.md
- created entities/items/19761202-childhood-toys.md
- created entities/items/1990-tv&radio-oneoclocknews.md
- created entities/events/1948-london-olympics.md
- created concepts/themes/childhood.md
- created concepts/themes/events.md
- created concepts/themes/people.md
- created concepts/themes/sport.md
- created concepts/themes/tv-radio.md
- created concepts/decades/1930s.md
- created concepts/decades/1940s.md
- created concepts/decades/1950s.md
- created concepts/decades/1970s.md
- created concepts/decades/1990s.md
- created queries/2026-12-03-vlm-vs-cv-5-item-benchmark.md
- updated index.md (17 pages)

Sources ingested: raw/sources/{1936_People_VoiceofBritain_18, 19480820_Sport_LondonOlympichorseriding, 19571211_Events_Gales_2, 19761202_Childhood_Toys, 1990_TV&Radio_OneOClockNews}.md (exported 2026-12-03 by scripts/04_export_wiki_raw.py; sha256 verified)

## [2026-12-04] lint | 0 issues found

17 pages checked; wikilinks, index, frontmatter, tags, raw sha256 all clean.
