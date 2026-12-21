# Extracted Datasets — Maktaba Jibreel

Every book in the Maktaba Jibreel library (`books/*.mjbz`, 5,181 files) was scanned and
the categories that contain extractable Unicode text were exported into standalone
datasets. **All 3,341 text-bearing books are covered — 0 missing.**
The remaining 1,840 books are image-only (عکسی) scans with only page-number
placeholders in the `Content` table; they need OCR and are listed in each dataset's
`progress.json`.

| Metric | Value |
| --- | --- |
| Datasets | **16** folders |
| Books extracted (unique) | **3,341 / 3,341** text books |
| Records (incl. Q&A pairs) | 3,506 book records + 81,181 Q&A + 253,917 ayahs |
| Committed size (`.jsonl.gz`) | **≈ 0.93 GB** (uncompressed ≈ 7.0 GB) |
| Library text | 1,359.7 M characters (~226 M words) |
| Languages | Urdu (`ur`), Arabic (`ar`), English (`en`), Sindhi |
| Generated | 2026-12-21 |

Machine-readable index: [`datasets_manifest.json`](datasets_manifest.json).

### Storage format

Each dataset ships **one** file: `<dataset>_books.jsonl.gz` (Qur'an also ships
`quran_ayahs.jsonl.gz` and `quran_parallel.jsonl.gz`). The uncompressed `.jsonl` stays
on the build machine for resumable runs and the derived `.json` arrays were removed —
no duplicated payloads. Decompress with:

```bash
gunzip -k quran_dataset/quran_books.jsonl.gz      # or: python -m gzip -d <file>
```

---

## 1. Dataset catalogue

| # | Dataset | Books | Skipped scans | Size (`.gz`) | Contents |
|---|---|---|---|---|---|
| 1 | [`quran_dataset/`](quran_dataset/) | 175 | 33 | 365 MB | **Ayah-aligned Qur'an corpus** — 253,917 per-book ayah records + 6,348 merged parallel ayahs with 25 translations and 30 tafsirs |
| 2 | [`fatawa_fiqh_dataset/`](fatawa_fiqh_dataset/) | 813 | 0 | 108 MB | Fatawa & fiqh (pre-existing) |
| 3 | [`fatawa_qa_dataset/`](fatawa_qa_dataset/) | 81,181 Q&A | 0 | 58 MB | Question/answer pairs (pre-existing) |
| 4 | [`arabic_books_dataset/`](arabic_books_dataset/) | 315 | 3 | 90 MB | Arabic originals: al-Mabsut, Bada'i as-Sana'i, Radd al-Muhtar, al-Hidaya commentaries, Kuwaiti Fiqh Encyclopedia, Fatawa Hindiyya, Lisan al-Arab, I'rab al-Qur'an |
| 5 | [`periodicals_dataset/`](periodicals_dataset/) | 757 | 477 | 56 MB | 29 journals (1971–2019): al-Haq, Anwar-e-Madina, al-Bayyinat, al-Faruq, Darul Uloom, Nida-e-Darul Uloom, Zabt-e-Momin, … |
| 6 | [`islahi_dataset/`](islahi_dataset/) | 623 | 254 | 53 MB | Sermons/lectures (خطبات، مواعظ، ملفوظات), ethics, virtues, Sufism, poetry |
| 7 | [`hadith_dataset/`](hadith_dataset/) | 285 | 210 | 57 MB | Hadith texts, translations and commentaries (pre-existing) |
| 8 | [`khatm_nubuwwat_dataset/`](khatm_nubuwwat_dataset/) | 116 | 18 | 36 MB | Finality of prophethood / Qadianism refutations + 1974 National Assembly report |
| 9 | [`seerah_dataset/`](seerah_dataset/) | 185 | 47 | 22 MB | Seerah, Companions, elders, prophets, shamail, dalail an-nubuwwah |
| 10 | [`dars_nizami_dataset/`](dars_nizami_dataset/) | 90 | 651 | 14 MB | Madrasa curriculum: fiqh, usul, nahw, sarf, balagha, mantiq, falsafa texts and commentaries (درجہ in path) |
| 11 | [`history_dataset/`](history_dataset/) | 63 | 5 | 11 MB | Tabari, Ibn Kathir, Ibn Khaldun, Ibn Sa'd (Urdu), Tarikh Da'wat-o-Azimat, travelogues, Arabic Tarikh at-Tabari |
| 12 | [`lughat_dataset/`](lughat_dataset/) | 10 | 10 | 9.5 MB | Dictionaries & Qur'anic glossaries (al-Qamoos al-Wahid, Feroz ul-Lughat, al-Munjid, Mufradat) |
| 13 | [`adab_dataset/`](adab_dataset/) | 23 | 30 | 5.7 MB | Letters of scholars, encyclopedias, Arabic grammar, poetry |
| 14 | [`aqeedah_dataset/`](aqeedah_dataset/) | 30 | 4 | 2.5 MB | Creed, kalam, death & hereafter, Dajjal |
| 15 | [`duas_dataset/`](duas_dataset/) | 15 | 6 | 0.9 MB | Hisn al-Hasin (Urdu/English), adhkar, wazaif, dream-interpretation dictionaries |
| 16 | [`contemporary_dataset/`](contemporary_dataset/) | 6 | 5 | 0.7 MB | Astronomy, medicine, computing (small, dated) |

