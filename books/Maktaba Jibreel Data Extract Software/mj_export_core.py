"""Selective multi-format exporter for Maktaba Jibreel `.mjbz` libraries.

This module powers the *Custom Export* screen of the GUI.  It lets the caller
pick **which books**, **which data sections**, **which metadata fields** and
**which output formats** are produced in one run.

Sections
    information        book level metadata columns
    categories         category path + ordered category node list
    table_of_contents  hierarchical heading/页码 index
    content            full page text from the Content table
    raw_information    untouched Information(Key, Value) dump

Formats
    json, jsonl, csv, tsv, xlsx, sqlite, xml, yaml, html, md, txt, parquet

Only the Python standard library is required.  ``xlsx`` needs ``openpyxl``,
``yaml`` needs ``PyYAML`` and ``parquet`` needs ``pyarrow``; formats whose
dependency is missing report a clear warning instead of crashing.
"""

from __future__ import annotations

import csv
import json
import os
import re
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Iterable, Iterator, Sequence
from xml.sax.saxutils import escape as _xml_escape

from extract_mjbz_json import (
    SCRIPT_DIR,
    export_text_books,
    extract_book_pages,
    sanitize_filename,
)


# ---------------------------------------------------------------------------
# Option definitions shared with the GUI
# ---------------------------------------------------------------------------

#: ``(key, label, default_checked)`` for the book level metadata fields.
FIELD_DEFS = [
    ('book_id', 'Book ID (.mjbz number)', True),
    ('book_title', 'Book Title', True),
    ('author', 'Author (ANAME)', True),
    ('publisher', 'Publisher (PNAME)', True),
    ('language', 'Language', True),
    ('page_count', 'Page Count', True),
    ('description', 'Description', True),
    ('version', 'Version', False),
    ('file_name', 'Database File Name', False),
    ('pdf_filename', 'PDF Filename', True),
    ('category_path', 'Category Path', True),
    ('total_headings', 'TOC Heading Count', False),
]

FIELD_KEYS = [key for key, _, _ in FIELD_DEFS]
DEFAULT_FIELDS = [key for key, _, default in FIELD_DEFS if default]

#: ``(key, label, default_checked)`` for the data sections.
SECTIONS = [
    ('information', 'Information table (selected metadata fields above)', True),
    ('categories', 'Category hierarchy (ordered category list)', True),
    ('table_of_contents', 'Table of Contents (all headings + page numbers)', True),
    ('content', 'Full page text from the Content table (large!)', False),
    ('raw_information', 'Raw Information key/value dump', False),
]

SECTION_KEYS = [key for key, _, _ in SECTIONS]
DEFAULT_SECTIONS = [key for key, _, default in SECTIONS if default]


class _LazyImport:
    """Tiny helper so optional dependencies stay optional."""

    def __init__(self, module_name, attribute=None):
        self.module_name = module_name
        self.attribute = attribute
        self._value = None
        self._failed = False

    def get(self):
        if self._value is not None or self._failed:
            return self._value
        try:
            mod = __import__(self.module_name)
            if self.attribute:
                for part in self.attribute.split('.'):
                    mod = getattr(mod, part)
            self._value = mod
        except Exception:
            self._failed = True
            self._value = None
        return self._value

    def available(self):
        return self.get() is not None


_OPENPYXL = _LazyImport('openpyxl')
_YAML = _LazyImport('yaml')
_PYARROW = _LazyImport('pyarrow')

#: ``(id, label, extension, dependency_module_or_None, description)``
FORMATS = [
    ('csv', 'CSV (books + TOC + pages + categories, Excel safe)', 'csv', None,
     'One UTF-8 BOM comma separated file per table.'),
    ('tsv', 'TSV (tab separated tables)', 'tsv', None,
     'Same tables as CSV but tab delimited.'),
    ('json', 'JSON (array of book objects)', 'json', None,
     'Readable, indented or compact JSON. One file per book is optional.'),
    ('jsonl', 'JSON Lines / NDJSON (1 book per line)', 'jsonl', None,
     'Best format for LLM / RAG ingestion and streaming.'),
    ('xlsx', 'Excel workbook (.xlsx, multi-sheet)', 'xlsx', 'openpyxl',
     'Sheets: Books, TOC, Pages, Categories, RawInformation.'),
    ('sqlite', 'SQLite database (.db, relational tables)', 'db', None,
     'Query with SQL afterwards; nested values stored as JSON text.'),
    ('xml', 'XML (nested <library><book> document)', 'xml', None,
     'XML escaped, hierarchy preserved.'),
    ('yaml', 'YAML (multi-document stream)', 'yaml', 'yaml',
     'Human friendly nested data.'),
    ('html', 'HTML (searchable book pages)', 'html', None,
     'Styled RTL pages with metadata, TOC and optional page text.'),
    ('md', 'Markdown books (one .md per book)', 'md', None,
     'Metadata header + "## Page N" sections, optional category folders.'),
    ('txt', 'Plain text books (one .txt per book)', 'txt', None,
     'Same content as Markdown, UTF-8 plain text.'),
    ('parquet', 'Parquet (columnar analytics)', 'parquet', 'pyarrow',
     'Requires the pyarrow package; flat book table plus optional tables.'),
]

