#!/usr/bin/env python3
"""Extract Urdu Q&A pairs from the Maktaba Jibreel Fatawa & Fiqh dataset.

Reads ../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl and detects question
and answer passages marked with سوال / سؤال and جواب / الجواب inside the
page text of each book.

Writes in the same dataset convention as BanuriIftaScrap:
- fatawa_qa.jsonl : one Q&A object per line
- fatawa_qa.json  : deduplicated JSON array
- progress.json   : completed book IDs, failed books, timestamps
- status.json     : summary metadata and file sizes
- README.md       : counts, schema and usage notes

Standard library only.
"""

import argparse
import bisect
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from datetime import datetime, timezone

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATASET = os.path.abspath(os.path.join(
    SCRIPT_DIR, '..', 'fatawa_fiqh_dataset', 'fatawa_fiqh_books.jsonl'
))
JSONL_NAME = 'fatawa_qa.jsonl'
JSON_NAME = 'fatawa_qa.json'

QUESTION_MARK = r'(?:سوال|سؤال)'
ANSWER_MARK = (
    r'(?:الجواب|جواب|'
    r'و\s*من[ھهہ]\s*الصد[یي]ق\s*و\s*الص[ّ]?واب|'
    r'و\s*من[ھهہ]\s*الصدق\s*و\s*الص[ّ]?واب)'
)
MARKER_RE = re.compile(
    r'(?m)^[ \t\u00A0]*(?P<marker1>' + QUESTION_MARK + '|' + ANSWER_MARK + r')(?![\u0600-\u06FF])[ \t\u00A0]*[:：؛\-–—]?[ \t\u00A0]*'
    r'|(?<![\u0600-\u06FF])(?P<marker2>' + QUESTION_MARK + '|' + ANSWER_MARK + r')(?![\u0600-\u06FF])[ \t\u00A0]*[:：؛\-–—][ \t\u00A0]*'
)
ANSWER_PREFIX_RE = re.compile(
    r'^\s*(?:'
    r'باسم\s*مل[ھهہ]م\s*الصواب|'
    r'باسم\s*مل[ھهہ]م\s*الصّواب|'
    r'و\s*من[ھهہ]\s*الصد[یي]ق\s*و\s*الص[ّ]?واب|'
    r'و\s*من[ھهہ]\s*الصدق\s*و\s*الص[ّ]?واب|'
    r'الجواب\s*[:：؛]?'
    r')\s*[،,۔\.\-–—]*\s*',
    re.UNICODE
)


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


def atomic_write_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def clean_page_text(text):
    text = str(text or '').replace('\r\n', '\n').replace('\r', '\n')
    text = re.sub(r'</?(?:urh1|arh1)>', '\n', text, flags=re.I)
    text = re.sub(r'<[^>]{1,120}>', ' ', text)
    text = text.replace('\u00A0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n[ \t]+', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def clean_field(text):
    text = str(text or '').replace('\u00A0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n[ \t]+', '\n', text)
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'^[\s:：؛,،\-–—]+', '', text)
    text = re.sub(r'[\s:：؛,،\-–—]+$', '', text)
    return text.strip()


def norm_key(text):
    text = text.lower()
    text = re.sub(r'[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]', '', text)
    text = re.sub(r'[أإآٱ]', 'ا', text)
    text = text.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def build_heading_lookup(toc):
    entries = []
    for item in (toc or []):
        try:
            page = int(str(item.get('page', '')).strip())
        except (TypeError, ValueError):
            continue
        heading = str(item.get('heading', '')).strip()
        if heading:
            entries.append((page, heading))
    entries.sort(key=lambda x: x[0])
    return [e[0] for e in entries], [e[1] for e in entries]


def heading_for_page(page, pages, headings):
    if not pages:
        return ''
    idx = bisect.bisect_right(pages, page) - 1
    if idx < 0:
        return ''
    return headings[idx]


