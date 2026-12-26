"""Persistent SQLite catalogue for the Maktaba Jibreel library.

Reading metadata out of 5,181 individual ``.mjbz`` databases costs ~11 seconds on
every launch.  This module builds one tidy catalogue database next to the books
and then loads the library from it in a fraction of a second.

The catalogue is a normal, human-readable SQLite file, so it can be opened with
DB Browser for SQLite or queried directly:

    books             one row per book (title, author, publisher, pdf, counts ...)
    book_categories   ordered category hierarchy for every book
    toc               every table-of-contents heading with its page number
    raw_information   untouched Information(Key, Value) pairs
    catalog_meta      schema version + library fingerprint (used for cache checks)
    library_overview  convenience view joining the most useful columns

Full page text is *not* copied (that would add gigabytes); it stays in the
original ``.mjbz`` files and is read on demand.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from extract_mjbz_json import SCRIPT_DIR, discover_mjbz_files, extract_mjbz_data


CATALOG_FILENAME = 'maktaba_jibreel_catalog.sqlite'
SCHEMA_VERSION = '2'

_SCHEMA = """
CREATE TABLE catalog_meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE books (
    book_id        TEXT PRIMARY KEY,   -- .mjbz file number, e.g. '1005'
    file_name      TEXT NOT NULL,
    book_title     TEXT,
    author         TEXT,
    publisher      TEXT,
    language       TEXT,
    page_count     INTEGER,
    description    TEXT,
    version        TEXT,
    pdf_filename   TEXT,
    category_path  TEXT,
    total_headings INTEGER,
    has_text       INTEGER,
    file_size      INTEGER,
    file_mtime     INTEGER,
    indexed_at     TEXT,
    toc_json       TEXT                -- pre-rendered TOC for instant loading
);

