import os
import shutil
import sqlite3

# Print current working directory for debugging
print("Current working directory:", os.getcwd())

# Set up source PDF directory (four levels up)
pdf_source_dir = os.path.abspath(os.path.join(os.getcwd(), "../../../PDF"))
print("PDF source directory:", pdf_source_dir)

# Check if PDF source directory exists and list files
if os.path.exists(pdf_source_dir):
    pdf_files = os.listdir(pdf_source_dir)
    print("PDF files found:", pdf_files)
else:
    print("PDF source directory does not exist! Please check the path.")
    exit(1)

# Destination directory
dest_dir = os.path.join(os.getcwd(), "fatawa and fiqh books only")
os.makedirs(dest_dir, exist_ok=True)
print("Destination directory:", dest_dir)

# List .mjbz files in current directory
mjbz_files = [f for f in os.listdir(os.getcwd()) if f.endswith('.mjbz')]
print("mjbz files in current directory:", mjbz_files)

if not mjbz_files:
    print("No .mjbz files found in current directory! Please check your files.")
    exit(1)

# Keywords for matching categories
keywords = ["فتاوی", "فتوی", "فقہ"]

# Main loop for processing .mjbz files
for db_path in mjbz_files:
    print(f"\nProcessing database file: {db_path}")
    try:
        con = sqlite3.connect(db_path)
        cur = con.cursor()
        # Get the PDF file name from key-value table
        cur.execute("SELECT value FROM Information WHERE key='PDF'")
        pdf_row = cur.fetchone()
        if not pdf_row or not pdf_row[0]:
            print(f"  No PDF file name in {db_path}")
            con.close()
            continue
        pdf_file = pdf_row[0]

        # Get all category names for this book
        cur.execute("SELECT Name FROM Category")
        categories = [row[0] for row in cur.fetchall()]
        category_string = " ".join(categories)
        print(f"  Categories: {category_string}")
        print(f"  PDF file name: {pdf_file}")

        # Check for Fiqh/Fatawa keywords
        if any(kw in category_string for kw in keywords):
            src_pdf = os.path.join(pdf_source_dir, pdf_file)
            dst_pdf = os.path.join(dest_dir, pdf_file)
            print(f"  Looking for PDF: {src_pdf}")
            if os.path.exists(src_pdf):
                shutil.copy(src_pdf, dst_pdf)
                print(f"  Copied: {pdf_file}")
            else:
                print(f"  PDF not found: {src_pdf}")
        else:
            print(f"  Skipped: Category does not match keywords.")
        con.close()
    except Exception as e:
        print(f"  Error processing {db_path}: {e}")

print("\nScript finished.")
