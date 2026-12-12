# Maktaba Jibreel — Book Database Archive & Data Extraction Suite

<p align="center">
  <strong>Complete Maktaba Jibreel (مکتبہ جبریل) <code>.mjbz</code> SQLite Book Collection, Pre-Extracted JSON Index, Android APK, and Multi-Threaded Desktop GUI &amp; CLI Data Extraction Toolkit.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Books-1%2C726%20(.mjbz)-0f766e?style=flat-square" alt="Books Count">
  <img src="https://img.shields.io/badge/Indexed%20Headings-401%2C305-0369a1?style=flat-square" alt="Indexed Headings">
  <img src="https://img.shields.io/badge/Categories-565-7c3aed?style=flat-square" alt="Categories">
  <img src="https://img.shields.io/badge/Python-3.8%2B%20(Stdlib%20Only)-3776ab?style=flat-square" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Android%20%7C%20Cross--Platform-334155?style=flat-square" alt="Platform">
</p>

---

## Full Archive Download (PDF Books, PC & Android Versions)

Because the complete PDF library and desktop installers exceed GitHub repository size limits, all **PDF books**, **PC (Windows) version**, and **Android version** packages are hosted on Google Drive:

> **[Download PDFs, PC Version & Android Version from Google Drive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR)**

The Android installer APK (`Maktaba+Jibreel_1.3.3_APKPure.apk`) is also included directly in the root of this repository.

---

## Dataset Overview

This repository houses the complete structured **Maktaba Jibreel** digital library (`books/*.mjbz`) along with pre-generated JSON indexes and an extraction toolkit built with zero external Python dependencies.

| Metric | Value |
| --- | --- |
| Total `.mjbz` Book Databases | **1,726** (`~1.65 GB` total) |
| Total Indexed TOC Headings | **401,305** |
| Unique Categories | **565** |
| Books Linked to PDF Filenames | **1,426** |
| Languages | Urdu (`ur`: 1,611), Arabic (`ar`: 114), English (`en`: 1) |

---

## Repository Structure

```text
Maktaba-Jibreel-Andriod-Version-With-Books-and-info/
├── README.md
├── Maktaba+Jibreel_1.3.3_APKPure.apk
└── books/
    ├── 101.mjbz ... (1,726 SQLite .mjbz book databases)
    └── Maktaba Jibreel Data Extract Software/
        ├── README.md
        ├── bismillah Extract all maktaba jibreel data into Folder file.py   # Desktop GUI Application
        ├── extract_mjbz_json.py                                             # Core Multi-Threaded Engine & CLI
        ├── bismillah.py                                                     # CLI Shortcut: Categorized HTML Export
        ├── copy only fatawa and fiqh files of pdf.py                        # CLI Shortcut: Fatawa/Fiqh PDF Copier
        ├── metadata.json                                                    # Full Extracted Metadata & TOCs
        └── manifest.json                                                    # Dataset Summary & Book Index
```

---

## Maktaba Jibreel Data Extract Software (GUI & CLI)

Located in [`books/Maktaba Jibreel Data Extract Software/`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/), the toolkit runs on **standard Python 3** (`tkinter`, `sqlite3`, `concurrent.futures`, `json`, `csv`) with **no `pip install` requirements**.

### 1. Desktop GUI Application

Launch the full-featured GUI:

```powershell
python "books\Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
```

#### GUI Modules
1. **Library Explorer & Book Inspector**
   - Multi-threaded scan of all `1,726` `.mjbz` databases in ~7–8 seconds.
   - Live filtering by Title, Author, Book ID, Publisher, Category, Language, and PDF availability, plus sortable columns.
   - **Book Details**: Full `Information` metadata viewer and single-book export (`JSON`, `HTML`, `TXT`).
   - **Table of Contents**: Filterable heading tree with page numbers and `#page=` PDF anchors; double-click any heading to jump straight to that page.
   - **Page Content Reader**: Direct RTL-friendly page-by-page reader powered by the SQLite `Content` table.
2. **JSON / JSONL / CSV Batch Extractor**
   - Generate `metadata.json`, `manifest.json`, `books.jsonl` (streaming JSON Lines for AI/RAG pipelines), `books_summary.csv`, and `toc_index.csv` (UTF-8 BOM Excel-ready).
   - Options for full `Content` page text extraction, hierarchical TOC IDs (`title_id`, `parent_id`, `sort_key`), compact minified JSON, and keyword/category filtering.
3. **HTML Folder Tree Extractor**
   - Export each book's Table of Contents into nested category folders (or a flat folder) with sanitized Windows-safe filenames, RTL styling, and clickable `../PDF/<file>.pdf#page=<n>` anchors.
4. **PDF Filter & Copier**
   - Filter books by keywords (pre-configured for `فتاوی, فتوی, فقہ`) across categories, titles, authors, or all metadata.
   - **Preview Mode** checks disk availability (`Found` vs `Missing on Disk` vs `No PDF Field`) against your downloaded Google Drive PDF folder before copying.
5. **Full-Text & Heading Search**
   - Search instantaneously across all `401,305` TOC headings or run concurrent full-text search across every book's `Content` table.
   - Double-click any search hit to open the exact book and page in the inspector, or export matches to CSV/JSON.