CREATE TABLE book_categories (
    book_id  TEXT NOT NULL REFERENCES books(book_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    mjcn     INTEGER,
    name     TEXT,
    p_mjcn   INTEGER,
    sort_key INTEGER,
    PRIMARY KEY (book_id, position)
);

CREATE TABLE toc (
    book_id  TEXT NOT NULL REFERENCES books(book_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    title_id  INTEGER,
    parent_id INTEGER,
    sort_key  INTEGER,
    heading   TEXT,
    page      TEXT,
    PRIMARY KEY (book_id, position)
);

CREATE TABLE raw_information (
    book_id  TEXT NOT NULL REFERENCES books(book_id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    key      TEXT,
    value    TEXT,
    PRIMARY KEY (book_id, position)
);

CREATE INDEX idx_books_title  ON books(book_title);
CREATE INDEX idx_books_author ON books(author);
CREATE INDEX idx_toc_book     ON toc(book_id);

CREATE VIEW library_overview AS
SELECT b.book_id,
       b.book_title,
       b.author,
       b.publisher,
       b.language,
       b.page_count,
       b.category_path,
       b.total_headings,
       b.pdf_filename,
       b.has_text,
       (SELECT COUNT(*) FROM toc t WHERE t.book_id = b.book_id) AS toc_entries
FROM books b;
"""


# ---------------------------------------------------------------------------
# Path / fingerprint helpers
# ---------------------------------------------------------------------------

def catalog_path_for(books_dir):
    """Return the catalogue location, preferring the books folder itself."""
    books_dir = os.path.abspath(books_dir)
    if os.access(books_dir, os.W_OK):
        return os.path.join(books_dir, CATALOG_FILENAME)
    return os.path.join(SCRIPT_DIR, CATALOG_FILENAME)


def library_fingerprint(books_dir):
    """Cheap signature of the library (count, total size, newest mtime)."""
    files = discover_mjbz_files(books_dir)
    total_size = 0
    max_mtime = 0
    for path in files:
        try:
            stat = os.stat(path)
        except OSError:
            continue
        total_size += stat.st_size
        max_mtime = max(max_mtime, int(stat.st_mtime))
    return {
        'path': os.path.abspath(books_dir),
        'count': len(files),
        'total_size': total_size,
        'max_mtime': max_mtime,
    }


def _meta_dict(con):
    try:
        return dict(con.execute('SELECT key, value FROM catalog_meta').fetchall())
    except sqlite3.Error:
        return {}


def _catalog_matches(catalog_path, fingerprint):
    if not os.path.isfile(catalog_path):
        return False
    con = None
    try:
        con = sqlite3.connect(f'{Path(catalog_path).as_uri()}?mode=ro', uri=True)
        meta = _meta_dict(con)
        if meta.get('schema_version') != SCHEMA_VERSION:
            return False
        if meta.get('file_count') != str(fingerprint['count']):
            return False
        if meta.get('total_size') != str(fingerprint['total_size']):
            return False
        # Mtimes only matter for the very library that built the catalogue.
        # A cloned or copied library has fresh mtimes but identical files.
        if meta.get('library_path') == fingerprint['path']:
            if meta.get('max_mtime') != str(fingerprint['max_mtime']):
                return False
        return True
    except sqlite3.Error:
        return False
    finally:
        if con is not None:
            con.close()


def catalog_status(books_dir):
    """Describe the current catalogue for the GUI (without building it)."""
    books_dir = os.path.abspath(books_dir)
    path = catalog_path_for(books_dir)
    status = {'path': path, 'exists': os.path.isfile(path), 'valid': False,
              'books': 0, 'built_at': '', 'size': 0, 'entries': 0}
    if not status['exists']:
        return status
    status['size'] = os.path.getsize(path)
    con = None
    try:
        con = sqlite3.connect(f'{Path(path).as_uri()}?mode=ro', uri=True)
        meta = _meta_dict(con)
        status['valid'] = _catalog_matches(path, library_fingerprint(books_dir))
        status['books'] = int(meta.get('book_count', 0) or 0)
        status['entries'] = int(meta.get('toc_count', 0) or 0)
        status['built_at'] = meta.get('built_at', '')
    except (sqlite3.Error, ValueError):
        pass
    finally:
        if con is not None:
            con.close()
    return status


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------

def _insert_book(con, book):
    file_path = book.get('file_path', '')
    try:
        stat = os.stat(file_path)
        size, mtime = stat.st_size, int(stat.st_mtime)
    except OSError:
        size, mtime = 0, 0

    toc = book.get('table_of_contents') or []
    pdf_name = book.get('pdf_filename', '')
    prefix = f'../PDF/{pdf_name}#page=' if pdf_name else '#page='
    toc_entries = []
    for entry in toc:
        page = entry.get('page', '1')
        item = {
            'heading': entry.get('heading', ''),
            'page': page,
            'pdf_anchor': entry.get('pdf_anchor') or f'{prefix}{page}',
        }
        for key in ('title_id', 'parent_id', 'sort_key'):
            if entry.get(key) is not None:
                item[key] = entry[key]
        toc_entries.append(item)

    con.execute(
        'INSERT OR REPLACE INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
        (
            str(book.get('book_id', '')),
            book.get('file_name', ''),
            book.get('book_title', ''),
            book.get('author', ''),
            book.get('publisher', ''),
            book.get('language', ''),
            int(book.get('page_count', 0) or 0),
            book.get('description', ''),
            book.get('version', ''),
            pdf_name,
            book.get('category_path', ''),
            len(toc),
            1 if book.get('has_text') else 0,
            size,
            mtime,
            time.strftime('%Y-%m-%d %H:%M:%S'),
            json.dumps(toc_entries, ensure_ascii=False),
        ),
    )

    nodes = book.get('category_nodes') or []
    if nodes:
        con.executemany(
            'INSERT OR REPLACE INTO book_categories VALUES (?,?,?,?,?,?)',
            [
                (str(book.get('book_id', '')), idx, node.get('mjcn'), node.get('name'),
                 node.get('p_mjcn'), node.get('sort_key'))
                for idx, node in enumerate(nodes, 1)
            ],
        )
    else:
        con.executemany(
            'INSERT OR REPLACE INTO book_categories VALUES (?,?,?,?,?,?)',
            [
                (str(book.get('book_id', '')), idx, None, name, None, None)
                for idx, name in enumerate(book.get('categories') or [], 1)
            ],
        )

    if toc:
        con.executemany(
            'INSERT OR REPLACE INTO toc VALUES (?,?,?,?,?,?,?)',
            [
                (
                    str(book.get('book_id', '')),
                    idx,
                    entry.get('title_id'),
                    entry.get('parent_id'),
                    entry.get('sort_key'),
                    entry.get('heading', ''),
                    str(entry.get('page', '1')),
                )
                for idx, entry in enumerate(toc, 1)
            ],
        )

    raw = book.get('raw_information') or {}
    if raw:
        con.executemany(
            'INSERT OR REPLACE INTO raw_information VALUES (?,?,?,?)',
            [
                (str(book.get('book_id', '')), idx, key, value)
                for idx, (key, value) in enumerate(raw.items(), 1)
            ],
        )


def build_catalog(books_dir, workers=None, progress_cb=None, cancel_event=None,
                  catalog_path=None, fingerprint=None):
    """Scan every .mjbz file and (re)write the catalogue. Returns book dicts."""
    books_dir = os.path.abspath(books_dir)
    fingerprint = fingerprint or library_fingerprint(books_dir)
    files = discover_mjbz_files(books_dir)
    total = len(files)
    path = catalog_path or catalog_path_for(books_dir)
    tmp_path = path + '.building'

    for stale in (tmp_path, tmp_path + '-wal', tmp_path + '-shm'):
        if os.path.exists(stale):
            try:
                os.remove(stale)
            except OSError:
                pass

    worker_count = workers or min(32, (os.cpu_count() or 4) * 2)
    books = []
    con = sqlite3.connect(tmp_path)
    cancelled = False
    try:
        con.executescript(_SCHEMA)
        con.execute('PRAGMA journal_mode = OFF')
        con.execute('PRAGMA synchronous = OFF')

        executor = ThreadPoolExecutor(max_workers=worker_count)
        try:
            futures = [executor.submit(extract_mjbz_data, p) for p in files]
            completed = 0
            for future in as_completed(futures):
                if cancel_event is not None and cancel_event.is_set():
                    cancelled = True
                    break
                try:
                    book = future.result()
                except Exception:
                    book = None
                if book:
                    _insert_book(con, book)
                    books.append(book)
                completed += 1
                if progress_cb is not None:
                    progress_cb(completed, total, 'Building catalogue database')
                if completed % 250 == 0:
                    con.commit()
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

        if not cancelled:
            toc_count = con.execute('SELECT COUNT(*) FROM toc').fetchone()[0]
            meta = {
                'schema_version': SCHEMA_VERSION,
                'library_path': fingerprint['path'],
                'file_count': str(fingerprint['count']),
                'total_size': str(fingerprint['total_size']),
                'max_mtime': str(fingerprint['max_mtime']),
                'book_count': str(len(books)),
                'toc_count': str(toc_count),
                'built_at': time.strftime('%Y-%m-%d %H:%M:%S'),
                'generator': 'Maktaba Jibreel Data Extract Software',
            }
            con.executemany('INSERT OR REPLACE INTO catalog_meta VALUES (?,?)', list(meta.items()))
            con.commit()
    finally:
        con.close()

    if cancelled:
        for stale in (tmp_path, tmp_path + '-wal', tmp_path + '-shm'):
            if os.path.exists(stale):
                try:
                    os.remove(stale)
                except OSError:
                    pass
        return books

    try:
        os.replace(tmp_path, path)
    except OSError:
        # Another process may hold the old file; fall back to writing in place.
        try:
            os.remove(path)
            os.replace(tmp_path, path)
        except OSError:
            pass
    return books


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def _empty_book():
    return {
        'book_id': '',
        'file_name': '',
        'file_path': '',
        'book_title': '',
        'author': '',
        'publisher': '',
        'language': '',
        'page_count': 0,
        'description': '',
        'version': '',
        'pdf_filename': '',
        'has_text': False,
        'categories': [],
        'category_path': '',
        'category_nodes': [],
        'table_of_contents': [],
        'total_headings': 0,
        'raw_information': {},
    }


def load_catalog(catalog_path, progress_cb=None, cancel_event=None, include_toc=False, books_dir=None):
    """Read the whole library from the catalogue as book dictionaries."""
    con = sqlite3.connect(f'{Path(catalog_path).as_uri()}?mode=ro', uri=True)
    try:
        meta = _meta_dict(con)
        books_dir = books_dir or meta.get('library_path', '')

        books = []
        index = {}
        if progress_cb is not None:
            progress_cb(0, 1, 'Reading catalogue database')
        cur = con.execute(
            'SELECT book_id, file_name, book_title, author, publisher, language, '
            'page_count, description, version, pdf_filename, category_path, '
            'total_headings, has_text, file_size, file_mtime FROM books '
            'ORDER BY CAST(book_id AS INTEGER), book_id'
        )
        total_books = int(meta.get('book_count', 0) or 0) or 5181
        for count, row in enumerate(cur, 1):
            book = _empty_book()
            book.update({
                'book_id': row[0],
                'file_name': row[1],
                'file_path': os.path.join(books_dir, row[1]) if books_dir else row[1],
                'book_title': row[2] or '',
                'author': row[3] or '',
                'publisher': row[4] or '',
                'language': row[5] or '',
                'page_count': int(row[6] or 0),
                'description': row[7] or '',
                'version': row[8] or '',
                'pdf_filename': row[9] or '',
                'category_path': row[10] or '',
                'total_headings': int(row[11] or 0),
                'has_text': bool(row[12]),
                'file_size': int(row[13] or 0),
                'file_mtime': int(row[14] or 0),
            })
            books.append(book)
            index[book['book_id']] = book
            if progress_cb is not None and count % 500 == 0:
                progress_cb(min(count, total_books), total_books, 'Reading catalogue database')

        if include_toc:
            if progress_cb is not None:
                progress_cb(0, total_books, 'Reading table of contents')
            for count, (bid, blob) in enumerate(
                con.execute('SELECT book_id, toc_json FROM books'), 1
            ):
                book = index.get(bid)
                if book is not None and blob:
                    try:
                        book['table_of_contents'] = json.loads(blob)
                    except ValueError:
                        book['table_of_contents'] = []
                if progress_cb is not None and count % 200 == 0:
                    progress_cb(count, total_books, 'Reading table of contents')
                if cancel_event is not None and cancel_event.is_set():
                    return books

        if progress_cb is not None:
            progress_cb(total_books, total_books, 'Reading catalogue: categories')
        for bid, mjcn, name, p_mjcn, sort_key in con.execute(
            'SELECT book_id, mjcn, name, p_mjcn, sort_key FROM book_categories '
            'ORDER BY book_id, position'
        ):
            book = index.get(bid)
            if book is None:
                continue
            if name:
                book['categories'].append(name)
            if mjcn is not None:
                book['category_nodes'].append({
                    'mjcn': int(mjcn),
                    'name': name or '',
                    'p_mjcn': int(p_mjcn or 0),
                    'sort_key': int(sort_key or 0),
                })
            if cancel_event is not None and cancel_event.is_set():
                return books

        for bid, key, value in con.execute(
            'SELECT book_id, key, value FROM raw_information ORDER BY book_id, position'
        ):
            book = index.get(bid)
            if book is not None:
                book['raw_information'][key] = value or ''

        if progress_cb is not None:
            progress_cb(total_books, total_books, 'Catalogue ready')
        return books
    finally:
        con.close()


def attach_toc(books, catalog_path, progress_cb=None, cancel_event=None):
    """Fill ``book['table_of_contents']`` from the catalogue (already parsed JSON)."""
    if not books:
        return books
    wanted = {str(book.get('book_id', '')) for book in books}
    by_id = {str(book.get('book_id', '')): book for book in books}
    con = sqlite3.connect(f'{Path(catalog_path).as_uri()}?mode=ro', uri=True)
    try:
        total = len(wanted)
        done = 0
        if total <= 40:
            rows = (
                con.execute('SELECT book_id, toc_json FROM books WHERE book_id = ?', (bid,)).fetchone()
                for bid in wanted
            )
        else:
            rows = con.execute('SELECT book_id, toc_json FROM books')
        for row in rows:
            if not row:
                continue
            bid, blob = row
            book = by_id.get(str(bid))
            if book is None:
                continue
            if blob:
                try:
                    book['table_of_contents'] = json.loads(blob)
                except ValueError:
                    book['table_of_contents'] = []
            done += 1
            if progress_cb is not None and done % 200 == 0:
                progress_cb(done, total, 'Loading table of contents')
            if cancel_event is not None and cancel_event.is_set():
                break
        return books
    finally:
        con.close()


def search_toc(catalog_path, query, limit=500, case_sensitive=False, use_regex=False,
               category='', progress_cb=None, cancel_event=None):
    """Search headings directly inside the catalogue (fast, no full TOC in memory)."""
    if not query or not os.path.isfile(catalog_path):
        return []
    con = sqlite3.connect(f'{Path(catalog_path).as_uri()}?mode=ro', uri=True)
    try:
        base = (
            'SELECT b.book_id, b.book_title, b.category_path, t.heading, t.page, b.pdf_filename '
            'FROM toc t JOIN books b ON b.book_id = t.book_id '
        )
        cat_clause = ''
        cat_params = []
        if category and category not in ('All Categories', 'All'):
            cat_clause = ' AND b.category_path LIKE ?'
            cat_params = [f'%{category}%']
        order = ' ORDER BY CAST(b.book_id AS INTEGER), t.position'

        hits = []
        if use_regex:
            import re as _re
            flags = 0 if case_sensitive else _re.IGNORECASE
            rx = _re.compile(query, flags)
            checked = 0
            for bid, title, cat, heading, page, pdf in con.execute(base + 'WHERE 1=1' + cat_clause + order, cat_params):
                checked += 1
                if cancel_event is not None and cancel_event.is_set():
                    break
                heading = heading or ''
                if rx.search(heading):
                    hits.append(_hit(bid, title, cat, heading, page, pdf))
                    if len(hits) >= limit:
                        break
                if progress_cb is not None and checked % 50000 == 0:
                    progress_cb(checked, checked, 'Searching headings')
            return hits

        heading = heading_col = 't.heading'
        if case_sensitive:
            where = f' WHERE instr({heading_col}, ?) > 0'
        else:
            where = f" WHERE {heading_col} LIKE ? ESCAPE '\\'"
        needle = query if case_sensitive else '%' + query.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        sql = base + where + cat_clause + order + ' LIMIT ?'
        for bid, title, cat, head, page, pdf in con.execute(sql, [needle, *cat_params, limit]):
            hits.append(_hit(bid, title, cat, head, page, pdf))
        return hits
    finally:
        con.close()


def _hit(book_id, book_title, category_path, heading, page, pdf_filename):
    page = str(page or '1')
    return {
        'book_id': book_id,
        'book_title': book_title or '',
        'category_path': category_path or '',
        'page': page,
        'snippet': heading or '',
        'pdf_anchor': f'../PDF/{pdf_filename}#page={page}' if pdf_filename else f'#page={page}',
    }


def load_or_build(books_dir, workers=None, progress_cb=None, cancel_event=None,
                  force_rebuild=False, catalog_path=None):
    """Return ``(books, info)`` using the catalogue cache whenever possible."""
    books_dir = os.path.abspath(books_dir)
    path = catalog_path or catalog_path_for(books_dir)
    fingerprint = library_fingerprint(books_dir)
    started = time.perf_counter()

    if not force_rebuild and _catalog_matches(path, fingerprint):
        try:
            books = load_catalog(path, progress_cb=progress_cb, cancel_event=cancel_event,
                                 books_dir=books_dir)
            if len(books) == fingerprint['count']:
                return books, {
                    'source': 'catalog',
                    'path': path,
                    'rebuilt': False,
                    'cancelled': False,
                    'elapsed': time.perf_counter() - started,
                    'fingerprint': fingerprint,
                }
        except sqlite3.Error:
            pass  # corrupt or unreadable -> rebuild below

    books = build_catalog(
        books_dir,
        workers=workers,
        progress_cb=progress_cb,
        cancel_event=cancel_event,
        catalog_path=path,
        fingerprint=fingerprint,
    )
    return books, {
        'source': 'built',
        'path': path,
        'rebuilt': True,
        'cancelled': bool(cancel_event is not None and cancel_event.is_set()),
        'elapsed': time.perf_counter() - started,
        'fingerprint': fingerprint,
    }
