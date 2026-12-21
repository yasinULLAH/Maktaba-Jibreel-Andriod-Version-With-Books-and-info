# Qur'an Dataset — Ayah-Aligned Tafsir & Translations

Part of the [Maktaba Jibreel](../README.md) dataset collection.
Built from the **208** Qur'an-category books in `books/*.mjbz` (`قرآن کریم/*`).

| Field | Value |
| --- | --- |
| Books in category | 208 |
| Books extracted (Unicode text) | **175** |
| Skipped — image-only (عکسی) scans | 33 |
| Ayah-aligned books | **40** (39 by header, 1 by text matching) |
| Ayah records | **253,917** |
| Qur'an ayahs covered | **6,348** (6,236 ayahs + 112 basmala pages) |
| Translation books | **25** (Urdu, English, Sindhi) |
| Tafsir books | **30** |
| Size | **365 MB** compressed (2.10 GB uncompressed) |

---

## Why this dataset is different

The Android library stores one Qur'an ayah per page and prefixes the page text with a
`SSS:AAA` reference — for example `002:255`. Ayah `000` is the basmala page that
precedes every surah except al-Fātiḥa (where the basmala is ayah 1) and an-Nās, which
is why there are 6,348 pages for 6,236 ayahs.

39 books follow that convention exactly (6,348 pages, 6,348 unique references). One
further book — the **Sindhi translation** — has no reference headers, so its pages are
aligned by matching the `<qr>` Arabic text against the canonical ayah text
(**99.95 %** coverage). That gives **40 fully aligned books**, and every ayah is
available with an average of **16.4 translations** and **21.3 tafsirs**.

The remaining 135 books (Qur'anic sciences, glossaries, translations with a different
layout, scans with a small text layer) are stored page-by-page only.

---

## Files

| File | Contents |
| --- | --- |
| `quran_books.jsonl.gz` | 175 book records, one per line (metadata + TOC + pages) — same schema as `fatawa_fiqh_dataset`. **134 MB** compressed. |
| `quran_ayahs.jsonl.gz` | **253,917** records, one per (book, surah, ayah): `arabic`, `translation`, `tafsir`, `arabic_notes`, `footnotes`, `page`. **120 MB** compressed. |
| `quran_parallel.jsonl.gz` | **6,348** records, one per (surah, ayah): the Arabic text plus every translation and every tafsir of that ayah in a single object. **111 MB** compressed. |
| `quran_index.json` | Surah table (number, Arabic name, ayah count, basmala flag) and the books that translate/exegete each surah, plus overall stats. Plain text. |
| `progress.json` | Completed book ids, scan-only skips and failures. |
| `status.json` | Counts, rules, file sizes. |

Decompress before use:

```bash
gunzip -k quran_ayahs.jsonl.gz
```

The uncompressed `.jsonl` files and the derived `quran_books.json` array are build-time
artifacts kept locally only (git-ignored); the repository ships the `.gz` payloads.

### `quran_ayahs.jsonl` record

```json
{
  "id": "3021-002-255",
  "key": "3021-002-255",
  "source": "maktaba_jibreel",
  "book_id": "3021",
  "book_title": "تفسیر معارف القرآن ( یونیکوڈ)",
  "author": "...",
  "language": "ur",
  "surah": 2,
  "surah_name": "البقرة",
  "ayah": 255,
  "is_basmala": false,
  "page": 263,
  "arabic": "الله لا إله إلا هو الحي القيوم ...",
  "translation": "اللہ کے سوا کوئی معبود نہیں ...",
  "tafsir": "خلاصہ تفسیر : اللہ (ایسا ہے کہ) ...",
  "arabic_notes": "",
  "footnotes": [],
  "category": "قرآن کریم/تفسیر/تفاسیر - یونیکوڈ - غیر موافق للمطبوع",
  "category_path": ["قرآن کریم", "تفسیر", "..."],
  "pdf_filename": "...",
  "extracted_at": "2026-12-21T..."
}
```

### `quran_parallel.jsonl` record

```json
{
  "surah": 1,
  "surah_name": "الفاتحة",
  "ayah": 1,
  "is_basmala": false,
  "arabic": "بسم الله الرحمن الرحيم",
  "translations": {
    "2990": {"book_title": "ترجمہ قرآن کریم - فتح محمد جالندھری", "author": "...",
             "language": "ur", "text": "شروع اللہ کے نام سے ...", "page": 1},
    "3025": {"book_title": "ترجمہ انگریزی مولانا تقی عثمانی", "author": "...",
             "language": "en", "text": "With the name of Allah ...", "page": 1}
  },
  "tafsirs": {
    "3021": {"book_title": "تفسیر معارف القرآن", "author": "...", "language": "ur",
             "text": "شروع کرتا ہوں اللہ کے نام سے ...", "page": 1}
  },
  "pages": {"2990": 1, "3025": 1, "3021": 1}
}
```

---

## Parsing rules

1. **Reference detection** — the first line of a page is matched against `^\d{1,3}:\d{1,3}$`.
2. **Sections** — `ترجمہ:` / `تفسیر:` (`<urh1>`) headings split translation from commentary;
   `<qr>` blocks carry the Arabic ayah, `<ur>`/`<en>` the translation or commentary,
   `<ar>` Arabic notes, `<urref>`/`<arref>` footnotes (kept in `footnotes`).
3. **Book role** — a book whose title contains `تفسیر`/`تفاسیر` and that has no
   `تفسیر:` headings is treated as commentary: its text is written to `tafsir`, not
   `translation`.
4. **Language** — Latin-script majority ⇒ `en`, otherwise `ur`. Sindhi text is reported
   as `ur` (same Arabic script) in `language` but is identifiable from the book title.
5. **Alignment** — `ref` (39 books), `match` (1 book, fuzzy text matching ≥ 90 %
   coverage), `page` (135 books).

Page text in `quran_books.jsonl` keeps the original inline markup, so downstream tools
can re-parse anything this dataset flattens.

## Rebuild

```bash
python scripts/build_quran_dataset.py              # incremental
python scripts/build_quran_dataset.py --rebuild    # from scratch (about 4 minutes)
python scripts/build_quran_dataset.py --no-parallel --no-json   # smaller output
```
