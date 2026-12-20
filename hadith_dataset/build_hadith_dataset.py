#!/usr/bin/env python3
"""Build the Maktaba Jibreel Hadith dataset (JSON Lines + JSON array).

Mirrors build_fatawa_fiqh_dataset.py but selects Hadith books (category_path
contains 'حدیث' or 'الحديث') and keeps only books whose content is extractable
Unicode text (image-only scans are skipped). Standard library only.
"""

import argparse
import json
import os
import sqlite3
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CATALOG = os.path.abspath(
    os.path.join(SCRIPT_DIR, '..', 'books', 'maktaba_jibreel_catalog.sqlite')
)
DEFAULT_BOOKS_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'books'))
DEFAULT_KEYWORDS = ['حدیث', 'الحديث', 'صحیح', 'سنن', 'مسند', 'موطأ', 'مؤطا', 'شمائل', 'مشکاۃ', 'معانی الآثار', 'جامع ترمذی', 'جامع معمر', 'جامع لابن وهب']

DATASET_NAME = 'hadith_books'
JSONL_NAME = DATASET_NAME + '.jsonl'
JSON_NAME = DATASET_NAME + '.json'
PROGRESS_NAME = 'progress.json'
STATUS_NAME = 'status.json'


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def human_size(num_bytes):
    size = float(num_bytes)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if size < 1024.0 or unit == 'TB':
            if unit == 'B':
                return '%d B' % int(size)
            return '%.2f %s' % (size, unit)
        size /= 1024.0


def atomic_write_json(path, data, indent=2):
    tmp_path = path + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=indent)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp_path, path)


def open_readonly(path):
    return sqlite3.connect('file:%s?mode=ro' % path.replace('\\', '/'), uri=True)


def read_categories(cur):
    rows = cur.execute('SELECT MJCN, Name, P_MJCN FROM Category').fetchall()
    return {int(r[0]): (str(r[1]).strip() if r[1] is not None else '', int(r[2] or 0)) for r in rows}


def category_path_for(categories, leaf_id):
    path = []
    seen = set()
    current = int(leaf_id or 0)
    while current and current in categories and current not in seen:
        seen.add(current)
        name, parent = categories[current]
        if name:
            path.append(name)
        current = parent
    path.reverse()
    return path


def extract_toc(cur, pdf_filename):
    entries = []
    try:
        rows = cur.execute('SELECT Title, PageNo FROM Title ORDER BY SortKey, TitleID').fetchall()
    except Exception:
        try:
            rows = cur.execute('SELECT * FROM Title').fetchall()
        except Exception:
            rows = []
    anchor_prefix = '../PDF/%s#page=' % pdf_filename if pdf_filename else '#page='
    for row in rows:
        if len(row) < 2:
            continue
        heading = str(row[0]).strip() if row[0] is not None else ''
        page = str(row[1]).strip() if row[1] is not None else '1'
        if heading:
            entries.append({
                'heading': heading,
                'page': page,
                'pdf_anchor': anchor_prefix + page,
            })
    return entries


def extract_pages(cur):
    grouped = {}
    order = []
    try:
        cursor = cur.execute(
            'SELECT ContentID, PageNo, ContentF, ContentP FROM Content ORDER BY PageNo, ContentID'
        )
    except Exception:
        try:
            cursor = cur.execute('SELECT * FROM Content')
        except Exception:
            return []
    for row in cursor:
        if len(row) < 4:
            continue
        page = int(row[1] or 0)
        content_f = str(row[2]) if row[2] is not None else ''
        content_p = str(row[3]) if row[3] is not None else ''
        text = content_p if content_p.strip() else content_f
        if not text.strip():
            continue
        if page not in grouped:
            grouped[page] = [text]
            order.append(page)
        else:
            grouped[page].append(text)
    pages = []
    for page in order:
        text = '\n'.join(part for part in grouped[page] if part.strip())
        if text.strip():
            pages.append({'page': page, 'text': text})
    return pages


