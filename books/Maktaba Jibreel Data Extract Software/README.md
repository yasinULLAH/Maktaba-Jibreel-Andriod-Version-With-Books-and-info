# Maktaba Jibreel Data Extract Software

Fast multi-threaded extraction suite (PySide6 GUI + Python CLI) for `.mjbz` SQLite book databases.

> For the full repository overview, Android APK, and **Google Drive archive containing all PDFs, PC version, and Android version**, see the [root README.md](../../README.md) or open the [Google Drive Archive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR).

## Files in This Folder

| File | Purpose |
| --- | --- |
| `bismillah Extract all maktaba jibreel data into Folder file.py` | Full-featured PySide6 (Qt 6) desktop GUI application with 9 modules |
| `extract_mjbz_json.py` | Core multi-threaded extraction engine & CLI tool |
| `bismillah.py` | CLI shortcut to extract categorized `.html` TOC files |
| `copy only fatawa and fiqh files of pdf.py` | CLI shortcut to filter & copy matching PDFs (default: Fatawa/Fiqh) |
| `requirements.txt` | GUI dependency (`PySide6>=6.5.0`) |
| `settings.json` | Persistent GUI folder paths, thread count, theme & reader zoom settings |
| `metadata.json` | Generated locally or by GitHub Actions (`5,181` books, `213.72 MB` — published via Releases `dataset-latest`) |
| `manifest.json` | Dataset summary, category list (`721`), and compact book manifest (`2.87 MB`) |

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
5. **HTML Builder**: Categorized nested or flat `.html` TOC pages with sanitized Windows filenames and clickable `#page=` PDF anchors.
6. **PDF Manager**: Keyword matcher (`ANY`/`ALL`, `categories`/`title`/`author`/`all`), disk status preview (`Found`, `Missing on Disk`, `No PDF Field`), and batch copy with category organization.
7. **Full-Text Search**: Instant search across `1,245,625` TOC headings or concurrent full-text `Content` search with **Regex** and **Case-Sensitive** options; double-click results to jump to the highlighted page.
8. **Audit & SQLite**: Health & Integrity Auditor (missing PDFs, empty TOCs, books without text, duplicates, CSV/JSON export) and read-only SQLite Inspector (`SELECT` query runner).
9. **Logs & Reference**: Timestamped activity log (`Clear`/`Save`), Light/Dark theme toggle, and `.mjbz` schema/CLI reference.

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
