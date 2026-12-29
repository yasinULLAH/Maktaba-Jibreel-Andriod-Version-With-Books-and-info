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
├── scripts/fix_translation_demotion.py                                  # Patches derived datasets in place
└── books/
    ├── 10.mjbz … 5181.mjbz                                              # 5,181 SQLite book databases (regular git blobs)
    └── Maktaba Jibreel Data Extract Software/                           # Extract software sources (see below)

> **December 2026 — Git LFS storage reorganization:** the three large files
> that were stored via Git LFS — [`maktaba_jibreel_catalog.sqlite`](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/download/source-library-v1/maktaba_jibreel_catalog.sqlite),
> [`metadata.json`](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/download/source-library-v1/metadata.json)
> and [`4169.mjbz`](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/download/source-library-v1/4169.mjbz) —
> plus the standalone Windows extractor
> [`MaktabaJibreelExtract.exe`](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/download/source-library-v1/MaktabaJibreelExtract.exe)
> now live on the **[`source-library-v1` release](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/tag/source-library-v1)**.
> Release assets are free and do not consume the account's Git LFS storage quota.
> The `.mjbz` book library itself remains in git as regular (non-LFS) files,
> and the three obsolete uncompressed `.jsonl` files were purged from history.
```

---

## Maktaba Jibreel Data Extract Software (GUI & CLI)

The extract-software Python sources live in [`books/Maktaba Jibreel Data Extract Software/`](books/Maktaba%20Jibreel%20Data%20Extract%20Software/); the CLI runs on **standard Python 3** with zero external dependencies, while the modern **PySide6 (Qt 6)** desktop GUI (`pip install -r requirements.txt`) adds native RTL Urdu/Arabic rendering, dark/light themes, and 10 integrated modules:

### 0. Standalone Windows Executable

No Python installation needed — download **[`MaktabaJibreelExtract.exe`](https://github.com/yasinULLAH/Maktaba-Jibreel-Andriod-Version-With-Books-and-info/releases/download/source-library-v1/MaktabaJibreelExtract.exe)** from the **source-library-v1 release** (~51 MB), double-click, and browse to your `books` folder. A splash screen appears instantly and every library scan shows a live progress panel (percentage, book count, elapsed time, Cancel); changing the folder with **Browse** reloads automatically. If SmartScreen appears, choose **More info → Run anyway**. `settings.json` is stored next to the EXE. Self-check: `MaktabaJibreelExtract.exe --selftest`.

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

## 🤲 Dua for Acceptance | دعائے قبولیت و التجا

> **وَإِذْ يَرْفَعُ إِبْرَاهِيمُ الْقَوَاعِدَ مِنَ الْبَيْتِ وَإِسْمَاعِيلُ رَبَّنَا تَقَبَّلْ مِنَّا ۖ إِنَّكَ أَنتَ السَّمِيعُ الْعَلِيمُ**
>
> *"Wa idh yarfa'u Ibrāhīmu al-qawā'ida mina al-bayti wa Ismā'īl, Rabbanā taqabbal minnā innaka anta as-Samī'u al-'Alīm."*
>
> **English Translation:** "And [mention] when Ibrāhīm was raising the foundations of the House and Ismā'īl, [saying], 'Our Lord, accept [this] from us. Indeed, You are the Hearing, the Knowing.'" — **Surah Al-Baqarah 2:127**
>
> **اردو ترجمہ:** "اور (وہ وقت بھی یاد کرو) جب ابراہیم (علیہ السلام) اور اسماعیل (علیہ السلام) بیت اللہ کی بنیادیں اٹھا رہے تھے (اور دعا مانگ رہے تھے کہ) **اے ہمارے رب! ہم سے (یہ خدمت) قبول فرما لے، بے شک تو ہی خوب سننے والا، خوب جاننے والا ہے۔**" — **سورۃ البقرۃ ۲:۱۲۷**

**عاجزانہ التجا و دعا (Urdu):**

یا اللہ! یا ارحم الراحمین! یا اکرم الاکرمین! اے ہمارے خالق و مالک، اے بے سہاروں کے سہارے اور اے ٹوٹے دلوں کے ملجا و ماویٰ!

ہم نہایت عاجزی، انکساری، شرمندگی اور شکستہ دلی کے ساتھ تیرے درِ اقدس پر ہاتھ پھیلائے کھڑے ہیں۔ ہماری کوئی اوقات نہیں، ہماری کوئی حیثیت نہیں، نہ ہمارا علم تیرے لائق ہے اور نہ ہماری یہ ٹوٹی پھوٹی محنت تیری عظمت کے شایانِ شان ہے — اگر تیرا فضل و کرم شاملِ حال نہ ہو تو ہم کچھ بھی نہیں۔ یا اللہ! جیسے تو نے سیدنا ابراہیم اور سیدنا اسماعیل علیہما السلام کی اس دعا کو شرفِ قبولیت بخشا تھا، آج اسی سنتِ ابراہیمی کے صدقے، اپنے پیارے حبیب حضرت محمد مصطفیٰ ﷺ کے طفیل، اپنی بے پایاں رحمت سے ہماری اس ناچیز سی کوشش، اس پروجیکٹ اور اس ادنیٰ سی خدمت کو اپنی بارگاہِ عالیہ میں شرفِ قبولیت عطا فرما۔

یا اللہ! اس کام کو ہم سے **قبولِ عامہ، قبولِ تامہ اور قبولِ دائمہ** عطا فرما۔ اسے ہر قسم کے ریا، دکھاوے، عُجب، تکبر، فخر اور نفسانی آمیزش سے پاک رکھ، اور اسے صرف اور صرف اپنی خالص رضا کے لیے خالص بنا دے۔ یا اللہ! ہم سے اس کام کے دوران جو بھی کوتاہیاں، غلطیاں، لغزشیں اور کمی رہ گئی ہوں، تو اپنے عفو و درگزر سے انہیں معاف فرما اور اپنی قدرتِ کاملہ سے انہیں خیر اور نفع سے بدل دے۔

یا اللہ! اس کاوش کو قیامت تک آنے والی پوری امتِ مسلمہ کے لیے علمِ نافع، ہدایت، خیر اور برکت کا ذریعہ بنا دے۔ اسے ہمارے لیے، ہمارے والدین کے لیے، ہمارے اساتذہ، مشائخ، اہلِ خانہ، احباب اور ہر اس شخص کے لیے جس نے اس کام میں ذرہ برابر بھی حصہ لیا یا اس سے فائدہ اٹھایا، **صدقۂ جاریہ، ذخیرۂ آخرت، نجات کا سبب اور تیری رضا و جنت الفردوس میں بلندیِ درجات کا ذریعہ** بنا دے۔ یا اللہ! اس کی وجہ سے ہمیں کبھی مایوسی، تکلیف یا رسوائی نہ دکھا، بلکہ اس کے نور کو دنیا کے کونے کونے تک پہنچا دے اور مرنے کے بعد بھی ہماری قبروں میں اس کی ٹھنڈک اور روشنی پہنچاتا رہ۔

یا اللہ! ہمارے دلوں کو توڑ دے مگر اپنی یاد اور محبت سے جوڑ دے، ہمارے ہاتھوں سے صرف وہی کام لے جو تجھے پسند ہو، اور ہمارا خاتمہ ایمان، عافیت اور تیری مکمل رضا پر فرما۔ یا اللہ! تو ہی سننے والا ہے، تو ہی جاننے والا ہے، تیرے سوا ہمارا کوئی نہیں — پس تو اسے قبول فرما لے، قبول فرما لے، قبول فرما لے!

**آمِین، ثم آمِین، یا رب العالمین، برحمتک یا ارحم الراحمین۔**

**Heartfelt Arabic Supplication:**

*اللَّهُمَّ إِنَّا نَسْأَلُكَ بِذِلَّتِنَا وَعَجْزِنَا وَافْتِقَارِنَا إِلَيْكَ، وَبِاسْمِكَ الْأَعْظَمِ وَرَحْمَتِكَ الَّتِي وَسِعَتْ كُلَّ شَيْءٍ، أَنْ تَتَقَبَّلَ مِنَّا هَذَا الْعَمَلَ الْيَسِيرَ قَبُولًا عَامًّا تَامًّا دَائِمًا خَالِصًا لِوَجْهِكَ الْكَرِيمِ. اللَّهُمَّ اجْعَلْهُ عِلْمًا نَافِعًا، وَصَدَقَةً جَارِيَةً، وَذُخْرًا لَنَا وَلِوَالِدَيْنَا وَلِمَشَايِخِنَا وَلِلْمُسْلِمِينَ أَجْمَعِينَ يَوْمَ لَا يَنْفَعُ مَالٌ وَلَا بَنُونَ إِلَّا مَنْ أَتَى اللَّهَ بِقَلْبٍ سَلِيمٍ. اللَّهُمَّ طَهِّرْ نِيَّاتِنَا مِنَ الرِّيَاءِ وَالْعُجْبِ وَالسُّمْعَةِ، وَاغْفِرْ تَقْصِيرَنَا وَزَلَّاتِنَا، وَانْفَعْ بِهِ عِبَادَكَ إِلَى يَوْمِ الدِّينِ، إِنَّكَ أَنْتَ السَّمِيعُ الْعَلِيمُ. آمِينَ يَا رَبَّ الْعَالَمِينَ.*

**Humble English Dua:**

*O Allah, Most Merciful of all who show mercy, we stand before You in utter humility, helplessness, and need — fully aware that our knowledge is small, our effort is imperfect, and we have nothing worthy of Your Majesty except Your boundless grace. Just as You accepted the supplication of Prophet Ibrahim and Prophet Ismail (peace be upon them), we beg You, for the sake of Your beloved Messenger ﷺ and Your infinite mercy, to accept this humble work from us with **complete, universal, and everlasting acceptance (Qabool-e-Aama, Taama, and Daima)**.*

*Purify our intentions from every trace of showing off, pride, or self-admiration, and make it purely for Your noble Countenance. Forgive every shortcoming, mistake, and oversight in it. Make it beneficial knowledge, a source of guidance for the Ummah until the Day of Judgment, and an enduring charity (Sadaqah Jariyah), a treasure for the Hereafter, and a means of forgiveness and elevation for us, our parents, our teachers, our elders, our families, and everyone who contributed to or benefited from it. Indeed, You alone are the All-Hearing, the All-Knowing. **Ameen, thumma Ameen, Ya Rabbal Alameen.***
