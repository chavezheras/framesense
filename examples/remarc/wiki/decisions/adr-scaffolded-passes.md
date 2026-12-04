---
title: Scaffolded machine seeing — the three-pass structure
created: 2026-12-04
updated: 2026-12-04
type: decision
tags: [decision, pipeline]
sources: []
confidence: medium
---

# ADR: Scaffolded machine seeing — the three-pass structure

**Author:** dch
**Date:** 2026-12-04
**Status:** accepted

## Context

The RemArc worked example pairs a VLM's answers against the BBC's
controlled vocabulary. The 5-item benchmark ([[queries/2026-12-03-vlm-vs-cv-5-item-benchmark]])
showed that the two tiers (frame-level local, clip-level remote) are
measuring different things, and that the ground truth is withheld from the
model on purpose. The question is what the example is *for*: not a
one-shot accuracy number, but a scaffold that a researcher, teacher or
creative practitioner can extend.

## Options considered

1. **Single monolithic pipeline** — one run, one set of answers, one
   accuracy table. Simple, but it hides the progression and gives no
   place to put human/machine fusion or research context.
2. **Three scaffolded passes** — perception → context → research, each
   building on the last, each with its own intermediate results.

## Decision

Structure the example as three passes, with the wiki sitting between
passes 2 and 3:

1. **Pass 1 — blind perception.** The model sees only the media; ground
   truth is withheld from the prompt. Purpose: test and validate the
   machine's senses before trusting it. The base perception layer has
   three senses: **visual** (frames locally via Ollama; whole video
   remotely via ARC — both done in this commit), **transcription**
   (whisper + VAD, following the ISSA pattern — not yet built), and
   **sound** (MOSS-Audio — not yet built).
2. **Pass 2 — context layer.** Once the model has earned trust, feed it
   what we already know: archival metadata, existing human annotation,
   the ground truth itself. The model then *negotiates* — correcting a
   decade it misread, enriching its perception with the catalogue's
   description. Human annotation is honoured without being fetishised:
   it is an input to machine perception, not a label to be parroted.
3. **Pass 3 — deep contextualisation by research.** From the summaries
   and synopses, invite trusted sources to enrich interpretation: the
   Wikipedia article on the 1948 Olympics, the O'Clock News archive page
   — event-oriented, media-oriented or theme-oriented lookups, heritage
   data services. Fully manual (the researcher reads and links) or
   agent-driven as data-service interoperability improves.

## Solution

- The committed pipeline implements pass 1 (visual sense only) plus the
  benchmark; passes 2–3 are the roadmap recorded here.
- A tutorial would hand-hold each pass and show the intermediate
  results, so the user sees the progressive complexity.
- The wiki is the seam: pass-1 and pass-2 text becomes queryable there
  (enabling parametric exploration of clip sets and, eventually,
  generative editing against a narrative), and pass-3 sources are filed
  as further raw sources. If pass-3 context is project-specific the wiki
  sits between passes 2 and 3; if it is general enough to reuse, it sits
  after pass 3.

## Consequences

- **Easier:** each new sense (transcription, sound, context) is a
  self-contained addition with its own intermediate deliverable; the
  benchmark gains new axes to measure; teaching follows the same
  scaffolding.
- **Harder:** more intermediate artefacts to commit and keep in sync;
  the review page and wiki must absorb new layers without blurring
  ground-truth vs prediction.
- **Owed:** the transcription operator (whisper + VAD, ISSA pattern),
  the sound operator (MOSS-Audio — inputs/outputs/requirements to be
  understood before implementation), and the pass-2 context questions.

## Related decisions

- [[queries/2026-12-03-vlm-vs-cv-5-item-benchmark]] — the pass-1 result
  that motivates the scaffold
- [[19480820-sport-londonolympichorseriding]] — the item whose clip-tier
  reading (year 1948, "the 1948 London Olympics") shows the kind of
  evidence pass 2 will negotiate with the context layer
