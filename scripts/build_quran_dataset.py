#!/usr/bin/env python3
"""Build the Maktaba Jibreel Qur'an dataset (ayah-aligned tafsir + translations).

Outputs (all UTF-8, standard library only):

- quran_books.jsonl / quran_books.json
      One record per Qur'an-category book (metadata + TOC + pages), same schema
      as the other Maktaba Jibreel datasets.
- quran_ayahs.jsonl
      One record per (book, surah, ayah) for ayah-aligned books: arabic text,
      translation, tafsir, footnotes and page number. ayah 0 = the basmala page
      that precedes every surah except al-Fatiha and an-Nas.
- quran_parallel.jsonl
      One record per (surah, ayah) merging every translation and every tafsir of
      that ayah into a single object (parallel corpus, sorted by surah/ayah).
- quran_index.json
      Surah table (number, name, ayah count) + which books cover each surah.
- progress.json / status.json

Alignment strategy:

1. `ref`        - page text starts with a `SSS:AAA` reference (40 books with
                  exactly 6348 pages / 6348 unique references).
2. `positional` - no references, but exactly 6348 non-empty pages and <qr>
                  blocks on >=95% of them; canonical order maps page -> ayah.
3. `page`       - everything else (Qur'an sciences, glossaries, image-only
                  scans with a small text layer): stored page-by-page only.

Standard library only.
"""

import argparse
import glob
import json
import os
import re
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, '..'))
sys.path.insert(0, SCRIPT_DIR)

import mj_dataset_lib as lib  # noqa: E402

DEFAULT_CATALOG = os.path.join(REPO_ROOT, 'books', 'maktaba_jibreel_catalog.sqlite')
DEFAULT_BOOKS_DIR = os.path.join(REPO_ROOT, 'books')
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, 'quran_dataset')
DEFAULT_KEYWORDS = ['قرآن کریم']

JSONL_NAME = 'quran_books.jsonl'
JSON_NAME = 'quran_books.json'
AYAHS_NAME = 'quran_ayahs.jsonl'
PARALLEL_NAME = 'quran_parallel.jsonl'
INDEX_NAME = 'quran_index.json'

