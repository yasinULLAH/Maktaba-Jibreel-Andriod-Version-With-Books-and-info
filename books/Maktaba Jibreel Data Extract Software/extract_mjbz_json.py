import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import html
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time


if getattr(sys, 'frozen', False):
    # PyInstaller build: keep settings/output next to the .exe instead of the temp bundle
    SCRIPT_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MJBZ_DIR = os.path.dirname(SCRIPT_DIR)
DEFAULT_OUTPUT_DIR = SCRIPT_DIR
INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
RESERVED_WIN_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    *(f'COM{i}' for i in range(1, 10)),
    *(f'LPT{i}' for i in range(1, 10)),
}


def sanitize_filename(name, fallback='untitled', max_len=140):
    cleaned = INVALID_WIN_CHARS.sub(' ', str(name or '')).strip().strip('.')
    cleaned = re.sub(r'\s+', ' ', cleaned)
    if not cleaned:
        cleaned = fallback
    if cleaned.upper() in RESERVED_WIN_NAMES:
        cleaned = f'_{cleaned}'
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(' .')
    return cleaned or fallback


def open_mjbz_readonly(db_path):
    try:
        return sqlite3.connect(
            f'{Path(db_path).as_uri()}?mode=ro&immutable=1',
            uri=True,
            check_same_thread=False,
        )
    except Exception:
        return sqlite3.connect(db_path, check_same_thread=False)


def discover_mjbz_files(input_dir):
    if not os.path.isdir(input_dir):
        return []
    files = []
    for entry in os.scandir(input_dir):
        if not entry.is_file():
            continue
        name = entry.name
        if name.endswith('.mjbz') or name.replace('.mjbz', '').isdigit():
            files.append(entry.path)
    files.sort(key=lambda p: (
        int(os.path.basename(p).replace('.mjbz', ''))
        if os.path.basename(p).replace('.mjbz', '').isdigit()
        else float('inf'),
        os.path.basename(p),
    ))
    return files


def _safe_int(val, default=0):
    try:
        return int(str(val).strip())
    except Exception:
        return default


def _extract_ordered_categories(cur):
    try:
        rows = cur.execute('SELECT MJCN, Name, P_MJCN, SortKey FROM Category').fetchall()
        if not rows:
            return [], []
        by_id = {_safe_int(r[0]): r for r in rows}
        children_map = {}
        roots = []
        for r in rows:
            parent_id = _safe_int(r[2])
            if parent_id == 0 or parent_id not in by_id or parent_id == _safe_int(r[0]):
                roots.append(r)
            else:
                children_map.setdefault(parent_id, []).append(r)

        ordered_rows = []
        visited = set()

        def walk(node):
            nid = _safe_int(node[0])
            if nid in visited:
                return
            visited.add(nid)
            ordered_rows.append(node)
            kids = sorted(children_map.get(nid, []), key=lambda x: (_safe_int(x[3]), _safe_int(x[0])))
            for k in kids:
                walk(k)

        for root in sorted(roots, key=lambda x: (_safe_int(x[3]), _safe_int(x[0]))):
            walk(root)
        for r in rows:
            if _safe_int(r[0]) not in visited:
                walk(r)

        names = []
        nodes = []
        for r in ordered_rows:
            name = str(r[1]).strip() if r[1] is not None else ''
            if name:
                names.append(name)
                nodes.append({
                    'mjcn': _safe_int(r[0]),
                    'name': name,
                    'p_mjcn': _safe_int(r[2]),
                    'sort_key': _safe_int(r[3]),
                })
        return names, nodes
    except Exception:
        try:
            names = [
                str(r[0]).strip()
                for r in cur.execute('SELECT Name FROM Category')
                if r[0] is not None and str(r[0]).strip()
            ]
            return names, []
        except Exception:
            return [], []


def _extract_toc_rows(cur, pdf_filename, include_toc_ids=False):
    toc_entries = []
    anchor_prefix = f'../PDF/{pdf_filename}#page=' if pdf_filename else '#page='
    try:
        rows = cur.execute('SELECT * FROM Title ORDER BY SortKey, TitleID').fetchall()
    except Exception:
        try:
            rows = cur.execute('SELECT * FROM Title').fetchall()
        except Exception:
            rows = []

    for line in rows:
        if len(line) >= 3:
            heading_text = str(line[1]).strip() if line[1] is not None else ''
            page_num = str(line[2]).strip() if line[2] is not None else '1'
        elif len(line) == 2:
            heading_text = str(line[0]).strip() if line[0] is not None else ''
            page_num = str(line[1]).strip() if line[1] is not None else '1'
        else:
            continue

        if heading_text:
            entry = {
                'heading': heading_text,
                'page': page_num,
                'pdf_anchor': f'{anchor_prefix}{page_num}',
            }
            if include_toc_ids and len(line) >= 5:
                entry['title_id'] = _safe_int(line[0])
                entry['parent_id'] = _safe_int(line[3])
                entry['sort_key'] = _safe_int(line[4])
            toc_entries.append(entry)
    return toc_entries


