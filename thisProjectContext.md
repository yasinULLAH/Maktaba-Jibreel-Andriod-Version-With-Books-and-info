# Project Context — Maktaba Jibreel Archive & Fatawa/Fiqh HTML Viewer

> Handover document. Last updated: 2026-12-19.
> Repository: `https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info`
> Branch: `main`

---

## 1. What This Project Is

This repository holds:

1. **Maktaba Jibreel source library** — 5,181 SQLite `.mjbz` book files (`books/*.mjbz`) with a catalogue SQLite (`books/maktaba_jibreel_catalog.sqlite`), prebuilt desktop extraction tools, and a Windows EXE.
2. **Fatawa & Fiqh dataset** — a filtered subset of 813 Urdu Fatawa/Fiqh books extracted to JSON/JSONL (`fatawa_fiqh_dataset/`).
3. **Fatawa Q&A dataset** — 81,181 automatically extracted question/answer pairs from those books (`fatawa_qa_dataset/`).
4. **HTML viewer app** — an offline, framework-free web app (`fatawa_fiqh_viewer/`) that browses the 813 books and 81,181 Q&A pairs. It can be opened from disk (`file://`) or served as a GitHub Pages site from the repository root (`index.html`).

No build step is needed for the frontend. The datasets are produced by standard-library Python scripts.

---

## 2. Repository Layout

```text
/
├── index.html                          # Root entry (GitHub Pages). Same app as viewer, loads files from fatawa_fiqh_viewer/
├── .nojekyll                           # Tells GitHub Pages to serve files as-is
├── thisProjectContext.md               # This handover document
├── README.md                           # Main repo README (archive + extraction tools)
├── .gitattributes                      # Git LFS rules
├── .gitignore
├── .github/workflows/
│   ├── generate-metadata.yml           # Rebuilds metadata.json/manifest.json and publishes a GitHub Release
│   └── deploy-pages.yml                # Pulls LFS viewer data and deploys the HTML viewer to GitHub Pages
├── Maktaba+Jibreel_1.3.3_APKPure.apk   # Original Android app
├── .github/workflows/
│   ├── generate-metadata.yml             # Rebuilds metadata.json/manifest.json and publishes a GitHub Release
│   ├── deploy-pages.yml                  # Pulls LFS viewer data and deploys the HTML viewer to GitHub Pages
│   ├── move-big-files-to-release.yml     # Dec 2026: moved big LFS files to Release + purged history
│   └── restore-books.yml                 # Dec 2026: restored the .mjbz library after the purge
├── settings.json                         # Local EXE settings (gitignored in practice)
├── books/
│   ├── 10.mjbz ... 5185.mjbz             # 5,181 SQLite book databases (~5.6 GB total, regular git blobs)
│   ├── index.html                        # Legacy regex search page ("Maktabatullah"), not part of the new viewer
│   ├── fatawa.js                         # Legacy synonym/helper script for the old search page
│   └── Maktaba Jibreel Data Extract Software/
│       ├── bismillah Extract all maktaba jibreel data into Folder file.py   # PySide6 desktop GUI (10 modules)
│       ├── extract_mjbz_json.py        # Core multi-threaded extractor + CLI
│       ├── mj_export_core.py           # Selective multi-format export engine
│       ├── mj_catalog.py               # Persistent catalogue SQLite reader
│       ├── bismillah.py                # CLI shortcut: categorized HTML TOC export
│       ├── copy only fatawa and fiqh files of pdf.py   # CLI shortcut: copy matching PDFs
│       ├── MaktabaJibreelExtract.spec  # PyInstaller recipe
│       ├── build_exe.ps1               # One-command EXE build
│       ├── assets/                     # Icon and splash images
│       ├── manifest.json               # Summary + category list + book manifest (~2.8 MB)
│       ├── requirements.txt            # PySide6>=6.5.0
│       ├── README.md                   # Tool documentation
│       └── fatawa and fiqh books only/ # Helper folder
│
│   # The following three large files + the EXE were Git LFS until Dec 2026 and
│   # now live on the `source-library-v1` GitHub Release (release assets are
│   # free and do not consume the LFS storage quota):
│   #   maktaba_jibreel_catalog.sqlite  (287 MB)  -> Release source-library-v1
│   #   .../metadata.json               (208 MB)  -> Release source-library-v1
│   #   4169.mjbz                       (151 MB)  -> Release source-library-v1
│   #   MaktabaJibreelExtract.exe       (51 MB)   -> Release source-library-v1
│
├── fatawa_fiqh_dataset/
│   ├── build_fatawa_fiqh_dataset.py    # Builder (standard library only)
│   ├── fatawa_fiqh_books.jsonl.gz      # 813 books, gzip JSONL (~107.5 MB, Git LFS)
│   ├── progress.json                   # Completed/failed book IDs + timestamp
│   ├── status.json                     # Generated summary, counts, keywords, file sizes
│   └── README.md
├── fatawa_qa_dataset/
│   ├── build_fatawa_qa_dataset.py      # Q&A extractor (standard library only)
│   ├── fatawa_qa.jsonl.gz              # 81,181 Q&A pairs, gzip JSONL (~57.7 MB, Git LFS)
│   ├── progress.json
│   ├── status.json
│   └── README.md
└── fatawa_fiqh_viewer/
    ├── index.html                      # Folder entry (open from disk or under /fatawa_fiqh_viewer/)
    ├── styles.css                      # All styling, light/dark themes
    ├── app.js                          # Entire frontend logic (~134 KB, vanilla JS IIFE, no dependencies)
    ├── build_viewer_data.py            # Converts fatawa_fiqh_books.jsonl -> data/index.js + data/books/*.js
    ├── build_qa_viewer_data.py         # Converts fatawa_qa.jsonl -> data/qa_index.js + data/qa/*.js
    ├── README.md                       # Viewer documentation
    └── data/                           # ~802 MB total, Git LFS
        ├── index.js                    # window.FATAWA_INDEX (metadata for 813 books, ~623 KB, plain text)
        ├── qa_index.js                 # window.FATAWA_QA_INDEX (81,181 compact entries, ~25.3 MB, Git LFS)
        ├── books/<book_id>.js          # 813 files, each sets window.__MJB_BOOK_CACHE__["<id>"] = full book record
        └── qa/<book_id>.js             # 307 files, each sets window.__MJB_QA_CACHE__["<id>"] = { [qaId]: record }
```

