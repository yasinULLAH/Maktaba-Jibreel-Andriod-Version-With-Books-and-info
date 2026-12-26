import os
import time

from extract_mjbz_json import DEFAULT_MJBZ_DIR, SCRIPT_DIR, export_html_folders, load_library


def main():
    start_time = time.perf_counter()
    books = load_library(DEFAULT_MJBZ_DIR)
    stats = export_html_folders(
        books,
        output_dir=os.path.join(SCRIPT_DIR, 'html_output'),
        nested_folders=True,
        link_style='styled',
        include_no_pdf=False,
        pdf_base='../PDF/',
    )
    elapsed = time.perf_counter() - start_time
    print(
        f"HTML extraction complete in {elapsed:.2f}s: "
        f"{stats['written']} written, {stats['skipped']} skipped, {len(stats['errors'])} errors."
    )
    if stats['errors']:
        err_path = os.path.join(SCRIPT_DIR, 'error.txt')
        with open(err_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(stats['errors']))
        print(f'Errors written to {err_path}')


if __name__ == '__main__':
    main()
