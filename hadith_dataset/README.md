# Hadith Dataset — Maktaba Jibreel

Local dataset built from the **Maktaba Jibreel** `.mjbz` book library for Hadith books
(Unicode/text books only):

- **`حدیث شریف`** (Hadith Sharif) — Urdu Hadith works
- **`الكتب العربية`** (Arabic books) — Arabic Hadith matn (متون الحديث)
- **`درس نظامی / دورہ حدیث`** — Dars-e-Nizami Hadith course texts

The folder layout and helper files follow the same convention as
[`fatawa_fiqh_dataset/`](../fatawa_fiqh_dataset/).

## Summary

| Metric | Value |
| --- | --- |
| Total books (`records`) | **285** |
| `درس نظامی` (Hadith sharh/matn courses) | 133 |
| `حدیث شریف` | 89 |
| `الكتب العربية` | 54 |
| `سیرت` (Shama'il) | 7 |
| `فقہ اور اصول فقہ` (فہم حدیث course) | 2 |
| Books with extractable Unicode text | 285 (all records) |
| Books skipped (image-only عکسی scans / tiny footers) | 210 |
| Indexed TOC headings | 121,057 |
| Content pages with text | 179,058 |
| Total extracted text characters | 143,602,886 |
| Languages | Urdu (`ur`: 90), Arabic (`ar`: 55) |
| Match rule | `category_path` contains any keyword: `حدیث`, `الحديث` |
| Text filter | `text_length >= 100` (scan/footer-only books excluded) |

## Coverage (what is included)

The dataset keeps only books whose `Content` table holds extractable Unicode text.
Major works included (volume counts in parentheses):

- **کشف الباری** — Urdu commentary on Sahih al-Bukhari (11 volumes)
- **اعلاء السنن** — Hadith commentary/collection (21 volumes)
- **معارف الحدیث / معارف السنۃ** — Hadith exegesis
- **تدوین حدیث**, **آثار الحدیث**, **درس حدیث**, **ترجمان السنۃ** — Hadith studies
- **کنز العمال** (Urdu translation)
- **گلدستہ احادیث** (4 volumes)
- **موطأ مالك** — Arabic matn (4 editions/transmissions)
- **مسند** collections — Abu Dawud al-Tayalisi, al-Shafi'i, al-Humaydi
- **جامع** collections — Ma'mar bin Rashid, Ibn Wahb
- **سنن سعيد بن منصور** + its tafsir (محققا / مخرجا)
- **مصنف عبد الرزاق الصنعاني**
- **الآثار** (Abu Yusuf, Muhammad bin al-Hasan), **الأدب** (Ibn Abi Shaybah), etc.
- **فہم حدیث** course (2 volumes)
- Many Hadith terminology/verification works (اصطلاحات, تخریج, حجیت حدیث, etc.)

The **Sahih Sitta** (Bukhari, Muslim, Tirmidhi, Abu Dawud, Nasa'i, Ibn Majah) are
included as Unicode translations: `صحیح بخاری شریف مترجم (یونی کوڈ)`,
`صحیح مسلم شریف`, `جامع ترمذی مترجم`, `سنن ابی داؤد مترجم (یونی کوڈ)`,
`سنن نسائی مترجم (یونی کوڈ)`, `سنن ابن ماجہ مترجم (یونی کوڈ)`, plus Urdu
commentaries (`کشف الباری`, `اعلاء السنن`, `انوار الباری`).
The color-print (عکسی) matn editions of the same books are image-only and are
excluded (listed under `skipped` in `progress.json`).

## Folder Files

| File | Size | Description |
| --- | ---: | --- |
| [`build_hadith_dataset.py`](./build_hadith_dataset.py) | `~23 KB` | Standard-library Python builder (incremental, crash-safe) |
| [`hadith_books.jsonl`](./hadith_books.jsonl) | `~61.3 MB` | JSON Lines dataset (145 books, one book per line) |
| [`hadith_books.json`](./hadith_books.json) | `~61.3 MB` | Deduplicated JSON array (145 books) |
| [`progress.json`](./progress.json) | `~5 KB` | Completed book IDs, failed/skipped IDs and timestamp |
| [`status.json`](./status.json) | Auto-generated | Status, counts, keywords and exact file sizes |

Total dataset size (`.json` + `.jsonl`): **~122.6 MB**.

## JSON Schema

One record per book (same shape as `fatawa_fiqh_dataset`, plus a few extra metadata fields):

```json
{
  "id": "852",
  "key": "852",
  "source": "maktaba_jibreel",
  "book_id": "852",
  "file_name": "852.mjbz",
  "title": "تدوین حدیث",
  "author": "حضرت علامہ سید مناظر احسن گیلانی صاحب",
  "publisher": "المیزان اردو بازار لاہور پاکستان",
  "language": "ur",
  "category": "حدیث شریف",
  "category_path": ["حدیث شریف"],
  "top_category": "حدیث شریف",
  "page_count": 496,
  "total_headings": 87,
  "pdf_filename": "TADVEEN_E_HADITH.pdf",
  "has_text": true,
  "text_length": 123456,
  "total_pages_with_text": 496,
  "toc": [
    { "heading": "فہرست", "page": "1", "pdf_anchor": "../PDF/TADVEEN_E_HADITH.pdf#page=1" }
  ],
  "pages": [
    { "page": 1, "text": "..." }
  ],
  "description": "",
  "version": "2",
  "is_dictionary": false,
  "is_content_index": false,
  "sort_key": 1,
  "raw_information": { "MJBN": "852", "MJAN": "165", "ANAME": "...", "..." : "..." },
  "extracted_at": "2026-12-20T..."
}
```

Field notes:

- `toc` — table of contents from the book's `Title` table, with linked PDF page anchor.
- `pages` — only non-empty pages from the `Content` table, in reading order (`ContentP` text, or `ContentF` when `ContentP` is empty).
- `has_text` — `true` for every record (only text books are kept).
- `text_length` — total characters across `pages`.
- `total_pages_with_text` — number of pages in `pages`.
- `raw_information` — full key/value dump of the book's `Information` table.
- `description`, `version`, `is_dictionary`, `is_content_index`, `sort_key` — extra metadata from `Information`.

## Using the Dataset (RAG / Search)

Stream records from the JSON Lines file:

```python
import json

with open("hadith_dataset/hadith_books.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        book = json.loads(line)
        print(book["book_id"], book["title"], book["language"], book["category"])
```

Example: chunk by page for a vector database:

```python
for book in books:
    for page in book["pages"]:
        chunk_text = f"{book['title']}\n{page['text']}"
        metadata = {
            "book_id": book["book_id"],
            "title": book["title"],
            "author": book["author"],
            "language": book["language"],
            "category": book["category"],
            "top_category": book["top_category"],
            "page": page["page"],
            "pdf_filename": book["pdf_filename"],
        }
        # store (chunk_text, metadata) in your vector DB
```

## Rebuild / Update

Run from the repository root:

```bash
python hadith_dataset/build_hadith_dataset.py
```

- The script reads `books/maktaba_jibreel_catalog.sqlite` and the matching `books/*.mjbz` files.
- It skips `book_id`s already present in `hadith_books.jsonl`, appends only new books, rewrites `hadith_books.json`, and updates `progress.json` + `status.json`.
- Use `--rebuild` for a full fresh build:

```bash
python hadith_dataset/build_hadith_dataset.py --rebuild --workers 6
```

Options:

| Flag | Default | Description |
| --- | --- | --- |
| `--catalog` | `books/maktaba_jibreel_catalog.sqlite` | Library catalogue SQLite file |
| `--books-dir` | `books/` | Folder with `.mjbz` files |
| `--output-dir` | `hadith_dataset/` | Output folder |
| `--keywords` | `حدیث,الحديث` | Comma-separated category keywords (ANY match) |
| `--workers` | `4` | Extraction threads |
| `--flush-every` | `10` | Flush JSONL + progress every N books |
| `--min-text-chars` | `100` | Minimum text characters for a book to be kept |
| `--include-scans` | off | Also keep image-only (scan) books with empty pages |
| `--rebuild` | off | Delete existing outputs and build from scratch |

## Source & Notes

- Source library: local Maktaba Jibreel `.mjbz` SQLite books in [`../books/`](../books/), catalogue [`../books/maktaba_jibreel_catalog.sqlite`](../books/maktaba_jibreel_catalog.sqlite).
- The selected books are Hadith works in Urdu (`ur`) and Arabic (`ar`).
- Text is kept as stored in the source `Content` table (including existing markup such as `<urh1>`).
- Image-only (عکسی) books are excluded; their IDs are recorded in `progress.json` under `skipped`.
- To widen the selection (e.g. include commentaries / sharh), pass broader keywords, e.g. `--keywords "حدیث,الحديث,سنن,مسند,صحیح,جامع,موطأ,شمائل"`.