def _fetch_content_rows(cur):
    grouped = {}
    order = []
    try:
        cursor = cur.execute('SELECT ContentID, PageNo, ContentF, ContentP FROM Content ORDER BY PageNo, ContentID')
    except Exception:
        try:
            cursor = cur.execute('SELECT * FROM Content')
        except Exception:
            return []

    for line in cursor:
        if len(line) < 4:
            continue
        cid = _safe_int(line[0])
        page = _safe_int(line[1])
        text_f = str(line[2]) if line[2] is not None else ''
        text_p = str(line[3]) if line[3] is not None else ''
        body = text_p if text_p.strip() else text_f
        if page not in grouped:
            grouped[page] = {
                'content_id': cid,
                'page': page,
                'parts': [body],
                'parts_f': [text_f],
            }
            order.append(page)
        else:
            if body:
                grouped[page]['parts'].append(body)
            if text_f:
                grouped[page]['parts_f'].append(text_f)

    return [
        {
            'content_id': grouped[p]['content_id'],
            'page': p,
            'text': '\n'.join(part for part in grouped[p]['parts'] if part),
            'text_plain': '\n'.join(part for part in grouped[p]['parts_f'] if part),
        }
        for p in order
    ]


def extract_mjbz_data(db_path, include_content=False, include_toc_ids=False):
    filename = os.path.basename(db_path)
    book_id = filename[:-5] if filename.endswith('.mjbz') else filename
    book_data = {
        'book_id': book_id,
        'file_name': filename,
        'file_path': os.path.abspath(db_path),
    }

    con = None
    try:
        con = open_mjbz_readonly(db_path)
        cur = con.cursor()

        info_dict = {}
        try:
            for row in cur.execute('SELECT * FROM Information'):
                if len(row) >= 2:
                    key = str(row[0]).strip() if row[0] is not None else ''
                    val = str(row[1]).strip() if row[1] is not None else ''
                    info_dict[key] = val
        except Exception as e:
            print(f'Warning extracting Information table from {db_path}: {e}')

        book_title = info_dict.get('Name', '')
        pdf_filename = info_dict.get('PDF', '')

        if not book_title and len(info_dict) > 7:
            book_title = list(info_dict.values())[7]
        if not pdf_filename and len(info_dict) > 11:
            pdf_filename = list(info_dict.values())[11]

        categories, category_nodes = _extract_ordered_categories(cur)
        category_path = '/'.join(categories)
        toc_entries = _extract_toc_rows(cur, pdf_filename, include_toc_ids=include_toc_ids)

        has_text = False
        pages = None
        if include_content:
            pages = _fetch_content_rows(cur)
            has_text = any(p['text'].strip() for p in pages)
        else:
            try:
                has_text = cur.execute(
                    "SELECT 1 FROM Content WHERE length(trim(coalesce(ContentP,'')))>0 OR length(trim(coalesce(ContentF,'')))>0 LIMIT 1"
                ).fetchone() is not None
            except Exception:
                has_text = False

        book_data.update({
            'book_title': book_title,
            'author': info_dict.get('ANAME', ''),
            'publisher': info_dict.get('PNAME', ''),
            'language': info_dict.get('Language', ''),
            'page_count': _safe_int(info_dict.get('PageCount', 0)),
            'description': info_dict.get('Description', ''),
            'version': info_dict.get('Version', ''),
            'pdf_filename': pdf_filename,
            'has_text': has_text,
            'categories': categories,
            'category_path': category_path,
            'category_nodes': category_nodes,
            'table_of_contents': toc_entries,
            'total_headings': len(toc_entries),
            'raw_information': info_dict,
        })
        if include_content:
            book_data['pages'] = pages or []
            book_data['total_content_pages'] = len(book_data['pages'])
        return book_data
    except Exception as e:
        print(f'Error processing database {db_path}: {e}')
        return None
    finally:
        if con is not None:
            con.close()


def extract_book_pages(db_path):
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        return _fetch_content_rows(con.cursor())
    finally:
        if con is not None:
            con.close()


