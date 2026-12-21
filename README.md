# Maktaba Jibreel — Book Database Archive & Data Extraction Suite

<p align="center">
  <strong>Complete Maktaba Jibreel (مکتبہ جبریل) <code>.mjbz</code> SQLite Book Collection, Pre-Extracted JSON Index, Android APK, and Multi-Threaded Desktop GUI &amp; CLI Data Extraction Toolkit.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Books-5%2C181%20(.mjbz)-0f766e?style=flat-square" alt="Books Count">
  <img src="https://img.shields.io/badge/Indexed%20Headings-1%2C245%2C625-0369a1?style=flat-square" alt="Indexed Headings">
  <img src="https://img.shields.io/badge/Categories-721-7c3aed?style=flat-square" alt="Categories">
  <img src="https://img.shields.io/badge/Python-3.8%2B%20%7C%20PySide6%20GUI-3776ab?style=flat-square" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Android%20%7C%20Cross--Platform-334155?style=flat-square" alt="Platform">
</p>
# https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR </br>
---

## Full Archive Download (PDF Books, PC & Android Versions)

Because the complete PDF library and desktop installers exceed GitHub repository size limits, all **PDF books**, **PC (Windows) version**, and **Android version** packages are hosted on Google Drive:

> **[Download PDFs, PC Version & Android Version from Google Drive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR)**

The Android installer APK (`Maktaba+Jibreel_1.3.3_APKPure.apk`) is also included directly in the root of this repository.

---

## Dataset Overview

This repository houses the complete structured **Maktaba Jibreel** digital library (`books/*.mjbz`) along with pre-generated JSON indexes and a PySide6 GUI + standard-library Python CLI extraction toolkit.

| Metric | Value |
| --- | --- |
| Total `.mjbz` Book Databases | **5,181** (`5.07 GB` / `5,188 MB` total) |
| Total Indexed TOC Headings | **1,245,625** |
| Unique Categories | **721** |
| Books Linked to PDF Filenames | **4,271** |
| Languages | Urdu (`ur`: 4,840), Arabic (`ar`: 340), English (`en`: 1) |

---

## Repository Structure

```text
Maktaba-Jibreel-Andriod-Version-With-Books-and-info/
├── .github/workflows/generate-metadata.yml
├── README.md
├── DATASETS.md                                                         # Dataset catalogue (16 datasets)
├── datasets_manifest.json                                              # Machine-readable dataset index
├── scripts/
│   ├── mj_dataset_lib.py                                               # Shared extraction helpers
│   ├── build_quran_dataset.py                                          # Ayah-aligned Qur'an corpus
│   └── build_library_datasets.py                                       # 13 category packs
├── quran_dataset/                                                      # Ayah-aligned tafsir + translations
├── arabic_books_dataset/ … contemporary_dataset/                       # Category packs (see DATASETS.md)
├── fatawa_fiqh_dataset/ · fatawa_qa_dataset/ · hadith_dataset/         # Earlier datasets
├── Maktaba+Jibreel_1.3.3_APKPure.apk
├── MaktabaJibreelExtract.exe                                            # Standalone Windows GUI (Git LFS, easy access)
├── dist/
│   └── MaktabaJibreelExtract.exe                                        # Same build (Git LFS)
└── books/
    ├── 101.mjbz ... (5,181 SQLite .mjbz book databases)
    ├── maktaba_jibreel_catalog.sqlite                                   # Fast library catalogue (Git LFS)
    └── Maktaba Jibreel Data Extract Software/
        ├── README.md
        ├── requirements.txt                                                 # PySide6 + openpyxl + PyYAML
        ├── settings.json                                                    # Saved GUI paths, theme & reader settings
        ├── bismillah Extract all maktaba jibreel data into Folder file.py   # PySide6 Desktop GUI Application (10 Modules)
        ├── mj_export_core.py                                                # Selective multi-format export engine
        ├── mj_catalog.py                                                    # Persistent library catalogue (fast startup)
        ├── extract_mjbz_json.py                                             # Core Multi-Threaded Engine & CLI
        ├── bismillah.py                                                     # CLI Shortcut: Categorized HTML Export
        ├── copy only fatawa and fiqh files of pdf.py                        # CLI Shortcut: Fatawa/Fiqh PDF Copier
        ├── MaktabaJibreelExtract.spec                                       # PyInstaller build recipe
        ├── build_exe.ps1                                                    # One-command EXE builder
        ├── assets/maktaba_jibreel.ico                                       # Application icon
        ├── metadata.json                                                    # Full Extracted Metadata & TOCs (Git LFS)
        └── manifest.json                                                    # Dataset Summary & Book Index
```