FORMAT_IDS = [f[0] for f in FORMATS]
FORMAT_LABELS = {f[0]: f[1] for f in FORMATS}


def missing_dependency(fmt_id):
    """Return the module name a format needs but cannot import, else ``''``."""
    for fid, _label, _ext, dep, _desc in FORMATS:
        if fid == fmt_id and dep:
            mod = {'openpyxl': _OPENPYXL, 'yaml': _YAML, 'pyarrow': _PYARROW}.get(dep)
            if mod is not None and not mod.available():
                return dep
    return ''


# ---------------------------------------------------------------------------
# Options container
# ---------------------------------------------------------------------------

@dataclass
class ExportOptions:
    output_dir: str = SCRIPT_DIR
    subfolder: str = ''
    sections: set = field(default_factory=lambda: set(DEFAULT_SECTIONS))
    fields: set = field(default_factory=lambda: set(DEFAULT_FIELDS))
    formats: set = field(default_factory=lambda: {'json'})
    include_internal: bool = False
    one_file_per_book: bool = False
    compact: bool = False
    nested_folders: bool = True
    overwrite: bool = True
    pdf_link_base: str = '../PDF/'

    def target_dir(self):
        root = self.output_dir or SCRIPT_DIR
        if self.subfolder:
            parts = [p for p in re.split(r'[\\/]+', self.subfolder) if p and p not in ('.', '..')]
            root = os.path.join(root, *[sanitize_filename(p, max_len=60) for p in parts])
        return root


# ---------------------------------------------------------------------------
# Record building
# ---------------------------------------------------------------------------

def _safe_int(value, default=0):
    try:
        return int(str(value).strip())
    except Exception:
        return default


def _book_pages(book):
    pages = book.get('pages')
    if pages is None:
        path = book.get('file_path', '')
        pages = extract_book_pages(path) if path and os.path.isfile(path) else []
    return pages or []


def get_field_value(book, key):
    if key == 'category_path':
        cats = book.get('categories') or []
        return book.get('category_path', '') or ' / '.join(cats)
    if key == 'total_headings':
        toc = book.get('table_of_contents')
        if toc is not None:
            return len(toc)
        return _safe_int(book.get('total_headings', 0))
    if key == 'page_count':
        return _safe_int(book.get('page_count', 0))
    value = book.get(key, '')
    return '' if value is None else value


def build_record(book, options):
    """Build one nested export record honouring section/field choices."""
    rec = {}

    if 'information' in options.sections:
        for key in FIELD_KEYS:
            if key in options.fields:
                rec[key] = get_field_value(book, key)

    if 'categories' in options.sections:
        rec['categories'] = list(book.get('categories') or [])
        if options.include_internal:
            rec['category_nodes'] = list(book.get('category_nodes') or [])

    if 'table_of_contents' in options.sections:
        toc = list(book.get('table_of_contents') or [])
        rec['table_of_contents'] = toc
        rec.setdefault('total_headings', len(toc))

    if 'content' in options.sections:
        pages = []
        for page in _book_pages(book):
            entry = {
                'page': _safe_int(page.get('page', 0)),
                'content_id': _safe_int(page.get('content_id', 0)),
                'text': page.get('text', '') or '',
            }
            if options.include_internal:
                entry['text_plain'] = page.get('text_plain', '') or ''
            pages.append(entry)
        rec['pages'] = pages
        rec['total_content_pages'] = len(pages)

    if 'raw_information' in options.sections:
        rec['raw_information'] = dict(book.get('raw_information') or {})

    if options.include_internal:
        rec.setdefault('file_name', book.get('file_name', ''))
        rec['file_path'] = book.get('file_path', '')
        rec['has_text'] = bool(book.get('has_text'))

    return rec