def extract_book_toc_with_ids(db_path, pdf_filename=''):
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        return _extract_toc_rows(con.cursor(), pdf_filename, include_toc_ids=True)
    finally:
        if con is not None:
            con.close()


def run_readonly_sql(db_path, sql_query, max_rows=500):
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        con.execute('PRAGMA query_only = ON')
        cur = con.cursor()
        cur.execute(sql_query)
        columns = [desc[0] for desc in cur.description] if cur.description else []
        rows = cur.fetchmany(max_rows)
        return columns, rows
    finally:
        if con is not None:
            con.close()


def load_library(
    input_dir,
    workers=None,
    include_content=False,
    include_toc_ids=False,
    progress_cb=None,
    cancel_event=None,
):
    mjbz_files = discover_mjbz_files(input_dir)
    total = len(mjbz_files)
    if total == 0:
        return []

    worker_count = workers or min(32, (os.cpu_count() or 4) * 2)
    results = [None] * total
    completed = 0

    executor = ThreadPoolExecutor(max_workers=worker_count)
    try:
        future_map = {
            executor.submit(extract_mjbz_data, path, include_content, include_toc_ids): idx
            for idx, path in enumerate(mjbz_files)
        }
        for future in as_completed(future_map):
            if cancel_event is not None and cancel_event.is_set():
                break
            idx = future_map[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                print(f'Error loading {mjbz_files[idx]}: {e}')
            completed += 1
            if progress_cb is not None:
                progress_cb(completed, total)
    finally:
        executor.shutdown(wait=True, cancel_futures=True)

    return [item for item in results if item is not None]


def filter_books(books, keywords=None, scope='all', match_all=False):
    if not keywords:
        return list(books)
    terms = [kw.strip().lower() for kw in keywords if kw and kw.strip()]
    if not terms:
        return list(books)

    matched = []
    for book in books:
        if scope == 'categories':
            haystack = f"{book.get('category_path', '')} {' '.join(book.get('categories', []))}".lower()
        elif scope == 'title':
            haystack = book.get('book_title', '').lower()
        elif scope == 'author':
            haystack = book.get('author', '').lower()
        else:
            haystack = ' '.join([
                book.get('book_id', ''),
                book.get('book_title', ''),
                book.get('author', ''),
                book.get('publisher', ''),
                book.get('category_path', ''),
                book.get('pdf_filename', ''),
            ]).lower()

        check = all(t in haystack for t in terms) if match_all else any(t in haystack for t in terms)
        if check:
            matched.append(book)
    return matched


def _strip_internal_fields(book):
    excluded = {'file_path', 'category_nodes', 'has_text'}
    return {k: v for k, v in book.items() if k not in excluded}


def export_json_bundle(books, output_dir, compact=False, write_metadata=True, write_manifest=True):
    os.makedirs(output_dir, exist_ok=True)
    serializable = [_strip_internal_fields(b) for b in books]

    dump_kwargs = {'ensure_ascii': False}
    if compact:
        dump_kwargs['separators'] = (',', ':')
    else:
        dump_kwargs['indent'] = 2

    metadata_path = None
    if write_metadata:
        metadata_path = os.path.join(output_dir, 'metadata.json')
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(serializable, f, **dump_kwargs)

    manifest_path = None
    if write_manifest:
        unique_categories = sorted(
            {cat for book in serializable for cat in book.get('categories', [])}
        )
        manifest_data = {
            'dataset_name': 'Maktaba Jibreel Library',
            'total_books': len(serializable),
            'total_indexed_headings': sum(b.get('total_headings', 0) for b in serializable),
            'categories': unique_categories,
            'books_manifest': [
                {
                    'book_id': b['book_id'],
                    'file_name': b['file_name'],
                    'book_title': b['book_title'],
                    'author': b.get('author', ''),
                    'publisher': b.get('publisher', ''),
                    'language': b.get('language', ''),
                    'page_count': b.get('page_count', 0),
                    'pdf_filename': b['pdf_filename'],
                    'category_path': b['category_path'],
                    'headings_count': b['total_headings'],
                }
                for b in serializable
            ],
        }
        manifest_path = os.path.join(output_dir, 'manifest.json')
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest_data, f, **dump_kwargs)

    return metadata_path, manifest_path


def export_jsonl(books, output_path):
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        for book in books:
            f.write(json.dumps(_strip_internal_fields(book), ensure_ascii=False))
            f.write('\n')
    return output_path


