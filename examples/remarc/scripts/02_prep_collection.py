#!/usr/bin/env python3
"""
Prepare a FrameSense collection from the BBC RemArc media folder.

Reads the RemArc metadata (id, type, decade, theme, description) and
samples videos according to the requested strategy, then builds the
FrameSense folder layout:

    <out>/<id>/<id>.mp4
    <out>/_gt/groundtruth.json   (the BBC controlled vocabulary, per item)

Sampling strategies:
    --n 100                          random sample of 100 items across all decades
    --decades 1950s                  restrict to one decade (random sample of --n inside it)
    --decades 1950s,1960s --compare  two-decade comparison: balanced sample per decade
    --themes Sport,Events            restrict to themes (combines with decades)
    --all                            use every item (no sampling)

The sample is deterministic for a given --seed.
"""

import argparse
import csv
import json
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

EXAMPLE_ROOT = Path(__file__).resolve().parent.parent

DECADES = ['1930s', '1940s', '1950s', '1960s', '1970s', '1980s', '1990s', '2000s']
THEMES = ['Animals', 'Childhood', 'Events', 'Leisure', 'Music', 'People', 'Sport', 'TV and Radio']


def load_metadata(media_path: Path):
    metadata = {}
    with open(media_path / 'metadata.csv') as f:
        for row in csv.DictReader(f):
            metadata[row['id']] = row
    return metadata


def verify_media_files(metadata, media_path: Path, ids):
    missing = [i for i in ids if not (media_path / f'{i}.mp4').is_file()]
    if missing:
        print(f'ERROR: {len(missing)} sampled items have no media file, e.g. {missing[:3]}', file=sys.stderr)
        sys.exit(1)


def sample_items(metadata, args):
    ids = [i for i, r in metadata.items()
           if r['type'] == 'video'
           and (not args.decades or r['decade'] in args.decades)
           and (not args.themes or r['theme'] in args.themes)]

    if args.compare:
        if len(args.decades) != 2:
            print('ERROR: --compare requires exactly two decades', file=sys.stderr)
            sys.exit(1)
        per_decade = max(1, args.n // len(args.decades))
        rng = random.Random(args.seed)
        sampled = []
        for decade in args.decades:
            pool = [i for i in ids if metadata[i]['decade'] == decade]
            if not pool:
                print(f'ERROR: no items in decade {decade}', file=sys.stderr)
                sys.exit(1)
            sampled += rng.sample(pool, min(per_decade, len(pool)))
        return sorted(sampled)

    if args.all:
        return sorted(ids)

    if args.n >= len(ids):
        return sorted(ids)

    rng = random.Random(args.seed)
    return sorted(rng.sample(ids, args.n))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--media', type=Path, default=EXAMPLE_ROOT / 'data' / 'media',
                        help='folder with RemArc media files and metadata.csv')
    parser.add_argument('--out', type=Path, default=EXAMPLE_ROOT / 'data' / 'remarc',
                        help='folder for the FrameSense collection')
    parser.add_argument('--n', type=int, default=100, help='number of items to sample (default 100)')
    parser.add_argument('--seed', type=int, default=42, help='random seed (default 42)')
    parser.add_argument('--decades', type=str, default='',
                        help='comma-separated decades, e.g. 1950s or 1950s,1960s')
    parser.add_argument('--themes', type=str, default='',
                        help='comma-separated themes, e.g. Sport,Events')
    parser.add_argument('--compare', action='store_true',
                        help='balanced sample per decade (requires exactly two decades)')
    parser.add_argument('--all', action='store_true', help='use every item in the (filtered) dataset')
    parser.add_argument('--force', action='store_true', help='rebuild even if the collection exists')
    args = parser.parse_args()

    args.decades = [d for d in args.decades.split(',') if d] if args.decades else []
    args.themes = [t for t in args.themes.split(',') if t] if args.themes else []
    for d in args.decades:
        if d not in DECADES:
            print(f'ERROR: unknown decade {d}; choose from {DECADES}', file=sys.stderr)
            sys.exit(1)
    for t in args.themes:
        if t not in THEMES:
            print(f'ERROR: unknown theme {t}; choose from {THEMES}', file=sys.stderr)
            sys.exit(1)

    metadata = load_metadata(args.media)
    ids = sample_items(metadata, args)
    verify_media_files(metadata, args.media, ids)

    if args.out.exists() and not args.force:
        print(f'ERROR: {args.out} exists; use --force to rebuild it')
        sys.exit(1)

    gt_path = args.out / '_gt' / 'groundtruth.json'
    gt_path.parent.mkdir(parents=True, exist_ok=True)

    copied = 0
    for item_id in ids:
        dest_folder = args.out / item_id
        dest_folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(args.media / f'{item_id}.mp4', dest_folder / f'{item_id}.mp4')
        copied += 1

    groundtruth = {
        'source': 'BBC Reminiscence Archive (RemArc), archive-downloader.bbcrewind.co.uk',
        'licence': 'RemArc Licence (media); Open Government Licence v3 (metadata)',
        'seed': args.seed if not args.all else None,
        'strategy': 'compare' if args.compare else ('all' if args.all else 'random'),
        'count': len(ids),
        'items': [
            {
                'id': item_id,
                'type': metadata[item_id]['type'],
                'decade': metadata[item_id]['decade'],
                'theme': metadata[item_id]['theme'],
                'description': metadata[item_id]['description'],
            }
            for item_id in ids
        ],
    }
    gt_path.write_text(json.dumps(groundtruth, indent=2))

    print(f'Prepared collection with {copied} videos under {args.out}')
    print(f'Ground truth (controlled vocabulary): {gt_path}')
    print('Decade distribution:', dict(Counter(groundtruth['items'][i]['decade'] for i in range(len(ids)))))
    print('Theme distribution: ', dict(Counter(groundtruth['items'][i]['theme'] for i in range(len(ids)))))


if __name__ == '__main__':
    main()
