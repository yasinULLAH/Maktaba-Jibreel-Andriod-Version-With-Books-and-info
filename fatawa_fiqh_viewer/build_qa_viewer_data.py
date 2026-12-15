#!/usr/bin/env python3
"""Generate viewer data for the extracted Fatawa Q&A dataset.

Reads ../fatawa_qa_dataset/fatawa_qa.jsonl and writes:

- data/qa_index.js       : window.FATAWA_QA_INDEX (compact index + stats)
- data/qa/<book_id>.js   : window.__MJB_QA_CACHE__[book_id] = { id: record }

Using .js files lets the viewer work from file:// and from HTTP.
Standard library only.
"""

import argparse
import json
import os
import re
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_INPUT = os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'fatawa_qa_dataset', 'fatawa_qa.jsonl'))
DEFAULT_OUT = os.path.join(SCRIPT_DIR, 'data')


def preview_text(text, limit=170):
    text = re.sub(r'\s+', ' ', str(text or '')).strip()
    if len(text) > limit:
        return text[:limit].rstrip() + '…'
    return text


def main():
    parser = argparse.ArgumentParser(description='Build Q&A viewer data')
    parser.add_argument('--input', default=DEFAULT_INPUT, help='Path to fatawa_qa.jsonl')
    parser.add_argument('--output-dir', default=DEFAULT_OUT, help='Viewer data directory')
    args = parser.parse_args()

    started = time.time()
    out_dir = os.path.abspath(args.output_dir)
    qa_dir = os.path.join(out_dir, 'qa')
    os.makedirs(qa_dir, exist_ok=True)

    entries = []
    books_by_id = {}
    book_counts = {}
    current_book = None
    current_map = None
    current_path = None
    book_handle = None
    total = 0

    def close_book():
        nonlocal book_handle, current_map, current_book, current_path
        if book_handle is not None:
            book_handle.write('window.__MJB_QA_CACHE__=window.__MJB_QA_CACHE__||{};\n')
            book_handle.write('window.__MJB_QA_CACHE__["%s"]=%s;\n' % (
                current_book, json.dumps(current_map, ensure_ascii=False, separators=(',', ':'))))
            book_handle.close()
            book_handle = None
        current_book = None
        current_map = None
        current_path = None

    with open(args.input, 'r', encoding='utf-8') as src:
        for line in src:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            total += 1
            book_id = str(rec.get('book_id') or '')
            if book_id != current_book:
                close_book()
                current_book = book_id
                current_map = {}
                current_path = os.path.join(qa_dir, '%s.js' % book_id)
                book_handle = open(current_path, 'w', encoding='utf-8', newline='\n')
                book_counts[book_id] = 0
                books_by_id[book_id] = {
                    'id': book_id,
                    'title': rec.get('book_title') or '',
                    'author': rec.get('author') or '',
                    'top_category': rec.get('top_category') or '',
                    'count': 0,
                }
            current_map[rec['id']] = rec
            book_counts[book_id] += 1
            books_by_id[book_id]['count'] = book_counts[book_id]
            entries.append([
                rec['id'],
                book_id,
                preview_text(rec.get('question', '')),
                rec.get('question_page'),
                rec.get('answer_page'),
            ])
            if total % 5000 == 0:
                print('Processed', total, 'Q&A records…')
    close_book()

    books = list(books_by_id.values())
    books.sort(key=lambda b: (-b['count'], int(b['id']) if b['id'].isdigit() else 0))
    index_data = {
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'source': 'fatawa_qa_dataset/fatawa_qa.jsonl',
        'stats': {
            'records': total,
            'books_with_qa': len(books),
            'top_categories': sorted({b['top_category'] for b in books if b['top_category']}),
        },
        'books': books,
        'entries': entries,
    }
    index_js = os.path.join(out_dir, 'qa_index.js')
    with open(index_js, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write('window.FATAWA_QA_INDEX=')
        json.dump(index_data, handle, ensure_ascii=False, separators=(',', ':'))
        handle.write(';\n')

    total_qa_bytes = sum(
        os.path.getsize(os.path.join(qa_dir, f)) for f in os.listdir(qa_dir) if f.endswith('.js')
    )
    print('Q&A records:', total)
    print('Q&A books:', len(books))
    print('Index JS:', index_js, '(%.1f MB)' % (os.path.getsize(index_js) / 1e6))
    print('Q&A book files:', len(books), '(%.1f MB)' % (total_qa_bytes / 1e6))
    print('Done in %.1fs' % (time.time() - started))


if __name__ == '__main__':
    main()
