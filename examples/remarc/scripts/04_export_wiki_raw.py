#!/usr/bin/env python3
"""
Export FrameSense outputs + BBC ground truth into LLM-wiki raw sources.

For every item in the FrameSense collection, writes
    wiki/raw/sources/<item_id>.md
with the wiki's raw-source frontmatter (source_url, ingested, sha256 of body)
and three sections: the BBC official record, the VLM record
(frame-level answers per shot + clip-level answers), and the shot scales.

Idempotent: an item whose content hasn't changed is left untouched;
a changed item is rewritten (sha256 drift is flagged on stdout).

This is the deterministic 'scaffolding' layer: it produces exactly the
data the wiki agent needs to ingest. The agent (per wiki/AGENTS.md)
does the synthesis — item pages, people, events, themes, decades.

No media is written anywhere: BBC licence forbids redistribution.
"""

import argparse
import datetime
import hashlib
import json
import sys
from pathlib import Path

EXAMPLE_ROOT = Path(__file__).resolve().parent.parent


def load_gt(out: Path):
    gt_path = out / '_gt' / 'groundtruth.json'
    if not gt_path.is_file():
        print(f'ERROR: {gt_path} not found; run 02_prep_collection.py first', file=sys.stderr)
        sys.exit(1)
    return {i['id']: i for i in json.loads(gt_path.read_text())['items']}


def shot_scales(frames_content):
    '''Return [(shot, frame, scale_value)] from a frames.json content'''
    ret = []
    for frame_name, frame_data in frames_content.get('data', {}).items():
        scale = frame_data.get('shot_scale', {}).get('value', None)
        if scale:
            ret.append((frame_name, scale))
    return ret


def frame_answers(frames_content):
    '''Return {frame_name: {question: (value, model)}}'''
    ret = {}
    for frame_name, frame_data in frames_content.get('data', {}).items():
        for q in ['describe', 'colour', 'decade', 'theme']:
            entry = frame_data.get(q, None)
            if entry:
                ret.setdefault(frame_name, {})[q] = (entry.get('value'), entry.get('model'))
    return ret


def clip_answers(item_path: Path):
    '''Return {question: (value, model)} from the full-clip answers file'''
    ret = {}
    for answers_json in sorted(item_path.glob('*-full/clip_answers.json')):
        try:
            content = json.loads(answers_json.read_text())
        except json.JSONDecodeError:
            continue
        for q, entry in content.get('data', {}).items():  # questions under "data"
            if isinstance(entry, dict) and entry.get('answer') is not None:
                ret[q] = (entry.get('answer'), entry.get('model'))
    return ret


