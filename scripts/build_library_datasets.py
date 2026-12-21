#!/usr/bin/env python3
"""Build every remaining Maktaba Jibreel category dataset.

One generic builder for the topic packs that are not covered by
fatawa_fiqh_dataset / fatawa_qa_dataset / hadith_dataset / quran_dataset.

Each pack is written to its own top-level folder using the same schema,
progress.json and status.json convention as the existing datasets:

    <pack>/<pack>_books.jsonl    one book record per line
    <pack>/<pack>_books.json     merged JSON array
    <pack>/progress.json         completed / failed / skipped ids
    <pack>/status.json           summary + file sizes
    <pack>/README.md             generated description

Only books with real Unicode text are kept (default --min-chars 5000);
image-only (عکسی) scans are skipped and listed in progress.json.

Usage:
    python scripts/build_library_datasets.py --all
    python scripts/build_library_datasets.py --pack seerah --pack history
    python scripts/build_library_datasets.py --pack islahi --rebuild

Standard library only.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..'))
sys.path.insert(0, SCRIPT_DIR)

import mj_dataset_lib as lib  # noqa: E402

DEFAULT_CATALOG = os.path.join(REPO_ROOT, 'books', 'maktaba_jibreel_catalog.sqlite')
DEFAULT_BOOKS_DIR = os.path.join(REPO_ROOT, 'books')

HADITH_TERMS = ['حدیث', 'الحديث', 'صحیح', 'سنن', 'مسند', 'موطأ', 'مؤطا',
                'شمائل', 'مشکاۃ', 'معانی الآثار', 'جامع ترمذی', 'جامع معمر']

PACKS = {
    'seerah': {
        'title': 'Seerah (Life of the Prophet ﷺ, Companions, Elders)',
        'prefixes': ['سیرت/'],
        'languages': ['ur'],
        'notes': 'Prophetic biography, Companions, elders, prophets, shamail and '
                 'prophetic proofs (دلائل النبوۃ).',
    },
    'islahi': {
        'title': 'Islahi Literature (lectures, sermons, malfuzat, akhlaq, tasawwuf)',
        'prefixes': ['اصلاحی کتب/'],
        'languages': ['ur'],
        'notes': 'Speeches/lectures (خطبات، مواعظ، ملفوظات، تقاریر), ethics and manners, '
                 'virtues and tabligh, Sufism, rights of people, asceticism, poetry.',
    },
    'khatm_nubuwwat': {
        'title': 'Khatm-e-Nubuwwat / Qadianism refutation literature',
        'prefixes': ['ختم نبوت/'],
        'languages': ['ur'],
        'notes': 'Finality of prophethood literature, Ahmadiyya/Qadiani rebuttals and the '
                 '1974 National Assembly report.',
    },
    'history': {
        'title': 'History, geography and travel',
        'prefixes': ['تاریخ جغرافیہ و ممالک/', 'الكتب العربية/التاريخ/'],
        'languages': ['ur', 'ar'],
        'notes': 'Urdu translations of at-Tabari, Ibn Kathir, Ibn Khaldun, Ibn Sa\'d, '
                 'Tarikh Da\'wat-o-Azimat, travelogues, and Arabic Tarikh at-Tabari.',
    },
    'aqeedah': {
        'title': 'Aqeedah and Ilm al-Kalam',
        'prefixes': ['عقائد و علم الکلام/'],
        'languages': ['ur'],
        'notes': 'Creed, theology, death and the hereafter, Dajjal, eschatology.',
    },
    'duas': {
        'title': 'Duas, wazaif and dream interpretation',
        'prefixes': ['دعائیں وظائف و عملیات/'],
        'languages': ['ur', 'en'],
        'notes': 'Hisn al-Hasin (Urdu and English), adhkar, wazaif, dream interpretation '
                 'dictionaries.',
    },
    'lughat': {
        'title': 'Dictionaries and Qur\'anic glossaries',
        'prefixes': ['لغات/', 'قرآن کریم/لغات/'],
        'languages': ['ur', 'ar'],
        'notes': 'Urdu/Arabic dictionaries (Feroz ul-Lughat, al-Munjid, al-Qamoos al-Wahid) '
                 'and Qur\'anic word glossaries (Mufradat, Lughat al-Qur\'an). Entries use '
                 '<ar>headword</ar> TAB meaning markup in some books.',
    },
    'adab': {
        'title': 'Urdu/Arabic language and literature',
        'prefixes': ['زبان و ادب/'],
        'languages': ['ur', 'ar'],
        'notes': 'Letters of scholars (مکتوبات), encyclopedias, Arabic grammar and poetry.',
    },
    'arabic_books': {
        'title': 'Arabic legacy corpus (fiqh, fatawa, lexicons, tafsir)',
        'prefixes': ['الكتب العربية/'],
        'excludes': ['الكتب العربية/التاريخ/'],
        'languages': ['ar'],
        'notes': 'Arabic originals: al-Mabsut, Bada\'i as-Sana\'i, Radd al-Muhtar, '
                 'al-Hidaya commentaries, Kuwaiti Fiqh Encyclopedia, Fatawa Hindiyya, '
                 'Lisan al-Arab, I\'rab al-Qur\'an.',
    },
    'periodicals': {
        'title': 'Periodicals archive (29 journals, 1971-2019)',
        'prefixes': ['رسائل جرائد مجلات اخبارات/'],
        'languages': ['ur'],
        'notes': 'Monthly/quarterly journals (al-Haq, Anwar-e-Madina, al-Bayyinat, '
                 'al-Faruq, Darul Uloom, Nida-e-Darul Uloom, Zabt-e-Momin, ...). '
                 'Issue year is available as the third path segment.',
    },
    'dars_nizami': {
        'title': 'Dars-e-Nizami curriculum (texts and commentaries)',
        'prefixes': ['درس نظامی/'],
        'excludes_any': HADITH_TERMS,
        'languages': ['ur', 'ar'],
        'notes': 'Madrasa curriculum: fiqh, usul, nahw, sarf, balagha, mantiq, falsafa, '
                 'aqeedah texts and their Urdu commentaries. درجہ (year) is in the path.',
    },
    'hadith_sharh': {
        'title': 'Hadith commentaries not yet in hadith_dataset',
        'prefixes': ['درس نظامی/'],
        'require_any': HADITH_TERMS,
        'exclude_ids_from': os.path.join(REPO_ROOT, 'hadith_dataset', 'progress.json'),
        'languages': ['ur', 'ar'],
        'notes': 'Additional Bukhari/Muslim/Tirmidhi/Abu Dawud/Nasa\'i/Ibn Majah/Muwatta/'
                 'Mishkat commentaries that were outside the hadith_dataset keyword match.',
    },
    'contemporary': {
        'title': 'Contemporary sciences',
        'prefixes': ['فنون عصریہ/'],
        'languages': ['ur'],
        'notes': 'Astronomy, medicine and computing titles from the library (small, dated).',
    },
}


def pack_ids(catalog_path, pack_name):
    pack = PACKS[pack_name]
    books = lib.load_all_books(catalog_path)
    selected = []
    excluded_ids = set()
    exclude_file = pack.get('exclude_ids_from')
    if exclude_file and os.path.isfile(exclude_file):
        try:
            with open(exclude_file, 'r', encoding='utf-8') as handle:
                data = json.load(handle)
            for key in ('completed', 'completed_ids', 'done'):
                if isinstance(data.get(key), list):
                    excluded_ids.update(str(x) for x in data[key])
        except Exception:
            pass

    prefixes = pack.get('prefixes') or []
    excludes = pack.get('excludes') or []
    excludes_any = pack.get('excludes_any') or []
    require_any = pack.get('require_any') or []

    for book in books:
        path = '/%s/' % (book['category_path'] or '').replace('\\', '/')
        if prefixes and not any(path.startswith('/' + p) for p in prefixes):
            continue
        if excludes and any(x in path for x in excludes):
            continue
        if excludes_any and any(x in path for x in excludes_any):
            continue
        if require_any and not any(x in path for x in require_any):
            continue
        if book['book_id'] in excluded_ids:
            continue
        selected.append(book)
    return selected


def write_readme(pack_dir, pack_name, status, selection_count):
    pack = PACKS[pack_name]
    lines = [
        '# %s' % pack['title'],
        '',
        'Part of the [Maktaba Jibreel](../README.md) dataset collection.',
        '',
        '| Field | Value |',
        '| --- | --- |',
        '| Pack | `%s` |' % pack_name,
        '| Books selected | %d |' % selection_count,
        '| Books extracted | %d |' % status['completed_count'],
        '| Books skipped (scan-only) | %d |' % status['skipped_count'],
        '| Failed | %d |' % status['failed_count'],
        '| Dataset size | %s |' % status['dataset_total_human'],
        '| Languages | %s |' % ', '.join(pack.get('languages', ['ur'])),
        '| Generated | %s |' % status['last_done_date'],
        '',
        '## Files',
        '',
        '- `%s_books.jsonl` - one book record per line (append-only, resumable).' % pack_name,
        '- `%s_books.json` - the same records as a JSON array.' % pack_name,
        '- `progress.json` - completed / failed / skipped book ids.',
        '- `status.json` - counts, keywords and file sizes.',
        '',
        '## Record schema',
        '',
        'Identical to `fatawa_fiqh_dataset` / `hadith_dataset`:',
        '',
        '```json',
        json.dumps({
            'id': '1234', 'key': '1234', 'source': 'maktaba_jibreel', 'book_id': '1234',
            'file_name': '1234.mjbz', 'title': '...', 'author': '...', 'publisher': '...',
            'language': 'ur', 'category': '...', 'category_path': ['...'],
            'top_category': '...', 'page_count': 100, 'total_headings': 50,
            'pdf_filename': '....pdf', 'has_text': True, 'text_length': 100000,
            'total_pages_with_text': 98, 'toc': [{'heading': '...', 'page': '1',
            'pdf_anchor': '../PDF/x.pdf#page=1'}],
            'pages': [{'page': 1, 'text': '...'}],
            'extracted_at': '2026-12-21T00:00:00+00:00'
        }, ensure_ascii=False, indent=2),
        '```',
        '',
        'Pages keep the original inline markup (`<urh1>`, `<ur>`, `<ar>`, `<qr>`, `<hd>`, '
        '`<urverse>`, footnote tags), which makes structured post-processing possible.',
        '',
        '## Selection rules',
        '',
        '```json',
        json.dumps({k: v for k, v in pack.items() if k not in ('title', 'notes')},
                   ensure_ascii=False, indent=2),
        '```',
        '',
        pack.get('notes', ''),
        '',
        '## Rebuild',
        '',
        '```bash',
        'python scripts/build_library_datasets.py --pack %s --rebuild' % pack_name,
        '```',
        '',
    ]
    with open(os.path.join(pack_dir, 'README.md'), 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('\n'.join(lines))


def build_pack(pack_name, args):
    pack = PACKS[pack_name]
    pack_dir = os.path.join(REPO_ROOT, pack_name + '_dataset')
    os.makedirs(pack_dir, exist_ok=True)
    dataset_name = pack_name + '_books'
    jsonl_path = os.path.join(pack_dir, dataset_name + '.jsonl')
    json_path = os.path.join(pack_dir, dataset_name + '.json')
    progress_path = os.path.join(pack_dir, 'progress.json')

    selected = pack_ids(args.catalog, pack_name)
    print('\n=== %s | selected %d books ===' % (pack_name, len(selected)))

    if args.rebuild:
        for path in (jsonl_path, json_path, progress_path, os.path.join(pack_dir, 'status.json')):
            if os.path.exists(path):
                os.remove(path)

    existing = lib.read_existing_keys(jsonl_path)
    existing_set = set(existing)
    pending = [b for b in selected if str(b['book_id']) not in existing_set]
    print('already saved %d | pending %d' % (len(existing), len(pending)))

    meta = {
        'dataset': pack_name,
        'script': 'scripts/build_library_datasets.py',
        'json_name': dataset_name + '.json',
        'jsonl_name': dataset_name + '.jsonl',
        'dataset_files': (dataset_name + '.jsonl', dataset_name + '.json'),
        'languages': pack.get('languages', ['ur']),
        'categories': pack.get('prefixes', []),
        'notes': pack.get('notes', ''),
    }
    rules = {k: v for k, v in pack.items() if k not in ('title', 'notes', 'exclude_ids_from')}
    rules['min_chars'] = args.min_chars

    completed = list(existing)
    failed = {}
    skipped = {}
    if os.path.isfile(progress_path):
        try:
            with open(progress_path, 'r', encoding='utf-8') as handle:
                old = json.load(handle)
            if isinstance(old.get('failed'), dict):
                failed = {str(k): str(v) for k, v in old['failed'].items()}
            if isinstance(old.get('skipped'), dict):
                skipped = {str(k): str(v) for k, v in old['skipped'].items()}
            for key in ('completed',):
                if isinstance(old.get(key), list) and not existing:
                    completed = [str(x) for x in old[key]]
                    existing_set = set(completed)
        except Exception:
            pass

    started = time.time()
    if pending:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
            futures = {executor.submit(lib.extract_book, b, args.books_dir): b for b in pending}
            processed = 0
            with open(jsonl_path, 'a', encoding='utf-8', newline='\n') as handle:
                for future in as_completed(futures):
                    book = futures[future]
                    book_id = str(book['book_id'])
                    try:
                        record = future.result()
                    except Exception as exc:
                        failed[book_id] = str(exc)
                        print('FAILED %s: %s' % (book_id, exc))
                        continue
                    if record['text_length'] < args.min_chars:
                        skipped[book_id] = 'scan-only (text_length=%d)' % record['text_length']
                        failed.pop(book_id, None)
                        continue
                    handle.write(json.dumps(record, ensure_ascii=False) + '\n')
                    if book_id not in existing_set:
                        existing_set.add(book_id)
                        completed.append(book_id)
                    failed.pop(book_id, None)
                    skipped.pop(book_id, None)
                    processed += 1
                    if processed % max(1, args.flush_every) == 0:
                        handle.flush()
                        os.fsync(handle.fileno())
                        state = {
                            'total_saved': len(completed),
                            'completed_count': len(completed),
                            'failed_count': len(failed),
                            'skipped_count': len(skipped),
                            'last_updated': lib.utc_now(),
                            'completed': completed,
                            'failed': failed,
                            'skipped': skipped,
                        }
                        lib.atomic_write_json(progress_path, state)
                        lib.build_status(pack_dir, state, len(selected), rules,
                                         lib.utc_now(), meta)
                        print('  [%d/%d] %s | %.1f MB' % (
                            processed, len(pending), pack_name,
                            os.path.getsize(jsonl_path) / 1e6), flush=True)
                handle.flush()
                os.fsync(handle.fileno())

    if not args.no_json:
        lib.rebuild_json_array(jsonl_path, json_path)

    last_done = lib.utc_now()
    progress = {
        'total_saved': len(completed),
        'completed_count': len(completed),
        'failed_count': len(failed),
        'skipped_count': len(skipped),
        'last_updated': last_done,
        'completed': completed,
        'failed': failed,
        'skipped': skipped,
    }
    lib.atomic_write_json(progress_path, progress)
    status = lib.build_status(pack_dir, progress, len(selected), rules, last_done, meta)
    write_readme(pack_dir, pack_name, status, len(selected))

    elapsed = time.time() - started
    print('%s done in %.1fs | books %d | skipped %d | failed %d | %s' % (
        pack_name, elapsed, status['completed_count'], status['skipped_count'],
        status['failed_count'], status['dataset_total_human']))
    return status


def rebuild_manifest():
    entries = []
    for name in sorted(os.listdir(REPO_ROOT)):
        if not name.endswith('_dataset'):
            continue
        folder = os.path.join(REPO_ROOT, name)
        if not os.path.isdir(folder):
            continue
        status_path = os.path.join(folder, 'status.json')
        if not os.path.isfile(status_path):
            continue
        try:
            with open(status_path, 'r', encoding='utf-8') as handle:
                status = json.load(handle)
        except Exception:
            continue
        entries.append({
            'folder': name,
            'dataset': status.get('dataset'),
            'script': status.get('script'),
            'books': status.get('completed_count', 0),
            'skipped': status.get('skipped_count', 0),
            'failed': status.get('failed_count', 0),
            'languages': status.get('languages', []),
            'categories': status.get('categories', []),
            'size_bytes': status.get('dataset_total_bytes', 0),
            'size_human': status.get('dataset_total_human', ''),
            'last_done_date': status.get('last_done_date'),
            'status': status.get('status'),
            'notes': status.get('notes', ''),
        })
    manifest = {
        'generated_at': lib.utc_now(),
        'source': 'maktaba_jibreel',
        'library_books': 5181,
        'datasets': entries,
        'totals': {
            'datasets': len(entries),
            'books': sum(e['books'] for e in entries),
            'size_bytes': sum(e['size_bytes'] for e in entries),
        },
    }
    lib.atomic_write_json(os.path.join(REPO_ROOT, 'datasets_manifest.json'), manifest)
    print('Manifest updated: %d datasets, %.1f GB' % (
        len(entries), manifest['totals']['size_bytes'] / 1e9))
    return manifest


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    parser = argparse.ArgumentParser(description='Build the Maktaba Jibreel category datasets')
    parser.add_argument('--catalog', default=DEFAULT_CATALOG)
    parser.add_argument('--books-dir', default=DEFAULT_BOOKS_DIR)
    parser.add_argument('--pack', action='append', default=[], choices=sorted(PACKS) + ['all'],
                        help='Pack to build (repeatable) or "all"')
    parser.add_argument('--all', action='store_true', help='Build every pack')
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--flush-every', type=int, default=25)
    parser.add_argument('--min-chars', type=int, default=lib.MIN_TEXT_CHARS,
                        help='Skip books with less extractable text (0 = keep everything)')
    parser.add_argument('--no-json', action='store_true')
    parser.add_argument('--rebuild', action='store_true')
    parser.add_argument('--list', action='store_true', help='List packs and exit')
    args = parser.parse_args()

    if args.list:
        for name, pack in PACKS.items():
            print('%-16s %s' % (name, pack['title']))
        return 0

    packs = ['all'] if args.all else (args.pack or ['all'])
    if 'all' in packs:
        packs = list(PACKS)

    started = time.time()
    for name in packs:
        build_pack(name, args)
    rebuild_manifest()
    print('\nAll done in %.1f min' % ((time.time() - started) / 60))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
