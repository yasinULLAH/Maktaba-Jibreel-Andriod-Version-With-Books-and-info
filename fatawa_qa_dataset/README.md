# Fatawa Q&A Dataset — Maktaba Jibreel

Urdu question-and-answer dataset extracted from the Fatawa books in the Maktaba Jibreel library.
Question and answer passages are detected from **سوال / سؤال** and **جواب / الجواب** markers in the page text.

## Summary

| Metric | Value |
| --- | --- |
| Total Q&A records | **81,181** |
| Books scanned | 813 |
| Books with at least one Q&A pair | 307 |
| Books with no detected pairs | 506 |
| Failed / skipped books | 0 |
| Rejected candidate pairs | 498 |
| Duplicate pairs removed | 2,633 |
| Mean question length | 505 chars |
| Mean answer length | 1,046 chars |
| Language | Urdu (`ur`) |
| Top categories included | `فتاوی`, `فقہ اور اصول فقہ` |
| Source dataset | `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl` |
| Generated | 2026-12-16T05:46:18.888078+00:00 |

## Folder Files

| File | Size | Description |
| --- | ---: | --- |
| [`build_fatawa_qa_dataset.py`](./build_fatawa_qa_dataset.py) | 36.95 KB | Python builder (standard library only) |
| [`fatawa_qa.jsonl`](./fatawa_qa.jsonl) | 311.37 MB | JSON Lines Q&A dataset (one pair per line) |
| [`fatawa_qa.json`](./fatawa_qa.json) | 311.45 MB | Deduplicated JSON array |
| [`progress.json`](./progress.json) | 14.67 KB | Completed books and counts |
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
  "toc_section": "کتاب الطہارۃ",
  "question": "...",
  "answer": "...",
  "question_page": 12,
  "answer_page": 13,
  "pdf_filename": "KITABUL_MASAIL_VOL_2.pdf",
  "source_file": "4780.mjbz",
  "url": "",
  "extracted_at": "2026-12-15T..."
}
```

`toc_heading` is the nearest inline section/fatwa heading found directly above the question
(from the book's `<urh1>`-style headings). `toc_section` is the table-of-contents heading for
the question page. `pdf_filename` is empty for `.mjbz` library files that have no PDF.

## Books With Most Q&A Pairs

| Book ID | Pairs | Title |
| --- | ---: | --- |
| `3114` | 1017 | فتاوی رشیدیہ - یونیکوڈ - غیر موافق للمطبوع |
| `912` | 892 | فتاوی دار العلوم دیوبند جلد 6 |
| `913` | 830 | فتاوی دار العلوم دیوبند جلد 7 |
| `911` | 797 | فتاوی دار العلوم دیوبند جلد 5 |
| `3077` | 780 | فتاوی حکمت جلد 1 - یونیکوڈ - غیر موافق للمطبوع |
| `997` | 747 | کفایت المفتی جلد 3 |
| `988` | 742 | نجم الفتاوی جلد 2 |
| `3216` | 736 | فتاوی حقانیہ جلد 2 - یونیکوڈ - غیر موافق للمطبوع |
| `4797` | 730 | فتاوی دینیہ جلد 1 |
| `909` | 703 | فتاوی دار العلوم دیوبند جلد 3 |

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