> `hadith_sharh` (extra hadith commentaries) resolves to **0 books**: every
> text-bearing commentary in that series is already inside `hadith_dataset`
> (285 books). The pack is kept in `scripts/build_library_datasets.py` for future runs.

---

## 2. Coverage by top-level category

| Category | Books | Text books | Dataset |
|---|---|---|---|
| قرآن کریم | 208 | 175 | `quran_dataset` |
| الكتب العربية | 329 | 326 | `arabic_books_dataset` + `history_dataset` (التاريخ) |
| فتاوی | 409 | 404 | `fatawa_fiqh_dataset` |
| درس نظامی | 1,075 | 222 | `dars_nizami_dataset` + `hadith_dataset` |
| رسائل جرائد مجلات اخبارات | 1,234 | 757 | `periodicals_dataset` |
| اصلاحی کتب | 877 | 623 | `islahi_dataset` |
| ختم نبوت | 134 | 116 | `khatm_nubuwwat_dataset` |
| سیرت | 232 | 185 | `seerah_dataset` |
| فقہ اور اصول فقہ | 404 | 327 | `fatawa_fiqh_dataset` |
| لغات | 7 | 6 | `lughat_dataset` |
| تاریخ جغرافیہ و ممالک | 57 | 52 | `history_dataset` |
| زبان و ادب | 53 | 23 | `adab_dataset` |
| حدیث شریف | 96 | 74 | `hadith_dataset` |
| عقائد و علم الکلام | 34 | 30 | `aqeedah_dataset` |
| دعائیں وظائف و عملیات | 21 | 15 | `duas_dataset` |
| فنون عصریہ | 11 | 6 | `contemporary_dataset` |

Overlaps are intentional: the 4 Qur'anic glossary books appear both page-by-page in
`quran_dataset` and as dictionary volumes in `lughat_dataset`.

---

## 3. Record schema

All book-level datasets (`*_books.jsonl`) use the same schema:

```json
{
  "id": "1234",
  "key": "1234",
  "source": "maktaba_jibreel",
  "book_id": "1234",
  "file_name": "1234.mjbz",
  "title": "...",
  "author": "...",
  "publisher": "...",
  "language": "ur",
  "category": "سیرت/سیرت النبی .../...",
  "category_path": ["سیرت", "سیرت النبی ...", "..."],
  "top_category": "سیرت",
  "page_count": 400,
  "total_headings": 250,
  "pdf_filename": "....pdf",
  "has_text": true,
  "text_length": 850000,
  "total_pages_with_text": 398,
  "toc": [{"heading": "...", "page": "3", "pdf_anchor": "../PDF/x.pdf#page=3"}],
  "pages": [{"page": 1, "text": "..."}],
  "extracted_at": "2026-12-21T..."
}
```

The Qur'an dataset adds `quran_alignment` (`ref` / `match` / `page`), `text_role`
(`tafsir` / `translation` / `page`), `ayah_count`, `ayah_records` and `missing_ayahs`,
plus the `quran_ayahs.jsonl` and `quran_parallel.jsonl` files.

Pages keep the original inline markup (`<urh1>`, `<ur>`, `<ar>`, `<qr>`, `<hd>`,
`<urverse>`, `<urref>`), which makes structured post-processing possible:
269,790 ayah blocks, 169,823 hadith blocks, 4,638 poetry verses.

**Low-text caveat:** books are kept from 5,000 extractable characters upward. Some scans
carry a tiny OCR/footer text layer, so check `text_length / total_pages_with_text`
(≈ 300+ chars per page indicates real text) before training or publishing.

---

## 4. Build commands

```bash
# Qur'an (ayah alignment, parallel corpus) — about 4 minutes
python scripts/build_quran_dataset.py
python scripts/build_quran_dataset.py --rebuild

# One category pack
python scripts/build_library_datasets.py --pack seerah
python scripts/build_library_datasets.py --pack islahi --rebuild

# Every pack + refresh datasets_manifest.json
python scripts/build_library_datasets.py --all
python scripts/build_library_datasets.py --list
```

Both builders are standard-library only, resume from `progress.json`, and skip
image-only scans. Shared extraction logic lives in
[`scripts/mj_dataset_lib.py`](scripts/mj_dataset_lib.py).

---

## 5. Storage notes

- One payload per dataset: `<dataset>_books.jsonl.gz` (Qur'an adds
  `quran_ayahs.jsonl.gz` and `quran_parallel.jsonl.gz`). Total **≈ 0.93 GB**
  (uncompressed ≈ 7.0 GB, gzip ratio ≈ 23 %).
- `.gitattributes` routes `*_dataset/*.jsonl.gz` to Git LFS.
- Raw `.jsonl` files stay on the build machine for incremental runs and are
  git-ignored, as are the removed `.json` duplicates.
- `progress.json`, `status.json`, `quran_index.json`, `datasets_manifest.json` and the
  READMEs are plain text and safe to commit normally.
- Recompressing after a rebuild: `python scripts/compress_datasets.py`.
- Reproducing everything from scratch needs ~8 GB free disk and about 10 minutes.