---

## 3. Source Library: `.mjbz` Databases

Each `books/<id>.mjbz` is a standalone SQLite 3 database.

| Table | Columns | Purpose |
| --- | --- | --- |
| `Information` | `Key`, `Value` | Key-value metadata (`MJBN`, `MJAN`, `ANAME`, `MJCN`, `MJPN`, `PNAME`, `MJBT`, `Name`, `PageCount`, `Description`, `Version`, `PDF`, `SortKey`, `IsDictionary`, `IsContentIndex`, `Language`) |
| `Category` | `MJCN`, `Name`, `P_MJCN`, `SortKey` | Category hierarchy (`P_MJCN` = parent) |
| `Title` | `TitleID`, `Title`, `PageNo`, `ParentID`, `SortKey` | Hierarchical table of contents with page numbers |
| `Content` | `ContentID`, `PageNo`, `ContentF`, `ContentP` | Page text (`ContentP` display text, `ContentF` searchable text) |

Library totals: 5,181 books, 1,245,625 indexed TOC headings, 721 categories, 4,271 PDF links, languages `ur` 4,840 / `ar` 340 / `en` 1. PDFs are NOT in the repo (hosted on Google Drive).

Largest dataset artifacts are tracked with **Git LFS** (see `.gitattributes`). Since Dec 2026 the very largest binaries (catalogue, metadata.json, 4169.mjbz, EXE) live on the `source-library-v1` **GitHub Release** instead — release assets are free and do not count against the LFS storage quota. The old uncompressed `.jsonl` dataset versions were purged from history; only the `.jsonl.gz` packs remain.

---

## 4. Dataset 1: Fatawa & Fiqh Books (`fatawa_fiqh_dataset/`)

