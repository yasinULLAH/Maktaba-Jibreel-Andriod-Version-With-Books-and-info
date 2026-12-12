import csv
import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from extract_mjbz_json import (
    DEFAULT_MJBZ_DIR,
    DEFAULT_OUTPUT_DIR,
    SCRIPT_DIR,
    copy_matching_pdfs,
    export_csv,
    export_html_folders,
    export_json_bundle,
    export_jsonl,
    extract_book_pages,
    filter_books,
    load_library,
    preview_matching_pdfs,
    sanitize_filename,
    search_content_across_books,
)


class MaktabaJibreelExtractorApp:
    def __init__(self, root):
        self.root = root
        self.root.title('Maktaba Jibreel Data Extract Software')
        self.root.geometry('1340x860')
        self.root.minsize(1100, 720)

        self.books = []
        self.filtered_books = []
        self.book_by_id = {}
        self.selected_book = None
        self.selected_book_pages = []
        self.selected_book_page_map = {}
        self.search_results = []
        self.pdf_preview_rows = []
        self.sort_reverse = {}

        self.ui_queue = queue.Queue()
        self.cancel_event = threading.Event()
        self.is_busy = False

        self._init_variables()
        self._configure_styles()
        self._build_layout()
        self.root.after(80, self._poll_queue)
        self.root.after(200, self.start_scan_library)

    def _init_variables(self):
        pdf_candidates = [
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', '..', 'PDF')),
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', 'PDF')),
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'PDF')),
        ]
        default_pdf_dir = next((p for p in pdf_candidates if os.path.isdir(p)), pdf_candidates[0])

        self.var_input_dir = tk.StringVar(value=DEFAULT_MJBZ_DIR)
        self.var_output_dir = tk.StringVar(value=DEFAULT_OUTPUT_DIR)
        self.var_pdf_dir = tk.StringVar(value=default_pdf_dir)
        self.var_workers = tk.IntVar(value=min(32, (os.cpu_count() or 4) * 2))
        self.var_status = tk.StringVar(value='Ready')
        self.var_stats = tk.StringVar(value='Books: 0 | Headings: 0 | Categories: 0 | With PDF: 0')

        self.var_filter_text = tk.StringVar()
        self.var_filter_category = tk.StringVar(value='All Categories')
        self.var_filter_lang = tk.StringVar(value='All Languages')
        self.var_filter_has_pdf = tk.BooleanVar(value=False)
        self.var_toc_filter = tk.StringVar()
        self.var_page_num = tk.IntVar(value=1)

        self.var_exp_metadata = tk.BooleanVar(value=True)
        self.var_exp_manifest = tk.BooleanVar(value=True)
        self.var_exp_jsonl = tk.BooleanVar(value=False)
        self.var_exp_csv = tk.BooleanVar(value=True)
        self.var_exp_content = tk.BooleanVar(value=False)
        self.var_exp_toc_ids = tk.BooleanVar(value=False)
        self.var_exp_compact = tk.BooleanVar(value=False)
        self.var_exp_use_filtered = tk.BooleanVar(value=False)
        self.var_exp_keywords = tk.StringVar()

        self.var_html_subdir = tk.StringVar(value='html_output')
        self.var_html_nested = tk.BooleanVar(value=True)
        self.var_html_style = tk.StringVar(value='styled')
        self.var_html_include_no_pdf = tk.BooleanVar(value=False)
        self.var_html_pdf_base = tk.StringVar(value='../PDF/')
        self.var_html_keywords = tk.StringVar()

        self.var_pdf_keywords = tk.StringVar(value='فتاوی, فتوی, فقہ')
        self.var_pdf_scope = tk.StringVar(value='categories')
        self.var_pdf_match_all = tk.BooleanVar(value=False)
        self.var_pdf_org_cat = tk.BooleanVar(value=False)
        self.var_pdf_dest_sub = tk.StringVar(value='fatawa and fiqh books only')

        self.var_search_query = tk.StringVar()
        self.var_search_mode = tk.StringVar(value='toc')
        self.var_search_category = tk.StringVar(value='All Categories')
        self.var_search_case = tk.BooleanVar(value=False)
        self.var_search_limit = tk.IntVar(value=500)

    def _configure_styles(self):
        style = ttk.Style(self.root)
        if 'clam' in style.theme_names():
            style.theme_use('clam')

        bg = '#f1f5f9'
        card_bg = '#ffffff'
        accent = '#0f766e'
        accent_active = '#115e59'
        text_fg = '#0f172a'

        self.root.configure(bg=bg)
        style.configure('.', background=bg, foreground=text_fg, font=('Segoe UI', 9))
        style.configure('Card.TFrame', background=card_bg, relief='flat')
        style.configure('Header.TLabel', font=('Segoe UI', 13, 'bold'), foreground='#0f172a', background=bg)
        style.configure('Stats.TLabel', font=('Segoe UI', 9, 'bold'), foreground='#0f766e', background=bg)
        style.configure('Section.TLabelframe', background=bg)
        style.configure('Section.TLabelframe.Label', font=('Segoe UI', 9, 'bold'), foreground='#1e293b', background=bg)
        style.configure('Accent.TButton', background=accent, foreground='#ffffff', font=('Segoe UI', 9, 'bold'), padding=(10, 5))
        style.map('Accent.TButton', background=[('active', accent_active), ('disabled', '#94a3b8')])
        style.configure('Treeview', rowheight=24, font=('Segoe UI', 9))
        style.configure('Treeview.Heading', font=('Segoe UI', 9, 'bold'), background='#e2e8f0', foreground='#0f172a')

    def _build_layout(self):
        top_frame = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        top_frame.pack(fill='x')

        title_row = ttk.Frame(top_frame)
        title_row.pack(fill='x', pady=(0, 6))
        ttk.Label(title_row, text='Maktaba Jibreel Data Extract Software', style='Header.TLabel').pack(side='left')
        ttk.Label(title_row, textvariable=self.var_stats, style='Stats.TLabel').pack(side='right')

        paths_box = ttk.LabelFrame(top_frame, text='Library & Output Paths', style='Section.TLabelframe', padding=8)
        paths_box.pack(fill='x')
        paths_box.columnconfigure(1, weight=1)
        paths_box.columnconfigure(4, weight=1)

        ttk.Label(paths_box, text='.mjbz Folder:').grid(row=0, column=0, sticky='w', padx=(0, 6), pady=3)
        ttk.Entry(paths_box, textvariable=self.var_input_dir).grid(row=0, column=1, sticky='ew', pady=3)
        ttk.Button(paths_box, text='Browse', command=lambda: self._browse_dir(self.var_input_dir)).grid(row=0, column=2, padx=(4, 12), pady=3)

        ttk.Label(paths_box, text='Output Folder:').grid(row=0, column=3, sticky='w', padx=(0, 6), pady=3)
        ttk.Entry(paths_box, textvariable=self.var_output_dir).grid(row=0, column=4, sticky='ew', pady=3)
        ttk.Button(paths_box, text='Browse', command=lambda: self._browse_dir(self.var_output_dir)).grid(row=0, column=5, padx=(4, 4), pady=3)
        ttk.Button(paths_box, text='Open', command=self._open_output_folder).grid(row=0, column=6, pady=3)

        ttk.Label(paths_box, text='PDF Folder:').grid(row=1, column=0, sticky='w', padx=(0, 6), pady=3)
        ttk.Entry(paths_box, textvariable=self.var_pdf_dir).grid(row=1, column=1, sticky='ew', pady=3)
        ttk.Button(paths_box, text='Browse', command=lambda: self._browse_dir(self.var_pdf_dir)).grid(row=1, column=2, padx=(4, 12), pady=3)

        ctrl_frame = ttk.Frame(paths_box)
        ctrl_frame.grid(row=1, column=3, columnspan=4, sticky='e', pady=3)
        ttk.Label(ctrl_frame, text='Threads:').pack(side='left', padx=(0, 4))
        ttk.Spinbox(ctrl_frame, from_=1, to=64, textvariable=self.var_workers, width=5).pack(side='left', padx=(0, 10))
        self.btn_scan = ttk.Button(ctrl_frame, text='Scan / Reload Library', style='Accent.TButton', command=self.start_scan_library)
        self.btn_scan.pack(side='left', padx=(0, 6))
        self.btn_cancel = ttk.Button(ctrl_frame, text='Cancel Task', command=self._cancel_task, state='disabled')
        self.btn_cancel.pack(side='left')

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill='both', expand=True, padx=12, pady=(4, 6))

        self.tab_explorer = ttk.Frame(self.notebook, padding=8)
        self.tab_batch = ttk.Frame(self.notebook, padding=10)
        self.tab_html = ttk.Frame(self.notebook, padding=10)
        self.tab_pdf = ttk.Frame(self.notebook, padding=10)
        self.tab_search = ttk.Frame(self.notebook, padding=10)
        self.tab_logs = ttk.Frame(self.notebook, padding=10)

        self.notebook.add(self.tab_explorer, text='1. Library Explorer & Inspector')
        self.notebook.add(self.tab_batch, text='2. JSON / JSONL / CSV Extractor')
        self.notebook.add(self.tab_html, text='3. HTML Folder Extractor')
        self.notebook.add(self.tab_pdf, text='4. PDF Filter & Copier')
        self.notebook.add(self.tab_search, text='5. Full-Text & Heading Search')
        self.notebook.add(self.tab_logs, text='6. Logs & Reference')

        self._build_tab_explorer()
        self._build_tab_batch()
        self._build_tab_html()
        self._build_tab_pdf()
        self._build_tab_search()
        self._build_tab_logs()

        status_bar = ttk.Frame(self.root, padding=(12, 2, 12, 8))
        status_bar.pack(fill='x')
        self.progress = ttk.Progressbar(status_bar, mode='determinate', maximum=100)
        self.progress.pack(side='right', fill='x', expand=False, ipadx=120, padx=(10, 0))
        ttk.Label(status_bar, textvariable=self.var_status).pack(side='left', fill='x', expand=True)

    def _build_tab_explorer(self):
        filter_bar = ttk.Frame(self.tab_explorer)
        filter_bar.pack(fill='x', pady=(0, 6))

        ttk.Label(filter_bar, text='Filter:').pack(side='left', padx=(0, 4))
        ent_filter = ttk.Entry(filter_bar, textvariable=self.var_filter_text, width=32)
        ent_filter.pack(side='left', padx=(0, 8))
        ent_filter.bind('<KeyRelease>', lambda e: self.apply_book_filters())

        ttk.Label(filter_bar, text='Category:').pack(side='left', padx=(0, 4))
        self.cmb_filter_category = ttk.Combobox(filter_bar, textvariable=self.var_filter_category, state='readonly', width=28)
        self.cmb_filter_category.pack(side='left', padx=(0, 8))
        self.cmb_filter_category.bind('<<ComboboxSelected>>', lambda e: self.apply_book_filters())

        ttk.Label(filter_bar, text='Lang:').pack(side='left', padx=(0, 4))
        self.cmb_filter_lang = ttk.Combobox(filter_bar, textvariable=self.var_filter_lang, state='readonly', width=12)
        self.cmb_filter_lang.pack(side='left', padx=(0, 8))
        self.cmb_filter_lang.bind('<<ComboboxSelected>>', lambda e: self.apply_book_filters())

        ttk.Checkbutton(filter_bar, text='Has PDF only', variable=self.var_filter_has_pdf, command=self.apply_book_filters).pack(side='left', padx=(0, 8))
        ttk.Button(filter_bar, text='Reset', command=self._reset_book_filters).pack(side='left')

        self.lbl_filtered_count = ttk.Label(filter_bar, text='Showing 0 books')
        self.lbl_filtered_count.pack(side='right')

        paned = ttk.PanedWindow(self.tab_explorer, orient='horizontal')
        paned.pack(fill='both', expand=True)

        left_frame = ttk.Frame(paned)
        right_frame = ttk.Frame(paned)
        paned.add(left_frame, weight=3)
        paned.add(right_frame, weight=2)

        cols = ('book_id', 'book_title', 'author', 'category_path', 'page_count', 'total_headings', 'pdf_filename', 'language')
        self.tree_books = ttk.Treeview(left_frame, columns=cols, show='headings', selectmode='browse')
        headers = {
            'book_id': ('ID', 65),
            'book_title': ('Book Title', 240),
            'author': ('Author', 160),
            'category_path': ('Category Path', 200),
            'page_count': ('Pages', 60),
            'total_headings': ('Headings', 70),
            'pdf_filename': ('PDF Filename', 180),
            'language': ('Lang', 50),
        }
        for col, (label, width) in headers.items():
            self.tree_books.heading(col, text=label, command=lambda c=col: self._sort_books_tree(c))
            self.tree_books.column(col, width=width, anchor='center' if col in ('book_id', 'page_count', 'total_headings', 'language') else 'w')

        ysb = ttk.Scrollbar(left_frame, orient='vertical', command=self.tree_books.yview)
        xsb = ttk.Scrollbar(left_frame, orient='horizontal', command=self.tree_books.xview)
        self.tree_books.configure(yscrollcommand=ysb.set, xscrollcommand=xsb.set)
        self.tree_books.grid(row=0, column=0, sticky='nsew')
        ysb.grid(row=0, column=1, sticky='ns')
        xsb.grid(row=1, column=0, sticky='ew')
        left_frame.rowconfigure(0, weight=1)
        left_frame.columnconfigure(0, weight=1)
        self.tree_books.bind('<<TreeviewSelect>>', self._on_book_selected)

        detail_tabs = ttk.Notebook(right_frame)
        detail_tabs.pack(fill='both', expand=True)
        self.detail_tabs = detail_tabs

        tab_info = ttk.Frame(detail_tabs, padding=6)
        tab_toc = ttk.Frame(detail_tabs, padding=6)
        tab_reader = ttk.Frame(detail_tabs, padding=6)
        detail_tabs.add(tab_info, text='Book Details')
        detail_tabs.add(tab_toc, text='Table of Contents')
        detail_tabs.add(tab_reader, text='Page Content Reader')

        self.tree_info = ttk.Treeview(tab_info, columns=('key', 'value'), show='headings')
        self.tree_info.heading('key', text='Field')
        self.tree_info.heading('value', text='Value')
        self.tree_info.column('key', width=130, anchor='w')
        self.tree_info.column('value', width=320, anchor='w')
        info_ysb = ttk.Scrollbar(tab_info, orient='vertical', command=self.tree_info.yview)
        self.tree_info.configure(yscrollcommand=info_ysb.set)
        self.tree_info.pack(side='top', fill='both', expand=True)
        info_ysb.place(relx=1.0, rely=0.0, relheight=0.88, anchor='ne')

        btn_single = ttk.Frame(tab_info)
        btn_single.pack(fill='x', pady=(8, 0))
        ttk.Button(btn_single, text='Export Selected -> JSON', command=lambda: self._export_selected_book('json')).pack(side='left', padx=(0, 6))
        ttk.Button(btn_single, text='Export Selected -> HTML', command=lambda: self._export_selected_book('html')).pack(side='left', padx=(0, 6))
        ttk.Button(btn_single, text='Export Selected -> TXT', command=lambda: self._export_selected_book('txt')).pack(side='left')

        toc_top = ttk.Frame(tab_toc)
        toc_top.pack(fill='x', pady=(0, 6))
        ttk.Label(toc_top, text='Filter Headings:').pack(side='left', padx=(0, 4))
        ent_toc = ttk.Entry(toc_top, textvariable=self.var_toc_filter)
        ent_toc.pack(side='left', fill='x', expand=True)
        ent_toc.bind('<KeyRelease>', lambda e: self._refresh_toc_tree())

        self.tree_toc = ttk.Treeview(tab_toc, columns=('heading', 'page', 'anchor'), show='headings')
        self.tree_toc.heading('heading', text='Heading')
        self.tree_toc.heading('page', text='Page')
        self.tree_toc.heading('anchor', text='PDF Anchor')
        self.tree_toc.column('heading', width=260, anchor='w')
        self.tree_toc.column('page', width=55, anchor='center')
        self.tree_toc.column('anchor', width=140, anchor='w')
        toc_ysb = ttk.Scrollbar(tab_toc, orient='vertical', command=self.tree_toc.yview)
        self.tree_toc.configure(yscrollcommand=toc_ysb.set)
        self.tree_toc.pack(side='left', fill='both', expand=True)
        toc_ysb.pack(side='right', fill='y')
        self.tree_toc.bind('<Double-1>', self._on_toc_double_click)

        reader_bar = ttk.Frame(tab_reader)
        reader_bar.pack(fill='x', pady=(0, 6))
        ttk.Button(reader_bar, text='< Prev', command=self._prev_page).pack(side='left', padx=(0, 4))
        ttk.Label(reader_bar, text='Page:').pack(side='left', padx=(2, 4))
        ttk.Spinbox(reader_bar, from_=1, to=99999, textvariable=self.var_page_num, width=7).pack(side='left', padx=(0, 4))
        ttk.Button(reader_bar, text='Go', command=self._show_page_number).pack(side='left', padx=(0, 4))
        ttk.Button(reader_bar, text='Next >', command=self._next_page).pack(side='left', padx=(0, 8))
        self.lbl_page_info = ttk.Label(reader_bar, text='0 pages loaded')
        self.lbl_page_info.pack(side='right')

        self.txt_reader = tk.Text(tab_reader, wrap='word', font=('Segoe UI', 11), bg='#ffffff', fg='#0f172a', padx=10, pady=10)
        reader_ysb = ttk.Scrollbar(tab_reader, orient='vertical', command=self.txt_reader.yview)
        self.txt_reader.configure(yscrollcommand=reader_ysb.set)
        self.txt_reader.pack(side='left', fill='both', expand=True)
        reader_ysb.pack(side='right', fill='y')

    def _build_tab_batch(self):
        box_fmt = ttk.LabelFrame(self.tab_batch, text='Output Formats', style='Section.TLabelframe', padding=12)
        box_fmt.pack(fill='x', pady=(0, 10))
        ttk.Checkbutton(box_fmt, text='metadata.json (Complete book details, raw_information & table of contents)', variable=self.var_exp_metadata).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_fmt, text='manifest.json (Dataset summary, category list & book index)', variable=self.var_exp_manifest).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_fmt, text='books.jsonl (Streaming JSON Lines format, one book JSON per line)', variable=self.var_exp_jsonl).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_fmt, text='books_summary.csv & toc_index.csv (UTF-8 BOM Excel-compatible CSVs)', variable=self.var_exp_csv).pack(anchor='w', pady=2)

        box_opt = ttk.LabelFrame(self.tab_batch, text='Extraction Options & Filters', style='Section.TLabelframe', padding=12)
        box_opt.pack(fill='x', pady=(0, 10))
        ttk.Checkbutton(box_opt, text='Include full page text from SQLite Content table (slower & larger JSON/JSONL)', variable=self.var_exp_content).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_opt, text='Include hierarchical TOC IDs (title_id, parent_id, sort_key)', variable=self.var_exp_toc_ids).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_opt, text='Compact JSON (minified, no indentation — smaller & faster)', variable=self.var_exp_compact).pack(anchor='w', pady=2)
        ttk.Checkbutton(box_opt, text='Export only books currently filtered in Library Explorer', variable=self.var_exp_use_filtered).pack(anchor='w', pady=2)

        kw_row = ttk.Frame(box_opt)
        kw_row.pack(fill='x', pady=(6, 0))
        ttk.Label(kw_row, text='Optional Keyword Filter (comma-separated):').pack(side='left', padx=(0, 6))
        ttk.Entry(kw_row, textvariable=self.var_exp_keywords, width=48).pack(side='left', fill='x', expand=True)

        ttk.Button(self.tab_batch, text='Run Batch Extraction', style='Accent.TButton', command=self.start_batch_export).pack(anchor='w', pady=6)

    def _build_tab_html(self):
        box = ttk.LabelFrame(self.tab_html, text='HTML Folder Tree Extraction Settings', style='Section.TLabelframe', padding=12)
        box.pack(fill='x', pady=(0, 10))
        box.columnconfigure(1, weight=1)

        ttk.Label(box, text='Output Subfolder Name:').grid(row=0, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Entry(box, textvariable=self.var_html_subdir, width=35).grid(row=0, column=1, sticky='w', pady=4)

        ttk.Label(box, text='PDF Relative Base Path:').grid(row=1, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Entry(box, textvariable=self.var_html_pdf_base, width=35).grid(row=1, column=1, sticky='w', pady=4)

        ttk.Label(box, text='HTML Link Format:').grid(row=2, column=0, sticky='w', pady=4, padx=(0, 8))
        cmb_style = ttk.Combobox(
            box,
            textvariable=self.var_html_style,
            values=['styled', 'with_book_page', 'simple'],
            state='readonly',
            width=32,
        )
        cmb_style.grid(row=2, column=1, sticky='w', pady=4)

        ttk.Label(box, text='Optional Keyword Filter:').grid(row=3, column=0, sticky='w', pady=4, padx=(0, 8))
        ttk.Entry(box, textvariable=self.var_html_keywords, width=45).grid(row=3, column=1, sticky='ew', pady=4)

        ttk.Checkbutton(box, text='Organize into nested Category subfolders', variable=self.var_html_nested).grid(row=4, column=0, columnspan=2, sticky='w', pady=4)
        ttk.Checkbutton(box, text='Include books without PDF filename or category', variable=self.var_html_include_no_pdf).grid(row=5, column=0, columnspan=2, sticky='w', pady=4)

        ttk.Button(self.tab_html, text='Generate HTML Files', style='Accent.TButton', command=self.start_html_export).pack(anchor='w', pady=6)

    def _build_tab_pdf(self):
        cfg = ttk.LabelFrame(self.tab_pdf, text='PDF Filter & Copy Settings', style='Section.TLabelframe', padding=10)
        cfg.pack(fill='x', pady=(0, 8))
        cfg.columnconfigure(1, weight=1)

        ttk.Label(cfg, text='Keywords (comma-separated):').grid(row=0, column=0, sticky='w', padx=(0, 8), pady=3)
        ttk.Entry(cfg, textvariable=self.var_pdf_keywords).grid(row=0, column=1, sticky='ew', pady=3)

        ttk.Label(cfg, text='Match Scope:').grid(row=0, column=2, sticky='w', padx=(12, 6), pady=3)
        ttk.Combobox(cfg, textvariable=self.var_pdf_scope, values=['categories', 'title', 'author', 'all'], state='readonly', width=14).grid(row=0, column=3, pady=3)

        ttk.Label(cfg, text='Destination Subfolder:').grid(row=1, column=0, sticky='w', padx=(0, 8), pady=3)
        ttk.Entry(cfg, textvariable=self.var_pdf_dest_sub).grid(row=1, column=1, sticky='ew', pady=3)

        opts = ttk.Frame(cfg)
        opts.grid(row=1, column=2, columnspan=2, sticky='w', padx=(12, 0))
        ttk.Checkbutton(opts, text='Match ALL keywords', variable=self.var_pdf_match_all).pack(side='left', padx=(0, 8))
        ttk.Checkbutton(opts, text='Organize by category', variable=self.var_pdf_org_cat).pack(side='left')

        actions = ttk.Frame(self.tab_pdf)
        actions.pack(fill='x', pady=(0, 6))
        ttk.Button(actions, text='Preview Matching PDFs', command=self.preview_pdf_matches).pack(side='left', padx=(0, 8))
        ttk.Button(actions, text='Copy Matching PDFs', style='Accent.TButton', command=self.start_pdf_copy).pack(side='left')
        self.lbl_pdf_summary = ttk.Label(actions, text='No preview loaded')
        self.lbl_pdf_summary.pack(side='right')

        cols = ('book_id', 'book_title', 'category_path', 'pdf_filename', 'status')
        self.tree_pdf = ttk.Treeview(self.tab_pdf, columns=cols, show='headings')
        for col, label, w in [
            ('book_id', 'ID', 65),
            ('book_title', 'Book Title', 260),
            ('category_path', 'Category Path', 240),
            ('pdf_filename', 'PDF Filename', 220),
            ('status', 'Status', 130),
        ]:
            self.tree_pdf.heading(col, text=label)
            self.tree_pdf.column(col, width=w, anchor='center' if col in ('book_id', 'status') else 'w')

        ysb = ttk.Scrollbar(self.tab_pdf, orient='vertical', command=self.tree_pdf.yview)
        self.tree_pdf.configure(yscrollcommand=ysb.set)
        self.tree_pdf.pack(side='left', fill='both', expand=True)
        ysb.pack(side='right', fill='y')

    def _build_tab_search(self):
        bar = ttk.LabelFrame(self.tab_search, text='Search Parameters', style='Section.TLabelframe', padding=10)
        bar.pack(fill='x', pady=(0, 8))
        bar.columnconfigure(1, weight=1)

        ttk.Label(bar, text='Search Query:').grid(row=0, column=0, sticky='w', padx=(0, 6), pady=3)
        ent_q = ttk.Entry(bar, textvariable=self.var_search_query)
        ent_q.grid(row=0, column=1, sticky='ew', pady=3)
        ent_q.bind('<Return>', lambda e: self.start_search())

        ttk.Label(bar, text='Search Mode:').grid(row=0, column=2, sticky='w', padx=(12, 6), pady=3)
        ttk.Combobox(bar, textvariable=self.var_search_mode, values=['toc', 'content'], state='readonly', width=14).grid(row=0, column=3, pady=3)

        ttk.Label(bar, text='Category:').grid(row=1, column=0, sticky='w', padx=(0, 6), pady=3)
        self.cmb_search_category = ttk.Combobox(bar, textvariable=self.var_search_category, state='readonly')
        self.cmb_search_category.grid(row=1, column=1, sticky='ew', pady=3)

        opt_row = ttk.Frame(bar)
        opt_row.grid(row=1, column=2, columnspan=2, sticky='w', padx=(12, 0))
        ttk.Checkbutton(opt_row, text='Case sensitive', variable=self.var_search_case).pack(side='left', padx=(0, 8))
        ttk.Label(opt_row, text='Max:').pack(side='left', padx=(0, 4))
        ttk.Spinbox(opt_row, from_=50, to=5000, increment=50, textvariable=self.var_search_limit, width=7).pack(side='left')

        btn_row = ttk.Frame(self.tab_search)
        btn_row.pack(fill='x', pady=(0, 6))
        ttk.Button(btn_row, text='Run Search', style='Accent.TButton', command=self.start_search).pack(side='left', padx=(0, 8))
        ttk.Button(btn_row, text='Export Results -> CSV', command=lambda: self._export_search_results('csv')).pack(side='left', padx=(0, 6))
        ttk.Button(btn_row, text='Export Results -> JSON', command=lambda: self._export_search_results('json')).pack(side='left')
        self.lbl_search_count = ttk.Label(btn_row, text='0 matches')
        self.lbl_search_count.pack(side='right')

        cols = ('book_id', 'book_title', 'category_path', 'page', 'match', 'pdf_anchor')
        self.tree_search = ttk.Treeview(self.tab_search, columns=cols, show='headings')
        for col, label, w in [
            ('book_id', 'ID', 60),
            ('book_title', 'Book Title', 220),
            ('category_path', 'Category', 180),
            ('page', 'Page', 60),
            ('match', 'Matched Heading / Content Snippet', 400),
            ('pdf_anchor', 'PDF Anchor', 180),
        ]:
            self.tree_search.heading(col, text=label)
            self.tree_search.column(col, width=w, anchor='center' if col in ('book_id', 'page') else 'w')

        ysb = ttk.Scrollbar(self.tab_search, orient='vertical', command=self.tree_search.yview)
        self.tree_search.configure(yscrollcommand=ysb.set)
        self.tree_search.pack(side='left', fill='both', expand=True)
        ysb.pack(side='right', fill='y')
        self.tree_search.bind('<Double-1>', self._on_search_result_double_click)

    def _build_tab_logs(self):
        paned = ttk.PanedWindow(self.tab_logs, orient='horizontal')
        paned.pack(fill='both', expand=True)

        log_frame = ttk.LabelFrame(paned, text='Activity Log', style='Section.TLabelframe', padding=8)
        ref_frame = ttk.LabelFrame(paned, text='Schema & CLI Reference', style='Section.TLabelframe', padding=8)
        paned.add(log_frame, weight=3)
        paned.add(ref_frame, weight=2)

        log_btns = ttk.Frame(log_frame)
        log_btns.pack(fill='x', pady=(0, 6))
        ttk.Button(log_btns, text='Clear Log', command=lambda: self.txt_log.delete('1.0', 'end')).pack(side='left', padx=(0, 6))
        ttk.Button(log_btns, text='Save Log', command=self._save_log).pack(side='left')

        self.txt_log = tk.Text(log_frame, wrap='word', font=('Consolas', 9), bg='#0f172a', fg='#e2e8f0', padx=8, pady=8)
        log_ysb = ttk.Scrollbar(log_frame, orient='vertical', command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=log_ysb.set)
        self.txt_log.pack(side='left', fill='both', expand=True)
        log_ysb.pack(side='right', fill='y')

        ref_text = tk.Text(ref_frame, wrap='word', font=('Segoe UI', 9), bg='#ffffff', fg='#0f172a', padx=10, pady=10)
        ref_ysb = ttk.Scrollbar(ref_frame, orient='vertical', command=ref_text.yview)
        ref_text.configure(yscrollcommand=ref_ysb.set)
        ref_text.pack(side='left', fill='both', expand=True)
        ref_ysb.pack(side='right', fill='y')
        ref_text.insert('1.0', (
            'Maktaba Jibreel (.mjbz) SQLite Tables\n'
            '----------------------------------------\n'
            '- Information(Key, Value): Book metadata (Name, ANAME, PNAME, PDF, PageCount, Language, Description, MJBN, MJAN, MJCN, MJPN, Version)\n'
            '- Category(MJCN, Name, P_MJCN, SortKey): Hierarchical category path\n'
            '- Title(TitleID, Title, PageNo, ParentID, SortKey): Table of contents entries\n'
            '- Content(ContentID, PageNo, ContentF, ContentP): Full page text\n\n'
            'CLI Usage (extract_mjbz_json.py)\n'
            '----------------------------------------\n'
            '1. Fast JSON metadata + manifest:\n'
            '   python extract_mjbz_json.py\n\n'
            '2. Export JSONL with full page Content:\n'
            '   python extract_mjbz_json.py --mode jsonl --include-content\n\n'
            '3. Export CSVs (books_summary.csv & toc_index.csv):\n'
            '   python extract_mjbz_json.py --mode csv\n\n'
            '4. Export HTML category folders:\n'
            '   python extract_mjbz_json.py --mode html\n\n'
            '5. Filter & copy matching PDFs:\n'
            '   python extract_mjbz_json.py --mode pdf-copy --keywords "فتاوی,فقہ" --pdf-dir "<PDF_DIR>"\n'
        ))
        ref_text.configure(state='disabled')

    def _browse_dir(self, var):
        initial = var.get() if os.path.isdir(var.get()) else SCRIPT_DIR
        chosen = filedialog.askdirectory(initialdir=initial)
        if chosen:
            var.set(chosen)

    def _open_output_folder(self):
        out_dir = self.var_output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)
        if sys.platform.startswith('win'):
            os.startfile(out_dir)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', out_dir])
        else:
            subprocess.Popen(['xdg-open', out_dir])

    def _log(self, msg):
        ts = time.strftime('%H:%M:%S')
        self.txt_log.insert('end', f'[{ts}] {msg}\n')
        self.txt_log.see('end')

    def _save_log(self):
        path = filedialog.asksaveasfilename(defaultextension='.txt', filetypes=[('Text Files', '*.txt')])
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.txt_log.get('1.0', 'end'))
            self._log(f'Log saved to {path}')

    def _set_busy(self, busy, status_text=''):
        self.is_busy = busy
        state = 'disabled' if busy else 'normal'
        self.btn_scan.configure(state=state)
        self.btn_cancel.configure(state='normal' if busy else 'disabled')
        if not busy:
            self.progress['value'] = 0
        if status_text:
            self.var_status.set(status_text)

    def _cancel_task(self):
        self.cancel_event.set()
        self.var_status.set('Cancelling current task...')
        self._log('Cancellation requested by user.')

    def _run_background(self, task_name, fn):
        if self.is_busy:
            messagebox.showinfo('Task Running', 'Another task is currently running. Please wait or cancel it first.')
            return
        self.cancel_event.clear()
        self._set_busy(True, f'{task_name}...')
        self._log(f'Started: {task_name}')
        threading.Thread(target=fn, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.ui_queue.get_nowait()
                if kind == 'progress':
                    done, total, msg = payload
                    pct = (done / total * 100) if total else 0
                    self.progress['value'] = pct
                    self.var_status.set(f'{msg} ({done}/{total})')
                elif kind == 'log':
                    self._log(payload)
                elif kind == 'scan_done':
                    books, elapsed = payload
                    self._on_scan_complete(books, elapsed)
                elif kind == 'search_done':
                    results, elapsed = payload
                    self._on_search_complete(results, elapsed)
                elif kind == 'task_done':
                    msg, show_popup = payload
                    self._set_busy(False, msg)
                    self._log(msg)
                    if show_popup:
                        messagebox.showinfo('Completed', msg)
                elif kind == 'error':
                    err_msg = payload
                    self._set_busy(False, 'Error occurred')
                    self._log(f'ERROR: {err_msg}')
                    messagebox.showerror('Error', err_msg)
        except queue.Empty:
            pass
        self.root.after(80, self._poll_queue)

    def start_scan_library(self):
        input_dir = self.var_input_dir.get().strip()
        if not os.path.isdir(input_dir):
            messagebox.showerror('Invalid Directory', f'Directory not found:\n{input_dir}')
            return
        workers = max(1, int(self.var_workers.get() or 8))

        def worker():
            t0 = time.perf_counter()
            try:
                books = load_library(
                    input_dir,
                    workers=workers,
                    include_content=False,
                    include_toc_ids=False,
                    progress_cb=lambda d, tot: self.ui_queue.put(('progress', (d, tot, 'Scanning .mjbz files'))),
                    cancel_event=self.cancel_event,
                )
                elapsed = time.perf_counter() - t0
                self.ui_queue.put(('scan_done', (books, elapsed)))
            except Exception as e:
                self.ui_queue.put(('error', str(e)))

        self._run_background('Scanning .mjbz Library', worker)

    def _on_scan_complete(self, books, elapsed):
        self.books = books
        self.book_by_id = {b['book_id']: b for b in books}
        total_headings = sum(b.get('total_headings', 0) for b in books)
        cats = sorted({c for b in books for c in b.get('categories', [])})
        langs = sorted({b.get('language', '').strip() for b in books if b.get('language', '').strip()})
        with_pdf = sum(1 for b in books if b.get('pdf_filename', '').strip())

        self.var_stats.set(
            f'Books: {len(books):,} | Headings: {total_headings:,} | Categories: {len(cats):,} | With PDF: {with_pdf:,}'
        )
        self.cmb_filter_category['values'] = ['All Categories', *cats]
        self.cmb_filter_category.set('All Categories')
        self.cmb_search_category['values'] = ['All Categories', *cats]
        self.cmb_search_category.set('All Categories')
        self.cmb_filter_lang['values'] = ['All Languages', *langs]
        self.cmb_filter_lang.set('All Languages')

        self.apply_book_filters()
        msg = f'Loaded {len(books)} books ({total_headings:,} headings) in {elapsed:.2f}s'
        self._set_busy(False, msg)
        self._log(msg)

    def _reset_book_filters(self):
        self.var_filter_text.set('')
        self.var_filter_category.set('All Categories')
        self.var_filter_lang.set('All Languages')
        self.var_filter_has_pdf.set(False)
        self.apply_book_filters()

    def apply_book_filters(self):
        q = self.var_filter_text.get().strip().lower()
        cat = self.var_filter_category.get()
        lang = self.var_filter_lang.get()
        has_pdf = self.var_filter_has_pdf.get()

        filtered = []
        for b in self.books:
            if cat and cat != 'All Categories' and cat not in b.get('categories', []):
                continue
            if lang and lang != 'All Languages' and b.get('language', '').strip() != lang:
                continue
            if has_pdf and not b.get('pdf_filename', '').strip():
                continue
            if q:
                haystack = ' '.join([
                    b.get('book_id', ''),
                    b.get('book_title', ''),
                    b.get('author', ''),
                    b.get('publisher', ''),
                    b.get('category_path', ''),
                    b.get('pdf_filename', ''),
                ]).lower()
                if q not in haystack:
                    continue
            filtered.append(b)

        self.filtered_books = filtered
        self.lbl_filtered_count.configure(text=f'Showing {len(filtered):,} books')
        self._populate_books_tree(filtered)

    def _populate_books_tree(self, books):
        self.tree_books.delete(*self.tree_books.get_children())
        for b in books:
            self.tree_books.insert('', 'end', iid=b['book_id'], values=(
                b.get('book_id', ''),
                b.get('book_title', ''),
                b.get('author', ''),
                b.get('category_path', ''),
                b.get('page_count', 0),
                b.get('total_headings', 0),
                b.get('pdf_filename', ''),
                b.get('language', ''),
            ))

    def _sort_books_tree(self, col):
        reverse = self.sort_reverse.get(col, False)
        if col in ('book_id', 'page_count', 'total_headings'):
            def key_fn(b):
                try:
                    return int(b.get(col, 0) or 0)
                except Exception:
                    return 0
        else:
            key_fn = lambda b: str(b.get(col, '')).lower()
        self.filtered_books.sort(key=key_fn, reverse=reverse)
        self.sort_reverse[col] = not reverse
        self._populate_books_tree(self.filtered_books)

    def _on_book_selected(self, event=None):
        sel = self.tree_books.selection()
        if not sel:
            return
        book = self.book_by_id.get(sel[0])
        if not book:
            return
        self._display_book_details(book)

    def _display_book_details(self, book, target_page=None):
        self.selected_book = book
        self.tree_info.delete(*self.tree_info.get_children())
        summary_rows = [
            ('Book ID', book.get('book_id', '')),
            ('Title', book.get('book_title', '')),
            ('Author', book.get('author', '')),
            ('Publisher', book.get('publisher', '')),
            ('Language', book.get('language', '')),
            ('Page Count', book.get('page_count', 0)),
            ('Headings', book.get('total_headings', 0)),
            ('PDF Filename', book.get('pdf_filename', '')),
            ('Category Path', book.get('category_path', '')),
            ('Description', book.get('description', '')),
        ]
        for k, v in summary_rows:
            self.tree_info.insert('', 'end', values=(k, v))
        for k, v in book.get('raw_information', {}).items():
            self.tree_info.insert('', 'end', values=(f'raw:{k}', v))

        self.var_toc_filter.set('')
        self._refresh_toc_tree()

        db_path = book.get('file_path', '')
        self.selected_book_pages = extract_book_pages(db_path) if db_path and os.path.isfile(db_path) else []
        self.selected_book_page_map = {p['page']: p['text'] for p in self.selected_book_pages}
        self.lbl_page_info.configure(text=f'{len(self.selected_book_pages)} content rows')
        if target_page is not None:
            self.var_page_num.set(int(target_page))
        elif self.selected_book_pages:
            self.var_page_num.set(self.selected_book_pages[0]['page'])
        else:
            self.var_page_num.set(1)
        self._show_page_number()

    def _refresh_toc_tree(self):
        self.tree_toc.delete(*self.tree_toc.get_children())
        if not self.selected_book:
            return
        q = self.var_toc_filter.get().strip().lower()
        for entry in self.selected_book.get('table_of_contents', []):
            heading = entry.get('heading', '')
            if q and q not in heading.lower():
                continue
            self.tree_toc.insert('', 'end', values=(heading, entry.get('page', ''), entry.get('pdf_anchor', '')))

    def _on_toc_double_click(self, event=None):
        sel = self.tree_toc.selection()
        if not sel:
            return
        vals = self.tree_toc.item(sel[0], 'values')
        if len(vals) >= 2:
            try:
                self.var_page_num.set(int(vals[1]))
            except Exception:
                self.var_page_num.set(1)
            self._show_page_number()
            self.detail_tabs.select(2)

    def _show_page_number(self):
        self.txt_reader.delete('1.0', 'end')
        if not self.selected_book:
            return
        try:
            page = int(self.var_page_num.get())
        except Exception:
            page = 1
        text = self.selected_book_page_map.get(page, '')
        if not text:
            text = f'[No text content stored in Content table for page {page}]'
        self.txt_reader.insert('1.0', text)

    def _prev_page(self):
        try:
            p = max(1, int(self.var_page_num.get()) - 1)
        except Exception:
            p = 1
        self.var_page_num.set(p)
        self._show_page_number()

    def _next_page(self):
        try:
            p = int(self.var_page_num.get()) + 1
        except Exception:
            p = 1
        self.var_page_num.set(p)
        self._show_page_number()

    def _export_selected_book(self, fmt):
        if not self.selected_book:
            messagebox.showinfo('No Selection', 'Select a book from the list first.')
            return
        book = dict(self.selected_book)
        book['pages'] = self.selected_book_pages
        safe_name = sanitize_filename(book.get('book_title') or book.get('book_id'))
        out_dir = self.var_output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)

        if fmt == 'json':
            path = filedialog.asksaveasfilename(initialdir=out_dir, initialfile=f'{safe_name}.json', defaultextension='.json')
            if path:
                payload = {k: v for k, v in book.items() if k != 'file_path'}
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False, indent=2)
                self._log(f'Exported single book JSON: {path}')
        elif fmt == 'html':
            stats = export_html_folders([book], out_dir, nested_folders=False, link_style='styled', include_no_pdf=True)
            self._log(f"Exported single book HTML ({stats['written']} written) to {out_dir}")
            messagebox.showinfo('Exported', f'Saved HTML into {os.path.join(out_dir, "html_books")}')
        elif fmt == 'txt':
            path = filedialog.asksaveasfilename(initialdir=out_dir, initialfile=f'{safe_name}.txt', defaultextension='.txt')
            if path:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(f"Title: {book.get('book_title', '')}\n")
                    f.write(f"Author: {book.get('author', '')}\n")
                    f.write(f"Category: {book.get('category_path', '')}\n")
                    f.write('=' * 60 + '\n\n')
                    for p in self.selected_book_pages:
                        f.write(f"--- Page {p['page']} ---\n{p['text']}\n\n")
                self._log(f'Exported single book TXT: {path}')

    def start_batch_export(self):
        if not self.books:
            messagebox.showinfo('No Library Loaded', 'Scan a .mjbz folder first.')
            return
        output_dir = self.var_output_dir.get().strip()
        want_meta = self.var_exp_metadata.get()
        want_manifest = self.var_exp_manifest.get()
        want_jsonl = self.var_exp_jsonl.get()
        want_csv = self.var_exp_csv.get()
        if not any([want_meta, want_manifest, want_jsonl, want_csv]):
            messagebox.showwarning('No Format Selected', 'Select at least one output format.')
            return

        include_content = self.var_exp_content.get()
        include_toc_ids = self.var_exp_toc_ids.get()
        compact = self.var_exp_compact.get()
        use_filtered = self.var_exp_use_filtered.get()
        kw_raw = self.var_exp_keywords.get().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()] if kw_raw else None
        workers = max(1, int(self.var_workers.get() or 8))
        input_dir = self.var_input_dir.get().strip()

        def worker():
            t0 = time.perf_counter()
            try:
                if include_content or include_toc_ids:
                    source_books = load_library(
                        input_dir,
                        workers=workers,
                        include_content=include_content,
                        include_toc_ids=include_toc_ids,
                        progress_cb=lambda d, tot: self.ui_queue.put(('progress', (d, tot, 'Extracting full details'))),
                        cancel_event=self.cancel_event,
                    )
                    if use_filtered:
                        allowed = {b['book_id'] for b in self.filtered_books}
                        source_books = [b for b in source_books if b['book_id'] in allowed]
                else:
                    source_books = list(self.filtered_books if use_filtered else self.books)

                if keywords:
                    source_books = filter_books(source_books, keywords=keywords, scope='all')

                if self.cancel_event.is_set():
                    self.ui_queue.put(('task_done', ('Batch export cancelled.', False)))
                    return

                outputs = []
                if want_meta or want_manifest:
                    meta_p, man_p = export_json_bundle(source_books, output_dir, compact=compact)
                    if not want_meta and os.path.exists(meta_p):
                        os.remove(meta_p)
                    else:
                        outputs.append(os.path.basename(meta_p))
                    if not want_manifest and os.path.exists(man_p):
                        os.remove(man_p)
                    else:
                        outputs.append(os.path.basename(man_p))
                if want_jsonl:
                    jp = export_jsonl(source_books, os.path.join(output_dir, 'books.jsonl'))
                    outputs.append(os.path.basename(jp))
                if want_csv:
                    s_csv, t_csv = export_csv(source_books, output_dir, include_toc=True)
                    outputs.append(os.path.basename(s_csv))
                    if t_csv:
                        outputs.append(os.path.basename(t_csv))

                elapsed = time.perf_counter() - t0
                msg = f"Batch export complete ({len(source_books)} books) in {elapsed:.2f}s -> {', '.join(outputs)}"
                self.ui_queue.put(('task_done', (msg, True)))
            except Exception as e:
                self.ui_queue.put(('error', str(e)))

        self._run_background('Batch Extraction', worker)

    def start_html_export(self):
        if not self.books:
            messagebox.showinfo('No Library Loaded', 'Scan a .mjbz folder first.')
            return
        out_dir = os.path.join(self.var_output_dir.get().strip(), self.var_html_subdir.get().strip() or 'html_output')
        nested = self.var_html_nested.get()
        style = self.var_html_style.get()
        include_no_pdf = self.var_html_include_no_pdf.get()
        pdf_base = self.var_html_pdf_base.get().strip()
        kw_raw = self.var_html_keywords.get().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()] if kw_raw else None
        source_books = filter_books(self.books, keywords=keywords, scope='all') if keywords else list(self.books)

        def worker():
            t0 = time.perf_counter()
            try:
                stats = export_html_folders(
                    source_books,
                    output_dir=out_dir,
                    nested_folders=nested,
                    link_style=style,
                    include_no_pdf=include_no_pdf,
                    pdf_base=pdf_base,
                    progress_cb=lambda d, tot: self.ui_queue.put(('progress', (d, tot, 'Writing HTML files'))),
                    cancel_event=self.cancel_event,
                )
                elapsed = time.perf_counter() - t0
                msg = (
                    f"HTML export finished in {elapsed:.2f}s: {stats['written']} written, "
                    f"{stats['skipped']} skipped, {len(stats['errors'])} errors -> {out_dir}"
                )
                self.ui_queue.put(('task_done', (msg, True)))
            except Exception as e:
                self.ui_queue.put(('error', str(e)))

        self._run_background('HTML Export', worker)

    def _get_pdf_params(self):
        kw_raw = self.var_pdf_keywords.get().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()]
        return (
            keywords,
            self.var_pdf_scope.get(),
            self.var_pdf_match_all.get(),
            self.var_pdf_org_cat.get(),
            self.var_pdf_dir.get().strip(),
            os.path.join(self.var_output_dir.get().strip(), self.var_pdf_dest_sub.get().strip() or 'filtered_pdfs'),
        )

    def preview_pdf_matches(self):
        if not self.books:
            messagebox.showinfo('No Library Loaded', 'Scan a .mjbz folder first.')
            return
        keywords, scope, match_all, _, pdf_dir, _ = self._get_pdf_params()
        rows = preview_matching_pdfs(self.books, pdf_dir, keywords, scope=scope, match_all=match_all)
        self.pdf_preview_rows = rows
        self.tree_pdf.delete(*self.tree_pdf.get_children())
        found_cnt = 0
        missing_cnt = 0
        no_pdf_cnt = 0
        for item in rows:
            if not item['pdf_filename']:
                status = 'No PDF Field'
                no_pdf_cnt += 1
            elif item['exists']:
                status = 'Found'
                found_cnt += 1
            else:
                status = 'Missing on Disk'
                missing_cnt += 1
            self.tree_pdf.insert('', 'end', values=(
                item['book_id'],
                item['book_title'],
                item['category_path'],
                item['pdf_filename'],
                status,
            ))
        summary = f'Matched: {len(rows)} | Found: {found_cnt} | Missing: {missing_cnt} | No PDF: {no_pdf_cnt}'
        self.lbl_pdf_summary.configure(text=summary)
        self._log(f'PDF Preview -> {summary}')

    def start_pdf_copy(self):
        if not self.books:
            messagebox.showinfo('No Library Loaded', 'Scan a .mjbz folder first.')
            return
        keywords, scope, match_all, org_cat, pdf_dir, dest_dir = self._get_pdf_params()
        if not os.path.isdir(pdf_dir):
            messagebox.showerror('PDF Folder Not Found', f'PDF source folder does not exist:\n{pdf_dir}')
            return

        def worker():
            t0 = time.perf_counter()
            try:
                stats = copy_matching_pdfs(
                    self.books,
                    pdf_source_dir=pdf_dir,
                    dest_dir=dest_dir,
                    keywords=keywords,
                    scope=scope,
                    match_all=match_all,
                    organize_by_category=org_cat,
                    progress_cb=lambda d, tot: self.ui_queue.put(('progress', (d, tot, 'Copying PDFs'))),
                    cancel_event=self.cancel_event,
                )
                elapsed = time.perf_counter() - t0
                msg = (
                    f"PDF copy finished in {elapsed:.2f}s: {stats['copied']} copied, "
                    f"{stats['missing']} missing, {stats['no_pdf']} without PDF -> {dest_dir}"
                )
                self.ui_queue.put(('task_done', (msg, True)))
            except Exception as e:
                self.ui_queue.put(('error', str(e)))

        self._run_background('Copying Matching PDFs', worker)

    def start_search(self):
        if not self.books:
            messagebox.showinfo('No Library Loaded', 'Scan a .mjbz folder first.')
            return
        query = self.var_search_query.get().strip()
        if not query:
            messagebox.showwarning('Empty Query', 'Enter a search query first.')
            return
        mode = self.var_search_mode.get()
        cat = self.var_search_category.get()
        case_sensitive = self.var_search_case.get()
        limit = max(10, int(self.var_search_limit.get() or 500))
        workers = max(1, int(self.var_workers.get() or 8))
        target_books = [
            b for b in self.books
            if cat == 'All Categories' or cat in b.get('categories', [])
        ]

        if mode == 'toc':
            t0 = time.perf_counter()
            needle = query if case_sensitive else query.lower()
            hits = []
            for b in target_books:
                for entry in b.get('table_of_contents', []):
                    heading = entry.get('heading', '')
                    hay = heading if case_sensitive else heading.lower()
                    if needle in hay:
                        hits.append({
                            'book_id': b.get('book_id', ''),
                            'book_title': b.get('book_title', ''),
                            'category_path': b.get('category_path', ''),
                            'page': entry.get('page', '1'),
                            'snippet': heading,
                            'pdf_anchor': entry.get('pdf_anchor', ''),
                        })
                        if len(hits) >= limit:
                            break
                if len(hits) >= limit:
                    break
            self._on_search_complete(hits, time.perf_counter() - t0)
            return

        def worker():
            t0 = time.perf_counter()
            try:
                hits = search_content_across_books(
                    target_books,
                    query=query,
                    case_sensitive=case_sensitive,
                    max_results=limit,
                    workers=workers,
                    progress_cb=lambda d, tot: self.ui_queue.put(('progress', (d, tot, 'Searching page content'))),
                    cancel_event=self.cancel_event,
                )
                self.ui_queue.put(('search_done', (hits, time.perf_counter() - t0)))
            except Exception as e:
                self.ui_queue.put(('error', str(e)))

        self._run_background('Full-Text Content Search', worker)

    def _on_search_complete(self, results, elapsed):
        self.search_results = results
        self.tree_search.delete(*self.tree_search.get_children())
        for idx, r in enumerate(results):
            self.tree_search.insert('', 'end', iid=str(idx), values=(
                r.get('book_id', ''),
                r.get('book_title', ''),
                r.get('category_path', ''),
                r.get('page', ''),
                r.get('snippet', ''),
                r.get('pdf_anchor', ''),
            ))
        self.lbl_search_count.configure(text=f'{len(results)} matches ({elapsed:.2f}s)')
        self._set_busy(False, f'Search complete: {len(results)} matches in {elapsed:.2f}s')
        self._log(f'Search complete: {len(results)} matches in {elapsed:.2f}s')

    def _on_search_result_double_click(self, event=None):
        sel = self.tree_search.selection()
        if not sel:
            return
        idx = int(sel[0])
        if idx >= len(self.search_results):
            return
        hit = self.search_results[idx]
        book = self.book_by_id.get(hit['book_id'])
        if not book:
            return
        self.notebook.select(0)
        if self.tree_books.exists(book['book_id']):
            self.tree_books.selection_set(book['book_id'])
            self.tree_books.see(book['book_id'])
        self._display_book_details(book, target_page=hit.get('page', 1))
        self.detail_tabs.select(2)

    def _export_search_results(self, fmt):
        if not self.search_results:
            messagebox.showinfo('No Results', 'Run a search first.')
            return
        out_dir = self.var_output_dir.get().strip()
        os.makedirs(out_dir, exist_ok=True)
        if fmt == 'csv':
            path = filedialog.asksaveasfilename(initialdir=out_dir, initialfile='search_results.csv', defaultextension='.csv')
            if path:
                with open(path, 'w', encoding='utf-8-sig', newline='') as f:
                    w = csv.writer(f)
                    w.writerow(['book_id', 'book_title', 'category_path', 'page', 'match', 'pdf_anchor'])
                    for r in self.search_results:
                        w.writerow([r['book_id'], r['book_title'], r['category_path'], r['page'], r['snippet'], r['pdf_anchor']])
                self._log(f'Exported search results CSV: {path}')
        else:
            path = filedialog.asksaveasfilename(initialdir=out_dir, initialfile='search_results.json', defaultextension='.json')
            if path:
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(self.search_results, f, ensure_ascii=False, indent=2)
                self._log(f'Exported search results JSON: {path}')


def main():
    root = tk.Tk()
    MaktabaJibreelExtractorApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