def _iter_records(books, options, progress_cb=None, cancel_event=None, stage='Preparing data'):
    total = len(books)
    for idx, book in enumerate(books, 1):
        if cancel_event is not None and cancel_event.is_set():
            break
        if progress_cb is not None:
            progress_cb(idx, total, stage)
        yield book, build_record(book, options)


# ---------------------------------------------------------------------------
# Flat table helpers (CSV / TSV / XLSX / SQLite / Parquet)
# ---------------------------------------------------------------------------

def book_columns(options):
    cols = []
    if 'information' in options.sections:
        for key in FIELD_KEYS:
            if key in options.fields:
                cols.append(key)
    if 'book_id' not in cols:
        cols.insert(0, 'book_id')
    if 'categories' in options.sections:
        cols.append('categories')
    if 'table_of_contents' in options.sections:
        cols.append('toc_count')
    if 'content' in options.sections:
        cols.append('content_pages')
    if 'raw_information' in options.sections:
        cols.append('raw_keys')
    return cols


def flat_row(book, options, pages=None):
    row = {col: get_field_value(book, col) for col in book_columns(options) if col in FIELD_KEYS}
    row['book_id'] = book.get('book_id', '')
    if 'categories' in options.sections:
        row['categories'] = ' | '.join(book.get('categories') or [])
    if 'table_of_contents' in options.sections:
        row['toc_count'] = len(book.get('table_of_contents') or [])
    if 'content' in options.sections:
        row['content_pages'] = len(pages if pages is not None else _book_pages(book))
    if 'raw_information' in options.sections:
        row['raw_keys'] = ', '.join((book.get('raw_information') or {}).keys())
    return row


def toc_rows(book, options):
    if 'table_of_contents' not in options.sections:
        return []
    rows = []
    for entry in book.get('table_of_contents') or []:
        row = [
            book.get('book_id', ''),
            book.get('book_title', ''),
            entry.get('heading', ''),
            entry.get('page', ''),
            book.get('pdf_filename', ''),
            entry.get('pdf_anchor', ''),
        ]
        if options.include_internal:
            row.extend([entry.get('title_id', ''), entry.get('parent_id', ''), entry.get('sort_key', '')])
        rows.append(row)
    return rows


TOC_HEADERS = ['book_id', 'book_title', 'heading', 'page', 'pdf_filename', 'pdf_anchor']
TOC_HEADERS_INTERNAL = TOC_HEADERS + ['title_id', 'parent_id', 'sort_key']

PAGE_HEADERS = ['book_id', 'book_title', 'page', 'content_id', 'text']
PAGE_HEADERS_INTERNAL = PAGE_HEADERS + ['text_plain']

CATEGORY_HEADERS = ['book_id', 'book_title', 'category_path', 'position', 'name', 'mjcn', 'p_mjcn', 'sort_key']

RAW_HEADERS = ['book_id', 'book_title', 'key', 'value']


def page_rows(book, pages, options):
    if 'content' not in options.sections:
        return []
    rows = []
    for page in pages:
        row = [
            book.get('book_id', ''),
            book.get('book_title', ''),
            _safe_int(page.get('page', 0)),
            _safe_int(page.get('content_id', 0)),
            page.get('text', '') or '',
        ]
        if options.include_internal:
            row.append(page.get('text_plain', '') or '')
        rows.append(row)
    return rows


def category_rows(book, options):
    if 'categories' not in options.sections:
        return []
    nodes = book.get('category_nodes') or []
    if nodes:
        return [
            [
                book.get('book_id', ''),
                book.get('book_title', ''),
                book.get('category_path', ''),
                idx,
                node.get('name', ''),
                node.get('mjcn', ''),
                node.get('p_mjcn', ''),
                node.get('sort_key', ''),
            ]
            for idx, node in enumerate(nodes, 1)
        ]
    return [
        [book.get('book_id', ''), book.get('book_title', ''), book.get('category_path', ''), idx, name, '', '', '']
        for idx, name in enumerate(book.get('categories') or [], 1)
    ]


def raw_rows(book, options):
    if 'raw_information' not in options.sections:
        return []
    return [
        [book.get('book_id', ''), book.get('book_title', ''), key, value]
        for key, value in (book.get('raw_information') or {}).items()
    ]


def _unique_path(path, overwrite):
    if overwrite or not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    candidate = f'{stem}_{stamp}{ext}'
    counter = 2
    while os.path.exists(candidate):
        candidate = f'{stem}_{stamp}_{counter}{ext}'
        counter += 1
    return candidate


# ---------------------------------------------------------------------------
# Individual format writers.  Each returns a list of written file paths.
# ---------------------------------------------------------------------------