def export_csv(books, output_dir, include_toc=True):
    os.makedirs(output_dir, exist_ok=True)
    summary_path = os.path.join(output_dir, 'books_summary.csv')
    with open(summary_path, 'w', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            'book_id', 'file_name', 'book_title', 'author', 'publisher',
            'language', 'page_count', 'total_headings', 'has_text',
            'pdf_filename', 'category_path', 'description',
        ])
        for b in books:
            writer.writerow([
                b.get('book_id', ''),
                b.get('file_name', ''),
                b.get('book_title', ''),
                b.get('author', ''),
                b.get('publisher', ''),
                b.get('language', ''),
                b.get('page_count', 0),
                b.get('total_headings', 0),
                b.get('has_text', False),
                b.get('pdf_filename', ''),
                b.get('category_path', ''),
                b.get('description', ''),
            ])

    toc_path = None
    if include_toc:
        toc_path = os.path.join(output_dir, 'toc_index.csv')
        with open(toc_path, 'w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'book_id', 'book_title', 'category_path',
                'heading', 'page', 'pdf_filename', 'pdf_anchor',
            ])
            for b in books:
                bid = b.get('book_id', '')
                title = b.get('book_title', '')
                cat_path = b.get('category_path', '')
                pdf_name = b.get('pdf_filename', '')
                for entry in b.get('table_of_contents', []):
                    writer.writerow([
                        bid,
                        title,
                        cat_path,
                        entry.get('heading', ''),
                        entry.get('page', ''),
                        pdf_name,
                        entry.get('pdf_anchor', ''),
                    ])

    return summary_path, toc_path


def export_text_books(
    books,
    output_dir,
    fmt='md',
    nested_folders=True,
    skip_empty=True,
    progress_cb=None,
    cancel_event=None,
):
    os.makedirs(output_dir, exist_ok=True)
    ext = 'md' if fmt == 'md' else 'txt'
    written = 0
    skipped = 0
    errors = []
    total = len(books)

    for idx, book in enumerate(books, 1):
        if cancel_event is not None and cancel_event.is_set():
            break

        db_path = book.get('file_path', '')
        pages = book.get('pages')
        if pages is None and db_path and os.path.isfile(db_path):
            pages = extract_book_pages(db_path)
        pages = pages or []

        non_empty_pages = [p for p in pages if p.get('text', '').strip()]
        if skip_empty and not non_empty_pages:
            skipped += 1
            if progress_cb:
                progress_cb(idx, total)
            continue

        categories = book.get('categories', [])
        if nested_folders and categories:
            rel_parts = [sanitize_filename(cat, fallback='Uncategorized', max_len=80) for cat in categories]
            target_dir = os.path.join(output_dir, *rel_parts)
        else:
            target_dir = output_dir

        book_title = book.get('book_title', '') or book.get('book_id', 'book')
        safe_name = sanitize_filename(book_title, fallback=book.get('book_id', 'book'))
        file_path = os.path.join(target_dir, f'{safe_name}.{ext}')
        if os.path.exists(file_path):
            file_path = os.path.join(target_dir, f"{safe_name}_{book.get('book_id', '')}.{ext}")

        try:
            os.makedirs(target_dir, exist_ok=True)
            with open(file_path, 'w', encoding='utf-8') as f:
                if ext == 'md':
                    f.write(f'# {book_title}\n\n')
                    f.write(f"- **Book ID:** {book.get('book_id', '')}\n")
                    if book.get('author'):
                        f.write(f"- **Author:** {book.get('author')}\n")
                    if book.get('publisher'):
                        f.write(f"- **Publisher:** {book.get('publisher')}\n")
                    if book.get('category_path'):
                        f.write(f"- **Category:** {book.get('category_path')}\n")
                    if book.get('pdf_filename'):
                        f.write(f"- **PDF:** {book.get('pdf_filename')}\n")
                    f.write('\n---\n\n')
                    for p in non_empty_pages:
                        f.write(f"## Page {p['page']}\n\n{p['text'].strip()}\n\n")
                else:
                    f.write(f'{book_title}\n')
                    f.write(f"Author: {book.get('author', '')}\n")
                    f.write(f"Publisher: {book.get('publisher', '')}\n")
                    f.write(f"Category: {book.get('category_path', '')}\n")
                    f.write('=' * 64 + '\n\n')
                    for p in non_empty_pages:
                        f.write(f"--- Page {p['page']} ---\n{p['text'].strip()}\n\n")
            written += 1
        except Exception as e:
            errors.append(f'{file_path}: {e}')

        if progress_cb:
            progress_cb(idx, total)

    return {'written': written, 'skipped': skipped, 'errors': errors}


