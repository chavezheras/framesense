#!/usr/bin/env python3
"""
Evaluate FrameSense VLM answers against the BBC RemArc controlled vocabulary.

Compares, per item:
  * ground truth        _gt/groundtruth.json  (BBC metadata: decade, theme)
  * frame-level answers frames.json per shot   (answer_frames_vlm: decade, theme, colour)
  * clip-level answers  clip_answers.json      (answer_clips_vlm: remarc JSON: decade, theme, ...)

Writes:
  * _gt/eval_report.json   machine-readable scores
  * _gt/eval_report.md     human-readable report (tables + confusion matrices)

This is the ISSA humantruth/predictions pattern:
a VLM (or pipeline) is scored against a controlled vocabulary it has not seen.
"""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

EXAMPLE_ROOT = Path(__file__).resolve().parent.parent

DECADES = ['1930s', '1940s', '1950s', '1960s', '1970s', '1980s', '1990s', '2000s']
THEMES = ['Animals', 'Childhood', 'Events', 'Leisure', 'Music', 'People', 'Sport', 'TV and Radio']


def normalize(value, vocab):
    '''Coerce a raw answer (string or JSON) onto the controlled vocabulary, case-insensitively.'''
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
    ```json ... ```); parse them into a dict, or return None.'''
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


def frame_predictions(item_path: Path):
    '''Collect frame-level answers across all shots; return {question: Counter(values)}'''
    counts = {q: Counter() for q in ['decade', 'theme', 'colour']}
    models = set()
    for frames_json in sorted(item_path.glob('*/shots/*/frames.json')):
        try:
            content = json.loads(frames_json.read_text())
        except json.JSONDecodeError:
            continue
        for frame_data in content.get('data', {}).values():
            for q in counts:
                answer = frame_data.get(q, {})
                if answer.get('model'):
                    models.add(answer['model'])
                value = answer.get('value', None)
                term = normalize(value, DECADES if q == 'decade' else THEMES if q == 'theme'
                                 else ['black-and-white', 'colour', 'sepia'])
                if term:
                    counts[q][term] += 1
    return {
        'predictions': {q: c.most_common(1)[0][0] if c else None for q, c in counts.items()},
        'models': sorted(models),
    }


def clip_predictions(item_path: Path):
    '''Collect clip-level answers; return {question: value}'''
    ret = {'models': set()}
    for answers_json in sorted(item_path.glob('*-full/clip_answers.json')):
        try:
            content = json.loads(answers_json.read_text())
        except json.JSONDecodeError:
            continue
        data = content.get('data', {})  # questions are nested under "data"
        for q in ('remarc', 'summary'):
            m = data.get(q, {}).get('model')
            if m:
                ret['models'].add(m)
        remarc = parse_json_answer(data.get('remarc', {}).get('answer', None))
        if isinstance(remarc, dict):
            ret['decade'] = normalize(remarc.get('decade'), DECADES)
            ret['theme'] = normalize(remarc.get('theme'), THEMES)
            ret['colour'] = normalize(remarc.get('colour'),
                                      ['black-and-white', 'colour', 'sepia', 'colour-and-black-and-white'])
            for k in ['year', 'setting', 'people', 'summary', 'synopsis', 'keywords']:
                if remarc.get(k) is not None:
                    ret[k] = remarc[k]
        summary = data.get('summary', {}).get('answer', None)
        if isinstance(summary, str) and summary.strip():
            ret['summary_text'] = summary.strip()
    return ret


def accuracy(pairs):
    scored = [(gt, pred) for gt, pred in pairs if pred is not None]
    if not scored:
        return None, 0, 0
    correct = sum(1 for gt, pred in scored if gt == pred)
    return correct / len(scored), correct, len(scored)


def confusion_matrix(pairs, vocab):
    matrix = {gt: {pred: 0 for pred in vocab} for gt in vocab}
    for gt, pred in pairs:
        if gt in matrix and pred in matrix[gt]:
            matrix[gt][pred] += 1
    return matrix


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, default=EXAMPLE_ROOT / 'data' / 'remarc',
                        help='folder of the FrameSense collection')
    args = parser.parse_args()

    gt_path = args.out / '_gt' / 'groundtruth.json'
    groundtruth = {i['id']: i for i in json.loads(gt_path.read_text())['items']}

    per_item = {}
    frame_models, clip_models = set(), set()
    for item_id, gt in groundtruth.items():
        item_path = args.out / item_id
        if item_path.exists():
            frames = frame_predictions(item_path)
            clips = clip_predictions(item_path)
            frame_models |= set(frames['models'])
            clip_models |= clips['models']
        else:
            frames, clips = {'predictions': {}, 'models': []}, {'models': set()}
        per_item[item_id] = {
            'groundtruth': {'decade': gt['decade'], 'theme': gt['theme']},
            'frame': frames['predictions'],
            'clip': {k: v for k, v in clips.items() if k != 'models'},
        }

    report = {
        'item_count': len(groundtruth),
        'frame_models': sorted(frame_models),
        'clip_models': sorted(clip_models),
        'scores': {},
        'per_item': per_item,
    }

    for level, key in [('frame', 'frame'), ('clip', 'clip')]:
        for dim in ['decade', 'theme']:
            pairs = [(d['groundtruth'][dim], d[key].get(dim)) for d in per_item.values()]
            acc, correct, scored = accuracy(pairs)
            missing = sum(1 for _, p in pairs if p is None)
            report['scores'][f'{level}.{dim}'] = {
                'accuracy': round(acc, 4) if acc is not None else None,
                'correct': correct,
                'scored': scored,
                'missing': missing,
            }
            vocab = DECADES if dim == 'decade' else THEMES
            report['scores'][f'{level}.{dim}']['confusion'] = confusion_matrix(pairs, vocab)

    # ---------- markdown report ----------
    frame_m = ', '.join(report['frame_models']) or 'n/a'
    clip_m = ', '.join(report['clip_models']) or 'n/a'
    md = ['# RemArc VLM vs controlled vocabulary evaluation', '',
          f"Items: {len(groundtruth)}  |  ground truth: BBC RemArc metadata (decade, theme)",
          f'Frame-level model: {frame_m}',
          f'Clip-level model: {clip_m}',
          'Note: `arc:*` names are KCL ARC-AI umbrella labels that rotate the '
          'underlying model without notice; the run-date fingerprint '
          '(`system_fingerprint`) is recorded in the run manifest. A '
          'future run may use a different underlying model under the same label.',
          '',
          '## Scores', '',
          '| level | dimension | accuracy | correct/scored | missing |',
          '|---|---|---|---|---|']
    for name, s in report['scores'].items():
        acc = f"{s['accuracy']:.1%}" if s['accuracy'] is not None else 'n/a'
        md.append(f"| {name.split('.')[0]} | {name.split('.')[1]} | {acc} "
                  f"| {s['correct']}/{s['scored']} | {s['missing']} |")

    for level in ['frame', 'clip']:
        for dim in ['decade', 'theme']:
            vocab = DECADES if dim == 'decade' else THEMES
            cm = report['scores'][f'{level}.{dim}']['confusion']
            md += ['', f"## Confusion matrix: {level}-level {dim}", '',
                   'rows = ground truth, columns = VLM answer', '',
                   '| gt \\ pred | ' + ' | '.join(vocab) + ' |',
                   '|' + '---|' * (len(vocab) + 1)]
            for gt_term in vocab:
                row = cm.get(gt_term, {})
                if all(v == 0 for v in row.values()):
                    continue
                md.append(f'| {gt_term} | ' + ' | '.join(str(row.get(p, 0)) for p in vocab) + ' |')

    md += ['', '## Per-item detail', '']
    for item_id, d in per_item.items():
        md.append(f"### {item_id}")
        md.append(f"- ground truth: **{d['groundtruth']['decade']}** / **{d['groundtruth']['theme']}**")
        md.append(f"- frame-level: decade={d['frame'].get('decade')}, theme={d['frame'].get('theme')}, colour={d['frame'].get('colour')}")
        c = d['clip']
        if c:
            md.append(f"- clip-level: decade={c.get('decade')}, theme={c.get('theme')}, colour={c.get('colour')}, setting={c.get('setting')}, people={c.get('people')}")
            if c.get('summary'):
                md.append(f"  - summary: {c['summary']}")
        md.append('')

    gt_dir = args.out / '_gt'
    (gt_dir / 'eval_report.json').write_text(json.dumps(
        {k: v for k, v in report.items() if k != 'per_item'}, indent=2))
    (gt_dir / 'eval_report_full.json').write_text(json.dumps(report, indent=2))
    (gt_dir / 'eval_report.md').write_text('\n'.join(md))

    print(f'Wrote {gt_dir / "eval_report.md"}')
    for name, s in report['scores'].items():
        acc = f"{s['accuracy']:.1%}" if s['accuracy'] is not None else 'n/a'
        print(f"  {name:<12} {acc} ({s['correct']}/{s['scored']}, {s['missing']} missing)")


if __name__ == '__main__':
    main()