def _write_csv_like(books, out_dir, options, progress_cb, cancel_event, delimiter, ext):
    tables = [('books', book_columns(options), True)]
    if 'table_of_contents' in options.sections:
        tables.append(('toc', TOC_HEADERS_INTERNAL if options.include_internal else TOC_HEADERS, False))
    if 'content' in options.sections:
        tables.append(('pages', PAGE_HEADERS_INTERNAL if options.include_internal else PAGE_HEADERS, False))
    if 'categories' in options.sections:
        tables.append(('categories', CATEGORY_HEADERS, False))
    if 'raw_information' in options.sections:
        tables.append(('raw_information', RAW_HEADERS, False))

    writers = {}
    handles = {}
    written = []
    try:
        for name, headers, _is_primary in tables:
            path = _unique_path(os.path.join(out_dir, f'{name}.{ext}'), options.overwrite)
            handle = open(path, 'w', encoding='utf-8-sig', newline='')
            handles[name] = handle
            writer = csv.writer(handle, delimiter=delimiter)
            if headers:
                writer.writerow(headers)
            writers[name] = writer
            written.append(path)

        total = len(books)
        for idx, book in enumerate(books, 1):
            if cancel_event is not None and cancel_event.is_set():
                break
            pages = _book_pages(book) if 'content' in options.sections else None
            row = flat_row(book, options, pages)
            if 'books' in writers:
                writers['books'].writerow([row.get(col, '') for col in book_columns(options)])
            for values in toc_rows(book, options):
                writers['toc'].writerow(values)
            for values in page_rows(book, pages or [], options):
                writers['pages'].writerow(values)
            for values in category_rows(book, options):
                writers['categories'].writerow(values)
            for values in raw_rows(book, options):
                writers['raw_information'].writerow(values)
            if progress_cb is not None:
                progress_cb(idx, total, f'Writing {ext.upper()} tables')
    finally:
        for handle in handles.values():
            handle.close()
    return written


def export_csv(books, out_dir, options, progress_cb=None, cancel_event=None):
    return _write_csv_like(books, out_dir, options, progress_cb, cancel_event, ',', 'csv')


def export_tsv(books, out_dir, options, progress_cb=None, cancel_event=None):
    return _write_csv_like(books, out_dir, options, progress_cb, cancel_event, '\t', 'tsv')


def export_json(books, out_dir, options, progress_cb=None, cancel_event=None):
    written = []
    if options.one_file_per_book:
        folder = os.path.join(out_dir, 'json_books')
        os.makedirs(folder, exist_ok=True)
        total = len(books)
        records = _iter_records(books, options, progress_cb, cancel_event, 'Writing per-book JSON')
        for idx, (book, rec) in enumerate(records, 1):
            name = sanitize_filename(book.get('book_title') or book.get('book_id'), fallback=book.get('book_id', 'book'))
            path = _unique_path(os.path.join(folder, f'{name}__{book.get("book_id", "")}.json'), options.overwrite)
            with open(path, 'w', encoding='utf-8') as handle:
                json.dump(rec, handle, ensure_ascii=False,
                          separators=(',', ':') if options.compact else None,
                          indent=None if options.compact else 2)
            written.append(path)
            if progress_cb is not None:
                progress_cb(idx, total, 'Writing per-book JSON')
        return written

    path = _unique_path(os.path.join(out_dir, 'books.json'), options.overwrite)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('[')
        first = True
        for book, rec in _iter_records(books, options, progress_cb, cancel_event, 'Writing JSON'):
            if not first:
                handle.write(',')
            first = False
            if options.compact:
                handle.write(json.dumps(rec, ensure_ascii=False, separators=(',', ':')))
            else:
                handle.write('\n')
                handle.write(json.dumps(rec, ensure_ascii=False, indent=2))
        handle.write(']' if options.compact else '\n]\n')
    written.append(path)
    return written


def export_jsonl(books, out_dir, options, progress_cb=None, cancel_event=None):
    path = _unique_path(os.path.join(out_dir, 'books.jsonl'), options.overwrite)
    with open(path, 'w', encoding='utf-8') as handle:
        for book, rec in _iter_records(books, options, progress_cb, cancel_event, 'Writing JSONL'):
            handle.write(json.dumps(rec, ensure_ascii=False, separators=(',', ':')))
            handle.write('\n')
    return [path]