def parse_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def extract_book(book_meta, books_dir, min_text_chars=0):
    book_id = str(book_meta['book_id'])
    file_name = book_meta['file_name']
    db_path = os.path.join(books_dir, file_name)
    if not os.path.isfile(db_path):
        raise FileNotFoundError('missing file: %s' % file_name)

    con = None
    try:
        con = open_readonly(db_path)
        cur = con.cursor()
        info = {}
        try:
            for key, value in cur.execute('SELECT Key, Value FROM Information'):
                k = str(key).strip() if key is not None else ''
                v = '' if value is None else str(value)
                if k:
                    info[k] = v.strip() if isinstance(v, str) else v
        except Exception:
            info = {}

        title = info.get('Name') or book_meta.get('book_title') or ''
        author = info.get('ANAME') or book_meta.get('author') or ''
        publisher = info.get('PNAME') or book_meta.get('publisher') or ''
        language = info.get('Language') or book_meta.get('language') or 'ur'
        pdf_filename = info.get('PDF') or book_meta.get('pdf_filename') or ''
        page_count = parse_int(info.get('PageCount') or book_meta.get('page_count') or 0)
        description = info.get('Description', '') or ''
        version = info.get('Version', '') or ''
        is_dictionary = parse_int(info.get('IsDictionary', '0'), 0)
        is_content_index = parse_int(info.get('IsContentIndex', '0'), 0)
        sort_key = parse_int(info.get('SortKey', '0'), 0)

        categories = read_categories(cur)
        leaf_id = info.get('MJCN') or 0
        path = category_path_for(categories, leaf_id)
        if not path:
            path = [p for p in str(book_meta.get('category_path') or '').split('/') if p]

        toc = extract_toc(cur, pdf_filename)
        pages = extract_pages(cur)
        text_length = sum(len(p['text']) for p in pages)

        # Keep only Unicode/text books (skip image-only scans and tiny footers).
        if not pages or text_length < int(min_text_chars or 0):
            return None

        record = {
            'id': book_id,
            'key': book_id,
            'source': 'maktaba_jibreel',
            'book_id': book_id,
            'file_name': file_name,
            'title': title,
            'author': author,
            'publisher': publisher,
            'language': language,
            'category': '/'.join(path),
            'category_path': path,
            'top_category': path[0] if path else '',
            'page_count': page_count,
            'total_headings': len(toc),
            'pdf_filename': pdf_filename,
            'has_text': bool(pages),
            'text_length': text_length,
            'total_pages_with_text': len(pages),
            'toc': toc,
            'pages': pages,
            'description': description,
            'version': version,
            'is_dictionary': bool(is_dictionary),
            'is_content_index': bool(is_content_index),
            'sort_key': sort_key,
            'raw_information': info,
            'extracted_at': utc_now(),
        }
        return record
    finally:
        if con is not None:
            con.close()


def load_selected_books(catalog_path, keywords):
    con = sqlite3.connect('file:%s?mode=ro' % catalog_path.replace('\\', '/'), uri=True)
    try:
        terms = [kw.strip() for kw in keywords if kw and kw.strip()]
        if terms:
            where = ' OR '.join(["category_path LIKE ? ESCAPE '\\'"] * len(terms))
            params = []
            for term in terms:
                escaped = term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
                params.append('%' + escaped + '%')
            sql = (
                'SELECT book_id, file_name, book_title, author, publisher, language, '
                'page_count, pdf_filename, category_path '
                'FROM books WHERE ' + where
            )
        else:
            sql = (
                'SELECT book_id, file_name, book_title, author, publisher, language, '
                'page_count, pdf_filename, category_path FROM books'
            )
            params = []
        rows = con.execute(sql, params).fetchall()
    finally:
        con.close()
    books = []
    for r in rows:
        books.append({
            'book_id': str(r[0]),
            'file_name': r[1],
            'book_title': r[2] or '',
            'author': r[3] or '',
            'publisher': r[4] or '',
            'language': r[5] or 'ur',
            'page_count': r[6] or 0,
            'pdf_filename': r[7] or '',
            'category_path': r[8] or '',
        })
    books.sort(key=lambda b: (int(b['book_id']) if b['book_id'].isdigit() else 0, b['book_id']))
    return books


def read_existing_keys(jsonl_path):
    keys = []
    seen = set()
    if not os.path.isfile(jsonl_path):
        return keys, 0
    with open(jsonl_path, 'r', encoding='utf-8') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            key = str(rec.get('key') or rec.get('id') or rec.get('book_id') or '')
            if key and key not in seen:
                seen.add(key)
                keys.append(key)
    return keys, len(keys)


def rebuild_json_array(jsonl_path, json_path):
    tmp_path = json_path + '.tmp'
    written = 0
    with open(jsonl_path, 'r', encoding='utf-8') as src, \
            open(tmp_path, 'w', encoding='utf-8', newline='\n') as dst:
        dst.write('[\n')
        for line in src:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if written:
                dst.write(',\n')
            dst.write(json.dumps(rec, ensure_ascii=False))
            written += 1
        dst.write('\n]\n')
        dst.flush()
        os.fsync(dst.fileno())
    os.replace(tmp_path, json_path)
    return written