def extract_pairs(book):
    pages = book.get('pages') or []
    toc = book.get('toc') or []
    pages_sorted, headings = build_heading_lookup(toc)
    results = []
    current = None
    mode = None
    seen = set()

    def append_to_current(fragment):
        if current is None or not fragment:
            return
        if current[mode]:
            current[mode] += '\n' + fragment
        else:
            current[mode] = fragment

    def flush_pair():
        nonlocal current
        if not current:
            return
        pair = current
        current = None
        q = clean_field(pair['q'])
        a = clean_field(ANSWER_PREFIX_RE.sub('', pair['a'], count=1))
        # Remove a trailing heading line such as "... :" left from the next section.
        a_lines = a.split('\n')
        while len(a_lines) > 1:
            last = a_lines[-1].strip()
            if last and len(last) <= 180 and last.endswith((':', '：', '؛')):
                a_lines.pop()
                while a_lines and not a_lines[-1].strip():
                    a_lines.pop()
            else:
                break
        a = '\n'.join(a_lines).strip()
        if len(q) < 20 or len(a) < 20:
            return
        if q in ('سوال', 'سؤال') or a in ('جواب', 'الجواب'):
            return
        q = q[:40000].strip()
        a = a[:40000].strip()
        dedupe_key = hashlib.sha1((norm_key(q)[:600] + '|' + norm_key(a)[:600]).encode('utf-8')).hexdigest()
        if dedupe_key in seen:
            return
        seen.add(dedupe_key)
        results.append({
            'question': q,
            'answer': a,
            'question_page': pair['question_page'],
            'answer_page': pair['answer_page'] if pair['answer_page'] is not None else pair['question_page'],
            'toc_heading': heading_for_page(pair['question_page'], pages_sorted, headings),
        })

    for page in pages:
        page_no = page.get('page')
        text = clean_page_text(page.get('text', ''))
        if not text:
            continue
        markers = list(MARKER_RE.finditer(text))
        if not markers:
            if current is not None:
                append_to_current(text)
            continue
        before = text[:markers[0].start()].strip()
        first_marker = markers[0].group('marker1') or markers[0].group('marker2') or ''
        first_is_question = first_marker.startswith('س')
        heading_before_question = (
            first_is_question and len(before) <= 300 and
            before.rstrip().endswith((':', '：', '؛'))
        )
        if before and current is not None and not heading_before_question:
            append_to_current(before)
        for i, match in enumerate(markers):
            raw_marker = match.group('marker1') or match.group('marker2') or ''
            kind = 'q' if raw_marker.startswith('س') else 'a'
            end = markers[i + 1].start() if i + 1 < len(markers) else len(text)
            segment = text[match.end():end].strip()
            if kind == 'q':
                # New question: keep the previous pair only if it got an answer.
                if current is not None and clean_field(current['a']):
                    flush_pair()
                if current is None:
                    current = {
                        'q': segment,
                        'a': '',
                        'question_page': page_no,
                        'answer_page': None,
                    }
                    mode = 'q'
                else:
                    # Previous question had no answer; replace it with the new question.
                    current = {
                        'q': segment,
                        'a': '',
                        'question_page': page_no,
                        'answer_page': None,
                    }
                    mode = 'q'
            else:
                if current is None:
                    mode = 'a'
                    continue
                if not clean_field(current['a']):
                    current['answer_page'] = page_no
                mode = 'a'
                append_to_current(segment)
    flush_pair()

    # Final record shaping.
    book_id = str(book.get('book_id') or book.get('id') or '')
    output = []
    extracted_at = utc_now()
    for idx, pair in enumerate(results, 1):
        qid = '%s-%05d' % (book_id, idx)
        heading = pair.get('toc_heading') or ''
        output.append({
            'id': qid,
            'key': qid,
            'source': 'maktaba_jibreel',
            'institution': 'Maktaba Jibreel',
            'book_id': book_id,
            'book_title': book.get('title') or '',
            'title': heading or book.get('title') or '',
            'author': book.get('author') or '',
            'mufti': book.get('author') or '',
            'publisher': book.get('publisher') or '',
            'language': book.get('language') or 'ur',
            'category': book.get('category') or '',
            'category_path': book.get('category_path') or [],
            'top_category': book.get('top_category') or '',
            'toc_heading': heading,
            'question': pair['question'],
            'answer': pair['answer'],
            'question_page': pair['question_page'],
            'answer_page': pair['answer_page'],
            'pdf_filename': book.get('pdf_filename') or '',
            'url': '',
            'extracted_at': extracted_at,
        })
    return output


def rebuild_json_array(jsonl_path, json_path):
    tmp = json_path + '.tmp'
    written = 0
    with open(jsonl_path, 'r', encoding='utf-8') as src, \
            open(tmp, 'w', encoding='utf-8', newline='\n') as dst:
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
    os.replace(tmp, json_path)
    return written