def export_xlsx(books, out_dir, options, progress_cb=None, cancel_event=None):
    openpyxl = _OPENPYXL.get()
    if openpyxl is None:
        raise RuntimeError('openpyxl is not installed. Run: pip install openpyxl')

    path = _unique_path(os.path.join(out_dir, 'maktaba_jibreel.xlsx'), options.overwrite)
    workbook = openpyxl.Workbook(write_only=True)

    sheets = {}
    headers_map = {
        'books': book_columns(options),
        'toc': TOC_HEADERS_INTERNAL if options.include_internal else TOC_HEADERS,
        'pages': PAGE_HEADERS_INTERNAL if options.include_internal else PAGE_HEADERS,
        'categories': CATEGORY_HEADERS,
        'raw_information': RAW_HEADERS,
    }
    wanted = ['books']
    if 'table_of_contents' in options.sections:
        wanted.append('toc')
    if 'content' in options.sections:
        wanted.append('pages')
    if 'categories' in options.sections:
        wanted.append('categories')
    if 'raw_information' in options.sections:
        wanted.append('raw_information')

    for name in wanted:
        sheet = workbook.create_sheet(name.title().replace('_', ''))
        sheet.append(headers_map[name])
        sheets[name] = sheet

    def clean(value):
        text = value if isinstance(value, (int, float)) else str(value if value is not None else '')
        if isinstance(text, str) and len(text) > 32767:
            return text[:32767]
        return text

    total = len(books)
    for idx, book in enumerate(books, 1):
        if cancel_event is not None and cancel_event.is_set():
            break
        pages = _book_pages(book) if 'content' in options.sections else None
        row = flat_row(book, options, pages)
        sheets['books'].append([clean(row.get(col, '')) for col in headers_map['books']])
        for target, values in (
            ('toc', toc_rows(book, options)),
            ('pages', page_rows(book, pages or [], options)),
            ('categories', category_rows(book, options)),
            ('raw_information', raw_rows(book, options)),
        ):
            if target in sheets:
                for values_row in values:
                    sheets[target].append([clean(v) for v in values_row])
        if progress_cb is not None:
            progress_cb(idx, total, 'Writing Excel workbook')

    workbook.save(path)
    return [path]