- Built by `build_fatawa_fiqh_dataset.py` from `books/maktaba_jibreel_catalog.sqlite` + `.mjbz` files.
- Filter: `category_path` contains any keyword `فتاوی`, `فتوی`, `فقہ`.
- Result: **813 books** — `فتاوی` 409, `فقہ اور اصول فقہ` 404; language `ur`.
- Stats: 314,254 pages, 280,841 TOC headings, 244,222 pages with text, 248,400,564 characters, 766 books with >=1,000 chars, 47 low-text (mostly image-only عکسی scans): 0 failed.
- Build is incremental: skips IDs already in JSONL and appends new ones; `--rebuild --workers 4` rebuilds fresh.

### Book record schema

```json
{
  "id": "4780",
  "key": "4780",
  "source": "maktaba_jibreel",
  "book_id": "4780",
  "file_name": "4780.mjbz",
  "title": "...",
  "author": "...",
  "publisher": "...",
  "language": "ur",
  "category": "فتاوی/.../کتاب المسائل",
  "category_path": ["فتاوی", "...", "کتاب المسائل"],
  "top_category": "فتاوی",
  "page_count": 352,
  "total_headings": 764,
  "pdf_filename": "KITABUL_MASAIL_VOL_2.pdf",
  "has_text": true,
  "text_length": 123456,
  "total_pages_with_text": 350,
  "toc": [
    { "heading": "...", "page": "3", "pdf_anchor": "../PDF/KITABUL_MASAIL_VOL_2.pdf#page=3" }
  ],
  "pages": [ { "page": 1, "text": "..." } ],
  "extracted_at": "2026-12-15T05:34:35.330797+00:00"
}
```

Notes:
- `pages` holds only non-empty pages, in reading order (`ContentP`, or `ContentF` fallback).
- `has_text` is true when at least one non-empty page exists. Image-only books may still have `has_text=true` with a few footer characters — use `text_length` / `total_pages_with_text` to filter.
- Text keeps original markup (e.g. `<urh1>` heading tags).

Builder options: `--catalog`, `--books-dir`, `--output-dir`, `--keywords` (default `فتاوی,فتوی,فقہ`), `--workers` (4), `--flush-every` (10), `--rebuild`.

---

## 5. Dataset 2: Q&A Pairs (`fatawa_qa_dataset/`)

- Built by `build_fatawa_qa_dataset.py` from `fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl`.
- Language `ur`; extraction version 2; generated 2026-12-16T05:46:18Z.
- **81,181 pairs** from **307 books**; 506 books had no pairs; 498 rejected candidates; 2,633 duplicates removed; mean question 505 chars, mean answer 1,046 chars.
- Top books: 3114 (1,017), 912 (892), 913 (830), 911 (797), 3077 (780), 997 (747), 988 (742), 3216 (736), 4797 (730), 909 (703).

### Q&A record schema

```json
{
  "id": "4780-00001",
  "key": "4780-00001",
  "source": "maktaba_jibreel",
  "institution": "Maktaba Jibreel",
  "book_id": "4780",
  "book_title": "...",
  "title": "طہارت کے مسائل",
  "author": "...",
  "mufti": "...",
  "publisher": "...",
  "language": "ur",
  "category": "...",
  "category_path": ["فتاوی", "..."],
  "top_category": "فتاوی",
  "toc_heading": "...",
  "toc_section": "...",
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

`pdf_filename` is empty when the book has no linked PDF. `toc_heading` = nearest inline heading above the question; `toc_section` = TOC heading for the question page.

### Extraction logic (key rules)

1. Read each book's `pages` from `fatawa_fiqh_books.jsonl`.
2. Remove footnotes (`<urref>`/`<arref>`), footnote separators, page headers and page numbers.
3. Detect markers: `سوال:` / `جواب:` / `الجواب`, `(سوال)` / `(جواب ۱)`, `(سوال ۵۱۳)`, `سوال ۵۱۳`; Arabic `سؤال` is normalized. Regex `(?:الجواب|جواب|جوا\s+ب|سؤال|سوال|سو\s+ال)` with `الجواب` tried before `جواب`.
4. Collect TOC + inline `<urh1>`-style headings; a new section closes an answer.
5. Question runs until answer marker; answer runs until next question marker, across page breaks. Numbered questions sharing one answer are merged into one multi-part question.
6. Strip answer openings like `باسم ملھم الصواب`, `ومنہ الصدیق والصواب`, answer footnotes and trailing headings.
7. Reject TOC/index fragments, heading-only fragments, markers-only records, and pairs shorter than 20 chars in either field.
8. Deduplicate inside each book, then across the whole dataset.
9. Writes JSONL, JSON, progress, status and README. Re-running rebuilds everything.

Limitations: automatic extraction; OCR noise/multi-column/page breaks can cause edge cases. Always verify high-stakes answers in the source book.

---

## 6. HTML Viewer

### Entry points and path wiring

Both entry pages run the **same** `app.js`, `styles.css` and `fatawa_fiqh_viewer/data/`:

| Entry | URL (local) | Stylesheet / scripts |
| --- | --- | --- |
| Root (GitHub Pages entry) | `index.html` | `fatawa_fiqh_viewer/styles.css`, `fatawa_fiqh_viewer/data/index.js`, `fatawa_fiqh_viewer/app.js` |
| Viewer folder | `fatawa_fiqh_viewer/index.html` | `styles.css`, `data/index.js`, `app.js` |

`app.js` computes `DATA_BASE` from `document.currentScript.src` (folder part of the loaded `app.js`) and prefixes it to `data/books/<id>.js`, `data/qa_index.js`, and `data/qa/<id>.js`. So both entries load data from `fatawa_fiqh_viewer/data/` with no duplication. Keep `document.currentScript` logic intact if `app.js` is renamed or moved. `root index.html` is a copy of `fatawa_fiqh_viewer/index.html` with only those three paths prefixed — if HTML changes, update both files.

All data files are JavaScript (not `fetch()` JSON) so the app works from `file://`. No libraries, no CDNs, no network requests.