def export_html_folders(
    books,
    output_dir,
    nested_folders=True,
    link_style='styled',
    include_no_pdf=False,
    pdf_base='../PDF/',
    progress_cb=None,
    cancel_event=None,
):
    os.makedirs(output_dir, exist_ok=True)
    written = 0
    skipped = 0
    errors = []
    total = len(books)
    base_prefix = pdf_base.rstrip('/') + '/' if pdf_base else ''

    for idx, book in enumerate(books, 1):
        if cancel_event is not None and cancel_event.is_set():
            break

        pdf_file = book.get('pdf_filename', '').strip()
        categories = book.get('categories', [])
        if not include_no_pdf and (not pdf_file or not categories):
            skipped += 1
            if progress_cb:
                progress_cb(idx, total)
            continue

        if nested_folders and categories:
            rel_parts = [sanitize_filename(cat, fallback='Uncategorized', max_len=80) for cat in categories]
            target_dir = os.path.join(output_dir, *rel_parts)
        else:
            target_dir = os.path.join(output_dir, 'html_books')

        book_title = book.get('book_title', '') or book.get('book_id', 'book')
        safe_name = sanitize_filename(book_title, fallback=book.get('book_id', 'book'))
        file_path = os.path.join(target_dir, f'{safe_name}.html')
        if os.path.exists(file_path):
            file_path = os.path.join(target_dir, f"{safe_name}_{book.get('book_id', '')}.html")

        try:
            os.makedirs(target_dir, exist_ok=True)
            toc = book.get('table_of_contents', [])
            with open(file_path, 'w', encoding='utf-8') as f:
                if link_style == 'styled':
                    esc_title = html.escape(book_title)
                    esc_author = html.escape(book.get('author', ''))
                    esc_cat = html.escape(book.get('category_path', ''))
                    f.write(
                        '<!DOCTYPE html>\n<html lang="ur" dir="rtl">\n<head>\n'
                        '<meta charset="utf-8">\n'
                        f'<title>{esc_title}</title>\n'
                        '<style>body{font-family:Segoe UI,Tahoma,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;line-height:1.8;background:#f8fafc;color:#1e293b}'
                        '.meta{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:16px;margin-bottom:20px}'
                        'a{display:block;padding:6px 10px;text-decoration:none;color:#0f172a;border-bottom:1px solid #e2e8f0}'
                        'a:hover{background:#e0f2fe}</style>\n'
                        f'</head>\n<body>\n<div class="meta"><h1>{esc_title}</h1>'
                        f'<p><strong>Author:</strong> {esc_author} | <strong>Category:</strong> {esc_cat} | <strong>PDF:</strong> {html.escape(pdf_file)}</p></div>\n'
                    )
                    for item in toc:
                        heading = html.escape(item.get('heading', '').replace('\n', ' ').replace('\r', ''))
                        page = html.escape(str(item.get('page', '1')).replace('\n', '').replace('\r', ''))
                        href = f"{html.escape(base_prefix + pdf_file)}#page={page}" if pdf_file else f"#page={page}"
                        f.write(f'<a href="{href}">{heading} (صفحہ: {page})</a>\n')
                    f.write('</body>\n</html>\n')
                else:
                    for item in toc:
                        heading = item.get('heading', '').replace('\n', '').replace('\r', '')
                        page = str(item.get('page', '1')).replace('\n', '').replace('\r', '')
                        href = f'{base_prefix}{pdf_file}#page={page}' if pdf_file else f'#page={page}'
                        if link_style == 'with_book_page':
                            label = f'{heading} :: {book_title} صفحہ: {page}'
                        else:
                            label = heading
                        f.write(f'<a href="{href}">{label}</a>\n')
            written += 1
        except Exception as e:
            errors.append(f'{file_path}: {e}')

        if progress_cb:
            progress_cb(idx, total)

    return {'written': written, 'skipped': skipped, 'errors': errors}


def preview_matching_pdfs(books, pdf_source_dir, keywords, scope='categories', match_all=False):
    matched = filter_books(books, keywords=keywords, scope=scope, match_all=match_all)
    entries = []
    for b in matched:
        pdf_name = b.get('pdf_filename', '').strip()
        src_path = os.path.join(pdf_source_dir, pdf_name) if (pdf_name and pdf_source_dir) else ''
        exists = bool(src_path and os.path.isfile(src_path))
        entries.append({
            'book_id': b.get('book_id', ''),
            'book_title': b.get('book_title', ''),
            'category_path': b.get('category_path', ''),
            'pdf_filename': pdf_name,
            'src_path': src_path,
            'exists': exists,
        })
    return entries


