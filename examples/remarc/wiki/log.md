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

## [2026-12-04] ingest | clip-level answers (arc:lite via KCL ARC-AI, run 2026-12-04) re-ingested over the 5-item sample

Raw sources re-exported by scripts/04_export_wiki_raw.py with the clip-level
answers (structured fields + short summary / long summary / synopsis); sha256
drift flagged and re-verified for all 5.

- updated entities/items/1936-people-voiceofbritain-18.md (clip section, vlc_clip_* frontmatter, discrepancy)
- updated entities/items/19480820-sport-londonolympichorseriding.md (clip section; clip tier nails decade + names the Olympics)
- updated entities/items/19571211-events-gales-2.md (clip section; clip tier recovers Events)
- updated entities/items/19761202-childhood-toys.md (clip section; frame/clip tiers split on every axis)
- updated entities/items/1990-tv&radio-oneoclocknews.md (clip section; clip tier nails the date, reads content as Events)
- updated entities/events/1948-london-olympics.md (clip synopsis independently names the Games)
- updated concepts/themes/{childhood,events,people,sport,tv-radio}.md (VLM agreement now frame vs clip tier)
- updated concepts/decades/{1930s,1940s,1950s,1970s,1990s}.md (VLM agreement now frame vs clip tier)
- updated queries/2026-12-03-vlm-vs-cv-5-item-benchmark.md (both-tier results, taxonomy-mismatch reading, model provenance/rotation, proxy story)
- updated SCHEMA.md (vlc_clip_decade / vlc_clip_theme on item pages; decision tag)
- updated index.md (both-tier summaries, ADR listed, 18 pages)

## [2026-12-04] decision | adr-scaffolded-passes filed

- created decisions/adr-scaffolded-passes.md — three-pass structure (blind perception → context layer → research); base perception layer = visual (done) + transcription + sound (owed); wiki as the seam

## [2026-12-04] lint | 0 issues found

18 pages checked after the clip-tier re-ingest; clean.