# Surah table (Hafs numbering): (number, Arabic name, ayah count).
SURAHS = [
    (1, 'الفاتحة', 7), (2, 'البقرة', 286), (3, 'آل عمران', 200), (4, 'النساء', 176),
    (5, 'المائدة', 120), (6, 'الأنعام', 165), (7, 'الأعراف', 206), (8, 'الأنفال', 75),
    (9, 'التوبة', 129), (10, 'يونس', 109), (11, 'هود', 123), (12, 'يوسف', 111),
    (13, 'الرعد', 43), (14, 'إبراهيم', 52), (15, 'الحجر', 99), (16, 'النحل', 128),
    (17, 'الإسراء', 111), (18, 'الكهف', 110), (19, 'مريم', 98), (20, 'طه', 135),
    (21, 'الأنبياء', 112), (22, 'الحج', 78), (23, 'المؤمنون', 118), (24, 'النور', 64),
    (25, 'الفرقان', 77), (26, 'الشعراء', 227), (27, 'النمل', 93), (28, 'القصص', 88),
    (29, 'العنكبوت', 69), (30, 'الروم', 60), (31, 'لقمان', 34), (32, 'السجدة', 30),
    (33, 'الأحزاب', 73), (34, 'سبأ', 54), (35, 'فاطر', 45), (36, 'يس', 83),
    (37, 'الصافات', 182), (38, 'ص', 88), (39, 'الزمر', 75), (40, 'غافر', 85),
    (41, 'فصلت', 54), (42, 'الشورى', 53), (43, 'الزخرف', 89), (44, 'الدخان', 59),
    (45, 'الجاثية', 37), (46, 'الأحقاف', 35), (47, 'محمد', 38), (48, 'الفتح', 29),
    (49, 'الحجرات', 18), (50, 'ق', 45), (51, 'الذاريات', 60), (52, 'الطور', 49),
    (53, 'النجم', 62), (54, 'القمر', 55), (55, 'الرحمن', 78), (56, 'الواقعة', 96),
    (57, 'الحديد', 29), (58, 'المجادلة', 22), (59, 'الحشر', 24), (60, 'الممتحنة', 13),
    (61, 'الصف', 14), (62, 'الجمعة', 11), (63, 'المنافقون', 11), (64, 'التغابن', 18),
    (65, 'الطلاق', 12), (66, 'التحريم', 12), (67, 'الملك', 30), (68, 'القلم', 52),
    (69, 'الحاقة', 52), (70, 'المعارج', 44), (71, 'نوح', 28), (72, 'الجن', 28),
    (73, 'المزمل', 20), (74, 'المدثر', 56), (75, 'القيامة', 40), (76, 'الإنسان', 31),
    (77, 'المرسلات', 50), (78, 'النبأ', 40), (79, 'النازعات', 46), (80, 'عبس', 42),
    (81, 'التكوير', 29), (82, 'الانفطار', 19), (83, 'المطففين', 36), (84, 'الانشقاق', 25),
    (85, 'البروج', 22), (86, 'الطارق', 17), (87, 'الأعلى', 19), (88, 'الغاشية', 26),
    (89, 'الفجر', 30), (90, 'البلد', 20), (91, 'الشمس', 15), (92, 'الليل', 21),
    (93, 'الضحى', 11), (94, 'الشرح', 8), (95, 'التين', 8), (96, 'العلق', 19),
    (97, 'القدر', 5), (98, 'البينة', 8), (99, 'الزلزلة', 8), (100, 'العاديات', 11),
    (101, 'القارعة', 11), (102, 'التكاثر', 8), (103, 'العصر', 3), (104, 'الهمزة', 9),
    (105, 'الفيل', 5), (106, 'قريش', 4), (107, 'الماعون', 7), (108, 'الكوثر', 3),
    (109, 'الكافرون', 6), (110, 'النصر', 3), (111, 'المسد', 5), (112, 'الإخلاص', 4),
    (113, 'الفلق', 5), (114, 'الناس', 6),
]
SURAH_NAME = {n: name for n, name, _ in SURAHS}
# Basmala pages exist for suras 2..113 (112 pages, 6236 ayahs + 112 = 6348).
BASMALA_SURAHS = set(range(2, 114))


def canonical_refs():
    refs = []
    for number, _name, ayahs in SURAHS:
        if number in BASMALA_SURAHS:
            refs.append((number, 0))
        for ayah in range(1, ayahs + 1):
            refs.append((number, ayah))
    return refs


CANONICAL = canonical_refs()

REF_RE = re.compile(r'^\s*(\d{1,3})\s*[:/]\s*(\d{1,3})\s*$')
QR_RE = re.compile(r'<qr>(.*?)</qr>', re.S | re.I)
UR_RE = re.compile(r'<ur>(.*?)</ur>', re.S | re.I)
EN_RE = re.compile(r'<en>(.*?)</en>', re.S | re.I)
AR_RE = re.compile(r'<ar>(.*?)</ar>', re.S | re.I)
URREF_RE = re.compile(r'<urref>(.*?)</urref>', re.S | re.I)
ARREF_RE = re.compile(r'<arref>(.*?)</arref>', re.S | re.I)
TAG_RE = re.compile(r'<[^>]{1,40}>')
TRANSLATION_HEAD_RE = re.compile(r'<urh1>\s*ترجمہ\s*:?\s*</urh1>', re.I)
TAFSIR_HEAD_RE = re.compile(r'<urh1>\s*(?:تفسیر|تشریح|وضاحت)\s*:?\s*</urh1>', re.I)
LATIN_RE = re.compile(r'[A-Za-z]')
ARABIC_SCRIPT_RE = re.compile(r'[\u0600-\u06FF]')


