# answer_clips_moss_audio

## Input

* clip sound files (e.g. `gotdfather/00.00.03-62/00.00.03-62.wav`,
output of [extract_sound_ffmpeg](../extract_sound_ffmpeg/))
* a set of questions

## Output

* answers in a json file `sound_answers.json` placed alongside each clip

## Method

Uses MOSS-Audio, an audio understanding LLM, behind an
OpenAI-compatible inference engine. The reference engine is the
[OpenMOSS SGLang fork](https://github.com/OpenMOSS/sglang/tree/moss-audio)
(branch `moss-audio`), which serves `/v1/chat/completions` with
`audio_url` content parts:

```bash
git clone -b moss-audio https://github.com/OpenMOSS/sglang.git
cd sglang
pip install -e "python[all]"
pip install nvidia-cudnn-cu12==9.16.0.29
sglang serve \
    --model-path OpenMOSS-Team/MOSS-Audio-8B-Instruct \
    --trust-remote-code
```

If the CUDA toolkit is assembled from component packages (as in a
minimal container) rather than the full toolkit deb, the `curand.h`
headers may be absent. The engine then boots and serves fine, but the
first real inference triggers a flashinfer JIT compile of the sampling
kernel that fails with `fatal error: curand.h: No such file or
directory` and crashes the server. Fix: symlink the headers shipped in
the `nvidia-curand` PyPI package into the CUDA include dir, e.g.
`ln -sf /usr/local/lib/python3.10/site-packages/nvidia/curand/include/*
/usr/local/cuda-12.8/targets/x86_64-linux/include/`, clear the
`~/.cache/flashinfer` and `~/.cache/tvm-ffi` caches, and relaunch.

Weights: `OpenMOSS-Team/MOSS-Audio-{4B,8B}-{Instruct,Thinking}` on
Hugging Face. The 8B-Instruct is 18.1 GB of bf16 weights (~18–20 GB
working VRAM: a 24 GB card fits tightly, 40 GB comfortably), so it
runs on a workstation or an HPC node; the 4B fits a smaller GPU.

The sound file is attached as an `audio_url` content part. Engines that
read files from this machine (collocated `sglang`/`vllm`/`llama-server`)
get a `file://` URL; any other engine (a remote gateway, the HPC reached
from a laptop, ...) receives the audio as a base64 data URI. A 16 kHz
mono wav of a short clip is small enough to upload per request.
Override with `audio_transport` (`auto` | `file_url` | `base64`).

**Gotcha — the fork's chat path drops the audio.** When served from
the `moss-audio` fork, `/v1/chat/completions` detects the model's
chat template as "string" content and silently ignores `audio_url`
parts: the request is processed as text-only, and the model
confidently answers about audio that was never ingested. The tell is
`usage.prompt_tokens` — it equals the text-prompt length (e.g. 50)
and does not grow with the clip. For audio-grounded answers, use the
fork's native `/generate` endpoint with `audio_data` set to the
local wav file, and verify that `prompt_tokens` scales with clip
length before trusting the output. (This operator still sends the
chat-path request; it needs to be switched to the `/generate` path.)

Applies to all clips in the collections that have a sound file.

## Run if

The answer to that same question by the same model over the same clip
sound is not found in the output file.

## Redo (-r)

Supported.

## Filtering (-f)

Supported.

## Parameters

* `model` - the model name as served by the engine
  (must match the served model; the OpenMOSS examples use `default`).
* `api_base` - base URL of the OpenAI-compatible API
  (default `http://localhost:30000/v1`, the SGLang default port).
* `api_key` - bearer token, if the endpoint requires one.
* `inference_engine` - `sglang` for the OpenMOSS fork.
* `audio_transport` - `auto` (default), `file_url` or `base64`.
* `seed`, `temperature`, `top_p`, `top_k`, `reasoning_effort`, `max_tokens`
  - sampling parameters. Defaults follow the MOSS-Audio examples
  (temperature 1.0, top_p 1.0, top_k 50). Note: the default
  `reasoning_effort: "none"` is rejected by the OpenMOSS SGLang
  MOSS-Audio endpoint with `HTTP 400` (it only accepts `low`, `medium`
  or `high`). Set it to `"low"`, or omit the field from the request —
  MOSS-Audio does not reason, so omission is the cleanest.
* `questions` - question set, keyed.
* `prompt_template` - template with a `{question}` placeholder.