---

## Maktaba Jibreel Data Extract Software (GUI & CLI)

Located in [`books/Maktaba Jibreel Data Extract Software/`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/), the CLI runs on **standard Python 3** with zero external dependencies, while the modern **PySide6 (Qt 6)** desktop GUI (`pip install -r requirements.txt`) adds native RTL Urdu/Arabic rendering, dark/light themes, and 10 integrated modules:

### 0. Standalone Windows Executable

No Python installation needed — download **[`MaktabaJibreelExtract.exe`](MaktabaJibreelExtract.exe)** from the repository root (also mirrored at [`dist/MaktabaJibreelExtract.exe`](dist/MaktabaJibreelExtract.exe)), double-click, and browse to your `books` folder. Both copies are the same `~51 MB` build (Git LFS). A splash screen appears instantly and every library scan shows a live progress panel (percentage, book count, elapsed time, Cancel); changing the folder with **Browse** reloads automatically. If SmartScreen appears, choose **More info → Run anyway**. `settings.json` is stored next to the EXE. Self-check: `MaktabaJibreelExtract.exe --selftest`.

### 1. Desktop GUI Application

Launch the full-featured GUI:

```powershell
python "books\Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
```

#### GUI Modules
1. **Dashboard & Analytics**: KPI cards (`Books`, `Pages`, `Headings`, `Categories`, `PDFs`, `Text Content`), language/author/category breakdowns, and one-click quick actions.
2. **Library Explorer & Reader**: Virtualized sortable table (`5,181+` books), multi-criteria filters, full `Information` inspector, collapsible hierarchical `Title` TOC, native RTL/LTR `Content` Page Reader with zoom & search highlighting, **Open Linked PDF**, and single-book `JSON`/`HTML`/`MD`/`TXT` export.
3. **Category Tree Browser**: Interactive hierarchical tree of all `721` categories with subtree book counts and instant book filtering.
4. **Batch Exporter**: Generate `metadata.json`, `manifest.json`, `books.jsonl`, Excel-ready `books_summary.csv` & `toc_index.csv`, and full-book `Markdown (.md)` / `Plain Text (.txt)` folder trees.
5. **Custom Export (pick books + data + format)**: Choose *which* books (whole library, current filters, or a searchable checklist picker), *which* data (Information metadata, categories, TOC, full page text, raw Information dump — every field individually), and *which* formats: `CSV`, `TSV`, `JSON`, `JSONL`, `XLSX`, `SQLite`, `XML`, `YAML`, `HTML`, `Markdown`, `TXT` and `Parquet`, all in one run with nested folders, compact JSON and one-file-per-book options.
6. **HTML Folder Builder**: Export categorized `.html` TOC files with sanitized Windows-safe filenames, RTL styling, and clickable `../PDF/<file>.pdf#page=<n>` anchors.
7. **PDF Manager**: Multi-keyword matching (`ANY`/`ALL`, `categories`/`title`/`author`/`all`), disk availability preview (`Found` vs `Missing on Disk` vs `No PDF Field`), and batch PDF copying with optional category subfolders.
8. **Full-Text, Heading & Regex Search**: Instant search across `1,245,625` TOC headings or concurrent search across every book's `Content` table (with Regex & Case-Sensitive support); double-click hits to jump directly to the highlighted page.
9. **Health Auditor & SQLite Inspector**: Detect missing PDFs, empty TOCs, PDF-only books without text, and duplicate titles/PDFs, plus run read-only `SELECT` SQL queries directly against any `.mjbz` database.
10. **Activity Logs & Reference**: Live timestamped logs and built-in `.mjbz` schema/CLI reference.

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

# Export full books as Markdown (.md) or Plain Text (.txt) organized by category
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode md
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode txt

