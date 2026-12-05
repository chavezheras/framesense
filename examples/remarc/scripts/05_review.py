#!/usr/bin/env python3
"""
Annotation review: the human (BBC) and machine (VLM) annotations, side by side.

For every item in the FrameSense collection, writes a card with two columns:

  * the BBC RemArc catalogue (decade, theme, official description) -
    the human, professional, ground-truth annotation; and
  * the VLM record - frame-level answers (describe, colour, decade, theme)
    and shot scales, with a check or cross against the catalogue for
    decade and theme; plus clip-level answers when they exist.

This is the ad hoc side-by-side comparison from the ISSA workshops,
adapted to RemArc: no media, pure HTML (no JS, no external assets),
generated deterministically from the FrameSense outputs, so the page
is committed to the repository and re-generated on every run.

Top of the page: the prompts sent to the model, verbatim from
collections.json, so the benchmark is reproducible and the
vocabulary-in-prompt setup is explicit.

The match marks use the ISSA review vocabulary: \u2713 (match),
\u2248 (close - one decade off), \u2260 (mismatch); free-text rows carry
no mark.

Usage:
    python3 scripts/05_review.py [--out data/remarc] [--dest eval/review.html]
"""

import argparse
import csv
import html
import json
import sys
from collections import Counter
from pathlib import Path

EXAMPLE_ROOT = Path(__file__).resolve().parent.parent

DECADES = ['1930s', '1940s', '1950s', '1960s', '1970s', '1980s', '1990s', '2000s']
THEMES = ['Animals', 'Childhood', 'Events', 'Leisure', 'Music', 'People', 'Sport', 'TV and Radio']

# canonical display order of the sampled frames of a shot
FRAME_ORDER = {'first.jpg': 0, 'middle.jpg': 1, 'last.jpg': 2}

CSS = """
:root { --ok: #1b7a3d; --close: #9a6b00; --bad: #b3401e; --muted: #6b7280;
        --line: #d7dbe0; --bg: #f8f9fb; }
* { box-sizing: border-box; }
body { font: 15px/1.5 system-ui, -apple-system, sans-serif; margin: 2rem auto;
       max-width: 1040px; padding: 0 1rem; color: #1f2430; }
h1 { font-size: 1.5rem; margin-bottom: .25rem; }
h2 { font-size: 1.1rem; margin: 0; }
h3 { font-size: .8rem; text-transform: uppercase; letter-spacing: .06em;
     color: var(--muted); margin: 0 0 .6rem; }
.meta { color: var(--muted); font-size: .9rem; }
table.scores { border-collapse: collapse; margin: 1rem 0 2rem; font-size: .9rem; }
table.scores th, table.scores td { border: 1px solid var(--line); padding: .3rem .7rem;
                                   text-align: left; }
table.scores td.ok { color: var(--ok); font-weight: 600; }
table.scores td.close { color: var(--close); font-weight: 600; }
table.scores td.bad { color: var(--bad); font-weight: 600; }
.topblock { border: 1px solid var(--line); border-radius: 8px; background: var(--bg);
            padding: 1rem 1.2rem; margin-bottom: 1.5rem; }
.topblock h3 { margin-top: 0; }
.prompt { margin: 0 0 .8rem; }
.prompt .key { font-size: .8rem; text-transform: uppercase; letter-spacing: .05em;
               color: var(--muted); font-weight: 600; }
.prompt .body { background: #fff; border: 1px solid var(--line); border-radius: 6px;
                padding: .5rem .8rem; font-size: .9rem; white-space: pre-wrap; }
details { margin-bottom: .5rem; }
details summary { cursor: pointer; font-weight: 600; font-size: .95rem; }

.item { border: 1px solid var(--line); border-radius: 8px; padding: 1rem 1.2rem;
        margin-bottom: 1.5rem; }
.item > header { display: flex; flex-wrap: wrap; align-items: baseline; gap: .5rem;
                 margin-bottom: .8rem; }
.item a { color: #2451a3; text-decoration: none; }
.item a:hover { text-decoration: underline; }
.badges { font-size: .8rem; }
.badge { display: inline-block; border: 1px solid var(--line); border-radius: 999px;
         padding: .05rem .55rem; margin-right: .3rem; color: var(--muted); }
.badge.ok { color: var(--ok); border-color: var(--ok); }
.badge.close { color: var(--close); border-color: var(--close); }
.badge.bad { color: var(--bad); border-color: var(--bad); }
.cols { display: grid; grid-template-columns: 1fr 1.6fr; gap: 1.2rem; }
@media (max-width: 760px) { .cols { grid-template-columns: 1fr; } }
.col { border-left: 2px solid var(--line); padding-left: 1rem; }
.col.machine { border-left-color: #2451a3; }
.col .desc { font-style: italic; }
.col dl { display: grid; grid-template-columns: max-content 1fr; gap: .15rem .8rem;
          margin: .6rem 0 0; font-size: .95rem; }
.col dt { color: var(--muted); }
table.frames { border-collapse: collapse; width: 100%; font-size: .85rem; }
table.frames th, table.frames td { border: 1px solid var(--line); padding: .3rem .5rem;
                                   text-align: left; vertical-align: top; }
table.frames th { background: #f3f5f8; }
.check { font-weight: 700; }
.check.ok { color: var(--ok); }
.check.bad { color: var(--bad); }
.check.na { color: var(--muted); font-weight: 400; }
.clip { margin-top: .8rem; font-size: .9rem; }
footer { margin-top: 3rem; color: var(--muted); font-size: .8rem; }
"""