def copy_matching_pdfs(
    books,
    pdf_source_dir,
    dest_dir,
    keywords,
    scope='categories',
    match_all=False,
    organize_by_category=False,
    overwrite=True,
    progress_cb=None,
    cancel_event=None,
):
    os.makedirs(dest_dir, exist_ok=True)
    matches = preview_matching_pdfs(books, pdf_source_dir, keywords, scope=scope, match_all=match_all)
    copied = 0
    skipped_existing = 0
    missing = 0
    no_pdf = 0
    errors = []
    total = len(matches)

    for idx, item in enumerate(matches, 1):
        if cancel_event is not None and cancel_event.is_set():
            break

        pdf_name = item['pdf_filename']
        if not pdf_name:
            no_pdf += 1
        elif not item['exists']:
            missing += 1
        else:
            if organize_by_category and item['category_path']:
                cat_parts = [sanitize_filename(p, max_len=80) for p in item['category_path'].split('/') if p]
                target_folder = os.path.join(dest_dir, *cat_parts)
            else:
                target_folder = dest_dir
            os.makedirs(target_folder, exist_ok=True)
            dst_path = os.path.join(target_folder, os.path.basename(pdf_name))
            if not overwrite and os.path.exists(dst_path):
                skipped_existing += 1
            else:
                try:
                    shutil.copy2(item['src_path'], dst_path)
                    copied += 1
                except Exception as e:
                    errors.append(f'{pdf_name}: {e}')

        if progress_cb:
            progress_cb(idx, total)

    return {
        'total_matched': total,
        'copied': copied,
        'skipped_existing': skipped_existing,
        'missing': missing,
        'no_pdf': no_pdf,
        'errors': errors,
    }


def _search_single_file_content(book, query, case_sensitive=False, compiled_regex=None, cancel_event=None):
    if cancel_event is not None and cancel_event.is_set():
        return []
    db_path = book.get('file_path', '')
    if not db_path or not os.path.isfile(db_path):
        return []

    needle = query if case_sensitive else query.lower()
    hits = []
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        cur = con.cursor()
        for row in cur.execute('SELECT PageNo, ContentF, ContentP FROM Content ORDER BY PageNo, ContentID'):
            if cancel_event is not None and cancel_event.is_set():
                break
            page_no = _safe_int(row[0])
            text_p = str(row[2]) if row[2] is not None else ''
            text_f = str(row[1]) if row[1] is not None else ''
            body = text_p if text_p.strip() else text_f

            match_span = None
            if compiled_regex is not None:
                m = compiled_regex.search(body)
                if m is None and text_f and text_f != body:
                    m = compiled_regex.search(text_f)
                    if m is not None:
                        body = text_f
                if m is not None:
                    match_span = (m.start(), m.end())
            else:
                haystack = body if case_sensitive else body.lower()
                pos = haystack.find(needle)
                if pos == -1 and text_f and text_f != body:
                    haystack_f = text_f if case_sensitive else text_f.lower()
                    pos = haystack_f.find(needle)
                    if pos != -1:
                        body = text_f
                if pos != -1:
                    match_span = (pos, pos + len(query))

            if match_span is not None:
                start = max(0, match_span[0] - 60)
                end = min(len(body), match_span[1] + 100)
                snippet = body[start:end].replace('\r', ' ').replace('\n', ' ').strip()
                pdf_name = book.get('pdf_filename', '')
                hits.append({
                    'book_id': book.get('book_id', ''),
                    'book_title': book.get('book_title', ''),
                    'category_path': book.get('category_path', ''),
                    'page': str(page_no),
                    'snippet': snippet,
                    'pdf_anchor': f'../PDF/{pdf_name}#page={page_no}' if pdf_name else f'#page={page_no}',
                })
                if len(hits) >= 25:
                    break
    except Exception:
        return []
    finally:
        if con is not None:
            con.close()
    return hits