# Filter & copy matching PDFs from your downloaded Google Drive PDF folder
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode pdf-copy --keywords "فتاوی,فتوی,فقہ" --pdf-dir "C:\path\to\PDF"

# Run a library health & integrity audit (missing PDFs, empty text, duplicates)
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode audit --pdf-dir "C:\path\to\PDF"

# Run all export formats with compact JSON
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode all --compact
```

<details>
<summary>All CLI Arguments (<code>--help</code>)</summary>

| Flag | Default | Description |
| --- | --- | --- |
| `--input-dir` | `books/` | Directory containing `.mjbz` files |
| `--output-dir` | `books/Maktaba Jibreel Data Extract Software/` | Output destination directory |
| `--mode` | `json` | `json`, `jsonl`, `csv`, `html`, `md`, `txt`, `pdf-copy`, `audit`, or `all` |
| `--include-content` | `False` | Include full page text from `Content` table (`json`, `jsonl`, `all`) |
| `--include-toc-ids` | `False` | Include `title_id`, `parent_id`, and `sort_key` in TOC entries |
| `--compact` | `False` | Write minified JSON without indentation |
| `--keywords` | `""` | Comma-separated filter keywords |
| `--scope` | `categories` | Keyword match scope: `all`, `categories`, `title`, `author` |
| `--match-all` | `False` | Require all keywords instead of any |
| `--pdf-dir` | `""` | Source directory containing downloaded PDF files (`pdf-copy` / `audit`) |
| `--nested-html` / `--flat-html` | `--nested-html` | Organize HTML/MD/TXT output into category subfolders or a single folder |
| `--workers` | `min(32, cpu * 2)` | Number of concurrent worker threads |

</details>

---

## Pre-Generated JSON Outputs

- **`manifest.json`**: Included directly in [`books/Maktaba Jibreel Data Extract Software/manifest.json`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/manifest.json) (`2.81 MB`), containing `dataset_name`, `total_books`, `total_indexed_headings`, sorted `categories`, and `books_manifest`.
- **`metadata.json`**: Full per-book records (`213.72 MB`) including `table_of_contents` and `raw_information`. Generated automatically on GitHub via [`.github/workflows/generate-metadata.yml`](.github/workflows/generate-metadata.yml), committed directly to [`books/Maktaba Jibreel Data Extract Software/metadata.json`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/metadata.json) using **Git LFS**, and also published as `metadata.json.zip` (`23.20 MB`) in:
  - **[GitHub Releases (`dataset-latest`)](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/tag/dataset-latest)** (`metadata.json.zip` & `manifest.json`)
  - **GitHub Actions Artifacts** on every workflow run (or run `extract_mjbz_json.py` locally to generate it in ~25 seconds).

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

## Extracted Datasets (16 datasets, ≈ 0.93 GB compressed)

Every text-bearing book in the library — **3,341 of 5,181** — has been exported into
categorised datasets with a shared schema. The remaining 1,840 are image-only (عکسی)
scans that need OCR. Each dataset ships **one** payload, `<dataset>_books.jsonl.gz`
(uncompressed ≈ 7 GB total). See **[`DATASETS.md`](DATASETS.md)** for the full catalogue,
coverage table and record schema, or the machine-readable
**[`datasets_manifest.json`](datasets_manifest.json)**.

| Dataset | Books | Size | Contents |
| --- | --- | --- | --- |
| [`quran_dataset/`](quran_dataset/) | 175 | 365 MB | **Ayah-aligned Qur'an corpus** — 253,917 ayah records, 6,348 parallel ayahs, 25 translations, 30 tafsirs |
| [`fatawa_fiqh_dataset/`](fatawa_fiqh_dataset/) | 813 | 108 MB | Fatawa & fiqh books |
| [`fatawa_qa_dataset/`](fatawa_qa_dataset/) | 81,181 Q&A | 58 MB | Extracted question/answer pairs |
| [`arabic_books_dataset/`](arabic_books_dataset/) | 315 | 90 MB | Arabic fiqh, fatawa, lexicons, tafsir |
| [`periodicals_dataset/`](periodicals_dataset/) | 757 | 56 MB | 29 journals, 1971–2019 |
| [`islahi_dataset/`](islahi_dataset/) | 623 | 53 MB | Sermons, malfuzat, ethics, Sufism |
| [`hadith_dataset/`](hadith_dataset/) | 285 | 57 MB | Hadith texts, translations, commentaries |
| [`khatm_nubuwwat_dataset/`](khatm_nubuwwat_dataset/) | 116 | 36 MB | Finality of prophethood literature |
| [`seerah_dataset/`](seerah_dataset/) | 185 | 22 MB | Seerah, Companions, shamail, dalail |
| [`dars_nizami_dataset/`](dars_nizami_dataset/) | 90 | 14 MB | Madrasa curriculum texts & commentaries |
| [`history_dataset/`](history_dataset/) | 63 | 11 MB | Tabari, Ibn Kathir, Ibn Khaldun, travelogues |
| [`lughat_dataset/`](lughat_dataset/) | 10 | 9.5 MB | Dictionaries & Qur'anic glossaries |
| [`adab_dataset/`](adab_dataset/) | 23 | 5.7 MB | Letters, encyclopedias, grammar, poetry |
| [`aqeedah_dataset/`](aqeedah_dataset/) | 30 | 2.5 MB | Creed and kalam |
| [`duas_dataset/`](duas_dataset/) | 15 | 0.9 MB | Duas, wazaif, dream interpretation |
| [`contemporary_dataset/`](contemporary_dataset/) | 6 | 0.7 MB | Astronomy, medicine, computing |

Builders (standard library only, resumable, skip scans automatically):

```bash
python scripts/build_quran_dataset.py              # ayah-aligned Qur'an corpus
python scripts/build_library_datasets.py --all     # every category pack
python scripts/compress_datasets.py                # refresh the .jsonl.gz payloads
```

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
2. **Install GUI dependency (optional for CLI-only usage):**
   ```powershell
   pip install -r "books\Maktaba Jibreel Data Extract Software\requirements.txt"
   ```
3. **Download PDFs, PC & Android builds (optional for PDF reading/copying):**
   - Get them from the **[Google Drive Archive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR)**, or install `Maktaba+Jibreel_1.3.3_APKPure.apk` on Android.
4. **Launch the Data Extraction GUI:**
   ```powershell
   python "books\Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
   ```
   …or skip Python entirely and run the prebuilt standalone executable (repo root, mirrored in `dist/`):
   ```powershell
   .\MaktabaJibreelExtract.exe
   ```

---

## 🤲 Dua for Acceptance | دعائے قبولیت

> **وَإِذْ يَرْفَعُ إِبْرَاهِيمُ الْقَوَاعِدَ مِنَ الْبَيْتِ وَإِسْمَاعِيلُ رَبَّنَا تَقَبَّلْ مِنَّا ۖ إِنَّكَ أَنتَ السَّمِيعُ الْعَلِيمُ**
>
> *"Wa idh yarfa'u Ibrāhīmu al-qawā'ida mina al-bayti wa Ismā'īl, Rabbana taqabbal minnā innaka anta as-Samī'u al-'Alīm."*
>
> **Translation:** "And [mention] when Ibrāhīm was raising the foundations of the House and Ismā'īl, [saying], 'Our Lord, accept [this] from us. Indeed, You are the Hearing, the Knowing.'" — **Surah Al-Baqarah 2:127**

**Urdu:** اے اللہ! ہماری اس محنت اور خدمت کو ہم سے قبول فرما، بے شک تو خوب سننے والا اور خوب جاننے والا ہے۔ یا اللہ! اس پروجیکٹ کو ہمارے لیے ذخیرۂ آخرت بنا اور ہماری اس کاوش کو قبولِ عام و تام سے نواز۔ آمین ثم آمین یا رب العالمین۔

**Dua:** *Allāhumma taqabbal minnā hādhihi al-khidmah, wa-j'alhā dhukhran lanā wa 'ilman nāfi'an wa ṣadaqatan jāriyatan, bi-qabūlin 'āmm tāmm, innaka anta as-Samī'u al-'Alīm. Āmīn.*

> *"Our Lord, accept this from us. Indeed, You are the Hearing, the Knowing."* — **Surah Al-Baqarah 2:127**
