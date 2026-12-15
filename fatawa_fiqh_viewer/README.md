# Fatawa & Fiqh Library — HTML Viewer

Offline HTML app for the `fatawa_fiqh_dataset` (813 Urdu Fatawa and Fiqh books from Maktaba Jibreel).

## Open the App

Double-click [`index.html`](./index.html). It works directly from disk (`file://`) — no server, no internet, no install.

Optionally serve it locally:

```bash
cd fatawa_fiqh_viewer
python -m http.server 8000
# open http://localhost:8000/
```

## Features & Modules

| Module | What it does |
| --- | --- |
| **Home** | KPI cards, category bars, recently opened books, quick actions and a search box. |
| **Library** | Browse all 813 books. Filter by keyword, top category, sub-category, book series, text quality and PDF name. Sort by ID, title, author, pages, text length or headings. Grid with pagination. |
| **Reader** | RTL Urdu reading view. TOC sidebar with filter, page list, bookmark, favorite, font size, font family (Nastaliq/Naskh/System), single page or continuous scroll mode, prev/next page, page jump from TOC, copy page, export TXT / Markdown / JSON, print all pages, book details. Remembers last page per book. |
| **Q&A tab (in reader)** | Detects passages marked `سوال` / `جواب` inside the book page text and shows them as a preview list with page links. |
| **In-book search** | Searches the current book's pages, shows match counts and clickable results, and highlights matches in the page text. |
| **Categories** | Browse `فتاوی` (409) and `فقہ اور اصول فقہ` (404), sub-categories and book series. Click to filter the library. |
| **Search** | Instant metadata search over titles, authors, publishers, categories and book IDs. Also has **full text search** that scans every page of all 813 books (progress bar + cancel, up to 300 matches). |
| **Saved** | Favorite books and page bookmarks stored in `localStorage`. Open, remove, clear all, export backup. |
| **Stats** | Category, sub-category, series, author, publisher and text/PDF coverage charts; longest books and books with most headings. |
| **Tools** | Export library metadata as JSON or CSV, export saved items backup, copy a text summary, show rebuild commands. |
| **Settings** | Light/dark/system theme, reading font, text size, line height, reading layout, books per page, keyboard shortcuts and dataset notes. |
| **Keyboard** | `←` next page, `→` previous page in the reader (RTL order), `Esc` clear in-book search, `/` open search page. |

## Data Files

```text
fatawa_fiqh_viewer/
├── index.html
├── styles.css
├── app.js
├── build_viewer_data.py
└── data/
    ├── index.js              # metadata index for all 813 books (~623 KB)
    └── books/
        ├── 4780.js           # full book record: metadata + TOC + pages
        └── ... (813 files)
```

- `data/index.js` sets `window.FATAWA_INDEX`.
- Each `data/books/<id>.js` sets `window.__MJB_BOOK_CACHE__[id]`. The app loads books on demand and also works from `file://` because scripts are used instead of `fetch()`.
- Data files are generated from `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl`. The original dataset is not modified.

## Rebuild Viewer Data

If you rebuild the dataset, regenerate the viewer data:

```bash
python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py
python fatawa_fiqh_viewer/build_viewer_data.py
```

Then reload `index.html`.

## Q&A Note

The book dataset JSON stores **books** with metadata, `toc` and `pages` text. It does **not** contain separate parsed `question` / `answer` fields. Many Fatawa books contain embedded `سوال` / `جواب` passages; the reader's Q&A tab is a best-effort preview.

A separate extracted Q&A dataset is available in [`../fatawa_qa_dataset/`](../fatawa_qa_dataset/):
`fatawa_qa.json` and `fatawa_qa.jsonl` with **71,673** question/answer records and book/page source fields. This viewer currently renders the book dataset only.

## Browser Support

Modern Chrome, Edge, Firefox and Safari. No external libraries, fonts, CDNs or tracking. All settings, favorites and bookmarks stay in the local browser profile.
