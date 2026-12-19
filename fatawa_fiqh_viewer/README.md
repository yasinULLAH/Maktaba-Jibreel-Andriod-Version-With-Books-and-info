# Fatawa & Fiqh Library — HTML Viewer

Offline HTML app for the `fatawa_fiqh_dataset` (813 Urdu Fatawa and Fiqh books from Maktaba Jibreel) and the extracted `fatawa_qa_dataset` (81,181 question and answer pairs from 307 books).

## Open the App

Double-click [`index.html`](./index.html). It works directly from disk (`file://`) — no server, no internet, no install.

A copy of the entry page lives at the repository root ([`../index.html`](../index.html)) for GitHub Pages. Both pages run the same `app.js`, `styles.css` and `fatawa_fiqh_viewer/data/` files. The root page loads the folder assets with prefixed paths; if you change the HTML, update both files.

GitHub Pages does not serve Git LFS files, so the repository workflow [`.github/workflows/deploy-pages.yml`](../.github/workflows/deploy-pages.yml) pulls the LFS viewer data and deploys the site to Pages. See [`../thisProjectContext.md`](../thisProjectContext.md) for full project context.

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
| **Q&A** | Browse all 81,181 extracted question and answer pairs from 307 books. Filter by keyword, category or book; sort; paginate; search inside all Q&A answers (progress bar + cancel, up to 300 matches). Open any pair to read the full question and answer, copy, export TXT/JSON, and jump to the source book page. |
| **Q&A tab (in reader)** | Detects passages marked `سوال` / `جواب` inside the book page text and shows them as a preview list with page links. |
| **In-book search** | Searches the current book's pages, shows match counts and clickable results, and highlights matches in the page text. |
| **Categories** | Browse `فتاوی` (409) and `فقہ اور اصول فقہ` (404), sub-categories and book series. Click to filter the library. |
| **Search** | Instant metadata search over titles, authors, publishers, categories and book IDs. Also has **full text search** that scans every page of all 813 books (progress bar + cancel, up to 300 matches). |
| **Saved** | Favorite books and page bookmarks stored in `localStorage`. Open, remove, clear all, export backup. |
| **Stats** | Category, sub-category, series, author, publisher and text/PDF coverage charts; longest books and books with most headings. |
| **Tools** | Export library metadata as JSON or CSV, export saved items backup, copy a text summary, show rebuild commands. |
| **Settings** | Light (default) or dark theme, app-wide font (default: Calibri; also Segoe UI, Arial, Tahoma, Verdana, Times New Roman, Georgia, Cambria, Consolas, Nastaliq, Naskh) that changes the whole app and reader, text size, line height, reading layout, books per page, keyboard shortcuts and dataset notes. |
| **Keyboard** | `←` next page, `→` previous page in the reader (RTL order), `Esc` clear in-book search, `/` open search page. |

## Data Files

```text
fatawa_fiqh_viewer/
├── index.html
├── styles.css
├── app.js
├── build_viewer_data.py
├── build_qa_viewer_data.py
└── data/
    ├── index.js              # metadata index for all 813 books (~623 KB)
    ├── qa_index.js           # compact Q&A index for all 81,181 pairs (~25.3 MB, lazy-loaded)
    ├── books/
    │   ├── 4780.js           # full book record: metadata + TOC + pages
    │   └── ... (813 files)
    └── qa/
        ├── 4211.js           # full Q&A records for one book
        └── ... (307 files)
```

- `data/index.js` sets `window.FATAWA_INDEX`.
- Each `data/books/<id>.js` sets `window.__MJB_BOOK_CACHE__[id]`. The app loads books on demand and also works from `file://` because scripts are used instead of `fetch()`.
- Each `data/qa/<id>.js` sets `window.__MJB_QA_CACHE__[id]`. Q&A book files are loaded on demand and deleted from memory after use.
- Data files are generated from `../fatawa_fiqh_dataset/fatawa_fiqh_books.jsonl` and `../fatawa_qa_dataset/fatawa_qa.jsonl`. The original datasets are not modified.

## Rebuild Viewer Data

If you rebuild the dataset, regenerate the viewer data:

```bash
python fatawa_fiqh_dataset/build_fatawa_fiqh_dataset.py
python fatawa_fiqh_viewer/build_viewer_data.py
python fatawa_fiqh_viewer/build_qa_viewer_data.py
```

Then reload `index.html`.

## Q&A Note

The book dataset JSON stores **books** with metadata, `toc` and `pages` text. It does **not** contain separate parsed `question` / `answer` fields. Many Fatawa books contain embedded `سوال` / `جواب` passages; the reader's Q&A tab is a best-effort preview.

A separate extracted Q&A dataset is available in [`../fatawa_qa_dataset/`](../fatawa_qa_dataset/):
`fatawa_qa.json` and `fatawa_qa.jsonl` with **81,181** question/answer records and book/page source fields. The viewer's **Q&A** module renders this dataset alongside the 813-book library in the same app.

## Browser Support

Modern Chrome, Edge, Firefox and Safari. No external libraries, fonts, CDNs or tracking. All settings, favorites and bookmarks stay in the local browser profile.
