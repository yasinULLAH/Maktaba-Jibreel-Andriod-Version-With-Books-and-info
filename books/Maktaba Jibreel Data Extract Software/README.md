# Maktaba Jibreel Data Extract Software

Fast multi-threaded extraction suite (PySide6 GUI + Python CLI) for `.mjbz` SQLite book databases.

> For the full repository overview, Android APK, and **Google Drive archive containing all PDFs, PC version, and Android version**, see the [root README.md](../../README.md) or open the [Google Drive Archive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR).

## Files in This Folder

| File | Purpose |
| --- | --- |
| `bismillah Extract all maktaba jibreel data into Folder file.py` | Full-featured PySide6 (Qt 6) desktop GUI application with 10 modules |
| `extract_mjbz_json.py` | Core multi-threaded extraction engine & CLI tool |
| `mj_export_core.py` | Selective multi-format export engine (books / sections / fields / CSV-JSON-XLSX-SQLite-XML-YAML-HTML-MD-TXT-Parquet) |
| `mj_catalog.py` | Persistent library catalogue (single fast SQLite index, ~0.9 s startup) |
| `MaktabaJibreelExtract.spec` | PyInstaller build recipe for the standalone Windows executable |
| `build_exe.ps1` | One-command EXE builder (installs PyInstaller, builds to `<repo>/dist`, runs `--selftest`) |
| `assets/maktaba_jibreel.ico` | Application / executable icon |
| `bismillah.py` | CLI shortcut to extract categorized `.html` TOC files |
| `copy only fatawa and fiqh files of pdf.py` | CLI shortcut to filter & copy matching PDFs (default: Fatawa/Fiqh) |
| `requirements.txt` | GUI dependency (`PySide6>=6.5.0`) |
| `settings.json` | Persistent GUI folder paths, thread count, theme & reader zoom settings |
| `metadata.json` | Generated locally or by GitHub Actions & committed via Git LFS (`5,181` books, `213.72 MB`) |
| `manifest.json` | Dataset summary, category list (`721`), and compact book manifest (`2.81 MB`) |

## GUI Application Features

Install the GUI dependency once (CLI tools use Python standard library only):
```powershell
pip install -r "books\Maktaba Jibreel Data Extract Software\requirements.txt"
```

Launch the GUI:
```powershell
python "books\Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
```

1. **Dashboard**: KPI summary cards, Top Categories / Authors / Languages breakdowns, and one-click Quick Actions.
2. **Library & Reader**: Virtualized sortable table (`5,181+` books), multi-filter bar, full `Information` table, **Open Linked PDF**, collapsible hierarchical `Title` TOC tree, native RTL/LTR `Content` Page Reader with zoom & search highlighting, and single-book `JSON`/`HTML`/`MD`/`TXT` export.
3. **Category Tree**: Interactive parent-child tree of all `721` categories with subtree book counts and double-click to inspect.
4. **Batch Exporter**: Generate `metadata.json`, `manifest.json`, `books.jsonl`, `books_summary.csv`, `toc_index.csv`, and full-book `Markdown (.md)` / `Plain Text (.txt)` folder trees.
5. **Custom Export (pick books + data + format)**: Full control over exactly what leaves the library.
   - **Books**: whole library, the current Library filters, or a searchable checklist picker (Check All / Invert Visible with category, language, PDF and text filters). The Library table is multi-select (`Ctrl`/`Shift` + **Export Selected...**).
   - **Data**: each section can be toggled — `Information` metadata, `Category` hierarchy, `Title` table of contents, full `Content` page text, and the raw `Information` key/value dump. Every metadata column (title, author, publisher, language, pages, description, version, PDF name, category path, TOC count) is individually checkable.
   - **Formats**: `CSV`, `TSV`, `JSON`, `JSONL/NDJSON`, `XLSX` (multi-sheet Excel), `SQLite` (`.db`), `XML`, `YAML`, `HTML`, `Markdown`, `TXT` and `Parquet` (optional `pyarrow`) — several at once, single bundle or one file per book, nested category folders, compact JSON and overwrite control. Missing optional packages are detected and reported instead of crashing.
6. **HTML Builder**: Categorized nested or flat `.html` TOC pages with sanitized Windows filenames and clickable `#page=` PDF anchors.
7. **PDF Manager**: Keyword matcher (`ANY`/`ALL`, `categories`/`title`/`author`/`all`), disk status preview (`Found`, `Missing on Disk`, `No PDF Field`), and batch copy with category organization.
8. **Full-Text Search**: Instant search across `1,245,625` TOC headings or concurrent full-text `Content` search with **Regex** and **Case-Sensitive** options; double-click results to jump to the highlighted page.
9. **Audit & SQLite**: Health & Integrity Auditor (missing PDFs, empty TOCs, books without text, duplicates, CSV/JSON export) and read-only SQLite Inspector (`SELECT` query runner).
10. **Logs & Reference**: Timestamped activity log (`Clear`/`Save`), Light/Dark theme toggle, and `.mjbz` schema/CLI reference.

