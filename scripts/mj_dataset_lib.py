#!/usr/bin/env python3
"""Shared helpers for the Maktaba Jibreel dataset builders.

Extracted from build_fatawa_fiqh_dataset.py / build_hadith_dataset.py so every
dataset folder uses the same record schema, extraction logic, progress file and
status file. Standard library only.
"""

import json
import os
import sqlite3
import time
from datetime import datetime, timezone

MIN_TEXT_CHARS = 5000  # below this a book is an image-only (عکسی) scan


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


def replace_with_retry(src, dst, attempts=12, delay=0.25):
    """os.replace with retries (Windows antivirus / indexer can hold a lock)."""
    last_error = None
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except OSError as exc:
            last_error = exc
            time.sleep(delay)
    raise last_error


def atomic_write_json(path, data, indent=2):
    tmp_path = path + '.tmp'
    with open(tmp_path, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=indent)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    replace_with_retry(tmp_path, path)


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
    """Non-empty pages in reading order, rows grouped by page number."""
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


def extract_book(book_meta, books_dir):
    """Extract one .mjbz file into the standard Maktaba Jibreel record."""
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
                v = str(value).strip() if value is not None else ''
                info[k] = v
        except Exception:
            info = {}

        title = info.get('Name') or book_meta.get('book_title') or ''
        author = info.get('ANAME') or book_meta.get('author') or ''
        publisher = info.get('PNAME') or book_meta.get('publisher') or ''
        language = info.get('Language') or book_meta.get('language') or 'ur'
        pdf_filename = info.get('PDF') or book_meta.get('pdf_filename') or ''
        try:
            page_count = int(info.get('PageCount') or book_meta.get('page_count') or 0)
        except (TypeError, ValueError):
            page_count = 0

        categories = read_categories(cur)
        leaf_id = info.get('MJCN') or 0
        path = category_path_for(categories, leaf_id)
        if not path:
            path = [p for p in str(book_meta.get('category_path') or '').split('/') if p]

        toc = extract_toc(cur, pdf_filename)
        pages = extract_pages(cur)
        text_length = sum(len(p['text']) for p in pages)

        return {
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
            'extracted_at': utc_now(),
        }
    finally:
        if con is not None:
            con.close()


def load_books(catalog_path, where_sql=None, params=()):
    """Load book metadata rows from the catalogue, sorted by numeric id."""
    con = sqlite3.connect('file:%s?mode=ro' % catalog_path.replace('\\', '/'), uri=True)
    try:
        sql = ('SELECT book_id, file_name, book_title, author, publisher, language, '
               'page_count, pdf_filename, category_path FROM books')
        if where_sql:
            sql += ' WHERE ' + where_sql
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


def load_all_books(catalog_path):
    return load_books(catalog_path)


def read_existing_keys(jsonl_path):
    keys = []
    seen = set()
    if not os.path.isfile(jsonl_path):
        return keys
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
    return keys


def rebuild_json_array(jsonl_path, json_path):
    """Stream a deduplicated JSON array out of the JSONL file."""
    tmp_path = json_path + '.tmp'
    written = 0
    seen = set()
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
            key = str(rec.get('key') or rec.get('id') or '')
            if key:
                if key in seen:
                    continue
                seen.add(key)
            if written:
                dst.write(',\n')
            dst.write(json.dumps(rec, ensure_ascii=False))
            written += 1
        dst.write('\n]\n')
        dst.flush()
        os.fsync(dst.fileno())
    replace_with_retry(tmp_path, json_path)
    return written


def file_stats(output_dir, dataset_names):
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
        if name in dataset_names:
            dataset_bytes += size
    return files_bytes, files_human, dataset_bytes


def build_status(output_dir, progress, selected_total, rules, last_done, meta):
    """Write the standard status.json for a dataset folder."""
    dataset_names = meta['dataset_files']
    files_bytes, files_human, dataset_bytes = file_stats(output_dir, dataset_names)
    completed_count = int(progress.get('completed_count', 0))
    failed_count = int(progress.get('failed_count', 0))
    skipped_count = int(progress.get('skipped_count', 0))
    done = completed_count + failed_count + skipped_count >= selected_total
    status = {
        'folder': os.path.basename(output_dir),
        'institution': 'Maktaba Jibreel Digital Library',
        'location': 'Local .mjbz library (books/)',
        'website': '',
        'languages': meta.get('languages', ['ur']),
        'script': meta['script'],
        'dataset': meta['dataset'],
        'status': 'completed' if done else 'in_progress',
        'has_been_run': True,
        'is_done': done,
        'last_done_date': last_done,
        'completed_count': completed_count,
        'failed_count': failed_count,
        'skipped_count': skipped_count,
        'discovered_count': selected_total,
        'estimated_total_count': selected_total,
        'remaining_count': max(0, selected_total - completed_count - failed_count - skipped_count),
        'has_json': os.path.isfile(os.path.join(output_dir, meta['json_name'])),
        'has_jsonl': os.path.isfile(os.path.join(output_dir, meta['jsonl_name'])),
        'dataset_total_bytes': dataset_bytes,
        'dataset_total_human': human_size(dataset_bytes),
        'rules': rules,
        'categories': meta.get('categories', []),
        'files_bytes': files_bytes,
        'files_human': files_human,
        'manifest': os.path.join('..', 'datasets_manifest.json'),
        'notes': meta.get('notes', ''),
    }
    atomic_write_json(os.path.join(output_dir, 'status.json'), status)
    return status
