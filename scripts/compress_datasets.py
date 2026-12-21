#!/usr/bin/env python3
"""Reduce the dataset folders to one committed format: gzip-compressed JSONL.

For every dataset folder this script:

1. gzip-compresses each ``*.jsonl`` file to ``*.jsonl.gz`` (deterministic header,
   level 6) and, with --keep-raw, keeps the uncompressed file for resumable builds.
2. removes the redundant ``*_books.json`` JSON-array duplicates.
3. regenerates ``status.json`` (file sizes / counts) and ``datasets_manifest.json``.

The raw ``.jsonl`` files stay on disk for incremental rebuilds and are ignored by
git (see .gitignore), so the repository carries a single compressed copy per dataset.

Usage:
    python scripts/compress_datasets.py                # compress + drop .json
    python scripts/compress_datasets.py --keep-json    # keep the JSON arrays too
    python scripts/compress_datasets.py --dry-run

Standard library only.
"""

import argparse
import glob
import gzip
import json
import os
import shutil
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..'))
sys.path.insert(0, SCRIPT_DIR)

import mj_dataset_lib as lib  # noqa: E402

SKIP_JSON = ('progress.json', 'status.json', 'datasets_manifest.json', 'quran_index.json')


def gzip_file(src, dst, level=6):
    tmp = dst + '.tmp'
    with open(src, 'rb') as fin, open(tmp, 'wb') as raw:
        with gzip.GzipFile(filename='', mode='wb', fileobj=raw, compresslevel=level, mtime=0) as gz:
            shutil.copyfileobj(fin, gz, length=4 * 1024 * 1024)
    lib.replace_with_retry(tmp, dst)
    return os.path.getsize(dst)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    parser = argparse.ArgumentParser(description='Compress dataset JSONL and drop JSON duplicates')
    parser.add_argument('--keep-json', action='store_true', help='Do not delete *_books.json')
    parser.add_argument('--keep-raw', action='store_true', default=True,
                        help='Keep uncompressed .jsonl on disk (default: yes, gitignored)')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()

    folders = sorted(d for d in os.listdir(REPO_ROOT)
                     if d.endswith('_dataset') and os.path.isdir(os.path.join(REPO_ROOT, d)))
    total_before = total_after = 0
    gz_count = 0

    for folder in folders:
        path = os.path.join(REPO_ROOT, folder)
        jsonl_files = sorted(glob.glob(os.path.join(path, '*.jsonl')))
        json_files = sorted(f for f in glob.glob(os.path.join(path, '*.json')))
        before = sum(os.path.getsize(f) for f in jsonl_files + json_files)
        total_before += before

        new_files = []
        for src in jsonl_files:
            dst = src + '.gz'
            if args.dry_run:
                print('[dry] gzip %s' % os.path.relpath(src, REPO_ROOT))
            else:
                size = gzip_file(src, dst)
                print('gzip %-52s %7.1f MB -> %6.1f MB' % (
                    os.path.relpath(src, REPO_ROOT), os.path.getsize(src) / 1e6, size / 1e6))
            new_files.append(dst)
            gz_count += 1

        removed = 0
        if not args.keep_json:
            for f in json_files:
                base = os.path.basename(f)
                if base in SKIP_JSON:
                    continue
                if not args.dry_run:
                    os.remove(f)
                removed += 1

        after = sum(os.path.getsize(f) for f in new_files) + sum(
            os.path.getsize(f) for f in json_files
            if os.path.basename(f) in SKIP_JSON or args.keep_json)
        total_after += after
        print('%-26s json+jsonl %.1f MB -> committed %.1f MB (removed %d json)' % (
            folder, before / 1e6, after / 1e6, removed))

    print('\nTotal before: %.2f GB | committed after: %.2f GB | gz files: %d' % (
        total_before / 1e9, total_after / 1e9, gz_count))
    if args.dry_run:
        print('Dry run: nothing written.')
        return 0

    # Refresh status.json + datasets_manifest.json with the committed file set.
    import build_library_datasets as packs
    packs.rebuild_manifest()

    for folder in folders:
        status_path = os.path.join(REPO_ROOT, folder, 'status.json')
        progress_path = os.path.join(REPO_ROOT, folder, 'progress.json')
        if not os.path.isfile(status_path) or not os.path.isfile(progress_path):
            continue
        with open(status_path, 'r', encoding='utf-8') as handle:
            status = json.load(handle)
        with open(progress_path, 'r', encoding='utf-8') as handle:
            progress = json.load(handle)
        files = sorted(os.listdir(os.path.join(REPO_ROOT, folder)))
        meta = {
            'dataset': status.get('dataset') or folder[:-8],
            'script': status.get('script', ''),
            'json_name': next((f for f in files if f.endswith('.json') and f.startswith(folder[:-8])), ''),
            'jsonl_name': next((f for f in files if f.endswith('.jsonl.gz')), ''),
            'dataset_files': tuple(f for f in files if f.endswith('.gz') or f.endswith('.json')),
            'languages': status.get('languages', ['ur']),
            'categories': status.get('categories', []),
            'notes': status.get('notes', ''),
        }
        lib.build_status(os.path.join(REPO_ROOT, folder), progress,
                         int(status.get('discovered_count', 0)),
                         status.get('rules', {}), lib.utc_now(), meta)
    packs.rebuild_manifest()
    print('status.json + datasets_manifest.json refreshed')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