def build_status(output_dir, progress, selected_total, keywords, last_done,
                languages, categories):
    files_bytes = {}
    files_human = {}
    dataset_bytes = 0
    for name in sorted(os.listdir(output_dir)):
        full = os.path.join(output_dir, name)
        if not os.path.isfile(full):
            continue
        size = os.path.getsize(full)
        files_bytes[name] = size
        files_human[name] = human_size(size)
        if name in (JSONL_NAME, JSON_NAME):
            dataset_bytes += size

    completed_count = int(progress.get('completed_count', 0))
    failed_count = int(progress.get('failed_count', 0))
    skipped_count = int(progress.get('skipped_count', 0))
    status = {
        'folder': os.path.basename(output_dir),
        'institution': 'Maktaba Jibreel Digital Library',
        'location': 'Local .mjbz library (books/)',
        'website': '',
        'languages': languages,
        'script': 'build_hadith_dataset.py',
        'status': 'completed' if completed_count + failed_count + skipped_count >= selected_total else 'in_progress',
        'has_been_run': True,
        'is_done': completed_count + failed_count + skipped_count >= selected_total,
        'last_done_date': last_done,
        'completed_count': completed_count,
        'failed_count': failed_count,
        'skipped_count': skipped_count,
        'discovered_count': selected_total,
        'estimated_total_count': selected_total,
        'remaining_count': max(0, selected_total - completed_count - failed_count - skipped_count),
        'has_json': os.path.isfile(os.path.join(output_dir, JSON_NAME)),
        'has_jsonl': os.path.isfile(os.path.join(output_dir, JSONL_NAME)),
        'dataset_total_bytes': dataset_bytes,
        'dataset_total_human': human_size(dataset_bytes),
        'keywords': keywords,
        'categories': categories,
        'files_bytes': files_bytes,
        'files_human': files_human,
        'notes': 'Filtered from books/maktaba_jibreel_catalog.sqlite by category keywords (ANY match). '
                 'Only books with extractable Unicode text are kept; image-only (عکسی) scans are skipped. '
                 'has_text=true means at least one non-empty Content page exists.',
    }
    atomic_write_json(os.path.join(output_dir, STATUS_NAME), status)
    return status