### Extract everything into one folder

1. Open **Custom Export** and leave the scope on **All books**.
2. Tick every section (`Information`, `Category`, `Table of Contents`, `Content`, `Raw Information`) and **Select All** fields.
3. Tick every format you need and press **Run Custom Export**.
4. Everything lands in `<Output Folder>/mj_export/` (change the subfolder name in *Output Options*).

For just the catalogue (no page text) leave `Content` unchecked — 5,181 books export to JSON+CSV in about 8 seconds.

## Standalone Windows Executable (no Python required)

A ready-to-run build is committed twice for convenience (both are the same file, tracked with **Git LFS** — run `git lfs pull` after cloning):

- **`MaktabaJibreelExtract.exe`** in the repository root — easiest download link
- [`dist/MaktabaJibreelExtract.exe`](../../dist/MaktabaJibreelExtract.exe) — build output folder

Size: ~51 MB. No Python installation is required.

1. Copy `MaktabaJibreelExtract.exe` anywhere on your PC (Desktop, USB stick, etc.).
2. Double-click it. A splash screen appears immediately while the bundle unpacks, and the library scan shows a full loading panel with percentage, book count, elapsed time and a **Cancel** button (the window title mirrors the progress too). Windows SmartScreen may warn about an unsigned app — choose **More info → Run anyway**.
3. Point **`.mjbz` Folder** at your books folder (or keep the auto-detected one). Picking a new folder with **Browse** rescans it automatically.
4. `settings.json` is created next to the EXE, so your paths, theme and zoom persist between runs.

The executable bundles Python 3.13, Qt 6 and the optional `openpyxl` / `PyYAML` exporters, so **XLSX, YAML, SQLite, XML and HTML** output all work out of the box. (`Parquet` still needs a separate `pyarrow`, which is intentionally not bundled.)

Verify a build at any time:

```powershell
.\dist\MaktabaJibreelExtract.exe --selftest
# exit code 0 and a line like: SELFTEST OK pages=10 nav=10 ... export[files=10 errors=[]]
```

Rebuild from source:

```powershell
powershell -ExecutionPolicy Bypass -File "books\Maktaba Jibreel Data Extract Software\build_exe.ps1"
```

## Library Catalogue Database (fast startup)

Scanning 5,181 `.mjbz` files takes ~11 seconds, so the app keeps a single, well-structured SQLite
catalogue beside the books and loads from it instead (~0.9 s).

`books/maktaba_jibreel_catalog.sqlite` (shipped in this repository via **Git LFS**, ~287 MB):

| Table | Contents |
| --- | --- |
| `books` | One row per book: title, author, publisher, language, pages, PDF name, category path, heading count, file size/mtime, pre-rendered TOC JSON |
| `book_categories` | Ordered category hierarchy for every book (`mjcn`, `name`, `p_mjcn`, `sort_key`) |
| `toc` | Every heading with its page number (`title_id`, `parent_id`, `sort_key`) — 1,245,625 rows |
| `raw_information` | Untouched `Information(Key, Value)` pairs |
| `catalog_meta` | Schema version, library fingerprint, build time, counts |
| `library_overview` | View joining the most useful book columns with TOC entry counts |

Query it directly, e.g. `SELECT book_id, book_title FROM library_overview WHERE author LIKE '%...%';`
or open it with [DB Browser for SQLite](https://sqlitebrowser.org/). Use **Open Catalogue DB** on the
Dashboard.

- **When is it rebuilt?** Automatically when the `.mjbz` folder changes (file count or total size differs),
  when files are edited in place, or when you click **Rebuild Catalogue**. A cloned/downloaded library
  reuses the shipped catalogue because file sizes match.
- **Where does it live?** Next to the `.mjbz` files; if that folder is read-only it falls back to the
  application folder.
- Full page text is **not** copied into the catalogue (that would add gigabytes) — it is still read on
  demand from each `.mjbz` file so the single-book reader, content search and page exports keep working.

## CLI Usage (`extract_mjbz_json.py`)

```powershell
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py"
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode jsonl --include-content
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode csv
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode html
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode md
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode txt
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode pdf-copy --keywords "فتاوی,فتوی,فقہ" --pdf-dir "C:\path\to\PDF"
python "books\Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode audit --pdf-dir "C:\path\to\PDF"
```

## `.mjbz` SQLite Schema

- `Information(Key, Value)` — `Name`, `ANAME`, `PNAME`, `PDF`, `PageCount`, `Language`, `Description`, `Version`, `MJBN`, `MJAN`, `MJCN`, `MJPN`, `MJBT`
- `Category(MJCN, Name, P_MJCN, SortKey)` — Category hierarchy (walked root-to-leaf via `P_MJCN`)
- `Title(TitleID, Title, PageNo, ParentID, SortKey)` — Hierarchical Table of Contents (ordered by `SortKey, TitleID`)
- `Content(ContentID, PageNo, ContentF, ContentP)` — Full page text