def render_body(item_id, gt, shots, clips):
    lines = [f'# {item_id}', '']

    lines += ['## BBC official record', '']
    lines += [f'- item type: {gt["type"]}',
              f'- decade (ground truth): {gt["decade"]}',
              f'- theme (ground truth): {gt["theme"]}',
              '',
              f'> {gt["description"]}',
              '> — bbc.co.uk, Reminiscence Archive, © BBC',
              '']

    lines += ['## VLM frame-level answers', '']
    if shots:
        models = {m for s in shots for answers in s['answers'].values()
                  for _, m in answers.values() if m}
        if models:
            lines.append(f'Model(s): {", ".join(sorted(models))}')
            lines.append('')
        for s in shots:
            lines.append(f'### Shot {s["num"]}')
            lines.append('')
            for frame_name, answers in s['answers'].items():
                for q in ['describe', 'colour', 'decade', 'theme']:
                    if q in answers:
                        value, _ = answers[q]
                        lines.append(f'- **{frame_name}** {q}: {value}')
            lines.append('')
    else:
        lines += ['(no frame answers yet — run the `remarc-frames` pipeline)']
        lines.append('')

    lines += ['## VLM clip-level answers', '']
    if clips:
        models = {m for v in clips.values() for m in [v[1]] if m}
        if models:
            lines.append(f'Model(s): {", ".join(sorted(models))}')
            lines.append('')
        remarc = clips['remarc'][0] if 'remarc' in clips and isinstance(clips['remarc'][0], dict) else {}
        if isinstance(remarc, dict):
            lines.append('### Structured fields')
            lines.append('')
            for k, v in remarc.items():
                if k not in ('summary', 'synopsis'):
                    lines.append(f'- {k}: {json.dumps(v) if isinstance(v, (dict, list)) else v}')
            lines.append('')
        # the three text levels, in order: one-sentence short summary
        # (structured answer, tends to be medium-meta-aware: "Archival
        # footage of..."), the two-sentence long summary (explicit about
        # actions and characters), then the full-paragraph synopsis
        levels = [
            ('short summary', remarc.get('summary') if isinstance(remarc, dict) else None),
            ('long summary', clips['summary'][0] if 'summary' in clips and not isinstance(clips['summary'][0], dict) else None),
            ('synopsis', remarc.get('synopsis') if isinstance(remarc, dict) else None),
        ]
        for label, value in levels:
            if value is not None:
                lines.append(f'### {label}')
                lines.append('')
                lines.append(str(value))
                lines.append('')
    else:
        lines += ['(no clip answers yet — run the `remarc` pipeline)']
        lines.append('')

    scales = [(s['num'], f, sc) for s in shots for (f, sc) in s['scales']]
    lines += ['## Shot scales (scale_frames_sssabet, controlled vocabulary)', '']
    if scales:
        lines.append('| shot | frame | scale |')
        lines.append('|---|---|---|')
        for num, frame, scale in scales:
            lines.append(f'| {num} | {frame} | {scale} |')
    else:
        lines.append('(no shot scales yet)')
    lines.append('')

    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, default=EXAMPLE_ROOT / 'data' / 'remarc',
                        help='folder of the FrameSense collection')
    parser.add_argument('--wiki', type=Path, default=EXAMPLE_ROOT / 'wiki',
                        help='folder of the wiki')
    args = parser.parse_args()

    gt = load_gt(args.out)
    raw_dir = args.wiki / 'raw' / 'sources'
    raw_dir.mkdir(parents=True, exist_ok=True)

    written, unchanged, drifted = 0, 0, []
    today = datetime.date.today().isoformat()

    for item_id in sorted(gt):
        item_path = args.out / item_id
        shots = []
        # shots live under the clip folder: <item>/<clip>/shots/<shot>/
        for shot_folder in sorted(item_path.glob('*/shots/*/')):
            frames_json = shot_folder / 'frames.json'
            if not frames_json.is_file():
                continue
            try:
                content = json.loads(frames_json.read_text())
            except json.JSONDecodeError:
                continue
            shots.append({
                'num': shot_folder.name,
                'answers': frame_answers(content),
                'scales': shot_scales(content),
            })
        clips = clip_answers(item_path)
        if not shots and not clips and not (item_path / 'groundtruth.json').exists():
            pass  # metadata-only source is still useful

        body = render_body(item_id, gt[item_id], shots, clips)
        # hash convention shared with wiki/scripts/hash_raw.py and lint.py:
        # SHA-256 of the body with leading/trailing whitespace stripped
        sha = hashlib.sha256(body.strip().encode('utf-8')).hexdigest()

        dest = raw_dir / f'{item_id}.md'
        if dest.is_file():
            existing = dest.read_text()
            old_sha = None
            for line in existing.splitlines():
                if line.startswith('sha256:'):
                    old_sha = line.split(':', 1)[1].strip()
            if old_sha == sha:
                unchanged += 1
                continue
            if old_sha:
                drifted.append(item_id)

        dest.write_text(
            '---\n'
            f'source_url: https://archive-downloader.bbcrewind.co.uk/remarc/{item_id}\n'
            f'ingested: {today}\n'
            f'sha256: {sha}\n'
            '---\n\n' + body
        )
        written += 1

    print(f'Raw sources under {raw_dir}:')
    print(f'  written: {written}, unchanged: {unchanged}, total: {len(gt)}')
    if drifted:
        print(f'  drift (content changed since last export): {len(drifted)} items, e.g. {drifted[:3]}')


if __name__ == '__main__':
    main()