6. **Activity Logs & Reference**
   - Timestamped live console logs (save/clear) plus built-in schema and CLI reference.

### 2. Command-Line Interface (`extract_mjbz_json.py`)

Run headless batch extractions directly from the terminal:

```powershell
# Default: Generate metadata.json & manifest.json
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py"

# Export JSON Lines including full page text (Content table)
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode jsonl --include-content

# Export Excel-compatible UTF-8 BOM CSVs (books_summary.csv & toc_index.csv)
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode csv

# Export categorized HTML TOC pages
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode html

# Filter & copy matching PDFs from your downloaded Google Drive PDF folder
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode pdf-copy --keywords "فتاوی,فتوی,فقہ" --pdf-dir "C:\path\to\PDF"

# Run all export formats with compact JSON
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode all --compact
```

<details>
<summary>All CLI Arguments (<code>--help</code>)</summary>

| Flag | Default | Description |
| --- | --- | --- |
| `--input-dir` | `books/` | Directory containing `.mjbz` files |
| `--output-dir` | `books/Maktaba Jibreel Data Extract Software/` | Output destination directory |
| `--mode` | `json` | `json`, `jsonl`, `csv`, `html`, `pdf-copy`, or `all` |
| `--include-content` | `False` | Include full page text from `Content` table (`json`, `jsonl`, `all`) |
| `--include-toc-ids` | `False` | Include `title_id`, `parent_id`, and `sort_key` in TOC entries |
| `--compact` | `False` | Write minified JSON without indentation |
| `--keywords` | `""` | Comma-separated filter keywords |
| `--scope` | `categories` | Keyword match scope: `all`, `categories`, `title`, `author` |
| `--match-all` | `False` | Require all keywords instead of any |
| `--pdf-dir` | `""` | Source directory containing downloaded PDF files |
| `--nested-html` / `--flat-html` | `--nested-html` | Organize HTML output into category subfolders or a single folder |
| `--workers` | `min(32, cpu * 2)` | Number of concurrent worker threads |

</details>

---

## Pre-Generated JSON Outputs

Ready-to-use JSON datasets are already included in [`books/Maktaba Jibreel Data Extract Software/`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/):

- **`manifest.json`**: High-level library index containing `dataset_name`, `total_books`, `total_indexed_headings`, sorted `categories`, and `books_manifest` (title, author, publisher, language, page count, PDF filename, category path, heading count).
- **`metadata.json`**: Full per-book records including `table_of_contents` entries (`heading`, `page`, `pdf_anchor`) and `raw_information`.

<details>
<summary>Sample <code>metadata.json</code> Record</summary>

```json
{
  "book_id": "1005",
  "file_name": "1005.mjbz",
  "book_title": "آپ کے مسائل اور ان کا حل جلد 4",
  "author": "حضرت مولانا محمد یوسف لدھیانوی صاحب",
  "publisher": "مکتبہ لدھیانوی کراچی پاکستان",
  "language": "ur",
  "page_count": 651,
  "description": "",
  "version": "1",
  "pdf_filename": "AAP_KAY_MASAIL_OR_UNKA_HAL_VOL_4.pdf",
  "categories": [
    "فتاوی",
    "فتاوی - عکسی - موافق للمطبوع",
    "آپ کے مسائل اور ان کا حل"
  ],
  "category_path": "فتاوی/فتاوی - عکسی - موافق للمطبوع/آپ کے مسائل اور ان کا حل",
  "table_of_contents": [
    {
      "heading": "فہرست",
      "page": "1",
      "pdf_anchor": "../PDF/AAP_KAY_MASAIL_OR_UNKA_HAL_VOL_4.pdf#page=1"
    }
  ],
  "total_headings": 520
}
```

</details>

---

## `.mjbz` SQLite Database Schema

Each `.mjbz` file is a standalone SQLite 3 database containing four core tables:

| Table | Columns | Purpose |
| --- | --- | --- |
| `Information` | `Key`, `Value` | Key-value book metadata (`MJBN`, `MJAN`, `ANAME`, `MJCN`, `MJPN`, `PNAME`, `MJBT`, `Name`, `PageCount`, `Description`, `Version`, `PDF`, `SortKey`, `IsDictionary`, `IsContentIndex`, `Language`) |
| `Category` | `MJCN`, `Name`, `P_MJCN`, `SortKey` | Category hierarchy (`P_MJCN` parent reference) |
| `Title` | `TitleID`, `Title`, `PageNo`, `ParentID`, `SortKey` | Hierarchical Table of Contents headings mapped to page numbers |
| `Content` | `ContentID`, `PageNo`, `ContentF`, `ContentP` | Page-by-page book text (`ContentP` display text, `ContentF` searchable text) |

---

## Getting Started

1. **Clone this repository:**
   ```powershell
   git clone https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info.git
   cd Maktaba-Jibreel-Andriod-Version-With-Books-and-info
   ```
2. **Download PDFs, PC & Android builds (optional for PDF reading/copying):**
   - Get them from the **[Google Drive Archive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR)**, or install `Maktaba+Jibreel_1.3.3_APKPure.apk` on Android.
3. **Launch the Data Extraction GUI:**
   ```powershell
   python "books\Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
   ```
