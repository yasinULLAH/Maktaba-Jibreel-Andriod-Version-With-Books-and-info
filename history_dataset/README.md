# History, geography and travel

Part of the [Maktaba Jibreel](../README.md) dataset collection.

| Field | Value |
| --- | --- |
| Pack | `history` |
| Books selected | 68 |
| Books extracted | 63 |
| Books skipped (scan-only) | 5 |
| Failed | 0 |
| Dataset size | 89.65 MB |
| Languages | ur, ar |
| Generated | 2026-12-21T10:46:57.173275+00:00 |

## Files

- `history_books.jsonl` - one book record per line (append-only, resumable).
- `history_books.json` - the same records as a JSON array.
- `progress.json` - completed / failed / skipped book ids.
- `status.json` - counts, keywords and file sizes.

## Record schema

Identical to `fatawa_fiqh_dataset` / `hadith_dataset`:

```json
{
  "id": "1234",
  "key": "1234",
  "source": "maktaba_jibreel",
  "book_id": "1234",
  "file_name": "1234.mjbz",
  "title": "...",
  "author": "...",
  "publisher": "...",
  "language": "ur",
  "category": "...",
  "category_path": [
    "..."
  ],
  "top_category": "...",
  "page_count": 100,
  "total_headings": 50,
  "pdf_filename": "....pdf",
  "has_text": true,
  "text_length": 100000,
  "total_pages_with_text": 98,
  "toc": [
    {
      "heading": "...",
      "page": "1",
      "pdf_anchor": "../PDF/x.pdf#page=1"
    }
  ],
  "pages": [
    {
      "page": 1,
      "text": "..."
    }
  ],
  "extracted_at": "2026-12-21T00:00:00+00:00"
}
```

Pages keep the original inline markup (`<urh1>`, `<ur>`, `<ar>`, `<qr>`, `<hd>`, `<urverse>`, footnote tags), which makes structured post-processing possible.

## Selection rules

```json
{
  "prefixes": [
    "تاریخ جغرافیہ و ممالک/",
    "الكتب العربية/التاريخ/"
  ],
  "languages": [
    "ur",
    "ar"
  ]
}
```

Urdu translations of at-Tabari, Ibn Kathir, Ibn Khaldun, Ibn Sa'd, Tarikh Da'wat-o-Azimat, travelogues, and Arabic Tarikh at-Tabari.

## Rebuild

```bash
python scripts/build_library_datasets.py --pack history --rebuild
```