def normalize(value, vocab):
    '''Coerce a raw answer onto the controlled vocabulary, case-insensitively (as in 03).'''
    if value is None:
        return None
    s = json.dumps(value) if not isinstance(value, str) else value
    s = s.strip().strip('"\'').lower()
    for term in vocab:
        if term.lower() == s:
            return term
    for term in vocab:
        if term.lower() in s:
            return term
    return None


def parse_json_answer(value):
    '''VLM JSON answers typically arrive as strings (sometimes fenced with
    ```json ... ```); parse them into a dict, or return None. (as in 03)'''
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    s = value.strip()
    if s.startswith('```'):
        s = s[3:]
        if s.lower().startswith('json'):
            s = s[4:]
        if s.rstrip().endswith('```'):
            s = s.rstrip()[:-3]
    try:
        parsed = json.loads(s.strip())
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def decade_index(term):
    '''Ordinal position of a decade term, or None.'''
    try:
        return DECADES.index(term)
    except (ValueError, TypeError):
        return None


def decade_distance(gt, pred):
    '''How many decades apart two decade terms are (decade is an ordered scale).'''
    g, p = decade_index(gt), decade_index(pred)
    if g is None or p is None:
        return None
    return abs(g - p)


def load_item(item_path: Path):
    '''Returns (frames, clips, sound, models): the frame-level record per shot,
    the clip-level record, the sound-level record (MOSS-Audio), and the set
    of model names used.'''
    frames, models = [], set()
    for shot_folder in sorted(item_path.glob('*/shots/*/')):
        frames_json = shot_folder / 'frames.json'
        if not frames_json.is_file():
            continue
        try:
            content = json.loads(frames_json.read_text())
        except json.JSONDecodeError:
            continue
        data = content.get('data', {})
        for frame_name in sorted(data, key=lambda n: (FRAME_ORDER.get(n, 3), n)):
            frame_data = data[frame_name]
            row = {'frame': frame_name}
            for q in ['describe', 'colour', 'decade', 'theme']:
                entry = frame_data.get(q, {})
                if entry:
                    row[q] = entry.get('value')
                    if entry.get('model'):
                        models.add(entry['model'])
            scale = frame_data.get('shot_scale', {}).get('value')
            if scale:
                row['scale'] = scale
            if len(row) > 1:
                frames.append({'shot': shot_folder.name, **row})
    clips = {}
    for answers_json in sorted(item_path.glob('*-full/clip_answers.json')):
        try:
            content = json.loads(answers_json.read_text())
        except json.JSONDecodeError:
            continue
        for q, entry in content.get('data', {}).items():  # questions under "data"
            if isinstance(entry, dict) and entry.get('answer') is not None:
                answer = entry['answer']
                if q == 'remarc':  # VLM usually returns the JSON as a string
                    answer = parse_json_answer(answer)
                if answer is not None:
                    clips[q] = answer
                if entry.get('model'):
                    models.add(entry['model'])
    sound = {}
    for answers_json in sorted(item_path.glob('*-full/sound_answers.json')):
        try:
            content = json.loads(answers_json.read_text())
        except json.JSONDecodeError:
            continue
        for q, entry in content.get('data', {}).items():
            if isinstance(entry, dict) and entry.get('answer') is not None:
                sound[q] = entry['answer']
                if entry.get('model'):
                    models.add(entry['model'])
    return frames, clips, sound, models


