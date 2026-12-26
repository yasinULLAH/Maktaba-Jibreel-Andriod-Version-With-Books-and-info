import os
import time

from extract_mjbz_json import DEFAULT_MJBZ_DIR, SCRIPT_DIR, copy_matching_pdfs, load_library


def main():
    start_time = time.perf_counter()
    pdf_candidates = [
        os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', '..', 'PDF')),
        os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', 'PDF')),
        os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'PDF')),
    ]
    pdf_source_dir = next((p for p in pdf_candidates if os.path.isdir(p)), pdf_candidates[0])
    dest_dir = os.path.join(SCRIPT_DIR, 'fatawa and fiqh books only')
    keywords = ['فتاوی', 'فتوی', 'فقہ']

    print('MJBZ source directory:', DEFAULT_MJBZ_DIR)
    print('PDF source directory:', pdf_source_dir)
    print('Destination directory:', dest_dir)

    if not os.path.isdir(pdf_source_dir):
        print('PDF source directory does not exist. Please check the path.')
        return

    books = load_library(DEFAULT_MJBZ_DIR)
    stats = copy_matching_pdfs(
        books,
        pdf_source_dir=pdf_source_dir,
        dest_dir=dest_dir,
        keywords=keywords,
        scope='categories',
        match_all=False,
        organize_by_category=False,
    )
    elapsed = time.perf_counter() - start_time
    print(
        f"Finished in {elapsed:.2f}s: {stats['total_matched']} matched, "
        f"{stats['copied']} copied, {stats['missing']} missing PDFs, {stats['no_pdf']} without PDF field."
    )


if __name__ == '__main__':
    main()
