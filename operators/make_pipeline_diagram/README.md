# make_pipeline_diagram

## Input

* a pipeline defined in the collections file under meta.pipelines
* optionally, a run manifest written by run_pipeline for this pipeline

## Output

* a mermaid flowchart (a .mmd file) of the pipeline,
  with one node per step, its model and, when a run manifest is used,
  the duration the step actually took

## Method

Builds a mermaid flowchart of the pipeline P of the collections file.

Two layouts are available:

* when the pipeline has no `diagram` property, the diagram is the plain
  sequence of the operations, one node per operation, linked in order.

* when the pipeline declares a `diagram` property, the diagram is built from it:
  a set of named nodes, optionally grouped into titled branches drawn side by side,
  linked by a set of edges (e.g. a pipeline which reads top to bottom,
  with a transcription branch and a visual segmentation branch
  merging before the VQA step). The left-to-right order of the branches and
  their vertical alignment are decided by mermaid's layout engine from the
  graph structure (in particular the edges between the branches); they are not
  controlled explicitly by the diagram definition.

In both layouts, each node shows the operator name, the model of its params
when set, and, when a run manifest is available, the duration the step took
in that run (an operator which runs several times in the pipeline,
e.g. two VQA passes, shows its total duration). The duration is drawn in bold
with a clock symbol, so it stands out from the text of the node.

When a pipeline declares a `diagram` property, the diagram also has:

* a title, drawn as a caption above the first node of the diagram,
  with the version and the context of the run appended
  (the run's date, host and gpus, when a run manifest is used);
* checks on the nodes (short verifications of the step), drawn as diamonds
  in the node itself: green for the auto checks, amber for the manual ones,
  grey for anything else;
* a key drawn at the bottom of the diagram, below the flow: it lists the
  symbols of the checks used, and, when a run manifest is used, the total
  elapsed duration of the run and, when the diagram declares its
  `watch_time_hours`, the real-time ratio (the watch time of the content
  over the elapsed time of the run).

The header of the diagram records the pipeline name,
an optional version (e.g. `v5`) and, when a run manifest is used,
the run status, its date, the host and the gpus.

When rendered with mermaid.js, the nodes link to the card of their operator
and the models link to their model card on hugging face. The generated
diagram carries a `securityLevel: loose` init directive so that the check
symbols keep their colors and the links work. Renderers that force a strict
security level (e.g. GitHub) drop the links and the colors, but keep the
plain text of the diagram.

This makes the diagram a living document:
after each run, re-run this operator and the diagram
updates itself with the measured data of the latest run,
instead of being maintained by hand.

The diagram can be committed to a repository and rendered
by GitHub, or embedded in html pages with mermaid.js
or exported to images for slides.

## The diagram property

```json
{
    "meta": {
        "pipelines": {
            "default": {
                "operations": [
                    {"operator": "extract_sound_ffmpeg", "params": {}},
                    {"operator": "detect_speech_vad", "params": {}},
                    {"operator": "answer_separators_vlm", "params": {"model": "some-model"}}
                ],
                "diagram": {
                    "title": "ISSA pipeline",
                    "watch_time_hours": 144,
                    "nodes": [
                        {"id": "input", "label": "Input video collection(s)",
                         "link": "data_audit.html", "link_label": "data audit"},
                        {"id": "compress", "label": "Compress videos", "operator": "transcode_clips_ffmpeg"},
                        {"id": "arrange", "label": "Re-arrange into folders", "operator": "clip_full_video"},
                        {"id": "extract", "label": "Extract audio channel", "operator": "extract_sound_ffmpeg", "branch": "Transcription"},
                        {"id": "vad", "label": "Active Voice Detection", "operator": "detect_speech_vad",
                         "branch": "Transcription"},
                        {"id": "boundaries", "label": "Detect programme boundaries", "operator": "answer_separators_vlm",
                         "branch": "Visual segmentation", "checks": ["Auto check", "Manual check"]},
                        {"id": "split", "label": "Split video into programmes", "operator": "separate_clips_ffmpeg",
                         "branch": "Visual segmentation"},
                        {"id": "vqa", "label": "VQA for content description", "operator": "answer_clips_vlm"}
                    ],
                    "edges": [
                        ["input", "compress"],
                        ["compress", "arrange"],
                        ["arrange", "extract"],
                        ["arrange", "boundaries"],
                        ["extract", "vad"],
                        ["boundaries", "split"],
                        ["vad", "split"],
                        ["split", "vqa"]
                    ]
                }
            }
        }
    }
}
```

* `title`: the name of the pipeline, drawn as a caption at the top of the
  diagram; the version and the context of the run are appended automatically.
* `watch_time_hours`: an optional number of hours of content processed by
  the pipeline (e.g. 144 for 400 videos of ~20 minutes); when set,
  the key shows the real-time ratio of the run (the watch time
  over the elapsed time).
* `nodes`: the steps of the diagram, each with:
    * `id`: a unique name (a letter, then letters, digits, `_` or `-`),
      used by the edges,
    * `label`: the text of the node,
    * `operator`: the operator of the pipeline this node depicts;
      the node then links to the card of the operator, shows the model of
      its params (linked to the model card when the model is a hugging face
      identifier) and the measured duration of that operator in the run.
      A node without an `operator` (e.g. the input of the pipeline) is a plain
      step, with no model and no duration,
    * `link`: an optional url; the node then shows a line below its label,
      linked to that url,
    * `link_label`: the text of that line (defaults to `link`); e.g. the input
      node of a pipeline, with a line `data audit` linking to the data audit page,
    * `branch`: the title of the branch the node belongs to;
      the nodes of a branch are drawn together in a titled group,
    * `checks`: optional verifications of the step, drawn as diamonds
      in the node (green for the auto checks, amber for the manual ones,
      grey for the others) and listed in the key.
* `edges`: pairs of node ids, in the reading order of the diagram.

## Parameters

* pipeline: name of the pipeline to diagram, as defined under meta.pipelines in the collections file. Default: default
* version: pipeline version to record in the header and the file name (e.g. `v5`). Default: empty (no version)
* manifest: path of the run manifest to use. Default: empty (uses the latest run manifest of this pipeline under `_runs/` next to the collections file, when one exists)
* output: where the .mmd file is written. Default: empty (writes `pipeline-<pipeline>[-<version>].mmd` next to the collections file)

## Run if

Always runs.
