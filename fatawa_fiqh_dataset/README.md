# Fatawa & Fiqh Dataset — Maktaba Jibreel

Local dataset built from the **Maktaba Jibreel** `.mjbz` book library for the two Fiqh / Fatwa categories:

- **`فتاوی`** (Fatawa) — `409` books
- **`فقہ اور اصول فقہ`** (Fiqh and Usul al-Fiqh) — `404` books

The folder layout and helper files follow the [BanuriIftaScrap](../BanuriIftaScrap) dataset convention.

## Summary

| Metric | Value |
| --- | --- |
| Total books (`records`) | **813** |
| `فتاوی` | 409 |
| `فقہ اور اصول فقہ` | 404 |
| Books with 1,000+ text characters | 766 |
| Books with 10,000+ text characters | 672 |
| Books with little/no text (image-only عکسی scans) | 47 |
| Indexed TOC headings | 280,841 |
| Content pages with text | 244,222 |
| Total extracted text characters | 248,400,564 |
| Language | Urdu (`ur`) |
| Match rule | `category_path` contains any keyword: `فتاوی`, `فتوی`, `فقہ` |

## Folder Files

| File | Size | Description |
| --- | ---: | --- |
| [`build_fatawa_fiqh_dataset.py`](./build_fatawa_fiqh_dataset.py) | `18.34 KB` | Standard-library Python builder (incremental, crash-safe) |
| [`fatawa_fiqh_books.jsonl`](./fatawa_fiqh_books.jsonl) | `467.85 MB` | JSON Lines dataset (`813` books, one book per line) |
| [`fatawa_fiqh_books.json`](./fatawa_fiqh_books.json) | `467.85 MB` | Deduplicated JSON array (`813` books) |
| [`progress.json`](./progress.json) | `9.55 KB` | Completed book IDs, failed IDs and timestamp |
| [`status.json`](./status.json) | Auto-generated | Status, counts, keywords and exact file sizes |

Total dataset size (`.json` + `.jsonl`): **`935.70 MB`**.

> These files are large. Track them with Git LFS before committing (same as the other dataset repositories), for example:
> ```bash
> git lfs track "fatawa_fiqh_dataset/*.json" "fatawa_fiqh_dataset/*.jsonl"
> ```

## JSON Schema

One record per book:

```json
{
  "id": "4780",
  "key": "4780",
  "source": "maktaba_jibreel",
  "book_id": "4780",
  "file_name": "4780.mjbz",
  "title": "کتاب المسائل جلد 2",
  "author": "مولانا مفتی سید محمد سلمان منصور پوری صاحب",
  "publisher": "المرکز العلمی للنشر والتحقیق مراد آباد",
  "language": "ur",
  "category": "فتاوی/فتاوی - عکسی - موافق للمطبوع/کتاب المسائل",
  "category_path": [
    "فتاوی",
    "فتاوی - عکسی - موافق للمطبوع",
    "کتاب المسائل"
  ],
  "top_category": "فتاوی",
  "page_count": 352,
  "total_headings": 764,
  "pdf_filename": "KITABUL_MASAIL_VOL_2.pdf",
  "has_text": true,
  "text_length": 123456,
  "total_pages_with_text": 350,
  "toc": [
    {
      "heading": "عرضِ مرتب (نظرِ ثانی)",
      "page": "3",
      "pdf_anchor": "../PDF/KITABUL_MASAIL_VOL_2.pdf#page=3"
    }
  ],
  "pages": [
    {
      "page": 1,
      "text": "﷽ ..."
    }
  ],
  "extracted_at": "2026-12-15T05:34:35.330797+00:00"
}
```

Field notes:

- `toc` — table of contents from the book's `Title` table, with linked PDF page anchor.
- `pages` — only non-empty pages from the `Content` table, in reading order (`ContentP` text, or `ContentF` when `ContentP` is empty).
- `has_text` — `true` when at least one non-empty page exists. Image-only (عکسی) books can still have `has_text=true` with a few footer characters; use `text_length` and `total_pages_with_text` to filter real text books (e.g. `text_length >= 1000`).
- `text_length` — total characters across `pages`.
- `total_pages_with_text` — number of pages in `pages`.

## Using the Dataset (RAG / Search)

Stream records from the JSON Lines file:

```python
import json

with open("fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        book = json.loads(line)
        if book["text_length"] < 1000:
            continue
        print(book["book_id"], book["title"], book["category"])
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
python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py
```

- The script reads `books/maktaba_jibreel_catalog.sqlite` and the matching `books/*.mjbz` files.
- It skips `book_id`s already present in `fatawa_fiqh_books.jsonl`, appends only new books, rewrites `fatawa_fiqh_books.json`, and updates `progress.json` + `status.json`.
- Use `--rebuild` for a full fresh build:

```bash
python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py --rebuild --workers 4
```

Options:

| Flag | Default | Description |
| --- | --- | --- |
| `--catalog` | `books/maktaba_jibreel_catalog.sqlite` | Library catalogue SQLite file |
| `--books-dir` | `books/` | Folder with `.mjbz` files |
| `--output-dir` | `fatawa_fiqh_dataset/` | Output folder |
| `--keywords` | `فتاوی,فتوی,فقہ` | Comma-separated category keywords (ANY match) |
| `--workers` | `4` | Extraction threads |
| `--flush-every` | `10` | Flush JSONL + progress every N books |
| `--rebuild` | off | Delete existing outputs and build from scratch |

## Source & Notes

- Source library: local Maktaba Jibreel `.mjbz` SQLite books in [`../books/`](../books/), catalogue [`../books/maktaba_jibreel_catalog.sqlite`](../books/maktaba_jibreel_catalog.sqlite).
- The selected books are mostly Hanafi / Deobandi Fatawa and Fiqh works, in Urdu (`ur`).
- Text is kept as stored in the source `Content` table (including existing markup such as `<urh1>`).
- Scanned (عکسی) books contain a TOC but little or no page text; their records are kept with `has_text`/`text_length` showing that.
