#!/usr/bin/env python3
"""Extract Urdu Q&A pairs from the Maktaba Jibreel Fatawa & Fiqh dataset.

Reads ../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl and detects question
and answer passages marked with سوال / سؤال and جواب / الجواب inside the
page text of each book.

Handled source variants (see README):
- plain line markers      ``سوال:`` / ``جواب:`` / ``الجواب``
- bracketed markers       ``(سوال)`` / ``(جواب ۱)``
- numbered markers        ``(سوال ۵۱۳)`` / ``سوال ۵۱۳``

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
EXTRACTION_VERSION = 2

# ---------------------------------------------------------------------------
# Marker detection
# ---------------------------------------------------------------------------

# Order matters: "الجواب" must be tried before "جواب".
WORD_RE = re.compile(r'(?:الجواب|جواب|جوا\s+ب|سؤال|سوال|سو\s+ال)')
NUM_TAIL_RE = re.compile(
    r'^[ \t\u00A0]*[0-9\u06F0-\u06F9]{1,4}'
    r'(?:[ \t]*[/\\][ \t]*[0-9\u06F0-\u06F9]{1,4})?'
    r'[ \t]*(?:[\)\]]|$)'
)
NUM_PAREN_RE = re.compile(
    r'^[ \t\u00A0]*[\(\[]\s*[0-9\u06F0-\u06F9]{1,4}\s*[\)\]]'
    r'[ \t\u00A0]*(?:[:：؛\-–—]*)'
)
COLON_CHARS = ':：؛-–—…۔'
OPEN_BRACKETS = '([{'
CLOSE_BRACKETS = ')]}'
# Words that follow a line-start answer marker in the source books, e.g.
# "الجواب حامدا ومصلیا", "الجواب وباللہ التوفیق", "الجواب صحیح: ...".
ANSWER_OPENERS = {
    'وباللہ', 'وباﷲ', 'صحیح', 'صحیحہ', 'حامدا', 'حامداو', 'حامداومصلیا',
    'بعون', 'باسم', 'باسمہ', 'ومنہ', 'ومن', 'الحمد', 'یہ', 'درست', 'از',
    'دیگر', 'فقط', 'صورت', 'مسئلہ', 'بعد', 'سوال', 'جواب', 'الجواب',
}
QUESTION_OPENERS = {'نمبر'}

ANSWER_PREFIX_RE = re.compile(
    r'^\s*(?:'
    r'باسم\s*مل[ھهہ]م\s*الصواب|'
    r'باسم\s*مل[ھهہ]م\s*الصّواب|'
    r'و\s*من[ھهہ]\s*الصد[یي]ق\s*و\s*الص[ّ]?واب|'
    r'و\s*من[ھهہ]\s*الصدق\s*و\s*الص[ّ]?واب|'
    r'الجواب\s*[:：؛]?|'
    r'جواب\s*[:：؛]?'
    r')\s*[،,۔\.\-–—]*\s*',
    re.UNICODE
)

# ---------------------------------------------------------------------------
# Cleaning regexes
# ---------------------------------------------------------------------------

REF_RE = re.compile(r'<(urref|arref|enref)\b[^>]*>.*?</\1\s*>', re.I | re.S)
HEADING_TAG_RE = re.compile(
    r'<(urh1|urh2|urh3|arh1|arh2|arh3|enh1)\b[^>]*>(.*?)</\1\s*>',
    re.I | re.S
)
ANY_TAG_RE = re.compile(r'<[^>]{1,200}>')
CONTROL_RE = re.compile(
    '[\x00-\x08\x0B\x0C\x0E-\x1F\x7F'
    '\u200B-\u200F\u202A-\u202E\u2066-\u2069\uFEFF'
    '\u0602\u0603]'
)
SEP_RE = re.compile(r'^[\s\-–—_\.۔…]{8,}$')
PAGE_NUM_RE = re.compile(r'^[\s\-–—_\.]*[0-9\u06F0-\u06F9]{1,4}[\s\-–—_\.]*$')
LETTER_RE = re.compile(r'[\u0600-\u06FF]')
SENTENCE_END = ('۔', '.', '؟', '!', ':', '：', '؛')
CLOSERS = {
    'فقط', 'واللہ اعلم', 'واللہ تعالی اعلم', 'واللہ تعالیٰ اعلم',
    'واللہ الموفق', 'واللہ المستعان', 'حامدا ومصلیا', 'تم',
}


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


def norm_key(text):
    text = text.lower()
    text = re.sub(r'[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]', '', text)
    text = re.sub(r'[أإآٱ]', 'ا', text)
    text = text.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def heading_key(text):
    text = norm_key(text)
    text = re.sub(r'^[\s\(\)\[\]\{\}\u06F0-\u06F90-9\.۔:؛,،\-–—]+', '', text)
    return text.strip(' .۔:؛،,')


def clean_field(text):
    text = str(text or '').replace('\u00A0', ' ')
    text = CONTROL_RE.sub('', text)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n[ \t]+', '\n', text)
    text = re.sub(r'[ \t]+\n', '\n', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    # Strip leading punctuation left by the source markers ("سوال: ۔ ..." / "… کیا ...").
    text = re.sub(r'^[\s:：؛,،\-–—\.۔…\(\)\[\]\{\}«»]+', '', text)
    text = re.sub(r'[\s:：؛,،\-–—]+$', '', text)
    return text.strip()


# ---------------------------------------------------------------------------
# Page preprocessing
# ---------------------------------------------------------------------------

def page_heading_texts(raw):
    return [m.group(2) for m in HEADING_TAG_RE.finditer(raw or '')]


def add_heading(heading_keys, text):
    text = str(text or '')
    for part in re.split(r'[\r\n]+', text):
        part = part.strip().strip(COLON_CHARS + ' ')
        if not part:
            continue
        key = heading_key(part)
        if key:
            heading_keys.add(key)


def collect_headings(pages, toc):
    keys = set()
    for item in (toc or []):
        heading = str(item.get('heading', '') or '')
        if heading:
            add_heading(keys, heading)
    for page in pages:
        for heading in page_heading_texts(page.get('text', '')):
            add_heading(keys, heading)
    keys.discard(heading_key('فہرست'))
    keys.discard('')
    return keys


def light_lines(raw):
    text = str(raw or '').replace('\r\n', '\n').replace('\r', '\n')
    text = REF_RE.sub('\n', text)
    text = ANY_TAG_RE.sub(' ', text)
    text = CONTROL_RE.sub('', text)
    out = []
    for line in text.split('\n'):
        line = re.sub(r'[ \t]+', ' ', line).strip()
        if line:
            out.append(line)
    return out


def collect_boilerplate(pages):
    """Lines repeated on at least half of the pages are running headers."""
    counts = Counter()
    for page in pages:
        lines = light_lines(page.get('text', ''))
        edge = lines[:2] + lines[-2:]
        seen = set()
        for line in edge:
            if len(line) > 60:
                continue
            key = norm_key(line)
            if not key or 'سوال' in key or 'جواب' in key:
                continue
            seen.add(key)
        for key in seen:
            counts[key] += 1
    total = len(pages)
    if total < 10:
        return set()
    threshold = max(10, total // 2)
    return {key for key, count in counts.items() if count >= threshold}


def build_page_text(raw, boilerplate):
    text = str(raw or '').replace('\r\n', '\n').replace('\r', '\n')
    text = REF_RE.sub('\n', text)
    text = HEADING_TAG_RE.sub(lambda m: '\n' + m.group(2) + '\n', text)
    text = ANY_TAG_RE.sub(' ', text)
    text = text.replace('\u00A0', ' ')
    text = CONTROL_RE.sub('', text)
    out = []
    for line in text.split('\n'):
        if SEP_RE.match(line.strip()):
            # Footnote separator: everything below it is reference text.
            break
        line = re.sub(r'[ \t]+', ' ', line).strip()
        if not line:
            continue
        key = norm_key(line)
        if key and len(line) <= 100 and key in boilerplate:
            continue
        if PAGE_NUM_RE.match(line):
            continue
        out.append(line)
    return '\n'.join(out)


# ---------------------------------------------------------------------------
# Marker finding (line based, so line-start markers stay distinguishable)
# ---------------------------------------------------------------------------

def is_arabic_letter(ch):
    return ch.isalpha()


def find_markers(line):
    """Return [(start, end, kind)] for Q/A markers on one line."""
    found = []
    for match in WORD_RE.finditer(line):
        word = match.group(0)
        start, end = match.start(), match.end()
        if start > 0 and is_arabic_letter(line[start - 1]):
            continue
        if end < len(line) and is_arabic_letter(line[end]):
            continue
        before = line[:start]
        before_trimmed = before.strip(' \t\u00A0')
        # Line start, optionally after a list number/footnote ref, e.g. "۱۔ سوال".
        at_start = re.fullmatch(
            r'[\s\u00A0\(\[\{\)\]\}0-9\u06F0-\u06F9\.۔:؛,،\-–—]*', before
        ) is not None
        bracketed = before_trimmed.endswith(tuple(OPEN_BRACKETS))
        after = line[end:]
        tail = after.lstrip(' \t\u00A0')
        kind = 'q' if word.startswith('س') else 'a'
        marker_end = end
        ok = False
        if tail[:1] and tail[0] in COLON_CHARS:
            ok = True
        elif tail == '':
            ok = at_start
        elif tail[0] in CLOSE_BRACKETS:
            ok = at_start
            if ok:
                offset = len(after) - len(tail)
                marker_end = end + offset + 1
        else:
            num_paren = NUM_PAREN_RE.match(after)
            num_match = NUM_TAIL_RE.match(after)
            if at_start or bracketed:
                if num_paren:
                    ok = True
                    marker_end = end + num_paren.end()
                elif num_match:
                    ok = True
                    marker_end = end + num_match.end()
            if not ok and at_start:
                first_word = tail.split()[0] if tail.split() else ''
                first_word = norm_key(first_word).strip('.,،۔:؛!؟"\'')
                openers = ANSWER_OPENERS if kind == 'a' else QUESTION_OPENERS
                if first_word in openers:
                    ok = True
        if not ok:
            continue
        # Consume an opening bracket that directly precedes the marker.
        pos = start - 1
        while pos >= 0 and line[pos] in ' \t\u00A0':
            pos -= 1
        if pos >= 0 and line[pos] in OPEN_BRACKETS:
            start = pos
        found.append((start, marker_end, kind))
    # Drop overlapping matches (keep first).
    cleaned = []
    last_end = -1
    for item in found:
        if item[0] < last_end:
            continue
        cleaned.append(item)
        last_end = item[1]
    return cleaned


def is_heading_text(text, heading_keys):
    if not text or len(text) > 400:
        return False
    key = heading_key(text)
    if not key:
        return False
    if key in heading_keys:
        return True
    # A single line ending with a colon is usually a section title.
    line = text.strip()
    return len(line) <= 120 and line.endswith((':', '：', '؛')) and '\n' not in line


def looks_like_heading_block(text):
    """Heading block left over between an answer and the next question."""
    text = text.strip()
    if not text:
        return False
    if text.endswith((':', '：', '؛')):
        return True
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    if not lines or len(lines) > 6:
        return False
    if any(len(l) > 120 for l in lines):
        return False
    if any(l.endswith(('۔', '.', '؟', '!')) for l in lines):
        return False
    return True


# ---------------------------------------------------------------------------
# Extraction
# ---------------------------------------------------------------------------

def build_heading_lookup(toc):
    entries = []
    for item in (toc or []):
        try:
            page = int(str(item.get('page', '')).strip())
        except (TypeError, ValueError):
            continue
        heading = str(item.get('heading', '') or '').strip().strip(COLON_CHARS + ' ')
        if heading and heading_key(heading) != heading_key('فہرست'):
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


def is_toc_like_question(question, heading_keys):
    lines = [line.strip() for line in question.split('\n') if line.strip()]
    if len(lines) >= 3:
        short = sum(1 for line in lines if len(line) <= 110)
        colon = sum(1 for line in lines if line.endswith((':', '：')))
        dots = sum(1 for line in lines if re.search(r'(\.{3,}|۔{2,}|…{2,})', line))
        if (short / len(lines) >= 0.8 and colon / len(lines) >= 0.55
                and max(len(line) for line in lines) <= 130):
            return True
        if dots / len(lines) >= 0.4:
            return True
    keys = [heading_key(line) for line in lines if line]
    hits = sum(1 for key in keys if key and key in heading_keys)
    if hits >= 3:
        return True
    if hits >= 2 and len(lines) <= 6:
        return True
    return False


def trim_answer(answer, heading_keys):
    lines = [line.strip() for line in answer.split('\n')]
    lines = [line for line in lines if line]
    # Remove section headings that slipped into the answer.
    lines = [
        line for line in lines
        if not (len(line) <= 400 and heading_key(line) in heading_keys)
    ]
    # Trailing headings without sentence punctuation.
    removed = 0
    while len(lines) > 1 and removed < 8:
        last = lines[-1]
        if last in CLOSERS:
            break
        if len(last) <= 120 and last.endswith((':', '：', '؛')):
            lines.pop()
            removed += 1
            continue
        if (len(last) <= 90 and not last.endswith(SENTENCE_END)
                and not last.endswith('"') and sum(len(x) for x in lines) > 150
                and heading_key(last) not in CLOSERS):
            lines.pop()
            removed += 1
            continue
        break
    return '\n'.join(lines).strip()


def trim_question(question, heading_keys):
    lines = [line.strip() for line in question.split('\n')]
    lines = [line for line in lines if line]
    lines = [
        line for line in lines
        if not (len(line) <= 400 and heading_key(line) in heading_keys)
    ]
    return '\n'.join(lines).strip()


def accept_pair(question, answer, heading_keys):
    if len(question) < 20 or len(answer) < 20:
        return False
    if len(LETTER_RE.findall(question)) < 8 or len(LETTER_RE.findall(answer)) < 8:
        return False
    if heading_key(question) in heading_keys:
        return False
    if is_toc_like_question(question, heading_keys):
        return False
    if re.match(r'^\s*(?:جواب|الجواب)\s*[:：؛]', question):
        return False
    if re.match(r'^\s*(?:سوال|سؤال)\s*[:：؛]', answer):
        return False
    if question.strip() in ('سوال', 'سؤال') or answer.strip() in ('جواب', 'الجواب'):
        return False
    return True


def first_content_page(toc):
    """First page that has a real (non-TOC) heading entry, if the TOC is usable."""
    entries = []
    for item in (toc or []):
        heading = str(item.get('heading', '') or '').strip()
        if not heading or heading_key(heading) == heading_key('فہرست'):
            continue
        try:
            page = int(str(item.get('page', '')).strip())
        except (TypeError, ValueError):
            continue
        entries.append(page)
    if len(entries) < 5:
        return None
    return min(entries)


def extract_pairs(book, stats):
    pages = book.get('pages') or []
    toc = book.get('toc') or []
    heading_keys = collect_headings(pages, toc)
    boilerplate = collect_boilerplate(pages)
    toc_pages, toc_headings = build_heading_lookup(toc)
    content_start = first_content_page(toc)

    results = []
    current = None
    mode = None
    pending_heading = ''
    seen = set()

    def append_question(text):
        if current is None:
            return
        if current['q']:
            current['q'] += '\n' + text
        else:
            current['q'] = text

    def append_answer(text):
        if current is None:
            return
        if current['answer_page'] is None:
            current['answer_page'] = current['page']
        if current['a']:
            current['a'] += '\n' + text
        else:
            current['a'] = text

    def flush_pair():
        nonlocal current
        if current is None:
            return
        pair = current
        current = None
        question = clean_field(trim_question(pair['q'], heading_keys))
        answer = clean_field(ANSWER_PREFIX_RE.sub('', pair['a'], count=1))
        answer = trim_answer(answer, heading_keys)
        if not accept_pair(question, answer, heading_keys):
            stats['rejected'] += 1
            return
        question = question[:40000].strip()
        answer = answer[:40000].strip()
        dedupe_key = hashlib.sha1(
            (norm_key(question)[:600] + '|' + norm_key(answer)[:600]).encode('utf-8')
        ).hexdigest()
        if dedupe_key in seen:
            stats['duplicates_in_book'] += 1
            return
        seen.add(dedupe_key)
        results.append({
            'question': question,
            'answer': answer,
            'question_page': pair['page'],
            'answer_page': pair['answer_page'] or pair['page'],
            'heading': pair['heading'],
        })

    def start_question(segment):
        nonlocal current, mode
        if current is not None and current['a'].strip():
            flush_pair()
        if current is not None and not current['a'].strip():
            existing = current['q'].strip()
            # Keep several numbered sub-questions that share one answer.
            if 200 <= len(existing) and len(existing) + len(segment) <= 2500:
                append_question(segment.strip())
                mode = 'q'
                return
            current = None
        current = {
            'q': segment.strip(),
            'a': '',
            'page': page_no,
            'answer_page': None,
            'heading': pending_heading,
        }
        mode = 'q'

    def start_answer(segment):
        nonlocal mode
        if current is None:
            mode = 'a'
            return
        mode = 'a'
        if segment.strip():
            append_answer(segment.strip())

    def feed(text, allow_heading_flush):
        nonlocal mode, pending_heading
        text = text.strip()
        if not text:
            return
        if is_heading_text(text, heading_keys):
            if mode == 'a' and current is not None and current['a'].strip():
                if allow_heading_flush:
                    flush_pair()
                    pending_heading = text
                    mode = None
                # else: drop the heading line and keep the answer flowing
            elif mode == 'q':
                pass  # heading inside a question: ignore
            else:
                pending_heading = text
            return
        if current is None:
            return
        if mode == 'q':
            append_question(text)
        elif mode == 'a':
            append_answer(text)

    for page in pages:
        try:
            page_no = int(page.get('page'))
        except (TypeError, ValueError):
            page_no = 0
        if content_start is not None and page_no < content_start:
            continue
        text = build_page_text(page.get('text', ''), boilerplate)
        if not text:
            continue
        lines = text.split('\n')
        markers_per_line = [find_markers(line) for line in lines]
        has_q_after = [False] * (len(lines) + 1)
        for i in range(len(lines) - 1, -1, -1):
            has_q_after[i] = has_q_after[i + 1] or any(
                kind == 'q' for _, _, kind in markers_per_line[i]
            )
        for i, line in enumerate(lines):
            markers = markers_per_line[i]
            if not markers:
                feed(line, False)
                continue
            pos = 0
            for start, end, kind in markers:
                pre = line[pos:start]
                if pre.strip():
                    feed(pre, has_q_after[i + 1])
                if kind == 'q':
                    start_question('')
                else:
                    start_answer('')
                pos = end
            rest = line[pos:]
            if rest.strip():
                feed(rest, has_q_after[i + 1])

    flush_pair()

    book_id = str(book.get('book_id') or book.get('id') or '')
    output = []
    extracted_at = utc_now()
    for idx, pair in enumerate(results, 1):
        qid = '%s-%05d' % (book_id, idx)
        heading = clean_field(pair['heading'])
        toc_heading = heading_for_page(pair['question_page'], toc_pages, toc_headings)
        output.append({
            'id': qid,
            'key': qid,
            'source': 'maktaba_jibreel',
            'institution': 'Maktaba Jibreel',
            'book_id': book_id,
            'book_title': book.get('title') or '',
            'title': heading or toc_heading or book.get('title') or '',
            'author': book.get('author') or '',
            'mufti': book.get('author') or '',
            'publisher': book.get('publisher') or '',
            'language': book.get('language') or 'ur',
            'category': book.get('category') or '',
            'category_path': book.get('category_path') or [],
            'top_category': book.get('top_category') or '',
            'toc_heading': heading or toc_heading,
            'toc_section': toc_heading,
            'question': pair['question'],
            'answer': pair['answer'],
            'question_page': pair['question_page'],
            'answer_page': pair['answer_page'],
            'pdf_filename': book.get('pdf_filename') or '',
            'source_file': book.get('file_name') or '',
            'url': '',
            'extracted_at': extracted_at,
        })
    return output


# ---------------------------------------------------------------------------
# Output files
# ---------------------------------------------------------------------------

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
| Rejected candidate pairs | {rejected:,} |
| Duplicate pairs removed | {duplicates:,} |
| Mean question length | {mean_q:,.0f} chars |
| Mean answer length | {mean_a:,.0f} chars |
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
  "toc_section": "کتاب الطہارۃ",
  "question": "...",
  "answer": "...",
  "question_page": 12,
  "answer_page": 13,
  "pdf_filename": "KITABUL_MASAIL_VOL_2.pdf",
  "source_file": "4780.mjbz",
  "url": "",
  "extracted_at": "2026-12-15T..."
}}
```

`toc_heading` is the nearest inline section/fatwa heading found directly above the question
(from the book's `<urh1>`-style headings). `toc_section` is the table-of-contents heading for
the question page. `pdf_filename` is empty for `.mjbz` library files that have no PDF.

## Books With Most Q&A Pairs

| Book ID | Pairs | Title |
| --- | ---: | --- |
{top_books_lines}

## How Pairs Are Extracted

1. Read each book's `pages` from `fatawa_fiqh_books.jsonl`.
2. Remove footnote blocks (`<urref>` / `<arref>`), footnote separators, tagged page headers
   and page numbers.
3. Detect markers in all the forms used by the source books:
   `سوال:` / `جواب:` / `الجواب`, `(سوال)` / `(جواب ۱)`, `(سوال ۵۱۳)` and `سوال ۵۱۳`.
4. Collect the section headings of each book from the TOC and from inline heading tags,
   and use them to close an answer when the next section starts.
5. Group question text until the answer marker, and answer text until the next question
   marker, including across page breaks. Several numbered questions that share one answer
   are merged into a single multi-part question instead of being dropped.
6. Strip answer openings such as `باسم ملھم الصواب` and `ومنہ الصدیق والصواب`, answer
   footnotes and trailing section headings.
7. Reject TOC/index fragments, heading-only fragments, markers-only records and pairs
   shorter than 20 characters in either field.
8. Remove duplicate pairs, first inside a book and then across the whole dataset.

## Validate & Rebuild

```bash
python fatawa_qa_dataset/build_fatawa_qa_dataset.py
```

The script rebuilds `fatawa_qa.jsonl`, `fatawa_qa.json`, `progress.json`, `status.json` and this README from the source book dataset.

## Notes

- This is an automatic extraction. OCR noise, multi-column layouts and page breaks can still
  introduce edge cases. Review pairs before using them as high-stakes religious answers.
- Pairs keep the source `book_id`, page numbers, `source_file` and heading so every answer can
  be verified in the original book.
- `status.json` includes the validation counters (`rejected`, `duplicates_removed`,
  `mean_question_chars`, `mean_answer_chars`).
""".format(
        records=stats['records'],
        books_scanned=stats['books_scanned'],
        books_with_pairs=stats['books_with_pairs'],
        books_without_pairs=stats['books_without_pairs'],
        failed=stats['failed'],
        rejected=stats['rejected'],
        duplicates=stats['duplicates'],
        mean_q=stats['mean_question_chars'],
        mean_a=stats['mean_answer_chars'],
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
        'extraction_version': EXTRACTION_VERSION,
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
        'rejected_pairs': stats['rejected'],
        'duplicates_removed': stats['duplicates'],
        'mean_question_chars': stats['mean_question_chars'],
        'mean_answer_chars': stats['mean_answer_chars'],
        'has_json': os.path.isfile(os.path.join(output_dir, JSON_NAME)),
        'has_jsonl': os.path.isfile(os.path.join(output_dir, JSONL_NAME)),
        'dataset_total_bytes': dataset_bytes,
        'dataset_total_human': human_size(dataset_bytes),
        'files_bytes': files_bytes,
        'files_human': files_human,
        'notes': 'Automatic سوال/جواب extraction from Maktaba Jibreel Fatawa/Fiqh book pages. '
                 'Handles plain, bracketed and numbered markers; strips footnotes and section '
                 'headings. Book metadata, page numbers and headings are kept for source verification.',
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
    parser.add_argument('--limit', type=int, default=0, help='Only process first N books (testing)')
    parser.add_argument('--book', action='append', default=[], help='Only process these book IDs (testing)')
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
    rejected = 0
    duplicates = 0
    sum_q = 0
    sum_a = 0
    global_seen = set()
    wanted = set(str(x) for x in args.book)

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
                book_id = str(book.get('book_id') or book.get('id') or '')
                if wanted and book_id not in wanted:
                    continue
                if args.limit and total_books >= args.limit:
                    break
                total_books += 1
                book_stats = {'rejected': 0, 'duplicates_in_book': 0}
                try:
                    pairs = extract_pairs(book, book_stats)
                except Exception as exc:
                    failed[book_id] = str(exc)
                    print('FAILED book', book_id, exc)
                    continue
                rejected += book_stats['rejected']
                book_ids.append(book_id)
                titles[book_id] = book.get('title') or ''
                kept = []
                for rec in pairs:
                    dedupe_key = hashlib.sha1(
                        (rec['question'] + '\x00' + rec['answer']).encode('utf-8')
                    ).hexdigest()
                    if dedupe_key in global_seen:
                        duplicates += 1
                        continue
                    global_seen.add(dedupe_key)
                    rec['id'] = rec['key'] = '%s-%05d' % (book_id, len(kept) + 1)
                    kept.append(rec)
                duplicates += book_stats['duplicates_in_book']
                if kept:
                    books_with_pairs += 1
                    pairs_per_book[book_id] = len(kept)
                    top_cat_counts[book.get('top_category') or ''] += len(kept)
                    for rec in kept:
                        jsonl_handle.write(json.dumps(rec, ensure_ascii=False))
                        jsonl_handle.write('\n')
                        sum_q += len(rec['question'])
                        sum_a += len(rec['answer'])
                    total_records += len(kept)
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
        'rejected_pairs': rejected,
        'duplicates_removed': duplicates,
        'extraction_version': EXTRACTION_VERSION,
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
        'rejected': rejected,
        'duplicates': duplicates,
        'mean_question_chars': (sum_q / record_count) if record_count else 0,
        'mean_answer_chars': (sum_a / record_count) if record_count else 0,
    }
    status = build_status(output_dir, progress, stats)
    write_readme(output_dir, stats, status)

    print('DONE in %.1fs | records=%d | books=%d | with_pairs=%d | no_pairs=%d | failed=%d | rejected=%d | dup=%d' % (
        time.time() - started, record_count, total_books, books_with_pairs,
        books_without_pairs, len(failed), rejected, duplicates))
    print('JSONL %.1f MB | JSON %.1f MB' % (
        os.path.getsize(jsonl_path) / 1e6, os.path.getsize(json_path) / 1e6))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
