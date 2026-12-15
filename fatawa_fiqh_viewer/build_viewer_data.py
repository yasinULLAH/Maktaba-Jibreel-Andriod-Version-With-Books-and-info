#!/usr/bin/env python3
"""Generate viewer data files for the Fatawa & Fiqh HTML app.

Reads ../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl and writes:

- data/index.js           : window.FATAWA_INDEX = {...} metadata for all books
- data/books/<id>.js      : window.__MJB_BOOK_CACHE__["<id>"] = {...full record...}

Using .js files lets the app work when opened directly from disk (file://)
and when served over HTTP. Standard library only.
"""

import argparse
import json
import os
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATASET = os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'fatawa_fiqh_dataset', 'fatawa_fiqh_books.jsonl'))
DEFAULT_OUT = os.path.join(SCRIPT_DIR, 'data')


def load_records(jsonl_path):
    records = []
    with open(jsonl_path, 'r', encoding='utf-8') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records


def build_category_tree(records):
    top = {}
    for rec in records:
        path = rec.get('category_path') or []
        if not path:
            continue
        t = path[0]
        t_node = top.setdefault(t, {'name': t, 'count': 0, 'children': {}})
        t_node['count'] += 1
        if len(path) > 1:
            s = path[1]
            s_node = t_node['children'].setdefault(s, {'name': s, 'count': 0, 'children': {}})
            s_node['count'] += 1
            if len(path) > 2:
                leaf = '/'.join(path[2:])
                leaf_node = s_node['children'].setdefault(leaf, {'name': leaf, 'count': 0, 'children': {}})
                leaf_node['count'] += 1

    def freeze(node):
        return {
            'name': node['name'],
            'count': node['count'],
            'children': [freeze(c) for c in sorted(node['children'].values(), key=lambda x: (-x['count'], x['name']))],
        }

    return [freeze(v) for v in sorted(top.values(), key=lambda x: (-x['count'], x['name']))]


def main():
    parser = argparse.ArgumentParser(description='Build viewer data for the Fatawa & Fiqh HTML app')
    parser.add_argument('--dataset', default=DEFAULT_DATASET, help='Path to fatawa_fiqh_books.jsonl')
    parser.add_argument('--output-dir', default=DEFAULT_OUT, help='Viewer data directory')
    args = parser.parse_args()

    started = time.time()
    records = load_records(args.dataset)
    out_dir = os.path.abspath(args.output_dir)
    books_dir = os.path.join(out_dir, 'books')
    os.makedirs(books_dir, exist_ok=True)

    index_books = []
    total_pages = 0
    total_headings = 0
    total_chars = 0
    total_pages_with_text = 0
    low_text = 0
    for rec in records:
        total_pages += int(rec.get('page_count') or 0)
        total_headings += int(rec.get('total_headings') or 0)
        total_chars += int(rec.get('text_length') or 0)
        total_pages_with_text += int(rec.get('total_pages_with_text') or 0)
        if int(rec.get('text_length') or 0) < 1000:
            low_text += 1
        index_books.append({
            'id': str(rec.get('book_id') or rec.get('id') or ''),
            'title': rec.get('title') or '',
            'author': rec.get('author') or '',
            'publisher': rec.get('publisher') or '',
            'language': rec.get('language') or 'ur',
            'category': rec.get('category') or '',
            'category_path': rec.get('category_path') or [],
            'top_category': rec.get('top_category') or '',
            'page_count': int(rec.get('page_count') or 0),
            'total_headings': int(rec.get('total_headings') or 0),
            'pdf_filename': rec.get('pdf_filename') or '',
            'has_text': bool(rec.get('has_text')),
            'text_length': int(rec.get('text_length') or 0),
            'total_pages_with_text': int(rec.get('total_pages_with_text') or 0),
            'extracted_at': rec.get('extracted_at') or '',
            'file': 'data/books/%s.js' % (rec.get('book_id') or rec.get('id')),
        })

        # Write one JS file per book.
        book_id = str(rec.get('book_id') or rec.get('id') or '')
        book_js = os.path.join(books_dir, '%s.js' % book_id)
        with open(book_js, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write('window.__MJB_BOOK_CACHE__=window.__MJB_BOOK_CACHE__||{};\n')
            handle.write('window.__MJB_BOOK_CACHE__["%s"]=%s;\n' % (
                book_id, json.dumps(rec, ensure_ascii=False, separators=(',', ':'))))

    index_data = {
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'source': 'Maktaba Jibreel (.mjbz library)',
        'dataset': 'fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl',
        'stats': {
            'books': len(records),
            'page_count': total_pages,
            'total_headings': total_headings,
            'total_characters': total_chars,
            'total_pages_with_text': total_pages_with_text,
            'low_text_books': low_text,
            'text_books_1k': len(records) - low_text,
        },
        'categories': build_category_tree(records),
        'books': index_books,
    }

    index_js = os.path.join(out_dir, 'index.js')
    with open(index_js, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('window.FATAWA_INDEX=')
        json.dump(index_data, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write(';\n')

    print('Records:', len(records))
    print('Index JS:', index_js, '(%.1f KB)' % (os.path.getsize(index_js) / 1024))
    print('Book JS files:', len(records), 'in', books_dir)
    print('Done in %.1fs' % (time.time() - started))


if __name__ == '__main__':
    main()