def wiki_slug(item_id: str) -> str:
    '''The wiki page name of an item: lowercase, underscores -> hyphens (SCHEMA.md).'''
    return item_id.lower().replace('_', '-')


def load_catalog(metadata_csv: Path):
    '''The BBC catalogue rows (id, type, decade, theme, description) for every
    RemArc item, from data/media/metadata.csv. Returns {item_id: row}; {} when
    the file is unavailable. Used for the items that carry machine output but
    are not part of the validation set in _gt/groundtruth.json.'''
    if not metadata_csv.is_file():
        return {}
    try:
        with open(metadata_csv) as f:
            return {row['id']: row for row in csv.DictReader(f)}
    except (OSError, csv.Error):
        return {}


def load_prompts(collections_path: Path):
    '''The verbatim question sets sent to the model, from collections.json
    (meta.params.answer_frames_vlm / answer_clips_moss_audio / answer_clips_vlm).
    Returns {operator: {question_name: text}}; {} when the file is unavailable.'''
    try:
        content = json.loads(collections_path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    params = content.get('meta', {}).get('params', {})
    out = {}
    for op in ('answer_frames_vlm', 'answer_clips_moss_audio', 'answer_clips_vlm'):
        questions = {}
        for name, spec in params.get(op, {}).get('questions', {}).items():
            if not isinstance(spec, dict):
                continue
            if 'question' in spec:
                questions[name] = spec['question']
            elif 'question_MULTILINES' in spec:
                questions[name] = '\n'.join(spec['question_MULTILINES'])
        if questions:
            out[op] = questions
    return out


def match_badge(dim, gt, pred):
    '''A badge for the header: ok / close (one decade off) / bad / n/a.'''
    key = 'decade' if 'decade' in dim else 'theme'
    vocab = DECADES if key == 'decade' else THEMES
    g, p = normalize(gt, vocab), normalize(pred, vocab)
    if p is None:
        return f'<span class="badge na">{dim}: n/a</span>'
    if g == p:
        return f'<span class="badge ok">{dim} \u2713</span>'
    if key == 'decade' and decade_distance(g, p) == 1:
        return f'<span class="badge close">{dim} \u2248</span>'
    return f'<span class="badge bad">{dim} \u2260</span>'


def check_span(gt, pred, dim='theme'):
    '''An inline \u2713 / \u2248 (one decade off) / \u2260 / n-a for a table cell
    (the ISSA review vocabulary; free-text rows carry no mark).'''
    key = 'decade' if dim == 'decade' else 'theme'
    vocab = DECADES if key == 'decade' else THEMES
    g, p = normalize(gt, vocab), normalize(pred, vocab)
    if p is None:
        return '<span class="check na">n/a</span>'
    if g == p:
        return '<span class="check ok">\u2713</span>'
    if key == 'decade' and decade_distance(g, p) == 1:
        return '<span class="check close">\u2248</span>'
    return '<span class="check bad">\u2260</span>'


def render(groundtruth, items, prompts=None, catalog=None):
    '''Builds the full HTML page. items: {item_id: (frames, clips, sound, models)};
    prompts: the verbatim question sets from collections.json (see load_prompts);
    catalog: the BBC catalogue rows from metadata.csv (see load_catalog), used
    for the items that carry machine output but are not in the validation set.'''
    prompts = prompts or {}
    catalog = catalog or {}
    models = set(m for _, _, _, ms in items.values() for m in ms)
    model_text = ', '.join(sorted(models)) if models else 'n/a'
    all_ids = sorted(set(groundtruth) | set(items))
    n = len(all_ids)

    # scores for the header table (same matching rules as 03_evaluate_cv.py)
    def extract_pairs(dim, level='frame'):
        '''(ground truth, prediction) per item; prediction is None when the
        item carries no {level}-level answer for {dim}.'''
        vocab = DECADES if dim == 'decade' else THEMES
        pairs = []
        for item_id, gt in groundtruth.items():
            frames, clips, _, _ = items.get(item_id, ([], {}, {}, set()))
            pred = None
            if level == 'frame':
                values = [f.get(dim) for f in frames if f.get(dim) is not None]
                if values:  # majority vote across the sampled frames of the item
                    pred = normalize(Counter(values).most_common(1)[0][0], vocab)
            elif level == 'clip' and clips:
                remarc = clips.get('remarc')
                if isinstance(remarc, dict):
                    pred = normalize(remarc.get(dim), vocab)
            pairs.append((gt[dim], pred))
        return pairs

    def score(dim, level='frame'):
        '''(accuracy, correct, scored, total) over the items with a prediction.'''
        pairs = extract_pairs(dim, level)
        scored = [(g, p) for g, p in pairs if p is not None]
        if not scored:
            return None, 0, 0, len(pairs)
        correct = sum(1 for g, p in scored if g == p)
        return correct / len(scored), correct, len(scored), len(pairs)

    def decade_stats(level='frame'):
        '''Tolerance accuracy and mean absolute error in decades (decade is
        an ordered scale, so "how far off" matters more than "right or not").'''
        distances = [decade_distance(g, p) for g, p in extract_pairs('decade', level)]
        distances = [d for d in distances if d is not None]
        if not distances:
            return None, 0, 0.0, len(distances)
        within1 = sum(1 for d in distances if d <= 1)
        mae = sum(distances) / len(distances)
        return within1 / len(distances), within1, mae, len(distances)

    def score_row(name, dim, level):
        acc, correct, scored, total = score(dim, level)
        if acc is None:
            return (f'<tr><td>{name}</td><td colspan="3">n/a '
                    f'({total} missing - no {level}-level answers yet)</td></tr>')
        cls = 'ok' if acc >= 0.75 else 'bad'
        return f'<tr><td>{name}</td><td class="{cls}">{acc:.0%}</td><td>{correct}/{scored}</td><td>{total - scored}</td></tr>'

    def tolerance_row(name, level='frame'):
        acc, within1, mae, scored = decade_stats(level)
        if acc is None:
            return f'<tr><td>{name}</td><td colspan="3">n/a</td></tr>'
        cls = 'ok' if acc >= 0.75 else 'bad'
        return (f'<tr><td>{name}</td><td class="{cls}">{acc:.0%}</td>'
                f'<td>{within1}/{scored}</td><td>MAE {mae:.1f} decade(s)</td></tr>')

    out = []
    out.append('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    out.append(f'<title>RemArc annotation review - human vs machine</title>')
    out.append(f'<style>{CSS}</style></head><body>')

    out.append('<h1>RemArc annotation review</h1>')
    n_gt = len(groundtruth)
    gt_note = f' ({n_gt} in the validation set)' if n_gt < n else ''
    out.append(f'<p class="meta">Human (BBC) vs machine annotations, side by side. '
               f'{n} items{gt_note} &middot; models: {html.escape(model_text)} '
               f'(frame-level: one middle frame per shot; clip-level: whole video; sound-level: audio only) &middot; '
               f'ground truth: BBC RemArc catalogue &middot; generated by <code>scripts/05_review.py</code></p>')

    # --- top block 1: the prompts actually sent to the model ---------------
    if prompts:
        out.append('<div class="topblock"><h3>Prompts sent to the model '
                   '<span class="meta">(verbatim, from <code>collections.json</code>)</span></h3>')
        out.append('<p class="meta" style="margin-top:0">The model is shown one image, '
                   'the whole clip, or the clip\'s sound channel, and asked each '
                   'question below. It has not seen the BBC catalogue or the '
                   'ground-truth decade/theme for its own item &mdash; the controlled '
                   'vocabulary is only the set of allowed answers.</p>')
        for op, questions in prompts.items():
            label = {'answer_frames_vlm': 'Frame-level',
                     'answer_clips_vlm': 'Clip-level',
                     'answer_clips_moss_audio': 'Audio-level (sound)'}[op]
            out.append(f'<details open><summary>{label} &mdash; {op}</summary>')
            for qname, text in questions.items():
                out.append(f'<div class="prompt"><span class="key">{qname}</span>'
                           f'<div class="body">{html.escape(text)}</div></div>')
            out.append('</details>')
        out.append('</div>')

    out.append('<table class="scores"><tr><th>dimension</th><th>accuracy</th>'
               '<th>correct</th><th>missing</th></tr>')
    out.append(score_row('frame.decade', 'decade', 'frame'))
    out.append(tolerance_row('frame.decade &plusmn;1', 'frame'))
    out.append(score_row('frame.theme', 'theme', 'frame'))
    out.append(score_row('clip.decade', 'decade', 'clip'))
    out.append(tolerance_row('clip.decade &plusmn;1', 'clip'))
    out.append(score_row('clip.theme', 'theme', 'clip'))
    out.append('</table>')

    for item_id in all_ids:
        gt = groundtruth.get(item_id)
        if gt is None:  # outside the validation set: the BBC row comes from metadata.csv
            row = catalog.get(item_id, {})
            gt = {'id': item_id, 'type': row.get('type') or 'n/a',
                  'decade': row.get('decade') or 'n/a',
                  'theme': row.get('theme') or 'n/a',
                  'description': row.get('description') or ''}
        frames, clips, sound, _ = items.get(item_id, ([], {}, {}, set()))
        frame_decade = None
        frame_theme = None
        if frames:
            for dim, key in [('decade', 'decade'), ('theme', 'theme')]:
                values = [f[key] for f in frames if f.get(key) is not None]
                if values:
                    term = Counter(values).most_common(1)[0][0]
                    norm = normalize(term, DECADES if dim == 'decade' else THEMES)
                    if dim == 'decade':
                        frame_decade = norm
                    else:
                        frame_theme = norm

        out.append('<section class="item"><header>')
        out.append(f'<h2><a href="https://archive-downloader.bbcrewind.co.uk/remarc/{item_id}">{html.escape(item_id)}</a></h2>')
        out.append(f'<span class="badges">{match_badge("frame.decade", gt["decade"], frame_decade)}'
                   f'{match_badge("frame.theme", gt["theme"], frame_theme)}</span>')
        wiki_page = EXAMPLE_ROOT / 'wiki' / 'entities' / 'items' / f'{wiki_slug(item_id)}.md'
        if wiki_page.is_file():  # only the validation-set items have wiki pages so far
            out.append(f'<a class="meta" href="../wiki/entities/items/{wiki_slug(item_id)}.md">'
                       f'wiki page &rarr;</a>')
        out.append('</header><div class="cols">')

        # left: the human annotation
        out.append('<div class="col human"><h3>BBC catalogue (ground truth)</h3>')
        out.append(f'<p class="desc">&ldquo;{html.escape(gt["description"])}&rdquo;<br>'
                   f'<span class="meta">bbc.co.uk, Reminiscence Archive, &copy; BBC</span></p>')
        out.append('<dl><dt>decade</dt><dd>%s</dd>'
                   '<dt>theme</dt><dd>%s</dd>'
                   '<dt>media</dt><dd>%s</dd></dl>'
                   % (html.escape(gt['decade']), html.escape(gt['theme']), html.escape(gt['type'])))
        if item_id not in groundtruth:
            out.append('<p class="meta">not part of the 5-item validation set</p>')
        out.append('</div>')

        # right: the machine annotation
        out.append(f'<div class="col machine"><h3>VLM &mdash; {html.escape(model_text or "n/a")}</h3>')
        if frames:
            out.append('<table class="frames"><tr><th>shot / frame</th><th>describe</th>'
                       '<th>colour</th><th>decade</th><th>theme</th><th>scale</th></tr>')
            for f in frames:
                out.append('<tr>')
                out.append(f'<td>{html.escape(f["shot"])}<br>{html.escape(f["frame"])}</td>')
                out.append(f'<td>{html.escape(f.get("describe") or "\u2014")}</td>')
                out.append(f'<td>{html.escape(f.get("colour") or "\u2014")}</td>')
                out.append(f'<td>{html.escape(f.get("decade") or "\u2014")} {check_span(gt["decade"], f.get("decade"), "decade")}</td>')
                out.append(f'<td>{html.escape(f.get("theme") or "\u2014")} {check_span(gt["theme"], f.get("theme"), "theme")}</td>')
                out.append(f'<td>{html.escape(f.get("scale") or "\u2014")}</td>')
                out.append('</tr>')
            out.append('</table>')
        else:
            out.append('<p class="meta">(no frame answers yet - run the <code>remarc-frames</code> pipeline)</p>')
        if clips:
            out.append('<div class="clip"><b>Clip-level</b>')
            remarc = clips.get('remarc')
            if isinstance(remarc, dict):
                for k in ['year', 'decade', 'theme', 'colour', 'setting', 'people']:
                    if remarc.get(k) is not None:
                        v = str(remarc[k])
                        check = check_span(gt[k], v, k) if k in ('decade', 'theme') else ''
                        out.append(f'<br><span class="meta">{k}:</span> {html.escape(v)}{check}')
                # three text levels: the one-sentence short summary (structured
                # answer) tends to be medium-meta-aware ("Archival footage of..."),
                # the two-sentence long summary is more explicit about actions and
                # characters, the synopsis is the full paragraph
                if remarc.get('summary') is not None:
                    out.append(f'<br><span class="meta">short summary:</span> {html.escape(str(remarc["summary"]))}')
                if clips.get('summary') is not None and not isinstance(clips.get('summary'), dict):
                    out.append(f'<br><span class="meta">long summary:</span> {html.escape(clips["summary"])}')
                if remarc.get('synopsis') is not None:
                    out.append(f'<br><span class="meta">synopsis:</span> {html.escape(str(remarc["synopsis"]))}')
                if remarc.get('keywords') is not None:
                    out.append(f'<br><span class="meta">keywords:</span> {html.escape(json.dumps(remarc["keywords"]))}')
            out.append('</div>')
        else:
            out.append('<p class="meta clip">(no clip answers yet - needs a video-capable engine: ARC-AI or vLLM/sglang)</p>')
        if sound:
            out.append('<div class="clip"><b>Sound &mdash; audio only '
                       '(MOSS-Audio 8B-Instruct, the clip\'s sound channel)</b>')
            scene = sound.get('sound_scene')
            if scene is not None:
                scene_text = scene if isinstance(scene, str) else json.dumps(scene, ensure_ascii=False)
                out.append(f'<br><span class="meta">sound scene:</span> {html.escape(scene_text)}')
            structured = sound.get('remarc_sound')
            if isinstance(structured, dict):
                for k in ['environment', 'setting', 'sounds', 'speech', 'music', 'summary']:
                    if structured.get(k) is not None:
                        out.append(f'<br><span class="meta">{k}:</span> {html.escape(str(structured[k]))}')
            elif structured is not None:
                out.append(f'<br>{html.escape(str(structured))}')
            out.append('</div>')
        out.append('</div></div></section>')

    out.append('<footer>Linked item pages on the BBC archive downloader hold all media; '
               'no video is reproduced, served, or distributed from this page. All rights '
               'over the video material remain with the BBC, and are used here under the '
               '<a href="https://sound-effects.bbcrewind.co.uk/licensing">RemArc licence</a>. '
               'This page holds text only (metadata under the Open Government Licence v3 + '
               'VLM answers generated for this research). Confusion matrices and per-item '
               'detail: <code>data/remarc/_gt/eval_report.md</code>.</footer>')
    out.append('</body></html>')
    return '\n'.join(out) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, default=EXAMPLE_ROOT / 'data' / 'remarc',
                        help='folder of the FrameSense collection')
    parser.add_argument('--dest', type=Path, default=EXAMPLE_ROOT / 'eval' / 'review.html',
                        help='where the HTML page is written')
    args = parser.parse_args()

    gt_path = args.out / '_gt' / 'groundtruth.json'
    if not gt_path.is_file():
        print(f'ERROR: {gt_path} not found; run 02_prep_collection.py first', file=sys.stderr)
        sys.exit(1)
    groundtruth = {i['id']: i for i in json.loads(gt_path.read_text())['items']}

    items = {}
    for item_id in sorted(groundtruth):
        item_path = args.out / item_id
        if item_path.is_dir():
            items[item_id] = load_item(item_path)
        else:
            items[item_id] = ([], {}, {}, set())
    # items with machine output that are not part of the validation set
    # (the sound sense ran on ten clips; the validation set is five)
    for item_path in sorted(args.out.iterdir()):
        if not item_path.is_dir() or item_path.name.startswith('_'):
            continue
        if item_path.name in items:
            continue
        if any(item_path.glob('*-full/sound_answers.json')):
            items[item_path.name] = load_item(item_path)

    prompts = load_prompts(EXAMPLE_ROOT / 'collections.json')
    catalog = load_catalog(args.out.parent / 'media' / 'metadata.csv')
    args.dest.parent.mkdir(parents=True, exist_ok=True)
    args.dest.write_text(render(groundtruth, items, prompts, catalog))
    print(f'Wrote {args.dest} ({len(groundtruth)} validation + '
          f'{len(items) - len(groundtruth)} extra items)')


if __name__ == '__main__':
    main()
