# Fatawa Q&A Dataset — Maktaba Jibreel

Urdu question-and-answer dataset extracted from the Fatawa books in the Maktaba Jibreel library.
Question and answer passages are detected from **سوال / سؤال** and **جواب / الجواب** markers in the page text.

## Summary

| Metric | Value |
| --- | --- |
| Total Q&A records | **71,673** |
| Books scanned | 813 |
| Books with at least one Q&A pair | 327 |
| Books with no detected pairs | 486 |
| Failed / skipped books | 0 |
| Language | Urdu (`ur`) |
| Top categories included | `فتاوی`, `فقہ اور اصول فقہ` |
| Source dataset | `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl` |
| Generated | 2026-12-15T06:24:51.086539+00:00 |

## Folder Files

| File | Size | Description |
| --- | ---: | --- |
| [`build_fatawa_qa_dataset.py`](./build_fatawa_qa_dataset.py) | 20.61 KB | Python builder (standard library only) |
| [`fatawa_qa.jsonl`](./fatawa_qa.jsonl) | 311.94 MB | JSON Lines Q&A dataset (one pair per line) |
| [`fatawa_qa.json`](./fatawa_qa.json) | 312.01 MB | Deduplicated JSON array |
| [`progress.json`](./progress.json) | 14.85 KB | Completed books and counts |
| [`status.json`](./status.json) | auto-generated | Status, counts and file sizes |

## JSON Schema

```json
{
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
}
```

## Books With Most Q&A Pairs

| Book ID | Pairs | Title |
| --- | ---: | --- |
| `3114` | 837 | فتاوی رشیدیہ - یونیکوڈ - غیر موافق للمطبوع |
| `3077` | 776 | فتاوی حکمت جلد 1 - یونیکوڈ - غیر موافق للمطبوع |
| `3166` | 745 | نجم الفتاوی جلد 2 - یونیکوڈ - غیر موافق للمطبوع |
| `988` | 743 | نجم الفتاوی جلد 2 |
| `4797` | 740 | فتاوی دینیہ جلد 1 |
| `3216` | 734 | فتاوی حقانیہ جلد 2 - یونیکوڈ - غیر موافق للمطبوع |
| `3124` | 701 | آئینہ رمضان - یونیکوڈ - غیر موافق للمطبوع |
| `3086` | 690 | فتاوی فریدیہ جلد 2 - یونیکوڈ - غیر موافق للمطبوع |
| `3090` | 681 | فتاوی فریدیہ جلد 7 - یونیکوڈ - غیر موافق للمطبوع |
| `3223` | 655 | امداد الاحکام جلد 1 - یونیکوڈ - غیر موافق للمطبوع |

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