### Data files loaded by the app

- `data/index.js` → `window.FATAWA_INDEX`:
  - `generated_at`, `source`, `dataset`
  - `stats`: `books` 813, `page_count` 314254, `total_headings` 280841, `total_characters` 248400564, `total_pages_with_text` 244222, `low_text_books` 47, `text_books_1k` 766
  - `categories`: tree `[{name, count, children:[...]}]` (top → sub → leaf path joined with `/`)
  - `books`: metadata array with `id, title, author, publisher, language, category, category_path, top_category, page_count, total_headings, pdf_filename, has_text, text_length, total_pages_with_text, extracted_at, file`
- `data/books/<id>.js` → `window.__MJB_BOOK_CACHE__["<id>"]` = full book record (metadata + `toc` + `pages`). Loaded on demand; app deletes the window cache entry after use and keeps an LRU of 4 books in memory (`bookCache`).
- `data/qa_index.js` → `window.FATAWA_QA_INDEX`:
  - `stats.records`, `stats.books_with_qa`, `stats.top_categories`
  - `books`: `[{id, title, author, top_category, count}]` sorted by count desc
  - `entries`: array of `[qaId, bookId, previewText, questionPage, answerPage]` (compact to keep size down)
  - Lazy-loaded the first time Q&A is opened.
- `data/qa/<bookId>.js` → `window.__MJB_QA_CACHE__["<bookId>"]` = object keyed by Q&A `id` with full records. Loaded on demand; LRU of 3 books (`qaBookCache`).

### Viewer generation scripts

- `build_viewer_data.py` reads `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl` (options `--dataset`, `--output-dir`) and writes `data/index.js` + `data/books/<book_id>.js`.
- `build_qa_viewer_data.py` reads `../fatawa_qa_dataset/fatawa_qa.jsonl` (options `--input`, `--output-dir`) and writes `data/qa_index.js` + `data/qa/<book_id>.js` (groups consecutive records by `book_id`; preview is truncated question text).
- Rebuild order:
  ```bash
  python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py
  python fatawa_qa_dataset/build_fatawa_qa_dataset.py
  python fatawa_fiqh_viewer/build_viewer_data.py
  python fatawa_fiqh_viewer/build_qa_viewer_data.py
  ```

### App structure (`fatawa_fiqh_viewer/app.js`)

Single IIFE, ~2,600 lines, vanilla ES5 style, `'use strict'`. Top-level globals: `INDEX`, `BOOKS`, `BOOK_BY_ID` (Map), `DATA_BASE`.

Routing is hash-based (`parseRoute` / `renderRoute`): `#/home`, `#/library`, `#/book/<id>?page=<n>`, `#/qa`, `#/qa/<qaId>`, `#/categories`, `#/search`, `#/saved`, `#/stats`, `#/tools`, `#/settings`.

