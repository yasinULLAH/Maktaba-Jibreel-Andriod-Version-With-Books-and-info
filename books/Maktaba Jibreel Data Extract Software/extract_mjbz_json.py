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
import time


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

        categories = []
        try:
            categories = [
                str(row[0]).strip()
                for row in cur.execute('SELECT Name FROM Category ORDER BY P_MJCN')
                if row[0] is not None and str(row[0]).strip()
            ]
        except Exception:
            try:
                categories = [
                    str(row[0]).strip()
                    for row in cur.execute('SELECT Name FROM Category')
                    if row[0] is not None and str(row[0]).strip()
                ]
            except Exception as e:
                print(f'Warning extracting Category table from {db_path}: {e}')

        category_path = '/'.join(categories)

        toc_entries = []
        anchor_prefix = f'../PDF/{pdf_filename}#page=' if pdf_filename else '#page='
        try:
            for line in cur.execute('SELECT * FROM Title'):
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
        except Exception as e:
            print(f'Warning extracting Title table from {db_path}: {e}')

        pages = None
        if include_content:
            pages = _fetch_content_rows(cur)

        book_data.update({
            'book_title': book_title,
            'author': info_dict.get('ANAME', ''),
            'publisher': info_dict.get('PNAME', ''),
            'language': info_dict.get('Language', ''),
            'page_count': _safe_int(info_dict.get('PageCount', 0)),
            'description': info_dict.get('Description', ''),
            'version': info_dict.get('Version', ''),
            'pdf_filename': pdf_filename,
            'categories': categories,
            'category_path': category_path,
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


def _fetch_content_rows(cur):
    rows = []
    try:
        for line in cur.execute('SELECT ContentID, PageNo, ContentF, ContentP FROM Content ORDER BY PageNo, ContentID'):
            text_p = str(line[3]) if line[3] is not None else ''
            text_f = str(line[2]) if line[2] is not None else ''
            rows.append({
                'content_id': _safe_int(line[0]),
                'page': _safe_int(line[1]),
                'text': text_p if text_p.strip() else text_f,
                'text_plain': text_f,
            })
    except Exception:
        try:
            for line in cur.execute('SELECT * FROM Content'):
                if len(line) >= 4:
                    text_p = str(line[3]) if line[3] is not None else ''
                    text_f = str(line[2]) if line[2] is not None else ''
                    rows.append({
                        'content_id': _safe_int(line[0]),
                        'page': _safe_int(line[1]),
                        'text': text_p if text_p.strip() else text_f,
                        'text_plain': text_f,
                    })
        except Exception:
            pass
    return rows


def extract_book_pages(db_path):
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        return _fetch_content_rows(con.cursor())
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

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        future_map = {
            executor.submit(extract_mjbz_data, path, include_content, include_toc_ids): idx
            for idx, path in enumerate(mjbz_files)
        }
        for future in as_completed(future_map):
            if cancel_event is not None and cancel_event.is_set():
                for pending in future_map:
                    pending.cancel()
                break
            idx = future_map[future]
            try:
                results[idx] = future.result()
            except Exception as e:
                print(f'Error loading {mjbz_files[idx]}: {e}')
            completed += 1
            if progress_cb is not None:
                progress_cb(completed, total)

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
    return {k: v for k, v in book.items() if k != 'file_path'}


def export_json_bundle(books, output_dir, compact=False):
    os.makedirs(output_dir, exist_ok=True)
    serializable = [_strip_internal_fields(b) for b in books]

    metadata_path = os.path.join(output_dir, 'metadata.json')
    dump_kwargs = {'ensure_ascii': False}
    if compact:
        dump_kwargs['separators'] = (',', ':')
    else:
        dump_kwargs['indent'] = 2

    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(serializable, f, **dump_kwargs)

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
            'language', 'page_count', 'total_headings', 'pdf_filename',
            'category_path', 'description',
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
    progress_cb=None,
    cancel_event=None,
):
    os.makedirs(dest_dir, exist_ok=True)
    matches = preview_matching_pdfs(books, pdf_source_dir, keywords, scope=scope, match_all=match_all)
    copied = 0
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
        'missing': missing,
        'no_pdf': no_pdf,
        'errors': errors,
    }


def _search_single_file_content(book, query, case_sensitive=False):
    db_path = book.get('file_path', '')
    if not db_path or not os.path.isfile(db_path):
        return []

    needle = query if case_sensitive else query.lower()
    hits = []
    con = None
    try:
        con = open_mjbz_readonly(db_path)
        cur = con.cursor()
        for row in cur.execute('SELECT PageNo, ContentF, ContentP FROM Content'):
            page_no = _safe_int(row[0])
            text_p = str(row[2]) if row[2] is not None else ''
            text_f = str(row[1]) if row[1] is not None else ''
            body = text_p if text_p.strip() else text_f
            haystack = body if case_sensitive else body.lower()
            pos = haystack.find(needle)
            if pos == -1 and text_f and text_f != body:
                haystack_f = text_f if case_sensitive else text_f.lower()
                pos = haystack_f.find(needle)
                if pos != -1:
                    body = text_f
            if pos != -1:
                start = max(0, pos - 60)
                end = min(len(body), pos + len(query) + 100)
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
    max_results=500,
    workers=None,
    progress_cb=None,
    cancel_event=None,
):
    if not query or not books:
        return []
    total = len(books)
    worker_count = workers or min(32, (os.cpu_count() or 4) * 2)
    results = []
    completed = 0

    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [
            executor.submit(_search_single_file_content, book, query, case_sensitive)
            for book in books
        ]
        for future in as_completed(futures):
            if cancel_event is not None and cancel_event.is_set():
                for pending in futures:
                    pending.cancel()
                break
            try:
                hits = future.result()
                if hits:
                    results.extend(hits)
                    if len(results) >= max_results:
                        results = results[:max_results]
                        for pending in futures:
                            pending.cancel()
                        break
            except Exception:
                pass
            completed += 1
            if progress_cb:
                progress_cb(completed, total)

    return results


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
        choices=['json', 'jsonl', 'csv', 'html', 'pdf-copy', 'all'],
        default='json',
        help='Extraction mode',
    )
    parser.add_argument('--include-content', action='store_true', help='Include full page text from Content table')
    parser.add_argument('--include-toc-ids', action='store_true', help='Include TitleID, ParentID, SortKey in TOC')
    parser.add_argument('--compact', action='store_true', help='Write minified JSON without indentation')
    parser.add_argument('--keywords', default='', help='Comma-separated keywords for filtering or PDF copy')
    parser.add_argument('--scope', choices=['all', 'categories', 'title', 'author'], default='categories')
    parser.add_argument('--match-all', action='store_true', help='Require all keywords instead of any')
    parser.add_argument('--pdf-dir', default='', help='Source PDF directory for pdf-copy mode')
    parser.add_argument('--nested-html', action='store_true', default=True, help='Nest HTML files by category')
    parser.add_argument('--flat-html', action='store_true', help='Write all HTML files into a single folder')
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

    elapsed = time.perf_counter() - start_time
    print(f'Finished in {elapsed:.2f}s.')


if __name__ == '__main__':
    main()