def export_sqlite(books, out_dir, options, progress_cb=None, cancel_event=None):
    path = _unique_path(os.path.join(out_dir, 'maktaba_jibreel.db'), options.overwrite)
    con = sqlite3.connect(path)
    try:
        cur = con.cursor()
        cur.execute('DROP TABLE IF EXISTS books')
        cur.execute(
            'CREATE TABLE books ('
            'book_id TEXT PRIMARY KEY, book_title TEXT, author TEXT, publisher TEXT, '
            'language TEXT, page_count INTEGER, description TEXT, version TEXT, '
            'file_name TEXT, pdf_filename TEXT, category_path TEXT, '
            'total_headings INTEGER, has_text INTEGER, categories TEXT, '
            'content_pages INTEGER, raw_information TEXT, file_path TEXT)'
        )
        if 'table_of_contents' in options.sections:
            cur.execute('DROP TABLE IF EXISTS toc')
            cur.execute(
                'CREATE TABLE toc (book_id TEXT, book_title TEXT, heading TEXT, page TEXT, '
                'pdf_filename TEXT, pdf_anchor TEXT, title_id INTEGER, parent_id INTEGER, sort_key INTEGER)'
            )
        if 'content' in options.sections:
            cur.execute('DROP TABLE IF EXISTS pages')
            cur.execute(
                'CREATE TABLE pages (book_id TEXT, book_title TEXT, page INTEGER, '
                'content_id INTEGER, text TEXT)'
            )
        if 'categories' in options.sections:
            cur.execute('DROP TABLE IF EXISTS categories')
            cur.execute(
                'CREATE TABLE categories (book_id TEXT, book_title TEXT, category_path TEXT, '
                'position INTEGER, name TEXT, mjcn INTEGER, p_mjcn INTEGER, sort_key INTEGER)'
            )
        if 'raw_information' in options.sections:
            cur.execute('DROP TABLE IF EXISTS raw_information')
            cur.execute(
                'CREATE TABLE raw_information (book_id TEXT, book_title TEXT, key TEXT, value TEXT)'
            )

        total = len(books)
        for idx, book in enumerate(books, 1):
            if cancel_event is not None and cancel_event.is_set():
                break
            pages = _book_pages(book) if 'content' in options.sections else None
            row = flat_row(book, options, pages)
            cur.execute(
                'INSERT OR REPLACE INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (
                    book.get('book_id', ''),
                    book.get('book_title', ''),
                    book.get('author', ''),
                    book.get('publisher', ''),
                    book.get('language', ''),
                    _safe_int(book.get('page_count', 0)),
                    book.get('description', ''),
                    book.get('version', ''),
                    book.get('file_name', ''),
                    book.get('pdf_filename', ''),
                    book.get('category_path', ''),
                    row.get('toc_count', get_field_value(book, 'total_headings')),
                    1 if book.get('has_text') else 0,
                    ' | '.join(book.get('categories') or []),
                    len(pages) if pages is not None else None,
                    json.dumps(book.get('raw_information') or {}, ensure_ascii=False) if 'raw_information' in options.sections else None,
                    book.get('file_path', ''),
                ),
            )
            if 'table_of_contents' in options.sections:
                entries = []
                for entry in book.get('table_of_contents') or []:
                    entries.append((
                        book.get('book_id', ''), book.get('book_title', ''),
                        entry.get('heading', ''), str(entry.get('page', '')),
                        book.get('pdf_filename', ''), entry.get('pdf_anchor', ''),
                        _safe_int(entry.get('title_id', 0)) if 'title_id' in entry else None,
                        _safe_int(entry.get('parent_id', 0)) if 'parent_id' in entry else None,
                        _safe_int(entry.get('sort_key', 0)) if 'sort_key' in entry else None,
                    ))
                cur.executemany('INSERT INTO toc VALUES (?,?,?,?,?,?,?,?,?)', entries)
            if 'content' in options.sections:
                cur.executemany(
                    'INSERT INTO pages VALUES (?,?,?,?,?)',
                    [(b[0], b[1], b[2], b[3], b[4]) for b in page_rows(book, pages or [], options)],
                )
            if 'categories' in options.sections:
                cur.executemany(
                    'INSERT INTO categories VALUES (?,?,?,?,?,?,?,?)',
                    [(r[0], r[1], r[2], r[3], r[4], _safe_int(r[5]) or None,
                      _safe_int(r[6]) or None, _safe_int(r[7]) or None)
                     for r in category_rows(book, options)],
                )
            if 'raw_information' in options.sections:
                cur.executemany('INSERT INTO raw_information VALUES (?,?,?,?)', raw_rows(book, options))
            if progress_cb is not None:
                progress_cb(idx, total, 'Writing SQLite database')
        con.commit()
        if 'table_of_contents' in options.sections:
            cur.execute('CREATE INDEX IF NOT EXISTS idx_toc_book ON toc(book_id)')
        if 'content' in options.sections:
            cur.execute('CREATE INDEX IF NOT EXISTS idx_pages_book ON pages(book_id)')
        con.commit()
    finally:
        con.close()
    return [path]


def _xml_tag(name):
    tag = re.sub(r'[^0-9A-Za-z_.-]', '_', str(name))
    if not tag or re.match(r'^[0-9.-]', tag):
        tag = f'field_{tag}'
    return tag


def _xml_lines(tag, value, depth):
    pad = '  ' * depth
    tag = _xml_tag(tag)
    if isinstance(value, dict):
        yield f'{pad}<{tag}>'
        for key, item in value.items():
            yield from _xml_lines(key, item, depth + 1)
        yield f'{pad}</{tag}>'
    elif isinstance(value, (list, tuple)):
        yield f'{pad}<{tag}>'
        for item in value:
            yield from _xml_lines('item', item, depth + 1)
        yield f'{pad}</{tag}>'
    elif value is None:
        yield f'{pad}<{tag} />'
    elif isinstance(value, bool):
        yield f'{pad}<{tag}>{"true" if value else "false"}</{tag}>'
    else:
        text = _xml_escape(str(value))
        yield f'{pad}<{tag}>{text}</{tag}>'


def export_xml(books, out_dir, options, progress_cb=None, cancel_event=None):
    path = _unique_path(os.path.join(out_dir, 'library.xml'), options.overwrite)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write('<?xml version="1.0" encoding="UTF-8"?>\n<library>\n')
        for book, rec in _iter_records(books, options, progress_cb, cancel_event, 'Writing XML'):
            handle.write('  <book>\n')
            for key, value in rec.items():
                for line in _xml_lines(key, value, 2):
                    handle.write(line + '\n')
            handle.write('  </book>\n')
        handle.write('</library>\n')
    return [path]