Key function groups:

- Helpers: `esc`, `nf`, `formatChars`, `formatBytes`, `formatDate`, `icon`, `isUrdu`, `cleanText`, `norm`, `queryTokens`, `hasAllTokens`, `bookRelevance`, `countToken`, `normWithMap` (Arabic/Urdu normalization with index map), `markAll` (search highlighting), `makeSnippet`.
- Storage/settings: `readLS`, `writeLS`, `applySettings`, `applyTheme`, `saveSettings`, `saveFavorites`, `saveBookmarks`, `saveRecent`, `saveProgress`, `addRecent`, `toast`, `download`, `copyText`, `fallbackCopy`, `debounce`.
- Loaders: `loadBook`, `loadQaIndex`, `loadQaBook`.
- UI primitives: `loadingHtml`, `barsHtml`, `bookCard`, `compactBookRow`, `renderPager`.
- Pages: `renderHome`, `renderLibrary` (+ `filterBooks`), `renderCategories`, `renderSearch` (+ metadata search, deep full-text search with progress bar, cancel, up to 300 matches), `renderSaved`, `renderStats`, `renderTools` (export metadata JSON/CSV, backup, copy summary), `renderSettings`.
- Reader: `renderBook`, `renderReaderShell`, `renderReaderContent`, `renderTocList`, `renderPagesList`, `renderQAList`, `extractQA`, `getQA`, `runBookSearch`, `updateReaderButtons`, `markActiveToc`, `goPageIndex`, `gotoBookPage`, `saveProgressForCurrent`, `toggleFavorite`, `toggleBookmark`, `changeFont`, `toggleReaderMode`, `exportBook` (TXT/MD/JSON), `printBook`.
- Q&A module: `renderQAList`, `renderQADetail`, `filterQAEntries`, `qaEntryScore`, `qaResultItem`, `updateQAListResults`, `renderQADeepArea`, `renderQADeepResults`, `startQADeepSearchFromButton`, `parseQaBookId`. Deep Q&A search scans full answers with progress/cancel (up to 300 matches).
- Reader Q&A tab: `extractQA(book)` is a best-effort preview that detects `سوال`/`جواب` markers inside the raw book page text (separate from the extracted dataset).

Features: Home KPI/quick actions; Library filters (keyword, top category, sub-category, series, text quality, PDF name) + sorting + pagination; RTL Urdu reader with TOC sidebar, bookmarks, favorites, fonts (Nastaliq/Naskh/system), single-page or continuous scroll, copy page, export TXT/MD/JSON, print; Q&A browser/search; Categories tree; Search (metadata + full-text across all books); Saved (favorites + bookmarks); Stats charts; Tools; Settings (theme, app font, text size, line height, layout, books per page); keyboard shortcuts (`←` next page, `→` previous page in RTL, `Esc` clear in-book search, `/` open search).

### Browser local storage keys (all stored locally, JSON)

| Key | Content |
| --- | --- |
| `mjb-settings` | `{theme: 'light'\|'dark', font: 'calibri'\|'segoe'\|'arial'\|'tahoma'\|'verdana'\|'times'\|'georgia'\|'cambria'\|'consolas'\|'nastaliq'\|'naskh', fontSize: 22, lineHeight: 2, perPage: 24, readerMode: 'single'\|'scroll'}` |
| `mjb-favorites` | Array of favorite book IDs |
| `mjb-bookmarks` | Array of bookmark objects (book ID, page, etc.) |
| `mjb-recent` | Last 12 opened books (`{id, ...}`) |
| `mjb-progress` | Map of book ID → last read page |

An inline script in `index.html` reads `mjb-settings` before CSS loads to prevent a theme/font flash.

---

## 7. GitHub Pages Deployment