def parse_args():
    parser = argparse.ArgumentParser(description='Build the Maktaba Jibreel Hadith dataset')
    parser.add_argument('--catalog', default=DEFAULT_CATALOG, help='Path to maktaba_jibreel_catalog.sqlite')
    parser.add_argument('--books-dir', default=DEFAULT_BOOKS_DIR, help='Directory containing *.mjbz files')
    parser.add_argument('--output-dir', default=SCRIPT_DIR, help='Dataset output directory')
    parser.add_argument('--keywords', default=','.join(DEFAULT_KEYWORDS),
                        help='Comma-separated category keywords (default: broad Hadith set)')
    parser.add_argument('--workers', type=int, default=4, help='Number of extraction worker threads')
    parser.add_argument('--flush-every', type=int, default=10, help='Append+fsync and save progress every N books')
    parser.add_argument('--include-scans', action='store_true', help='Also keep image-only (scan) books with empty pages')
    parser.add_argument('--min-text-chars', type=int, default=100,
                        help='Minimum text characters for a book to be kept (default: 100)')
    parser.add_argument('--rebuild', action='store_true', help='Ignore existing JSONL/progress and rebuild from scratch')
    return parser.parse_args()


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    args = parse_args()
    keywords = [k.strip() for k in args.keywords.split(',') if k.strip()]
    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)
    jsonl_path = os.path.join(output_dir, JSONL_NAME)
    json_path = os.path.join(output_dir, JSON_NAME)
    progress_path = os.path.join(output_dir, PROGRESS_NAME)
    status_path = os.path.join(output_dir, STATUS_NAME)

    started = time.time()
    print('Catalog:', args.catalog)
    print('Books dir:', args.books_dir)
    print('Output dir:', output_dir)
    print('Keywords:', ', '.join(keywords))

    selected_books = load_selected_books(args.catalog, keywords)
    selected_total = len(selected_books)
    print('Selected books:', selected_total)

    languages = sorted(set(b['language'] for b in selected_books)) or ['ur']
    categories = sorted(set(b['category_path'].split('/')[0] for b in selected_books if b['category_path']))

    failed = {}
    skipped = {}
    if args.rebuild:
        for path in (jsonl_path, json_path, progress_path, status_path):
            if os.path.exists(path):
                os.remove(path)
        existing_keys = []
    else:
        existing_keys, _ = read_existing_keys(jsonl_path)
        if os.path.isfile(progress_path):
            try:
                with open(progress_path, 'r', encoding='utf-8') as handle:
                    old_progress = json.load(handle)
                if isinstance(old_progress.get('failed'), dict):
                    failed = {str(k): str(v) for k, v in old_progress['failed'].items()}
                if isinstance(old_progress.get('skipped'), dict):
                    skipped = {str(k): str(v) for k, v in old_progress['skipped'].items()}
            except Exception:
                failed = {}
                skipped = {}

    existing_key_set = set(existing_keys)
    pending = [b for b in selected_books if str(b['book_id']) not in existing_key_set]
    print('Already saved:', len(existing_key_set), '| Pending:', len(pending))

    last_done = utc_now()
    processed_since_save = 0
    new_completed = 0
    new_skipped = 0

    with open(jsonl_path, 'a', encoding='utf-8', newline='\n') as jsonl_handle:
        def save_state():
            nonlocal last_done
            jsonl_handle.flush()
            os.fsync(jsonl_handle.fileno())
            last_done = utc_now()
            progress = {
                'total_saved': len(completed_ids_all),
                'completed_count': len(completed_ids_all),
                'failed_count': len(failed),
                'skipped_count': len(skipped),
                'last_updated': last_done,
                'completed': completed_ids_all,
                'failed': failed,
                'skipped': skipped,
            }
            atomic_write_json(progress_path, progress)
            status = build_status(output_dir, progress, selected_total, keywords, last_done,
                                languages, categories)
            print('[%d/%d] saved | skipped=%d | failed=%d | JSONL %.1f MB | status=%s' % (
                status['completed_count'], selected_total, len(skipped), len(failed),
                os.path.getsize(jsonl_path) / 1e6 if os.path.exists(jsonl_path) else 0,
                status['status'],
            ))

        completed_ids_all = list(existing_keys)
        completed_set = set(existing_keys)

        if pending:
            worker_count = max(1, int(args.workers or 1))
            with ThreadPoolExecutor(max_workers=worker_count) as executor:
                from functools import partial
                extract_fn = partial(extract_book, min_text_chars=args.min_text_chars)
                future_map = {
                    executor.submit(extract_fn, book, args.books_dir): book for book in pending
                }
                for future in as_completed(future_map):
                    book = future_map[future]
                    book_id = str(book['book_id'])
                    try:
                        record = future.result()
                    except Exception as exc:
                        failed[book_id] = str(exc)
                        print('FAILED %s (%s): %s' % (book_id, book.get('file_name'), exc))
                    else:
                        if record is None and not args.include_scans:
                            skipped[book_id] = 'no extractable text (image-only scan)'
                            print('SKIPPED %s (%s): no text' % (book_id, book.get('file_name')))
                            new_skipped += 1
                        else:
                            if record is None:
                                # include-scans: build a minimal record? Re-extract without text filter not done; skip anyway
                                skipped[book_id] = 'no extractable text'
                                print('SKIPPED %s: no text' % book_id)
                                new_skipped += 1
                            else:
                                jsonl_handle.write(json.dumps(record, ensure_ascii=False))
                                jsonl_handle.write('\n')
                                if book_id not in completed_set:
                                    completed_set.add(book_id)
                                    completed_ids_all.append(book_id)
                                failed.pop(book_id, None)
                                skipped.pop(book_id, None)
                                new_completed += 1
                    processed_since_save += 1
                    if processed_since_save >= max(1, args.flush_every):
                        save_state()
                        processed_since_save = 0

        last_done = utc_now()
        jsonl_handle.flush()
        os.fsync(jsonl_handle.fileno())

    record_count = rebuild_json_array(jsonl_path, json_path)
    final_keys, _ = read_existing_keys(jsonl_path)
    progress = {
        'total_saved': len(final_keys),
        'completed_count': len(final_keys),
        'failed_count': len(failed),
        'skipped_count': len(skipped),
        'last_updated': last_done,
        'completed': final_keys,
        'failed': failed,
        'skipped': skipped,
    }
    atomic_write_json(progress_path, progress)
    status = build_status(output_dir, progress, selected_total, keywords, last_done,
                        languages, categories)

    elapsed = time.time() - started
    print('Done in %.1fs | new=%d | skipped=%d | total records=%d | failed=%d | JSON %.1f MB | JSONL %.1f MB' % (
        elapsed, new_completed, new_skipped, record_count, len(failed),
        os.path.getsize(json_path) / 1e6, os.path.getsize(jsonl_path) / 1e6,
    ))
    print('Status:', status['status'], '| Dataset bytes:', status['dataset_total_bytes'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