def export_yaml(books, out_dir, options, progress_cb=None, cancel_event=None):
    yaml = _YAML.get()
    if yaml is None:
        raise RuntimeError('PyYAML is not installed. Run: pip install pyyaml')
    path = _unique_path(os.path.join(out_dir, 'library.yaml'), options.overwrite)
    with open(path, 'w', encoding='utf-8') as handle:
        yaml.safe_dump_all(
            (rec for _book, rec in _iter_records(books, options, progress_cb, cancel_event, 'Writing YAML')),
            handle,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            explicit_start=True,
        )
    return [path]


_HTML_STYLE = (
    'body{font-family:Segoe UI,Tahoma,sans-serif;max-width:1000px;margin:24px auto;'
    'padding:0 18px;line-height:1.9;background:#f8fafc;color:#1e293b}'
    'h1{color:#0f766e}h2{margin-top:28px;border-bottom:2px solid #0f766e;padding-bottom:6px}'
    '.meta{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:14px 18px;margin:14px 0}'
    '.meta td{padding:3px 10px;vertical-align:top}.meta td:first-child{font-weight:700;white-space:nowrap}'
    'a{color:#0f766e}nav{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:10px 16px}'
    'nav a{display:inline-block;margin:2px 10px 2px 0}'
    'pre{white-space:pre-wrap;font-family:"Segoe UI",Tahoma,sans-serif;background:#fff;'
    'border:1px solid #e2e8f0;border-radius:8px;padding:14px}'
    'details{margin:6px 0}summary{cursor:pointer;font-weight:600}'
)


def _html_book_section(book, rec, options, depth=1):
    title = book.get('book_title') or book.get('book_id', 'book')
    h = f'h{depth}'
    out = [f'<{h}>{_xml_escape(title)}</{h}>', '<table class="meta">']
    for key in FIELD_KEYS:
        if key in rec:
            out.append(f'<tr><td>{_xml_escape(key)}</td><td>{_xml_escape(str(rec[key]))}</td></tr>')
    if 'category_path' not in rec and book.get('category_path'):
        out.append(f'<tr><td>category_path</td><td>{_xml_escape(book.get("category_path"))}</td></tr>')
    out.append('</table>')

    toc = rec.get('table_of_contents') or []
    if toc:
        out.append(f'<{h} style="font-size:1.1em">Table of Contents</{h}>')
        pdf = book.get('pdf_filename', '')
        base = options.pdf_link_base or ''
        for entry in toc:
            page = str(entry.get('page', ''))
            href = f'{base}{pdf}#page={page}' if pdf else f'#page={page}'
            out.append(
                f'<a href="{_xml_escape(href)}">{_xml_escape(entry.get("heading", ""))} '
                f'({_xml_escape(page)})</a><br>'
            )

    for page in rec.get('pages') or []:
        text = _xml_escape(page.get('text', '') or '')
        out.append(f'<details><summary>Page {page.get("page", "")}</summary><pre>{text}</pre></details>')

    if rec.get('raw_information'):
        rows = ''.join(
            f'<tr><td>{_xml_escape(str(k))}</td><td>{_xml_escape(str(v))}</td></tr>'
            for k, v in rec['raw_information'].items()
        )
        out.append(f'<details><summary>Raw Information</summary><table class="meta">{rows}</table></details>')
    return '\n'.join(out)


def export_html(books, out_dir, options, progress_cb=None, cancel_event=None):
    written = []
    if options.one_file_per_book:
        folder = os.path.join(out_dir, 'html_books')
        os.makedirs(folder, exist_ok=True)
        for book, rec in _iter_records(books, options, progress_cb, cancel_event, 'Writing HTML'):
            name = sanitize_filename(book.get('book_title') or book.get('book_id'), fallback='book')
            path = _unique_path(os.path.join(folder, f'{name}__{book.get("book_id", "")}.html'), options.overwrite)
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(
                    '<!DOCTYPE html>\n<html lang="ur" dir="rtl"><head><meta charset="utf-8">'
                    f'<title>{_xml_escape(book.get("book_title", ""))}</title>'
                    f'<style>{_HTML_STYLE}</style></head><body>\n'
                )
                handle.write(_html_book_section(book, rec, options, depth=1))
                handle.write('\n</body></html>\n')
            written.append(path)
        return written

    path = _unique_path(os.path.join(out_dir, 'library.html'), options.overwrite)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(
            '<!DOCTYPE html>\n<html lang="ur" dir="rtl"><head><meta charset="utf-8">'
            '<title>Maktaba Jibreel Export</title>'
            f'<style>{_HTML_STYLE}</style></head><body>\n'
            f'<h1>Maktaba Jibreel - {len(books)} books</h1>\n'
        )
        handle.write('<nav>')
        for idx, book in enumerate(books, 1):
            handle.write(f'<a href="#book-{idx}">{_xml_escape(book.get("book_title") or book.get("book_id", ""))}</a>')
        handle.write('</nav>\n')
        for idx, (book, rec) in enumerate(_iter_records(books, options, progress_cb, cancel_event, 'Writing HTML'), 1):
            handle.write(f'<section id="book-{idx}">\n')
            handle.write(_html_book_section(book, rec, options, depth=2))
            handle.write('\n</section>\n')
        handle.write('</body></html>\n')
    return [path]