def write_readme(output_dir, stats, status):
    per_book = stats['pairs_per_book']
    top_books = sorted(per_book.items(), key=lambda kv: -kv[1])[:10]
    top_books_lines = '\n'.join(
        '| `%s` | %s | %s |' % (bid, count, stats['titles'].get(bid, ''))
        for bid, count in top_books
    )
    readme = """# Fatawa Q&A Dataset — Maktaba Jibreel

Urdu question-and-answer dataset extracted from the Fatawa books in the Maktaba Jibreel library.
Question and answer passages are detected from **سوال / سؤال** and **جواب / الجواب** markers in the page text.

## Summary

| Metric | Value |
| --- | --- |
| Total Q&A records | **{records:,}** |
| Books scanned | {books_scanned:,} |
| Books with at least one Q&A pair | {books_with_pairs:,} |
| Books with no detected pairs | {books_without_pairs:,} |
| Failed / skipped books | {failed:,} |
| Language | Urdu (`ur`) |
| Top categories included | `فتاوی`, `فقہ اور اصول فقہ` |
| Source dataset | `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl` |
| Generated | {generated} |

## Folder Files

| File | Size | Description |
| --- | ---: | --- |
| [`build_fatawa_qa_dataset.py`](./build_fatawa_qa_dataset.py) | {script_size} | Python builder (standard library only) |
| [`fatawa_qa.jsonl`](./fatawa_qa.jsonl) | {jsonl_size} | JSON Lines Q&A dataset (one pair per line) |
| [`fatawa_qa.json`](./fatawa_qa.json) | {json_size} | Deduplicated JSON array |
| [`progress.json`](./progress.json) | {progress_size} | Completed books and counts |
| [`status.json`](./status.json) | auto-generated | Status, counts and file sizes |

## JSON Schema

```json
{{
  "id": "4780-00001",
  "key": "4780-00001",
  "source": "maktaba_jibreel",
  "institution": "Maktaba Jibreel",
  "book_id": "4780",
  "book_title": "کتاب المسائل جلد 2",
  "title": "طہارت کے مسائل",
  "author": "مولانا مفتی سید محمد سلمان منصور پوری صاحب",
  "mufti": "مولانا مفتی سید محمد سلمان منصور پوری صاحب",
  "publisher": "المرکز العلمی للنشر والتحقیق مراد آباد",
  "language": "ur",
  "category": "فتاوی/...",
  "category_path": ["فتاوی", "..."],
  "top_category": "فتاوی",
  "toc_heading": "طہارت کے مسائل",
  "question": "...",
  "answer": "...",
  "question_page": 12,
  "answer_page": 13,
  "pdf_filename": "KITABUL_MASAIL_VOL_2.pdf",
  "url": "",
  "extracted_at": "2026-12-15T..."
}}
```

## Books With Most Q&A Pairs

| Book ID | Pairs | Title |
| --- | ---: | --- |
{top_books_lines}

## How Pairs Are Extracted

1. Read each book's `pages` from `fatawa_fiqh_books.jsonl`.
2. Clean HTML-like tags (`<urh1>`, `<arh1>`) and whitespace.
3. Find standalone markers `سوال`, `سؤال`, `جواب`, `الجواب` at line start or followed by `:` / `؛` / `-`.
4. Group question text until the answer marker, and answer text until the next question marker (including across page breaks).
5. Strip common answer openings such as `باسم ملھم الصواب` and `ومنہ الصدیق والصواب`.
6. Keep pairs with at least 20 characters in both question and answer, and remove duplicate pairs within each book.

## Validate & Rebuild

```bash
python fatawa_qa_dataset/build_fatawa_qa_dataset.py
```

The script rebuilds `fatawa_qa.jsonl`, `fatawa_qa.json`, `progress.json`, `status.json` and this README from the source book dataset.

## Notes

- This is an automatic extraction. Long answers, multi-part questions and page breaks can still introduce edge cases. Review pairs before using them as high-stakes religious answers.
- Pairs keep the source `book_id`, page numbers and TOC heading so every answer can be verified in the original book.
""".format(
        records=stats['records'],
        books_scanned=stats['books_scanned'],
        books_with_pairs=stats['books_with_pairs'],
        books_without_pairs=stats['books_without_pairs'],
        failed=stats['failed'],
        generated=stats['generated'],
        script_size=status['files_human'].get('build_fatawa_qa_dataset.py', ''),
        jsonl_size=status['files_human'].get(JSONL_NAME, ''),
        json_size=status['files_human'].get(JSON_NAME, ''),
        progress_size=status['files_human'].get('progress.json', ''),
        top_books_lines=top_books_lines,
    )
    with open(os.path.join(output_dir, 'README.md'), 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(readme)


def build_status(output_dir, progress, stats):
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
    status = {
        'folder': os.path.basename(output_dir),
        'institution': 'Maktaba Jibreel',
        'location': 'Local .mjbz library (books/)',
        'website': '',
        'languages': ['ur'],
        'script': 'build_fatawa_qa_dataset.py',
        'status': 'completed',
        'has_been_run': True,
        'is_done': True,
        'last_done_date': progress['last_updated'],
        'completed_count': stats['records'],
        'failed_count': stats['failed'],
        'discovered_count': stats['books_scanned'],
        'estimated_total_count': stats['books_scanned'],
        'remaining_count': 0,
        'books_with_pairs': stats['books_with_pairs'],
        'books_without_pairs': stats['books_without_pairs'],
        'has_json': os.path.isfile(os.path.join(output_dir, JSON_NAME)),
        'has_jsonl': os.path.isfile(os.path.join(output_dir, JSONL_NAME)),
        'dataset_total_bytes': dataset_bytes,
        'dataset_total_human': human_size(dataset_bytes),
        'files_bytes': files_bytes,
        'files_human': files_human,
        'notes': 'Automatic سوال/جواب extraction from Maktaba Jibreel Fatawa/Fiqh book pages. '
                 'Book metadata, page numbers and TOC heading are kept for source verification.',
    }
    atomic_write_json(os.path.join(output_dir, 'status.json'), status)
    return status


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    parser = argparse.ArgumentParser(description='Build the Fatawa Q&A dataset')
    parser.add_argument('--dataset', default=DEFAULT_DATASET, help='Path to fatawa_fiqh_books.jsonl')
    parser.add_argument('--output-dir', default=SCRIPT_DIR, help='Output directory')
    parser.add_argument('--flush-every', type=int, default=10, help='Flush every N books')
    args = parser.parse_args()

    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)
    jsonl_path = os.path.join(output_dir, JSONL_NAME)
    json_path = os.path.join(output_dir, JSON_NAME)
    progress_path = os.path.join(output_dir, 'progress.json')

    started = time.time()
    print('Input:', args.dataset)
    print('Output:', output_dir)

    total_books = 0
    books_with_pairs = 0
    books_without_pairs = 0
    failed = {}
    pairs_per_book = {}
    titles = {}
    top_cat_counts = Counter()
    book_ids = []
    total_records = 0

    with open(jsonl_path, 'w', encoding='utf-8', newline='\n') as jsonl_handle:
        with open(args.dataset, 'r', encoding='utf-8') as src:
            for line in src:
                line = line.strip()
                if not line:
                    continue
                try:
                    book = json.loads(line)
                except Exception as exc:
                    failed['parse-error'] = str(exc)
                    continue
                total_books += 1
                book_id = str(book.get('book_id') or book.get('id') or '')
                try:
                    pairs = extract_pairs(book)
                except Exception as exc:
                    failed[book_id] = str(exc)
                    print('FAILED book', book_id, exc)
                    continue
                book_ids.append(book_id)
                titles[book_id] = book.get('title') or ''
                if pairs:
                    books_with_pairs += 1
                    pairs_per_book[book_id] = len(pairs)
                    top_cat_counts[book.get('top_category') or ''] += len(pairs)
                    for rec in pairs:
                        jsonl_handle.write(json.dumps(rec, ensure_ascii=False))
                        jsonl_handle.write('\n')
                    total_records += len(pairs)
                else:
                    books_without_pairs += 1
                if total_books % max(1, args.flush_every) == 0:
                    jsonl_handle.flush()
                    os.fsync(jsonl_handle.fileno())
                    print('Scanned %d books | pairs=%d | books with pairs=%d | no-pairs=%d' % (
                        total_books, total_records, books_with_pairs, books_without_pairs))
        jsonl_handle.flush()
        os.fsync(jsonl_handle.fileno())

    record_count = rebuild_json_array(jsonl_path, json_path)
    last_done = utc_now()
    progress = {
        'total_saved': record_count,
        'completed_count': len(book_ids),
        'failed_count': len(failed),
        'last_updated': last_done,
        'completed': book_ids,
        'failed': failed,
        'books_with_pairs': books_with_pairs,
        'books_without_pairs': books_without_pairs,
        'pairs_per_book': pairs_per_book,
        'pairs_by_top_category': dict(top_cat_counts),
    }
    atomic_write_json(progress_path, progress)
    stats = {
        'records': record_count,
        'books_scanned': total_books,
        'books_with_pairs': books_with_pairs,
        'books_without_pairs': books_without_pairs,
        'failed': len(failed),
        'generated': last_done,
        'pairs_per_book': pairs_per_book,
        'titles': titles,
    }
    status = build_status(output_dir, progress, stats)
    write_readme(output_dir, stats, status)

    print('DONE in %.1fs | records=%d | books=%d | with_pairs=%d | no_pairs=%d | failed=%d' % (
        time.time() - started, record_count, total_books, books_with_pairs, books_without_pairs, len(failed)))
    print('JSONL %.1f MB | JSON %.1f MB' % (
        os.path.getsize(jsonl_path) / 1e6, os.path.getsize(json_path) / 1e6))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