def search_content_across_books(
    books,
    query,
    case_sensitive=False,
    use_regex=False,
    max_results=500,
    workers=None,
    progress_cb=None,
    cancel_event=None,
):
    if not query or not books:
        return []

    compiled_regex = None
    if use_regex:
        flags = 0 if case_sensitive else re.IGNORECASE
        compiled_regex = re.compile(query, flags)

    total = len(books)
    worker_count = workers or min(32, (os.cpu_count() or 4) * 2)
    results = []
    completed = 0

    executor = ThreadPoolExecutor(max_workers=worker_count)
    try:
        futures = [
            executor.submit(
                _search_single_file_content,
                book,
                query,
                case_sensitive,
                compiled_regex,
                cancel_event,
            )
            for book in books
        ]
        for future in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                break
            try:
                hits = future.result()
                if hits:
                    results.extend(hits)
                    if len(results) >= max_results:
                        results = results[:max_results]
                        if cancel_event is not None:
                            cancel_event.set()
                        break
            except Exception:
                pass
            completed += 1
            if progress_cb:
                progress_cb(completed, total)
    finally:
        executor.shutdown(wait=True, cancel_futures=True)

    return results


def audit_library(books, pdf_dir=''):
    issues = []
    title_seen = {}
    pdf_seen = {}
    has_pdf_dir = bool(pdf_dir and os.path.isdir(pdf_dir))

    summary = {
        'total_books': len(books),
        'missing_pdf_field': 0,
        'missing_pdf_on_disk': 0,
        'no_toc_headings': 0,
        'no_content_text': 0,
        'duplicate_titles': 0,
        'duplicate_pdfs': 0,
    }

    for b in books:
        bid = b.get('book_id', '')
        title = b.get('book_title', '').strip()
        pdf_name = b.get('pdf_filename', '').strip()

        if title:
            title_seen.setdefault(title, []).append(bid)
        if pdf_name:
            pdf_seen.setdefault(pdf_name.lower(), []).append(bid)

        if not pdf_name:
            summary['missing_pdf_field'] += 1
            issues.append({
                'book_id': bid,
                'book_title': title,
                'issue_type': 'No PDF Filename',
                'detail': 'Information.PDF is empty',
            })
        elif has_pdf_dir and not os.path.isfile(os.path.join(pdf_dir, pdf_name)):
            summary['missing_pdf_on_disk'] += 1
            issues.append({
                'book_id': bid,
                'book_title': title,
                'issue_type': 'Missing PDF on Disk',
                'detail': pdf_name,
            })

        if b.get('total_headings', 0) == 0:
            summary['no_toc_headings'] += 1
            issues.append({
                'book_id': bid,
                'book_title': title,
                'issue_type': 'Empty TOC',
                'detail': 'Title table has 0 headings',
            })

        if not b.get('has_text', False):
            summary['no_content_text'] += 1
            issues.append({
                'book_id': bid,
                'book_title': title,
                'issue_type': 'No Content Text',
                'detail': 'Content table has no extracted text (PDF-only or empty)',
            })

    for title, ids in title_seen.items():
        if len(ids) > 1:
            summary['duplicate_titles'] += 1
            issues.append({
                'book_id': ', '.join(ids),
                'book_title': title,
                'issue_type': 'Duplicate Title',
                'detail': f'{len(ids)} books share this exact title',
            })

    for pdf_lower, ids in pdf_seen.items():
        if len(ids) > 1:
            summary['duplicate_pdfs'] += 1
            issues.append({
                'book_id': ', '.join(ids),
                'book_title': '',
                'issue_type': 'Shared PDF Filename',
                'detail': f'{pdf_lower} referenced by {len(ids)} books',
            })

    return summary, issues


def generate_metadata_and_manifest(
    input_dir=DEFAULT_MJBZ_DIR,
    output_dir=DEFAULT_OUTPUT_DIR,
    include_content=False,
    include_toc_ids=False,
    compact=False,
    workers=None,
):
    start_time = time.perf_counter()
    books = load_library(
        input_dir=input_dir,
        workers=workers,
        include_content=include_content,
        include_toc_ids=include_toc_ids,
    )
    metadata_path, manifest_path = export_json_bundle(books, output_dir, compact=compact)
    elapsed = time.perf_counter() - start_time
    print(f'Processed {len(books)} files in {elapsed:.2f}s.')
    print(f'Metadata output saved to: {metadata_path}')
    print(f'Manifest output saved to: {manifest_path}')
    return books, metadata_path, manifest_path