def clean(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = TAG_RE.sub('', text)
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def detect_lang(text):
    if not text:
        return 'ur'
    latin = len(LATIN_RE.findall(text))
    arabic = len(ARABIC_SCRIPT_RE.findall(text))
    return 'en' if latin > arabic else 'ur'


def collect_blocks(zone):
    """Join <ur>/<urverse>/<hd> style blocks, falling back to loose text."""
    parts = []
    for regex in (UR_RE, EN_RE):
        parts.extend(clean(x) for x in regex.findall(zone))
    parts = [p for p in parts if p]
    if parts:
        return '\n'.join(parts)
    return clean(UR_RE.sub(' ', EN_RE.sub(' ', zone)))


def parse_page(page_text):
    """Split one page into arabic / translation / tafsir / footnotes."""
    footnotes = []
    for regex in (URREF_RE, ARREF_RE):
        for block in regex.findall(page_text):
            text = clean(block)
            if text:
                footnotes.append(text)

    body = ARREF_RE.sub(' ', URREF_RE.sub(' ', page_text))

    arabic = ' '.join(p for p in (clean(x) for x in QR_RE.findall(body)) if p)

    translation_head = TRANSLATION_HEAD_RE.search(body)
    tafsir_head = TAFSIR_HEAD_RE.search(body)

    if translation_head and tafsir_head and tafsir_head.start() > translation_head.start():
        translation_zone = body[translation_head.end():tafsir_head.start()]
        tafsir_zone = body[tafsir_head.end():]
    elif tafsir_head and (not translation_head or tafsir_head.start() < translation_head.start()):
        tafsir_zone = body[tafsir_head.end():translation_head.start()] if translation_head else body[tafsir_head.end():]
        translation_zone = body[translation_head.end():] if translation_head else ''
    elif translation_head:
        translation_zone = body[translation_head.end():]
        tafsir_zone = ''
    else:
        translation_zone = body
        tafsir_zone = ''

    translation = collect_blocks(translation_zone)
    tafsir = collect_blocks(tafsir_zone)

    if not tafsir and not translation_head and not tafsir_head:
        # book without headings: everything after the arabic is commentary
        leftover = clean(body)
        if arabic and arabic in leftover:
            leftover = leftover.replace(arabic, ' ', 1).strip()
        tafsir = leftover if leftover and leftover != translation else ''

    arabic_notes = '\n'.join(p for p in (clean(x) for x in AR_RE.findall(body)) if p)
    lang = detect_lang(translation or tafsir)

    return {
        'arabic': arabic,
        'translation': translation,
        'tafsir': tafsir,
        'arabic_notes': arabic_notes,
        'footnotes': footnotes,
        'lang': lang,
    }


def load_quran_books(catalog_path, keywords):
    terms = [k.strip() for k in keywords if k and k.strip()]
    where = ' OR '.join(["category_path LIKE ? ESCAPE '\\'"] * len(terms))
    params = []
    for term in terms:
        escaped = term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        params.append('%' + escaped + '%')
    return lib.load_books(catalog_path, where, params)


def align_book(pages):
    """Return (alignment, [(surah, ayah, page_no)], page_map)."""
    page_map = {p['page']: i for i, p in enumerate(pages)}
    refs = []
    for page in pages:
        first = page['text'].split('\n')[0].strip()
        match = REF_RE.match(first)
        refs.append((int(match.group(1)), int(match.group(2))) if match else None)

    if refs and all(r is not None for r in refs) and len(refs) == len(CANONICAL) and refs == CANONICAL:
        return 'ref', [(s, a, p['page']) for (s, a), p in zip(refs, pages)], page_map

    if refs and all(r is not None for r in refs) and len(set(refs)) == len(refs):
        return 'ref', [(r[0], r[1], p['page']) for r, p in zip(refs, pages)], page_map

    return 'page', [], page_map


def make_ayah_records(record, refs):
    by_page = {p['page']: p['text'] for p in record['pages']}
    book_id = str(record['book_id'])
    ayahs = []
    seen = set()
    for surah, ayah, page_no in refs:
        if not (1 <= int(surah) <= 114):
            continue
        if (surah, ayah) in seen:
            continue
        seen.add((surah, ayah))
        parsed = parse_page(by_page.get(page_no, ''))
        if record.get('text_role') == 'tafsir' and not parsed['tafsir'] and parsed['translation']:
            parsed['tafsir'] = parsed['translation']
            parsed['translation'] = ''
        ayahs.append({
            'id': '%s-%03d-%03d' % (book_id, surah, ayah),
            'key': '%s-%03d-%03d' % (book_id, surah, ayah),
            'source': 'maktaba_jibreel',
            'book_id': book_id,
            'book_title': record['title'],
            'author': record['author'],
            'language': parsed['lang'],
            'surah': surah,
            'surah_name': SURAH_NAME.get(surah, ''),
            'ayah': ayah,
            'is_basmala': ayah == 0,
            'page': page_no,
            'arabic': parsed['arabic'],
            'translation': parsed['translation'],
            'tafsir': parsed['tafsir'],
            'arabic_notes': parsed['arabic_notes'],
            'footnotes': parsed['footnotes'],
            'category': record['category'],
            'category_path': record['category_path'],
            'pdf_filename': record['pdf_filename'],
            'extracted_at': record['extracted_at'],
        })
    return ayahs


def extract_quran_book(book_meta, books_dir):
    record = lib.extract_book(book_meta, books_dir)
    alignment, refs, _page_map = align_book(record['pages'])
    record['quran_alignment'] = alignment
    record['ayah_count'] = len(refs)

    title = record['title']
    if alignment == 'page':
        role = 'page'
    elif 'تفسیر' in title or 'تفاسیر' in title:
        role = 'tafsir'
    else:
        role = 'translation'
    record['text_role'] = role

    present = set((s, a) for s, a, _p in refs)
    record['missing_ayahs'] = len(CANONICAL) - len(present) if alignment == 'ref' else 0
    record['has_basmala'] = any(a == 0 for _s, a in present)

    ayahs = make_ayah_records(record, refs)
    record['ayah_records'] = len(ayahs)
    return record, ayahs


# ---------------------------------------------------------------------------
# Deep alignment: books with no `SSS:AAA` headers (e.g. the Sindhi and some
# Urdu translations) are aligned by matching their <qr> text against the
# canonical ayah text collected from the `ref` books.
# ---------------------------------------------------------------------------
DIACRITICS_RE = re.compile(r'[\u0610-\u061A\u064B-\u065F\u06D6-\u06ED\u0640]')
NORM_MAP = str.maketrans({
    'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا', 'ى': 'ي', 'ئ': 'ي',
    'ؤ': 'و', 'ة': 'ه', 'ۃ': 'ه', 'ۀ': 'ه', 'ک': 'ك', 'ی': 'ي',
})
NON_ARABIC_RE = re.compile(r'[^\u0600-\u06FF]')
CANON_INDEX = {ref: i for i, ref in enumerate(CANONICAL)}


def normalize_arabic(text):
    text = text.replace('\u0670', 'ا')
    text = DIACRITICS_RE.sub('', text)
    text = text.translate(NORM_MAP)
    return NON_ARABIC_RE.sub('', text)


def build_canonical_texts(jsonl_path, max_books=4):
    """Collect one arabic text per ayah from books aligned by `ref`."""
    texts = {}
    used = 0
    with open(jsonl_path, 'r', encoding='utf-8') as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                continue
            if rec.get('quran_alignment') != 'ref' or used >= max_books:
                continue
            alignment, refs, _pm = align_book(rec['pages'])
            if len(refs) != len(CANONICAL):
                continue
            by_page = {p['page']: p['text'] for p in rec['pages']}
            filled = 0
            for surah, ayah, page_no in refs:
                key = (surah, ayah)
                if key in texts:
                    continue
                arabic = parse_page(by_page.get(page_no, ''))['arabic']
                norm = normalize_arabic(arabic)
                if len(norm) >= 3:
                    texts[key] = norm
                    filled += 1
            if filled:
                used += 1
                print('  canonical texts from book %s (+%d ayat)' % (rec['book_id'], filled), flush=True)
    return texts


def match_page_refs(pages, canon_texts):
    """Fuzzy-match every page to a canonical ayah; return (refs, coverage)."""
    import difflib

    prefix = {}
    for ref, text in canon_texts.items():
        prefix.setdefault(text[:4], []).append((ref, text))

    matched = []
    for position, page in enumerate(pages):
        norm = normalize_arabic(parse_page(page['text'])['arabic'])
        if len(norm) < 4:
            continue
        best = None
        for ref, text in prefix.get(norm[:4], ()):
            ratio = difflib.SequenceMatcher(None, norm, text).ratio()
            if best is None or ratio > best[0]:
                best = (ratio, ref)
        if best and best[0] >= 0.80:
            matched.append((position, CANON_INDEX[best[1]]))

    if not matched:
        return [], 0.0

    # Keep a strictly increasing (monotonic) sequence of matches.
    kept = []
    last = -1
    for position, index in matched:
        if index > last:
            kept.append((position, index))
            last = index

    assigned = {}
    for position, index in kept:
        assigned[position] = index
    for (p1, i1), (p2, i2) in zip(kept, kept[1:]):
        if i2 - i1 == p2 - p1:
            for offset in range(1, p2 - p1):
                assigned.setdefault(p1 + offset, i1 + offset)

    refs = []
    for position, index in sorted(assigned.items()):
        if 0 <= index < len(CANONICAL):
            surah, ayah = CANONICAL[index]
            refs.append((surah, ayah, pages[position]['page']))
    coverage = len(assigned) / float(len(pages)) if pages else 0.0
    return refs, coverage


def deep_align(output_dir, jsonl_path, ayahs_path):
    """Re-align books that have no ayah headers but a full page-per-ayah layout."""
    canon_texts = build_canonical_texts(jsonl_path)
    if len(canon_texts) < 6000:
        print('Deep align skipped: canonical texts incomplete (%d)' % len(canon_texts))
        return 0

    tmp_books = jsonl_path + '.tmp'
    new_ayahs = []
    updated = 0
    with open(jsonl_path, 'r', encoding='utf-8') as src, \
            open(tmp_books, 'w', encoding='utf-8', newline='\n') as dst:
        for line in src:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except Exception:
                dst.write(line + '\n')
                continue
            pages = rec.get('pages') or []
            if rec.get('quran_alignment') in ('positional', 'page') and len(pages) >= 6000:
                refs, coverage = match_page_refs(pages, canon_texts)
                if coverage >= 0.90:
                    ayahs = make_ayah_records(rec, refs)
                    rec['quran_alignment'] = 'match'
                    rec['alignment_coverage'] = round(coverage, 4)
                    rec['ayah_records'] = len(ayahs)
                    present = set((s, a) for s, a, _p in refs)
                    rec['missing_ayahs'] = len(CANONICAL) - len(present)
                    rec['has_basmala'] = any(a == 0 for _s, a in present)
                    new_ayahs.extend(ayahs)
                    updated += 1
                    print('  deep-aligned %s (%s) coverage=%.2f%%' % (
                        rec['book_id'], rec['title'][:40], coverage * 100), flush=True)
            dst.write(json.dumps(rec, ensure_ascii=False) + '\n')
        dst.flush()
        os.fsync(dst.fileno())
    lib.replace_with_retry(tmp_books, jsonl_path)

    if new_ayahs:
        existing = set()
        with open(ayahs_path, 'r', encoding='utf-8') as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    existing.add(json.loads(line)['id'])
                except Exception:
                    pass
        with open(ayahs_path, 'a', encoding='utf-8', newline='\n') as handle:
            for rec in new_ayahs:
                if rec['id'] in existing:
                    continue
                handle.write(json.dumps(rec, ensure_ascii=False) + '\n')
            handle.flush()
            os.fsync(handle.fileno())
    return updated


def write_parallel(jsonl_path, parallel_path, stats_sink, temp_dir):
    """Merge per-book ayah records into one record per (surah, ayah).
    Buckets records by surah on disk so peak RAM stays proportional to the
    largest surah (al-Baqarah, ~286 pages) instead of the whole corpus.
    """
    if os.path.isdir(temp_dir):
        shutil.rmtree(temp_dir)
    os.makedirs(temp_dir)
    buckets = {n: os.path.join(temp_dir, '%03d.jsonl' % n) for n, _x, _a in SURAHS}
    handles = {}
    try:
        with open(jsonl_path, 'r', encoding='utf-8') as src:
            for line in src:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                surah = int(rec.get('surah') or 0)
                if surah not in buckets:
                    continue
                handle = handles.get(surah)
                if handle is None:
                    handle = open(buckets[surah], 'a', encoding='utf-8', newline='\n')
                    handles[surah] = handle
                handle.write(line + '\n')
    finally:
        for handle in handles.values():
            handle.close()

    per_surah = {}
    total = 0
    with open(parallel_path, 'w', encoding='utf-8', newline='\n') as out:
        for number, _name, ayah_count in SURAHS:
            path = buckets[number]
            merged = {}
            if os.path.isfile(path):
                with open(path, 'r', encoding='utf-8') as handle:
                    for line in handle:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            rec = json.loads(line)
                        except Exception:
                            continue
                        key = int(rec.get('ayah') or 0)
                        entry = merged.get(key)
                        if entry is None:
                            entry = {
                                'surah': number,
                                'surah_name': rec['surah_name'],
                                'ayah': key,
                                'is_basmala': bool(rec.get('is_basmala')),
                                'arabic': '',
                                'translations': {},
                                'tafsirs': {},
                                'pages': {},
                            }
                            merged[key] = entry
                        if rec.get('arabic') and not entry['arabic']:
                            entry['arabic'] = rec['arabic']
                        if rec.get('translation'):
                            entry['translations'][rec['book_id']] = {
                                'book_title': rec['book_title'],
                                'author': rec['author'],
                                'language': rec['language'],
                                'text': rec['translation'],
                                'page': rec['page'],
                            }
                        if rec.get('tafsir'):
                            entry['tafsirs'][rec['book_id']] = {
                                'book_title': rec['book_title'],
                                'author': rec['author'],
                                'language': rec['language'],
                                'text': rec['tafsir'],
                                'page': rec['page'],
                            }
                        entry['pages'][rec['book_id']] = rec['page']
                        per_surah.setdefault(number, set()).add(rec['book_id'])
            for ayah in sorted(merged):
                out.write(json.dumps(merged[ayah], ensure_ascii=False) + '\n')
                total += 1
        out.flush()
        os.fsync(out.fileno())

    shutil.rmtree(temp_dir, ignore_errors=True)
    stats_sink['ayahs_merged'] = total
    stats_sink['books_per_surah'] = {n: sorted(v) for n, v in per_surah.items()}
    return total


def build_index(jsonl_path, ayahs_path, stats, index_path):
    books = []
    if os.path.isfile(jsonl_path):
        with open(jsonl_path, 'r', encoding='utf-8') as handle:
            for line in handle:
                line = line.strip()
                if line:
                    try:
                        books.append(json.loads(line))
                    except Exception:
                        pass

    surah_stats = {n: {'ayah_records': 0, 'translation_books': set(), 'tafsir_books': set()}
                   for n, _x, _a in SURAHS}
    if os.path.isfile(ayahs_path):
        with open(ayahs_path, 'r', encoding='utf-8') as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                entry = surah_stats.get(rec.get('surah'))
                if entry is None:
                    continue
                entry['ayah_records'] += 1
                if rec.get('translation'):
                    entry['translation_books'].add(rec['book_id'])
                if rec.get('tafsir'):
                    entry['tafsir_books'].add(rec['book_id'])

    surahs = []
    for number, name, ayahs in SURAHS:
        entry = surah_stats[number]
        surahs.append({
            'number': number,
            'name': name,
            'ayah_count': ayahs,
            'has_basmala': number in BASMALA_SURAHS,
            'ayah_records': entry['ayah_records'],
            'translation_books': sorted(entry['translation_books']),
            'tafsir_books': sorted(entry['tafsir_books']),
        })

    aligned = [b for b in books if b.get('quran_alignment') in ('ref', 'positional')]
    index = {
        'generated_at': lib.utc_now(),
        'source': 'maktaba_jibreel',
        'dataset': 'quran',
        'script': 'build_quran_dataset.py',
        'stats': {
            'books': len(books),
            'aligned_books': len(aligned),
            'ref_books': sum(1 for b in books if b.get('quran_alignment') == 'ref'),
            'match_books': sum(1 for b in books if b.get('quran_alignment') == 'match'),
            'positional_books': sum(1 for b in books if b.get('quran_alignment') == 'positional'),
            'page_only_books': sum(1 for b in books if b.get('quran_alignment') == 'page'),
            'surahs': len(SURAHS),
            'ayahs_in_quran': len(CANONICAL),
            'ayahs_in_quran_without_basmala': sum(a for _n, _x, a in SURAHS),
            'ayah_records': stats.get('ayah_records', 0),
            'parallel_ayahs': stats.get('ayahs_merged', 0),
            'translation_books': sorted({b for s in surahs for b in s['translation_books']}),
            'tafsir_books': sorted({b for s in surahs for b in s['tafsir_books']}),
        },
        'surahs': surahs,
        'books': [{
            'id': b['book_id'],
            'title': b['title'],
            'author': b['author'],
            'language': b['language'],
            'category': b['category'],
            'page_count': b['page_count'],
            'alignment': b.get('quran_alignment'),
            'text_role': b.get('text_role'),
            'ayah_records': b.get('ayah_records', 0),
            'missing_ayahs': b.get('missing_ayahs', 0),
            'pdf_filename': b['pdf_filename'],
        } for b in books],
    }
    lib.atomic_write_json(index_path, index)
    return index, books, surahs


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    parser = argparse.ArgumentParser(description='Build the Maktaba Jibreel Quran dataset')
    parser.add_argument('--catalog', default=DEFAULT_CATALOG)
    parser.add_argument('--books-dir', default=DEFAULT_BOOKS_DIR)
    parser.add_argument('--output-dir', default=DEFAULT_OUTPUT_DIR)
    parser.add_argument('--keywords', default=','.join(DEFAULT_KEYWORDS))
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--flush-every', type=int, default=10)
    parser.add_argument('--no-parallel', action='store_true', help='Skip quran_parallel.jsonl')
    parser.add_argument('--no-json', action='store_true', help='Skip the merged JSON array')
    parser.add_argument('--no-deep-align', action='store_true',
                        help='Skip text-based alignment of books without ayah headers')
    parser.add_argument('--rebuild', action='store_true')
    args = parser.parse_args()

    keywords = [k.strip() for k in args.keywords.split(',') if k.strip()]
    output_dir = os.path.abspath(args.output_dir)
    os.makedirs(output_dir, exist_ok=True)
    jsonl_path = os.path.join(output_dir, JSONL_NAME)
    json_path = os.path.join(output_dir, JSON_NAME)
    ayahs_path = os.path.join(output_dir, AYAHS_NAME)
    parallel_path = os.path.join(output_dir, PARALLEL_NAME)
    index_path = os.path.join(output_dir, INDEX_NAME)
    progress_path = os.path.join(output_dir, 'progress.json')

    started = time.time()
    selected = load_quran_books(args.catalog, keywords)
    print('Quran books selected:', len(selected))

    if args.rebuild:
        for path in (jsonl_path, json_path, ayahs_path, parallel_path, index_path, progress_path):
            if os.path.exists(path):
                os.remove(path)
    existing = lib.read_existing_keys(jsonl_path)
    existing_set = set(existing)
    pending = [b for b in selected if str(b['book_id']) not in existing_set]
    print('Already saved:', len(existing), '| Pending:', len(pending))

    meta = {
        'dataset': 'quran',
        'script': 'build_quran_dataset.py',
        'json_name': JSON_NAME,
        'jsonl_name': JSONL_NAME,
        'dataset_files': (JSONL_NAME, JSON_NAME, AYAHS_NAME, PARALLEL_NAME),
        'languages': ['ar', 'ur', 'en'],
        'categories': ['قرآن کریم'],
        'notes': "Ayah-aligned Qur'an corpus. quran_alignment=ref/positional books have one "
                 "record per surah:ayah (ayah 0 = basmala). page-only books are stored "
                 "page-by-page only. Original <qr>/<ur>/<ar> markup is stripped; footnotes "
                 "are kept in the footnotes field.",
    }
    rules = {'category_prefixes': ['قرآن کریم'], 'keywords': keywords}

    completed = list(existing)
    failed = {}
    skipped = {}
    ayah_records_written = 0

    if pending:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
            futures = {executor.submit(extract_quran_book, b, args.books_dir): b for b in pending}
            processed = 0
            with open(jsonl_path, 'a', encoding='utf-8', newline='\n') as handle, \
                    open(ayahs_path, 'a', encoding='utf-8', newline='\n') as ayah_handle:
                for future in as_completed(futures):
                    book = futures[future]
                    book_id = str(book['book_id'])
                    try:
                        record, ayahs = future.result()
                    except Exception as exc:
                        failed[book_id] = str(exc)
                        print('FAILED %s: %s' % (book_id, exc))
                        continue
                    if record['text_length'] < lib.MIN_TEXT_CHARS:
                        skipped[book_id] = 'scan-only (text_length=%d)' % record['text_length']
                        continue
                    handle.write(json.dumps(record, ensure_ascii=False) + '\n')
                    for rec in ayahs:
                        ayah_handle.write(json.dumps(rec, ensure_ascii=False) + '\n')
                    ayah_records_written += len(ayahs)
                    if book_id not in existing_set:
                        existing_set.add(book_id)
                        completed.append(book_id)
                    failed.pop(book_id, None)
                    processed += 1
                    if processed % max(1, args.flush_every) == 0:
                        handle.flush()
                        ayah_handle.flush()
                        print('  %d/%d books | %d ayah records' % (
                            processed, len(pending), ayah_records_written), flush=True)
                handle.flush()
                os.fsync(handle.fileno())
                ayah_handle.flush()
                os.fsync(ayah_handle.fileno())

    total_ayah_records = 0
    if os.path.isfile(ayahs_path):
        with open(ayahs_path, 'r', encoding='utf-8') as handle:
            total_ayah_records = sum(1 for line in handle if line.strip())

    if not args.no_deep_align and os.path.isfile(jsonl_path):
        print('Deep alignment pass (books without ayah headers)...')
        deep_updated = deep_align(output_dir, jsonl_path, ayahs_path)
        print('Deep aligned books:', deep_updated)

    total_ayah_records = 0
    if os.path.isfile(ayahs_path):
        with open(ayahs_path, 'r', encoding='utf-8') as handle:
            total_ayah_records = sum(1 for line in handle if line.strip())

    stats = {'ayah_records': total_ayah_records, 'ayahs_merged': 0}
    if not args.no_parallel:
        merged = write_parallel(ayahs_path, parallel_path,
                                stats, os.path.join(output_dir, '.parallel_tmp'))
        print('Parallel ayahs:', merged, 'in %.1fs' % (time.time() - started))
    if not args.no_json:
        lib.rebuild_json_array(jsonl_path, json_path)
        print('JSON array rebuilt')

    books_for_index = []
    if os.path.isfile(jsonl_path):
        with open(jsonl_path, 'r', encoding='utf-8') as handle:
            for line in handle:
                line = line.strip()
                if line:
                    try:
                        books_for_index.append(json.loads(line))
                    except Exception:
                        pass

    index, _books, surahs = build_index(jsonl_path, ayahs_path, stats, index_path)

    last_done = lib.utc_now()
    progress = {
        'total_saved': len(completed),
        'completed_count': len(completed),
        'failed_count': len(failed),
        'skipped_count': len(skipped),
        'last_updated': last_done,
        'completed': completed,
        'failed': failed,
        'skipped': skipped,
    }
    lib.atomic_write_json(progress_path, progress)
    status = lib.build_status(output_dir, progress, len(selected), rules, last_done, meta)

    print('\nDone in %.1fs' % (time.time() - started))
    print('Books:', status['completed_count'], '| ayah records:', total_ayah_records,
          '| parallel:', stats['ayahs_merged'], '| skipped:', status['skipped_count'])
    print('Alignment:', json.dumps({
        'ref': index['stats']['ref_books'],
        'match': index['stats'].get('match_books', 0),
        'page': index['stats']['page_only_books'],
    }, ensure_ascii=False))
    print('Dataset size:', status['dataset_total_human'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
