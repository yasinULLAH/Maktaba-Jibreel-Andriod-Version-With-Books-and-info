# Periodicals archive (29 journals, 1971-2019)

Part of the [Maktaba Jibreel](../README.md) dataset collection.

| Field | Value |
| --- | --- |
| Pack | `periodicals` |
| Books selected | 1234 |
| Books extracted | 757 |
| Books skipped (scan-only) | 477 |
| Failed | 0 |
| Dataset size | 423.42 MB |
| Languages | ur |
| Generated | 2026-12-21T10:47:28.924096+00:00 |

## Files

- `periodicals_books.jsonl` - one book record per line (append-only, resumable).
- `periodicals_books.json` - the same records as a JSON array.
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
    "رسائل جرائد مجلات اخبارات/"
  ],
  "languages": [
    "ur"
  ]
}
```

Monthly/quarterly journals (al-Haq, Anwar-e-Madina, al-Bayyinat, al-Faruq, Darul Uloom, Nida-e-Darul Uloom, Zabt-e-Momin, ...). Issue year is available as the third path segment.

## Rebuild

```bash
python scripts/build_library_datasets.py --pack periodicals --rebuild
```
