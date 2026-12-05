# Worked Example: BBC RemArc Archive

An end-to-end walkthrough of FrameSense on a real, licensed dataset with
**ground truth**: the [BBC Reminiscence Archive (RemArc)](https://archive-downloader.bbcrewind.co.uk/) —
775 short clips (1930s–2000s) from the BBC television and radio archive,
each catalogued by the BBC with a controlled vocabulary:
**decade** (8 terms), **theme** (8 terms), media type, and an official description.

This example does three things:

1. **Runs the full FrameSense pipeline** (clips → shots → frames → shot scales
   → VLM frame answers → VLM clip answers) with one command,
   showcasing `run_pipeline` and its run manifest.
2. **Benchmarks the VLM against the BBC controlled vocabulary**
   (decade, theme) — the ISSA `humantruth.json` vs `predictions.json` pattern,
   with the BBC catalogue as the ground truth.
3. **Feeds an LLM wiki** (the [Karpathy pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f),
   via [llm-wiki-template](https://github.com/bhumikabhatia/llm-wiki-template)):
   a deterministic export step scaffolds `raw/` sources from the FrameSense
   outputs, and an LLM agent ingests and maintains item pages, people,
   events, themes and decades in `wiki/` — browsable in Obsidian,
   queryable by an agent, lintable.

End goal (not yet built): use the wiki to curate clip sets for narrative
video essays — e.g. *"growing up as a woman in the 60s"* → script →
storyboard → wiki query → matched clips → NLE-importable XML.

---

## 1. Licensing (read this first)

| Asset | Licence | What that means here |
|---|---|---|
| RemArc **metadata** (titles, descriptions, decade, theme) | Open Government Licence v3 | free to use, including analysis |
| RemArc **media** (video/audio/image) | [RemArc Licence](https://sound-effects.bbcrewind.co.uk/licensing) | **non-commercial personal/educational/research use only** |

Consequences for this repository:

- The media is **never committed** — it lives in `data/` (gitignored) and is
  obtained by you, from the [BBC archive downloader](https://archive-downloader.bbcrewind.co.uk/),
  where you agree to the RemArc licence.
- The wiki contains **text only** (metadata + model answers). Every item
  page links out to its item on the BBC downloader; nothing is redistributed.
- Use this example for research and teaching. Do not use RemArc media in
  commercial products, on social media, or in paid services.
- Note that systematic *computer analysis* of BBC media (running VLMs over
  it) technically falls under §8(d) of the RemArc licence, which asks for
  BBC permission; for research/education at a university it is practice to
  proceed under the research/education clauses and, where the analysis is
  published, to credit the BBC and link to the dataset. If you plan to
  publish results or train models on the media, request permission in
  writing (contact listed on the [RemArc page](https://www.bbc.co.uk/taster/pilots/remarc)).

## 2. Setup

Requirements: Python 3.10+, Docker (or Singularity) — with NVIDIA
container support, e.g. `nvidia-container-toolkit`, for the GPU
containers (parakeet ASR; also any collocated engine) — and either:

- **ARC-AI** (default, KCL): an API key from the [ARC-AI dashboard](https://ai.create.kcl.ac.uk/), or
- **Ollama** (alternative, local): `ollama pull qwen3-vl:8b`.

```bash
# from the repository root
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

cd examples/remarc
cp .env.example .env     # then fill in your API key (ARC-AI)
# …or switch .env to the Ollama tier (documented in .env.example)
```

## 3. Obtain the dataset

```bash
# the 775 clips + metadata.csv, obtained from the BBC archive downloader
tar xf /path/to/RemArc_media.tar -C data/media
```

`data/media/` holds the raw download (775 `.mp4` + thumbnails + `metadata.csv`).
It is gitignored and never redistributed.

## 4. Prepare a sample collection

```bash
python3 scripts/02_prep_collection.py --n 100 --seed 42
```

This samples 100 items (deterministic for the seed), copies them into the
FrameSense layout (`data/remarc/<id>/<id>.mp4`) and writes the ground truth
to `data/remarc/_gt/groundtruth.json`. Sampling options:

```bash
# random 100 across all decades (default)
python3 scripts/02_prep_collection.py --n 100

# two-decade comparison (balanced per decade)
python3 scripts/02_prep_collection.py --decades 1950s,1960s --compare --n 100

# one decade only
python3 scripts/02_prep_collection.py --decades 1960s --n 40

# a theme across decades
python3 scripts/02_prep_collection.py --themes Sport,Events --n 50

# the whole dataset
python3 scripts/02_prep_collection.py --all
```

## 5. Run the pipeline

```bash
cd <repo root>
FRAMESENSE_DOTENV_PATH=examples/remarc/.env RUN_PIPELINE_PIPELINE=remarc \
    python3 framesense.py run_pipeline -v
```

(The pipeline name is an operator *parameter* — `RUN_PIPELINE_PIPELINE` —
not a command-line flag. `stop_before` is the other one, e.g.
`RUN_PIPELINE_STOP_BEFORE=answer_clips_vlm`.)

The `remarc` pipeline (defined in `examples/remarc/collections.json`):

| # | operator | what it does |
|---|---|---|
| 1 | `clip_full_video` | each RemArc item is one atomic clip |
| 2 | `make_shots_scenedetect` | scene detection |
| 3 | `make_frames_ffmpeg` | first/middle/last frame per shot |
| 4 | `scale_frames_sssabet` | shot scale, controlled vocabulary ECS/CS/MS/FS/LS (container) |
| 5 | `answer_frames_vlm` | per frame: description, colour, **decade**, **theme** |
| 6 | `answer_clips_vlm` | per clip (video): ISSA-style structured JSON + summary |

A cheaper, laptop-friendly tier with no video-to-LLM step:
`RUN_PIPELINE_PIPELINE=remarc-frames python3 framesense.py run_pipeline -v`.

**Inference tiers and the clip-level step.** `answer_clips_vlm` sends the
whole clip to the engine. FrameSense ships the video in two ways
(`operators/base/operator.py`): engines that read local files
(`inference_engine: vllm | sglang | llama-server`) get a `file://` URL;
everything else (Ollama, ARC-AI, any remote gateway) receives the clip as a
base64 data URI. Override with `video_transport: auto | file_url | base64`.

**Size control for longer clips (the on-the-fly proxy).** Remote
gateways have request-body limits — the ARC-AI gateway answers `413`
beyond ~7.4 MB, and a base64 data URI inflates the file by a third. So
before uploading, `answer_clips_vlm` measures the clip against
`video_max_mb` (default 4 MB) and, if it exceeds it, re-encodes the
video on the fly into a small proxy: `scale=-2:video_proxy_height`
(default 480), frame rate capped at `max_fps` (default 2), no audio —
in this run a 10–17 MB clip became ≤ 1.2 MB. The proxy is *visible*:
the operator logs one line per transcoded file
(`transcoding a 480p/2.0fps proxy for upload`), so it shows up in the
verbose pipeline output and in the run log. It is *controllable* via
the operator parameters `video_max_mb`, `video_proxy_height` and
`max_fps`, overridable per run as `ANSWER_CLIPS_VLM_VIDEO_MAX_MB`,
`ANSWER_CLIPS_VLM_VIDEO_PROXY_HEIGHT` and `ANSWER_CLIPS_VLM_MAX_FPS` —
raise the ceiling (or the proxy height / frame rate) when a longer or
denser clip is worth the bandwidth, or disable transcoding entirely on
engines without limits.

One gotcha learned the hard way: **Ollama has no video input.** Probed
2026-12-04 on Ollama 0.24.0: `qwen3-vl:8b` reports capabilities
`completion, vision, tools, thinking` — no `video`; the
OpenAI-compatible endpoint rejects `video_url` content parts with
`400 invalid message format`; and the capability docs have no video
page. Ollama does expose speech/audio endpoints (e.g. transcription),
so a local pipeline can still mine the *audio* track of a clip even
though it cannot watch it. On a local Ollama box, frame-level steps
therefore work normally but step 6 fails — for a local run use
`remarc-frames`, or stop the pipeline early:

```bash
RUN_PIPELINE_STOP_BEFORE=answer_clips_vlm \
FRAMESENSE_DOTENV_PATH=examples/remarc/.env RUN_PIPELINE_PIPELINE=remarc \
    python3 framesense.py run_pipeline -v
```

Clip-level answers need ARC-AI (the default tier) or a collocated
vLLM/sglang engine.

Every run writes a **manifest** next to the collections file
(`_runs/remarc-<utc>.json`): what ran, when, on what hardware,
how long each operation took, with provenance (FrameSense version,
git hash, GPUs). The committed run is **mixed-tier**: the manifest
(`_runs/remarc-20261203T181449Z.json`) covers the frame-level steps on
local Ollama (2026-12-03, 31 m 42 s, status `failed` only because the
pipeline was stopped before the clip step that Ollama cannot run), and
the clip-level step ran separately on KCL ARC-AI (2026-12-04, 29 s
wall-clock, `arc:lite`). The annotated diagram
(`pipeline-remarc.mmd`, measured per-step durations) carries both
durations, with a header comment noting the split. Regenerate both
after your own run:

```bash
FRAMESENSE_DOTENV_PATH=examples/remarc/.env \
MAKE_PIPELINE_DIAGRAM_PIPELINE=remarc python3 framesense.py make_pipeline_diagram
```

Useful filters are defined in `collections.json`, e.g.:
`-f decade1960s`, `-f themeSport`, or combinations
(`-f 'decade1960s|decade1970s'`).

**The base perception layer: a sound pipeline (`remarc-perception`).**
The `remarc` pipeline above is the *clip* tier — it watches the video and
answers questions. The perception layer is the foundation the scaffolded
machine (section 9) builds on: it gives the machine a base sense of the
item's *sound* — the words that are spoken and the acoustic scene around
them. It is a separate pipeline, also defined in `collections.json`:

| # | operator | what it does |
|---|---|---|
| 1 | `clip_full_video` | each RemArc item is one atomic clip |
| 2 | `extract_sound_ffmpeg` | mp4 → mono 16 kHz wav |
| 3 | `detect_speech_vad` | Silero VAD (cpu container) → `voice_segments.json`; keeps the ASR from hallucinating on long silences |
| 4 | `transcribe_vad_parakeet` | NVIDIA parakeet-tdt-0.6b-v3 (container service, gpu) → `transcription.json` |
| 5 | `transcription_vad_sub` | human-readable SRT from the VAD-gated transcription |
| 6 | `answer_clips_moss_audio` | **the sound sense** — MOSS-Audio 8B-Instruct → `sound_answers.json` |

Two of the three base senses live here. **Transcription** is the
VAD-gated ASR chain (steps 2–5): fully laptop-local, no remote endpoint.
**Sound** is step 6, which asks an audio understanding LLM
([MOSS-Audio 8B-Instruct](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-8B-Instruct))
to describe the acoustic scene — *what is being said, any music, the
ambient sound* — plus a structured `remarc_sound` answer (environment,
setting, sounds, speech, music, summary). The third sense, the *visual*
one (frame + clip descriptions), is the `remarc` pipeline above.

Step 6 needs the MOSS-Audio endpoint up: the 8B-Instruct weights are
18.1 GB in bf16, so the working VRAM is ~18–20 GB — an A100 40 GB node
runs it comfortably, a 24 GB card just fits, and anything under ~20 GB
won't take it without quantisation. It therefore runs on a GPU node
(in this example a rented A40 on RunPod; the KCL HPC node is the
planned home for the full-scale run). Steps 2–5 run on the laptop
regardless. The pipeline ships with `audio_transport: base64`,
because that endpoint is remote — the 16 kHz mono wav (a few MB per
clip) is uploaded per request as a base64 data URI.

Run the local half (clips → sound → VAD → ASR → SRT), stopping before the
MOSS step:

```bash
RUN_PIPELINE_STOP_BEFORE=answer_clips_moss_audio \
FRAMESENSE_DOTENV_PATH=examples/remarc/.env RUN_PIPELINE_PIPELINE=remarc-perception \
    python3 framesense.py run_pipeline -v
```

Then, with the MOSS-Audio endpoint up (see the HPC setup block in
`.env.example`), point `ANSWER_CLIPS_MOSS_AUDIO_API_BASE` at it and run the
full `remarc-perception` pipeline to add the sound sense. The first run
builds the `detect_speech_vad` and `transcribe_vad_parakeet` container
images on demand (the parakeet image is the long pole), and the parakeet
weights (~1.2 GB) download to `hf_cache` on first use.
The perception-layer run is annotated in `pipeline-remarc-perception.mmd`
(a three-prong diagram — what is shown, what is said, what it sounded
like — with measured per-step durations: the shown prong from the
`remarc` runs of 2026-12-03/05, the said prong from the
`remarc-perception` runs of 2026-12-04/05, and the MOSS node carrying
its standalone RunPod run of 2026-12-05 — 46 s of inference for the
ten clips on a rented A40).

**Perception-layer gotchas (learned the hard way).**

- **Parakeet pins** (`operators/transcribe_vad_parakeet/app/requirements.txt`):
  `nemo_toolkit[asr]==2.7.3` — NeMo 3.0 rewrote the packaging and dropped
  the `nemo_asr` module layout the processor imports; `torch==2.14.0` —
  the newest torch whose CUDA toolkit (13.0) fits modern laptop drivers
  (580.x); torch 2.15 needs CUDA 13.2.
- **Docker bridge vs campus VPN**: if all container traffic suddenly
  blackholes (docker pulls stall, the container service unreachable),
  check that the VPN isn't routing a range that overlaps Docker's
  default bridge `172.17.0.0/16`. Give Docker its own bridge in
  `/etc/docker/daemon.json` (here: `"bip": "192.168.64.1/20"`) and
  public DNS, so the bridge never collides with the VPN.
- **`direct_child_only` in the clip-level sound operators**: after the
  clip tier has run, each clip folder also contains the leftover
  `shots/NNN/shot.mp4` files from scene detection, and the operators'
  "pick the biggest video file in the clip folder" resolution is
  recursive — it grabbed a shot instead of the clip's full video. The
  sound/VAD/ASR/answer operators therefore resolve the clip with
  `_get_video_file_path(..., direct_child_only=True)`.
- **Docker image rebuilds**: `_build_container_image()`'s docker branch
  now skips the build when the image is newer than the Dockerfile
  (mirroring the singularity branch) — otherwise every pipeline run
  rebuilt the parakeet image from scratch.
- **MOSS-Audio VRAM**: the 8B-Instruct is 18.1 GB of bf16 weights, so
  ~18–20 GB of working VRAM per GPU. A 40 GB card (A100) is comfortable,
  a 24 GB card (RTX 6000 Ada) fits tightly (short contexts, batch 1),
  and anything under ~20 GB needs quantisation. The audio itself is
  tiny (a 16 kHz mono wav of a ~1-min clip is ~2 MB), so one clip per
  request over base64 is cheap; the weights are the only heavy asset,
  and they are downloaded once.
- **MOSS-Audio `reasoning_effort`**: the operator's default
  `reasoning_effort: "none"` is rejected by the OpenMOSS SGLang
  endpoint with `HTTP 400` (it only accepts `low`, `medium` or
  `high`). Set it to `"low"`, or omit the field — MOSS-Audio does not
  reason, so omission is the cleanest.
- **Missing `curand.h` in a component-built CUDA**: if CUDA is
  assembled from component packages (as in a minimal container)
  instead of the full toolkit, the `curand.h` headers may be absent.
  The engine then boots and serves fine, but the *first* real
  inference triggers a flashinfer JIT compile of the sampling kernel
  that fails with `fatal error: curand.h: No such file or directory`
  and crashes the server. Fix: symlink the headers from the
  `nvidia-curand` PyPI package into the CUDA include dir, clear the
  `~/.cache/flashinfer` and `~/.cache/tvm-ffi` caches, and relaunch.

**Running the whole perception layer on one GPU workstation.**
If a single machine has a card that can hold MOSS (24 GB tightly,
40 GB comfortably), the entire pipeline runs there — no HPC, no
tunnelling. One-off, serve MOSS-Audio locally (the weights download
themselves on first serve, ~18 GB):

```bash
git clone -b moss-audio https://github.com/OpenMOSS/sglang.git
cd sglang && pip install -e "python[all]"
pip install nvidia-cudnn-cu12==9.16.0.29
sglang serve --model-path OpenMOSS-Team/MOSS-Audio-8B-Instruct \
    --host 0.0.0.0 --port 30000 --trust-remote-code
```

No `.env` changes are needed: the operator's default `api_base` is
`http://localhost:30000/v1` (SGLang's default port), and the pipeline's
`audio_transport: base64` works against a local engine too (the server
simply decodes the data URI); prefer direct file access on the same
machine with `ANSWER_CLIPS_MOSS_AUDIO_AUDIO_TRANSPORT=file_url`. Then
run the full `remarc-perception` pipeline as usual. On a single 24 GB
card, run the two halves *sequentially* — the parakeet container is
also a GPU service, and MOSS (18–20 GB) plus parakeet (~2 GB) leaves
no headroom to share the card.

**Sound-step provenance for this worked example.** The ten clips'
`sound_answers.json` files were produced by
[MOSS-Audio 8B-Instruct](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-8B-Instruct)
served on a single GPU (an A40 rented for this run, as a stand-in for
the KCL HPC reservation; the same `sglang serve` command as above,
with the [OpenMOSS sglang fork](https://github.com/OpenMOSS/sglang)
`moss-audio` branch as the engine). Audio was fed through the fork's
native `/generate` endpoint (`audio_data` pointing at the local wav) —
the OpenAI-compatible chat path silently drops `audio_url` parts for
this model (see the operator's gotchas). One model, seed 3407 and,
per question, one prompt across all clips — the `prompt_hash` is
identical per question (`b95d6987` for `sound_scene`, `8ae11b04` for
`remarc_sound`). Caveat: on this 1930s–2000s archive audio the
model's sound descriptions are mediocre and seed-dependent — treat
the sound sense as a best-effort model pass, not ground truth.

## 6. Evaluate the VLM against the controlled vocabulary

```bash
python3 scripts/03_evaluate_cv.py
```

Compares, per item, the BBC ground truth against:

- **frame-level** answers (majority vote across frames): decade, theme
- **clip-level** answers (the video-level structured JSON): decade, theme

Reports: per-level accuracy, confusion matrices (ground truth rows ×
VLM columns), per-item detail. Output: `data/remarc/_gt/eval_report.md`
(+ `.json`). This is the same pattern as the ISSA workshop's
`humantruth.json` vs `predictions.json` — except the "human truth" here is
a professional BBC catalogue, so the numbers are stable across workshops.

**First numbers (5-item validation run).** Five items (seed 42).
Two inference tiers: frame-level qwen3-vl:8b via local Ollama
(2026-12-03, one middle frame per shot); clip-level `arc:lite` via
KCL ARC-AI (2026-12-04, the whole video — 29 s wall-clock; `arc:lite`
is an umbrella label, see the note in `eval_report.md` about model
rotation):

| level | dimension | accuracy |
|---|---|---|
| frame | decade | 2/5 (40%) |
| frame | theme | 3/5 (60%) |
| clip | decade | 3/5 (60%) — 5/5 within ±1 decade, mean error 0.4 decades |
| clip | theme | 2/5 (40%) |

Patterns from the confusion matrices: black-and-white footage is dated
correctly while colour footage is dated one to two decades *early*
(frame-level); watching the whole clip improves dating (5/5 within one
decade; the 1948 item even returns `year: 1948` and names the London
Olympics) and recovers the event-level theme the frame tier missed
(1957 gales → `Events` instead of `Leisure`) — but *worsens* theme
overall: the model answers content, while the BBC curation theme can
encode narrative (harmonicist → `People`, toy-sorting → `Childhood`,
news bulletin → `TV and Radio` all read as `Leisure`/`Events`).
That vocabulary mismatch, not model error, is the interesting output:
the two taxonomies are measuring different things.
Full report: `data/remarc/_gt/eval_report.md`; the benchmark is also
filed in the wiki as `wiki/queries/2026-12-03-vlm-vs-cv-5-item-benchmark.md`.
Treat n=5 as a smoke test — the default sample is 100 items.

**Reading the results:** the VLM has *never seen* the controlled vocabulary
as labels — it guesses decade from clothing/technology/visual style and
theme from content. The confusion matrix shows *where* the vocabulary
breaks down for the model (e.g. `Leisure` vs `Sport`, `1950s` vs `1960s`),
which is the interesting research output: controlled vocabularies are not
just for humans.

## 7. Annotation review: human vs machine, side by side

```bash
python3 scripts/05_review.py
```

A deterministic, self-contained HTML page (`eval/review.html`, no JS,
no external assets, committed to the repository): one card per item with
two columns — the **BBC catalogue** on the left (decade, theme, official
description, © BBC) and the **VLM record** on the right (per-frame
answers and shot scales, ✓ ≈ ≠ against the catalogue — match, one
decade off, mismatch — and clip answers when they exist). It is the
ad hoc side-by-side comparison from the ISSA workshops, adapted here:
the human annotation and the machine annotation read as one continuous
text, so biases (studio light → *TV and Radio*, missing storm
damage → *Leisure*) are visible at a glance.

Each clip card shows three labelled text levels, in order:

- **short summary** — the one-sentence answer inside the structured
  JSON. Often medium-meta-aware: "Archival footage of…",
  "A vintage news bulletin…", "A historical film documenting…".
- **long summary** — two sentences (a separate pipeline question),
  explicit about actions and characters, less about form.
- **synopsis** — the full paragraph.

On this small sample the forced shortness of the first level seems to
push the model to think about the *form* of the material (archive
footage, bulletin, film) rather than only its content — an
observation to test at n=100, not a claim.

The top of the page carries the **prompts sent to the model**, verbatim
from `collections.json` (frame-level and clip-level question sets), so
the benchmark is reproducible and the vocabulary-in-prompt setup is
explicit.

This is a *static* page, deliberately: the RemArc licence forbids
embedding or redistributing the media, and the page is a committed
deliverable rather than a review server (the ISSA workshop used the
interactive, server-based Paratext review tool with video tracks —
this page follows its side-by-side comparison pattern, not its
function as a media-adjacent review tool). Regenerate after every run;
it picks up clip-level answers automatically once a video-capable
engine has produced them.

## 8. Build the wiki

```bash
python3 scripts/04_export_wiki_raw.py
```

Deterministic scaffolding: for each item, `wiki/raw/sources/<id>.md`
containing the BBC official record, the VLM record (frame answers, clip
answers, shot scales) with raw-source frontmatter and a body hash
(idempotent re-runs; drift is flagged).

Then open the wiki in your agent and say:

> Read `AGENTS.md`, then ingest all of `raw/sources/`.

The agent creates the item pages (`entities/items/`), the theme and decade
aggregation pages (`concepts/`), and person/event pages as they recur —
per the operating manual in `wiki/AGENTS.md`. Open `wiki/` in **Obsidian**
to browse; run `python3 scripts/lint.py` from the wiki folder to health-check.

The wiki in this repository already contains the first ingest: the five
items of the validation run above, 17 pages in total (item, theme, decade
and event pages plus the filed benchmark), linting clean. Browse it as-is,
or delete `entities/`, `concepts/` and `queries/` and re-ingest after your
own run.

Try a query the agent must answer *from the wiki*:

> Which items show school life in the 1940s? Cite item pages.
> Curation request: ten clips for a mini essay on "growing up as a woman in the 60s".

## 9. The bigger picture: a scaffolded machine seeing (roadmap)

This example commits the *first tier* of a progression; the intended
teaching arc is to show each tier build on the previous one, with the
intermediate results visible at every step:

1. **Frames, local.** Frame-level answers on your own hardware
   (Ollama here): cheap, private, a few GPU-minutes per item. This is
   the naive blind pass — the ground truth is deliberately *withheld*
   from the model (never put in the prompt) so that this first tier
   honestly tests perception: is the machine seeing what we see, or
   hallucinating? That is exactly what §6 measures.
2. **Video, remote.** The same questions on whole clips via a
   remote video-capable VLM (ARC-AI here): better dating
   (5/5 within ±1 decade, `year: 1948` named) and event-level themes
   a single frame misses — for a fraction of a minute of compute per
   clip. The 413/proxy story in §5 is what "longer videos" costs in
   engineering: a visible, controllable transcode before upload.
3. **Audio.** The `remarc-perception` pipeline (§5): a VAD-gated
   transcription chain (Silero VAD → parakeet ASR → SRT, all
   laptop-local) plus an acoustic-scene sense from MOSS-Audio 8B
   (remote GPU). News bulletins name their own decade, weather
   reports and dialogue carry context no visual can.
4. **Human + machine fusion in the wiki.** The annotation review page
   and the wiki are the seam where the two annotations become one
   queryable text-space — the path to *parametric exploration* (filter
   clips by decade × theme × scale × colour) and, eventually, to
   generative editing of clip sets against a narrative.

A tutorial would teach that progression by hand-holding each tier and
showing the intermediate results. And the perception test is only the
**first of three passes**:

- **Pass 1 — blind perception.** This repository. Naïve checking of
  machine seeing, ground truth held out, model earning trust.
- **Pass 2 — context layer.** Once the model is trusted, feed it what
  we *already know*: archival metadata, the ground truth itself,
  existing human annotation. The model then *negotiates*: it can
  correct a decade it misread, and the human annotation enriches
  machine perception — honoured, never fetishised.
- **Pass 3 — deep contextualisation by research.** From the summaries
  and synopses, invite trusted sources to enrich interpretation: the
  Wikipedia article on the 1948 Olympics, the O'Clock News archive
  page — event-oriented, media-oriented or theme-oriented lookups,
  heritage data services. Fully manual (the researcher reads and
  links), or agent-driven as data-service interoperability improves.

The wiki sits between passes 2 and 3: it is where the fused annotation
becomes queryable, and where pass-3 sources are filed as further raw
sources. Passes 2–3 are not built yet; what is committed is pass 1
plus the clip tier and the base perception layer (all three senses —
visual, transcription and sound — verified on the ten items), so this
scaffold itself is the roadmap.

## 10. Re-running with a different dataset

The pattern generalises: anything that is (a) a folder of media files,
(b) a metadata file with a controlled vocabulary, and (c) obtainable under
a licence you can comply with, can be run through the same pipeline:

1. a `prep` script that samples and lays out the FrameSense collection
   (write it; it is ~100 lines)
2. a `collections.json` with the question set tailored to that vocabulary
3. the same `evaluate` script pointed at the new ground truth file
4. the same wiki, or a new one (the template is domain-agnostic)

That is the workshop story: *bring a dataset, a model, and a workflow —
the pipeline, the benchmark and the wiki are the same.*

## Layout

```
examples/remarc/
├── README.md                 this file
├── .env.example              inference backend tiers (ARC-AI / Ollama / MOSS-Audio)
├── .env                      your copy (gitignored; API keys)
├── collections.json          collection + pipelines + question sets
├── scripts/
│   ├── 02_prep_collection.py sample + build the collection + ground truth
│   ├── 03_evaluate_cv.py     VLM vs controlled vocabulary benchmark
│   ├── 04_export_wiki_raw.py FrameSense outputs → wiki raw sources
│   └── 05_review.py          human vs machine annotations, side by side
├── eval/                     review.html (generated, committed)
├── _runs/                    run manifests (one per pipeline run)
├── pipeline-remarc.mmd       annotated mermaid diagram of the clip-tier pipeline
├── pipeline-remarc-perception.mmd  annotated mermaid diagram of the perception layer (three prongs)
├── data/                     (gitignored)
│   ├── media/                raw download: 775 mp4 + metadata.csv
│   └── remarc/               the FrameSense collection + all outputs
└── wiki/                     the LLM wiki (text only, no media)
    ├── AGENTS.md             operating manual (ingest / query / lint)
    ├── SCHEMA.md             RemArc tag taxonomy, conventions
    ├── raw/sources/          generated per-item raw sources
    ├── entities/             items, people, places, events
    ├── concepts/             themes, decades
    ├── queries/              filed investigations, clip-curation requests
    └── index.md, log.md
```

## Provenance & credits

- Dataset: BBC Reminiscence Archive (RemArc),
  <https://archive-downloader.bbcrewind.co.uk/> — metadata © BBC,
  licensed under the Open Government Licence v3; media under the
  RemArc Licence (non-commercial use).
- Shot-scale classifier: [Shot_Type_Classification](https://github.com/sssabet/Shot_Type_Classification)
  (MovieShots-trained MobileNetV3), via FrameSense's `scale_frames_sssabet`.
- Wiki pattern: [Karpathy's LLM wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f),
  implemented via [llm-wiki-template](https://github.com/bhumikabhatia/llm-wiki-template).
