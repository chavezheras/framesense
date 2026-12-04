---
title: Events — RemArc theme
created: 2026-12-04
updated: 2026-12-04
type: concept
tags: [aggregation, theme:events]
sources: [raw/sources/19571211_Events_Gales_2.md]
confidence: medium
---

# Events

One of the eight RemArc themes: items the BBC catalogues under *Events* —
news events, weather, incidents, national occasions.

## Items (5-item sample)

- [[19571211-events-gales-2]] — gales and damage across the country, 1957 (black-and-white)

## VLM agreement

Frame tier: 0/1 on theme — the sampled middle frame shows a quiet misty
street with no visible storm damage, so the event-level context was simply
not in frame. Clip tier: **1/1** — the whole video carries the flooding and
sea-wall damage, and the model recovers *Events*. This is the cleanest case
in the sample of the clip tier fixing a frame-tier sampling failure.

## Narrative

A single item in the sample, but it is the clearest case in the benchmark of
a sampling problem rather than a model problem: the item *is* about a
weather event, yet the one sampled frame carries no trace of it.
Clip-level answers (when a video-capable engine runs) should be the fix.
They have now run, and the fix is confirmed: the clip tier calls the item
*Events* (see [[queries/2026-12-03-vlm-vs-cv-5-item-benchmark]]).

## Related

- Decade: [[concepts/decades/1950s]]
- Benchmark: [[queries/2026-12-03-vlm-vs-cv-5-item-benchmark]]