- Root `index.html` + `.nojekyll` make the repository root a Pages entry point.
- **Important:** viewer data (`fatawa_fiqh_viewer/data/books/*.js`, `qa/*.js`, `qa_index.js`) is tracked in Git LFS, and **GitHub Pages does not resolve Git LFS pointers**. Deploying directly from the `main` branch serves pointer text files and the app will not load data.
- Therefore `.github/workflows/deploy-pages.yml` deploys via GitHub Actions:
  1. Checkout without LFS, then `git lfs pull --include="fatawa_fiqh_viewer/data/**"`.
  2. Build `_site/` with root `index.html`, `.nojekyll`, and `fatawa_fiqh_viewer/{index.html,styles.css,app.js,data}`.
  3. `actions/configure-pages` → `actions/upload-pages-artifact` → `actions/deploy-pages`.
- Required repo setting: **Settings → Pages → Build and deployment → Source: GitHub Actions**. Expected URL: `https://yasinullah.github.io/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/` (folder version at `/fatawa_fiqh_viewer/`).
- Site payload ~800 MB (books 468 MB + qa 310 MB + qa_index 25 MB). Free Pages sites should stay under ~1 GB. If it exceeds limits, split datasets or host data elsewhere and update `DATA_BASE`/loaders.

### Other workflow

`.github/workflows/generate-metadata.yml` runs on push touching `.mjbz` files or extractor, runs `extract_mjbz_json.py`, commits `metadata.json`/`manifest.json` via LFS, and publishes the `dataset-latest` GitHub Release (`metadata.json.zip`, `manifest.json`).

---

## 8. Legacy / Other Files

- `books/index.html` + `books/fatawa.js`: older "Maktabatullah" regex search engine (jQuery + localforage, appcache). Not connected to the new viewer. Paths like `jquery.min.js`/`localforage.js` are not present in the repo.
- `books/Maktaba Jibreel Data Extract Software/`: desktop GUI/CLI for reading `.mjbz` databases and batch exporting to CSV/JSON/JSONL/XLSX/SQLite/XML/YAML/HTML/MD/TXT/Parquet. Standalone EXE: download from the `source-library-v1` release (moved off LFS in Dec 2026).
- Google Drive archive holds PDFs, Windows PC version, and Android version: `https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR`
- `Maktaba+Jibreel_1.3.3_APKPure.apk`: original Android app package.

---

## 9. Conventions & Operational Notes

- Python scripts use **standard library only** (except the PySide6 GUI).
- Windows development environment, Git Bash; paths in scripts use `os.path` and relative-to-script paths.
- Keep dataset `.jsonl.gz` packs and viewer data in Git LFS; `.gitattributes` rules cover `data/books/*.js`, `data/qa/*.js`, `data/qa_index.js`, `*.jsonl.gz`, `*.exe`, `*.sqlite`. `data/index.js` is plain text (not LFS).
- **Dec 2026 storage reorganization:** the account's 10 GB LFS storage quota was exhausted. `move-big-files-to-release.yml` moved the catalogue, metadata.json, 4169.mjbz and the EXE to the `source-library-v1` release and purged them (plus three obsolete uncompressed `.jsonl` files) from history via `git filter-repo`; `restore-books.yml` then restored the 5,181 regular `.mjbz` blobs and extract-software sources, which belong in git (regular blobs are free). Because the LFS batch API is quota-blocked, pushes that add no new LFS objects must run with `GIT_LFS_SKIP_PUSH=1` until orphaned objects are purged (GitHub Support GC request filed / pending).
- Viewer data is generated — never hand-edit `fatawa_fiqh_viewer/data/*`; rerun builders after dataset changes.
- Caches/backups are in the browser only (`localStorage`); the app has no backend, no auth, no network calls.
- Git LFS is installed locally (`git-lfs 3.6.1`). Commits containing changed LFS files need `git lfs push` (normal `git push` with LFS hooks does this).
- `settings.json` files and build temp files are gitignored.

## 10. Quick Commands

```bash
# Open locally: double-click index.html (root) or fatawa_fiqh_viewer/index.html
# Or serve:
python -m http.server 8000    # open http://localhost:8000/

# Rebuild all data
python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py
python fatawa_qa_dataset/build_fatawa_qa_dataset.py
python fatawa_fiqh_viewer/build_viewer_data.py
python fatawa_fiqh_viewer/build_qa_viewer_data.py

# Desktop extractor CLI example
python "books/Maktaba Jibreel Data Extract Software/extract_mjbz_json.py" --mode all --compact

# Windows EXE self-test
MaktabaJibreelExtract.exe --selftest
```
