from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sqlite3
import time


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MJBZ_DIR = os.path.dirname(SCRIPT_DIR)
OUTPUT_DIR = SCRIPT_DIR


def extract_mjbz_data(db_path):
    filename = os.path.basename(db_path)
    book_id = filename[:-5] if filename.endswith('.mjbz') else filename
    book_data = {'book_id': book_id, 'file_name': filename}

    try:
        try:
            con = sqlite3.connect(f'{Path(db_path).as_uri()}?mode=ro&immutable=1', uri=True)
        except Exception:
            con = sqlite3.connect(db_path)

        cur = con.cursor()

        info_dict = {}
        try:
            for row in cur.execute('SELECT * FROM Information'):
                if len(row) >= 2:
                    key = str(row[0]).strip() if row[0] is not None else ''
                    val = str(row[1]).strip() if row[1] is not None else ''
                    info_dict[key] = val
        except Exception as e:
            print(f'Warning extracting Information table from {db_path}: {e}')

        book_title = info_dict.get('Name', '')
        pdf_filename = info_dict.get('PDF', '')

        if not book_title and len(info_dict) > 7:
            book_title = list(info_dict.values())[7]
        if not pdf_filename and len(info_dict) > 11:
            pdf_filename = list(info_dict.values())[11]

        categories = []
        try:
            categories = [
                str(row[0]).strip()
                for row in cur.execute('SELECT Name FROM Category ORDER BY P_MJCN')
                if row[0] is not None and str(row[0]).strip()
            ]
        except Exception:
            try:
                categories = [
                    str(row[0]).strip()
                    for row in cur.execute('SELECT Name FROM Category')
                    if row[0] is not None and str(row[0]).strip()
                ]
            except Exception as e:
                print(f'Warning extracting Category table from {db_path}: {e}')

        category_path = '/'.join(categories)

        toc_entries = []
        anchor_prefix = f'../PDF/{pdf_filename}#page=' if pdf_filename else '#page='
        try:
            for line in cur.execute('SELECT * FROM Title'):
                if len(line) >= 3:
                    heading_text = str(line[1]).strip() if line[1] is not None else ''
                    page_num = str(line[2]).strip() if line[2] is not None else '1'
                elif len(line) == 2:
                    heading_text = str(line[0]).strip() if line[0] is not None else ''
                    page_num = str(line[1]).strip() if line[1] is not None else '1'
                else:
                    continue

                if heading_text:
                    toc_entries.append({
                        'heading': heading_text,
                        'page': page_num,
                        'pdf_anchor': f'{anchor_prefix}{page_num}',
                    })
        except Exception as e:
            print(f'Warning extracting Title table from {db_path}: {e}')

        con.close()

        book_data.update({
            'book_title': book_title,
            'pdf_filename': pdf_filename,
            'categories': categories,
            'category_path': category_path,
            'table_of_contents': toc_entries,
            'total_headings': len(toc_entries),
            'raw_information': info_dict,
        })
        return book_data
    except Exception as e:
        print(f'Error processing database {db_path}: {e}')
        return None


def generate_metadata_and_manifest():
    start_time = time.perf_counter()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    mjbz_files = sorted(
        os.path.join(MJBZ_DIR, f)
        for f in os.listdir(MJBZ_DIR)
        if os.path.isfile(os.path.join(MJBZ_DIR, f))
        and (f.endswith('.mjbz') or f.replace('.mjbz', '').isdigit())
    )
    print(f'Found {len(mjbz_files)} .mjbz files to process.')

    workers = min(32, (os.cpu_count() or 4) * 2)
    with ThreadPoolExecutor(max_workers=workers) as executor:
        all_metadata = [item for item in executor.map(extract_mjbz_data, mjbz_files) if item]

    metadata_path = os.path.join(OUTPUT_DIR, 'metadata.json')
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(all_metadata, f, ensure_ascii=False, indent=2)

    unique_categories = sorted(
        {cat for book in all_metadata for cat in book.get('categories', [])}
    )
    manifest_data = {
        'dataset_name': 'Maktaba Jibreel Library',
        'total_books': len(all_metadata),
        'total_indexed_headings': sum(
            b.get('total_headings', 0) for b in all_metadata
        ),
        'categories': unique_categories,
        'books_manifest': [
            {
                'book_id': b['book_id'],
                'file_name': b['file_name'],
                'book_title': b['book_title'],
                'pdf_filename': b['pdf_filename'],
                'category_path': b['category_path'],
                'headings_count': b['total_headings'],
            }
            for b in all_metadata
        ],
    }

    manifest_path = os.path.join(OUTPUT_DIR, 'manifest.json')
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, ensure_ascii=False, indent=2)

    elapsed = time.perf_counter() - start_time
    print(f'Processed {len(all_metadata)}/{len(mjbz_files)} files in {elapsed:.2f}s.')
    print(f'Metadata output saved to: {metadata_path}')
    print(f'Manifest output saved to: {manifest_path}')


if __name__ == '__main__':
    generate_metadata_and_manifest()