def export_markdown_or_text(books, out_dir, options, progress_cb=None, cancel_event=None, fmt='md'):
    sub = 'md_books' if fmt == 'md' else 'txt_books'
    cb = None
    if progress_cb is not None:
        def cb(done, total):  # export_text_books reports (done, total)
            progress_cb(done, total, f'Exporting {fmt.upper()} books')
    stats = export_text_books(
        books,
        os.path.join(out_dir, sub),
        fmt=fmt,
        nested_folders=options.nested_folders,
        skip_empty=not ('content' in options.sections),
        progress_cb=cb,
        cancel_event=cancel_event,
    )
    return os.path.join(out_dir, sub), stats


def export_parquet(books, out_dir, options, progress_cb=None, cancel_event=None):
    pyarrow = _PYARROW.get()
    if pyarrow is None:
        raise RuntimeError('pyarrow is not installed. Run: pip install pyarrow')
    import pyarrow.parquet as pq  # noqa: WPS433 - optional dependency

    written = []
    cols = book_columns(options)
    rows = []
    total = len(books)
    for idx, book in enumerate(books, 1):
        if cancel_event is not None and cancel_event.is_set():
            break
        pages = _book_pages(book) if 'content' in options.sections else None
        rows.append({col: flat_row(book, options, pages).get(col, '') for col in cols})
        if progress_cb is not None:
            progress_cb(idx, total, 'Writing Parquet')

    table = pyarrow.Table.from_pylist(rows)
    path = _unique_path(os.path.join(out_dir, 'books.parquet'), options.overwrite)
    pq.write_table(table, path)
    written.append(path)

    if 'table_of_contents' in options.sections:
        toc = []
        for book in books:
            for values in toc_rows(book, options):
                toc.append(dict(zip(TOC_HEADERS_INTERNAL if options.include_internal else TOC_HEADERS, values)))
        toc_path = _unique_path(os.path.join(out_dir, 'toc.parquet'), options.overwrite)
        pq.write_table(pyarrow.Table.from_pylist(toc or [{}]), toc_path)
        written.append(toc_path)
    return written


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

_WRITERS = {
    'csv': export_csv,
    'tsv': export_tsv,
    'json': export_json,
    'jsonl': export_jsonl,
    'xlsx': export_xlsx,
    'sqlite': export_sqlite,
    'xml': export_xml,
    'yaml': export_yaml,
    'html': export_html,
    'parquet': export_parquet,
}


def run_export(books, options, progress_cb=None, cancel_event=None):
    """Run every selected format and return a summary dictionary."""
    start = time.perf_counter()
    out_dir = options.target_dir()
    os.makedirs(out_dir, exist_ok=True)

    summary = {
        'output_dir': out_dir,
        'books': len(books),
        'files': [],
        'written_books': {},
        'warnings': [],
        'errors': [],
        'cancelled': False,
        'elapsed': 0.0,
    }

    ordered = [fid for fid in FORMAT_IDS if fid in options.formats]
    for fid in ordered:
        if cancel_event is not None and cancel_event.is_set():
            summary['cancelled'] = True
            break
        dep = missing_dependency(fid)
        if dep:
            summary['warnings'].append(f'{fid.upper()} skipped: {dep} is not installed (pip install {dep})')
            continue
        try:
            if fid in ('md', 'txt'):
                folder, stats = export_markdown_or_text(
                    books, out_dir, options, progress_cb, cancel_event, fmt=fid
                )
                summary['files'].append(folder)
                summary['written_books'][fid] = stats.get('written', 0)
                if stats.get('errors'):
                    summary['errors'].extend(stats['errors'][:20])
            else:
                paths = _WRITERS[fid](books, out_dir, options, progress_cb, cancel_event)
                summary['files'].extend(paths)
                summary['written_books'][fid] = len(books)
        except Exception as exc:  # noqa: BLE001 - report, keep other formats running
            summary['errors'].append(f'{fid.upper()}: {exc}')

    summary['elapsed'] = time.perf_counter() - start
    return summary