def parse_args():
    parser = argparse.ArgumentParser(
        description='Maktaba Jibreel (.mjbz) Fast Batch Data Extractor'
    )
    parser.add_argument('--input-dir', default=DEFAULT_MJBZ_DIR, help='Directory containing .mjbz files')
    parser.add_argument('--output-dir', default=DEFAULT_OUTPUT_DIR, help='Destination output directory')
    parser.add_argument(
        '--mode',
        choices=['json', 'jsonl', 'csv', 'html', 'md', 'txt', 'pdf-copy', 'audit', 'all'],
        default='json',
        help='Extraction mode',
    )
    parser.add_argument('--include-content', action='store_true', help='Include full page text from Content table')
    parser.add_argument('--include-toc-ids', action='store_true', help='Include TitleID, ParentID, SortKey in TOC')
    parser.add_argument('--compact', action='store_true', help='Write minified JSON without indentation')
    parser.add_argument('--keywords', default='', help='Comma-separated keywords for filtering or PDF copy')
    parser.add_argument('--scope', choices=['all', 'categories', 'title', 'author'], default='categories')
    parser.add_argument('--match-all', action='store_true', help='Require all keywords instead of any')
    parser.add_argument('--pdf-dir', default='', help='Source PDF directory for pdf-copy or audit mode')
    parser.add_argument('--nested-html', action='store_true', default=True, help='Nest HTML/MD/TXT files by category')
    parser.add_argument('--flat-html', action='store_true', help='Write all HTML/MD/TXT files into a single folder')
    parser.add_argument('--workers', type=int, default=None, help='Concurrent worker threads')
    return parser.parse_args()


def main():
    args = parse_args()
    start_time = time.perf_counter()
    keywords = [k.strip() for k in args.keywords.split(',') if k.strip()] if args.keywords else None
    include_content = args.include_content and args.mode in ('json', 'jsonl', 'all')

    books = load_library(
        input_dir=args.input_dir,
        workers=args.workers,
        include_content=include_content,
        include_toc_ids=args.include_toc_ids,
    )
    print(f'Loaded {len(books)} .mjbz books from {args.input_dir}')

    if keywords and args.mode != 'pdf-copy':
        books = filter_books(books, keywords=keywords, scope=args.scope, match_all=args.match_all)
        print(f'Filtered down to {len(books)} matching books.')

    if args.mode in ('json', 'all'):
        meta_path, man_path = export_json_bundle(books, args.output_dir, compact=args.compact)
        print(f'JSON saved: {meta_path} & {man_path}')

    if args.mode in ('jsonl', 'all'):
        jsonl_path = export_jsonl(books, os.path.join(args.output_dir, 'books.jsonl'))
        print(f'JSONL saved: {jsonl_path}')

    if args.mode in ('csv', 'all'):
        sum_csv, toc_csv = export_csv(books, args.output_dir, include_toc=True)
        print(f'CSV saved: {sum_csv} & {toc_csv}')

    if args.mode in ('html', 'all'):
        html_out = os.path.join(args.output_dir, 'html_output')
        stats = export_html_folders(
            books,
            html_out,
            nested_folders=not args.flat_html,
            link_style='styled',
        )
        print(f"HTML export: {stats['written']} written, {stats['skipped']} skipped, {len(stats['errors'])} errors")

    if args.mode in ('md', 'txt'):
        out_sub = os.path.join(args.output_dir, f'{args.mode}_books')
        stats = export_text_books(books, out_sub, fmt=args.mode, nested_folders=not args.flat_html)
        print(f"{args.mode.upper()} export: {stats['written']} written, {stats['skipped']} skipped, {len(stats['errors'])} errors")

    if args.mode == 'pdf-copy':
        pdf_keywords = keywords or ['فتاوی', 'فتوی', 'فقہ']
        pdf_dir = args.pdf_dir or os.path.abspath(os.path.join(args.input_dir, '..', 'PDF'))
        dest_dir = os.path.join(args.output_dir, 'fatawa and fiqh books only')
        stats = copy_matching_pdfs(
            books,
            pdf_source_dir=pdf_dir,
            dest_dir=dest_dir,
            keywords=pdf_keywords,
            scope=args.scope,
            match_all=args.match_all,
        )
        print(f"PDF copy: {stats['copied']} copied, {stats['missing']} missing, {stats['no_pdf']} without PDF")

    if args.mode == 'audit':
        summary, issues = audit_library(books, pdf_dir=args.pdf_dir)
        audit_path = os.path.join(args.output_dir, 'library_audit.json')
        with open(audit_path, 'w', encoding='utf-8') as f:
            json.dump({'summary': summary, 'issues': issues}, f, ensure_ascii=False, indent=2)
        print(f'Audit saved to {audit_path}: {summary}')

    elapsed = time.perf_counter() - start_time
    print(f'Finished in {elapsed:.2f}s.')


if __name__ == '__main__':
    main()
