# Maktaba Jibreel Data Extract Software

Fast multi-threaded extraction suite (GUI + CLI) for `.mjbz` SQLite book databases.

> For the full repository overview, Android APK, and **Google Drive archive containing all PDFs, PC version, and Android version**, see the [root README.md](../../README.md) or open the [Google Drive Archive](https://drive.google.com/drive/folders/1Z6U-jcVx7-t2SLZ9wlXil9_UozFW2oTR).

## Files in This Folder

| File | Purpose |
| --- | --- |
| `bismillah Extract all maktaba jibreel data into Folder file.py` | Full-featured Tkinter desktop GUI application with 6 modules |
| `extract_mjbz_json.py` | Core multi-threaded extraction engine & CLI tool |
| `bismillah.py` | CLI shortcut to extract categorized `.html` TOC files |
| `copy only fatawa and fiqh files of pdf.py` | CLI shortcut to filter & copy matching PDFs (default: Fatawa/Fiqh) |
| `metadata.json` | Extracted full book details, categories, and TOCs |
| `manifest.json` | Dataset summary, category list, and compact book manifest |

## GUI Application Features

Run the GUI:
```powershell
python "Maktaba Jibreel Data Extract Software\bismillah Extract all maktaba jibreel data into Folder file.py"
```

1. **Library Explorer & Inspector**: Filter/sort all books, inspect `Information` fields, browse/filter `Title` TOCs, read actual `Content` pages, and export single books to JSON, HTML, or TXT.
2. **JSON / JSONL / CSV Batch Extractor**: Export `metadata.json`, `manifest.json`, `books.jsonl`, `books_summary.csv`, and `toc_index.csv` with optional full page `Content`, TOC hierarchy IDs, compact JSON, and keyword filtering.
3. **HTML Folder Extractor**: Generate categorized nested (or flat) `.html` files with sanitized Windows filenames and clickable `#page=` PDF anchors.
4. **PDF Filter & Copier**: Filter books by keyword across categories/title/author, preview disk availability before copying, and copy matching PDFs.
5. **Full-Text & Heading Search**: Search across all TOC headings instantaneously or run multi-threaded full-text search across SQLite `Content` tables; double-click results to open the exact page.
6. **Logs & Reference**: Real-time activity log and `.mjbz` schema/CLI reference.

## CLI Usage (`extract_mjbz_json.py`)

```powershell
python "Maktaba Jibreel Data Extract Software\extract_mjbz_json.py"
python "Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode jsonl --include-content
python "Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode csv
python "Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode html
python "Maktaba Jibreel Data Extract Software\extract_mjbz_json.py" --mode pdf-copy --keywords "فتاوی,فتوی,فقہ" --pdf-dir "C:\path\to\PDF"
```

## `.mjbz` SQLite Schema

- `Information(Key, Value)` — `Name`, `ANAME`, `PNAME`, `PDF`, `PageCount`, `Language`, `Description`, `Version`, `MJBN`, `MJAN`, `MJCN`, `MJPN`, `MJBT`
- `Category(MJCN, Name, P_MJCN, SortKey)` — Category hierarchy
- `Title(TitleID, Title, PageNo, ParentID, SortKey)` — Table of contents headings
- `Content(ContentID, PageNo, ContentF, ContentP)` — Full page text
