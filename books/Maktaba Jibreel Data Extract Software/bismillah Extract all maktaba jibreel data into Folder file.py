import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from PySide6.QtCore import Qt
except ImportError as exc:
    raise SystemExit(
        'PySide6 is required to run the GUI. Install it with: pip install PySide6'
    ) from exc

from extract_mjbz_json import (
    DEFAULT_MJBZ_DIR,
    DEFAULT_OUTPUT_DIR,
    SCRIPT_DIR,
    audit_library,
    copy_matching_pdfs,
    export_csv,
    export_html_folders,
    export_json_bundle,
    export_jsonl,
    export_text_books,
    extract_book_pages,
    extract_book_toc_with_ids,
    filter_books,
    load_library,
    preview_matching_pdfs,
    run_readonly_sql,
    sanitize_filename,
    search_content_across_books,
)
import mj_export_core as mjx
import mj_catalog


SETTINGS_PATH = os.path.join(SCRIPT_DIR, 'settings.json')


LIGHT_QSS = """
QMainWindow, QDialog, QMessageBox, QStackedWidget {
    background-color: #f4f6f9;
    color: #0f172a;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9.5pt;
}
QWidget {
    color: #0f172a;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9.5pt;
}
QLabel, QCheckBox, QRadioButton {
    background-color: transparent;
    color: #0f172a;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #64748b;
    border-radius: 4px;
    background-color: #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #0f766e;
    border-color: #0f766e;
}
#Sidebar {
    background-color: #0f172a;
    border-right: 1px solid #1e293b;
}
#SidebarTitle {
    color: #f8fafc;
    font-size: 12pt;
    font-weight: 700;
    padding: 4px 2px;
}
#SidebarSub {
    color: #94a3b8;
    font-size: 8.5pt;
}
QPushButton#NavBtn {
    background-color: transparent;
    color: #cbd5e1;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
}
QPushButton#NavBtn:hover {
    background-color: #1e293b;
    color: #ffffff;
}
QPushButton#NavBtn[active="true"] {
    background-color: #0f766e;
    color: #ffffff;
}
#TopBar, #Card {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 10px;
}
#KpiTitle {
    color: #475569;
    font-size: 8.5pt;
    font-weight: 600;
}
#KpiValue {
    color: #0f766e;
    font-size: 18pt;
    font-weight: 700;
}
#SectionTitle {
    font-size: 11pt;
    font-weight: 700;
    color: #0f172a;
}
#BusyPanel {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 12px;
}
#BusyTitle {
    font-size: 17pt;
    font-weight: 700;
    color: #0f766e;
}
#BusyDetail {
    color: #475569;
    font-size: 10pt;
}
#BusyCount {
    color: #0f172a;
    font-size: 10pt;
    font-weight: 600;
}
#BusyElapsed {
    color: #64748b;
    font-size: 9pt;
}
#BusyBar {
    min-height: 26px;
    font-size: 10pt;
    font-weight: 700;
}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 5px 8px;
}
QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    selection-background-color: #ccfbf1;
    selection-color: #0f172a;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {
    border: 1.5px solid #0f766e;
}
QPushButton {
    background-color: #e2e8f0;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #cbd5e1;
}
QPushButton:disabled {
    background-color: #f1f5f9;
    color: #94a3b8;
    border-color: #e2e8f0;
}
QPushButton#PrimaryBtn {
    background-color: #0f766e;
    color: #ffffff;
    border: none;
}
QPushButton#PrimaryBtn:hover {
    background-color: #115e59;
}
QPushButton#PrimaryBtn:disabled {
    background-color: #94a3b8;
    color: #f8fafc;
}
QPushButton#DangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
}
QPushButton#DangerBtn:hover {
    background-color: #b91c1c;
}
QPushButton#DangerBtn:disabled {
    background-color: #e2e8f0;
    color: #94a3b8;
}
QTableView, QTreeWidget, QTableWidget, QListWidget {
    background-color: #ffffff;
    alternate-background-color: #f8fafc;
    color: #0f172a;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    gridline-color: #e2e8f0;
    selection-background-color: #ccfbf1;
    selection-color: #0f172a;
}
QTableView::item, QTreeWidget::item, QTableWidget::item, QListWidget::item {
    color: #0f172a;
}
QTableView::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #ccfbf1;
    color: #0f172a;
}
QHeaderView::section {
    background-color: #e2e8f0;
    color: #0f172a;
    font-weight: 700;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #cbd5e1;
    border-right: 1px solid #cbd5e1;
}
QTabWidget::pane {
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    background-color: #ffffff;
}
QTabBar::tab {
    background-color: #e2e8f0;
    color: #1e293b;
    padding: 7px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0f766e;
    color: #ffffff;
}
QProgressBar {
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    text-align: center;
    background-color: #e2e8f0;
    color: #0f172a;
    font-weight: 600;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #0f766e;
    border-radius: 5px;
}
QGroupBox {
    font-weight: 700;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 14px;
    background-color: #ffffff;
    color: #0f172a;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #0f766e;
    background-color: #ffffff;
}
QMenu {
    background-color: #ffffff;
    color: #0f172a;
    border: 1px solid #cbd5e1;
}
QMenu::item:selected {
    background-color: #ccfbf1;
    color: #0f172a;
}
QToolTip {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    padding: 4px 6px;
}
"""


DARK_QSS = """
QMainWindow, QDialog, QMessageBox, QStackedWidget {
    background-color: #0b1120;
    color: #e2e8f0;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9.5pt;
}
QWidget {
    color: #e2e8f0;
    font-family: "Segoe UI", Tahoma, sans-serif;
    font-size: 9.5pt;
}
QLabel, QCheckBox, QRadioButton {
    background-color: transparent;
    color: #e2e8f0;
}
QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #64748b;
    border-radius: 4px;
    background-color: #0f172a;
}
QCheckBox::indicator:checked {
    background-color: #14b8a6;
    border-color: #14b8a6;
}
#Sidebar {
    background-color: #020617;
    border-right: 1px solid #1e293b;
}
#SidebarTitle {
    color: #f8fafc;
    font-size: 12pt;
    font-weight: 700;
    padding: 4px 2px;
}
#SidebarSub {
    color: #94a3b8;
    font-size: 8.5pt;
}
QPushButton#NavBtn {
    background-color: transparent;
    color: #94a3b8;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
}
QPushButton#NavBtn:hover {
    background-color: #1e293b;
    color: #f8fafc;
}
QPushButton#NavBtn[active="true"] {
    background-color: #0f766e;
    color: #ffffff;
}
#TopBar, #Card {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 10px;
}
#KpiTitle {
    color: #94a3b8;
    font-size: 8.5pt;
    font-weight: 600;
}
#KpiValue {
    color: #2dd4bf;
    font-size: 18pt;
    font-weight: 700;
}
#SectionTitle {
    font-size: 11pt;
    font-weight: 700;
    color: #f8fafc;
}
#BusyPanel {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 12px;
}
#BusyTitle {
    font-size: 17pt;
    font-weight: 700;
    color: #2dd4bf;
}
#BusyDetail {
    color: #94a3b8;
    font-size: 10pt;
}
#BusyCount {
    color: #e2e8f0;
    font-size: 10pt;
    font-weight: 600;
}
#BusyElapsed {
    color: #64748b;
    font-size: 9pt;
}
#BusyBar {
    min-height: 26px;
    font-size: 10pt;
    font-weight: 700;
}
QLineEdit, QComboBox, QSpinBox, QPlainTextEdit, QTextEdit {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 5px 8px;
}
QComboBox QAbstractItemView {
    background-color: #0f172a;
    color: #f1f5f9;
    border: 1px solid #334155;
    selection-background-color: #115e59;
    selection-color: #ffffff;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus {
    border: 1.5px solid #2dd4bf;
}
QPushButton {
    background-color: #1e293b;
    color: #e2e8f0;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #334155;
}
QPushButton:disabled {
    background-color: #0f172a;
    color: #475569;
    border-color: #1e293b;
}
QPushButton#PrimaryBtn {
    background-color: #0f766e;
    color: #ffffff;
    border: none;
}
QPushButton#PrimaryBtn:hover {
    background-color: #14b8a6;
    color: #042f2e;
}
QPushButton#PrimaryBtn:disabled {
    background-color: #1e293b;
    color: #475569;
}
QPushButton#DangerBtn {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
}
QPushButton#DangerBtn:hover {
    background-color: #ef4444;
}
QPushButton#DangerBtn:disabled {
    background-color: #1e293b;
    color: #475569;
}
QTableView, QTreeWidget, QTableWidget, QListWidget {
    background-color: #0f172a;
    alternate-background-color: #131c31;
    color: #e2e8f0;
    border: 1px solid #1e293b;
    border-radius: 8px;
    gridline-color: #1e293b;
    selection-background-color: #115e59;
    selection-color: #ffffff;
}
QTableView::item, QTreeWidget::item, QTableWidget::item, QListWidget::item {
    color: #e2e8f0;
}
QTableView::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected, QListWidget::item:selected {
    background-color: #115e59;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #1e293b;
    color: #cbd5e1;
    font-weight: 700;
    padding: 6px 8px;
    border: none;
    border-bottom: 1px solid #334155;
    border-right: 1px solid #0f172a;
}
QTabWidget::pane {
    border: 1px solid #1e293b;
    border-radius: 8px;
    background-color: #111827;
}
QTabBar::tab {
    background-color: #1e293b;
    color: #94a3b8;
    padding: 7px 14px;
    margin-right: 4px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 600;
}
QTabBar::tab:selected {
    background-color: #0f766e;
    color: #ffffff;
}
QProgressBar {
    border: 1px solid #334155;
    border-radius: 6px;
    text-align: center;
    background-color: #1e293b;
    color: #f8fafc;
    font-weight: 600;
    height: 18px;
}
QProgressBar::chunk {
    background-color: #14b8a6;
    border-radius: 5px;
}
QGroupBox {
    font-weight: 700;
    border: 1px solid #1e293b;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 14px;
    background-color: #111827;
    color: #e2e8f0;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #2dd4bf;
    background-color: #111827;
}
QMenu {
    background-color: #111827;
    color: #e2e8f0;
    border: 1px solid #334155;
}
QMenu::item:selected {
    background-color: #115e59;
    color: #ffffff;
}
QToolTip {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #475569;
    padding: 4px 6px;
}
"""


def build_app_palette(theme):
    pal = QtGui.QPalette()
    if theme == 'dark':
        pal.setColor(QtGui.QPalette.Window, QtGui.QColor('#0b1120'))
        pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor('#e2e8f0'))
        pal.setColor(QtGui.QPalette.Base, QtGui.QColor('#0f172a'))
        pal.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor('#131c31'))
        pal.setColor(QtGui.QPalette.Text, QtGui.QColor('#f1f5f9'))
        pal.setColor(QtGui.QPalette.Button, QtGui.QColor('#1e293b'))
        pal.setColor(QtGui.QPalette.ButtonText, QtGui.QColor('#e2e8f0'))
        pal.setColor(QtGui.QPalette.Highlight, QtGui.QColor('#0f766e'))
        pal.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor('#ffffff'))
        pal.setColor(QtGui.QPalette.PlaceholderText, QtGui.QColor('#64748b'))
        pal.setColor(QtGui.QPalette.ToolTipBase, QtGui.QColor('#1e293b'))
        pal.setColor(QtGui.QPalette.ToolTipText, QtGui.QColor('#f8fafc'))
    else:
        pal.setColor(QtGui.QPalette.Window, QtGui.QColor('#f4f6f9'))
        pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor('#0f172a'))
        pal.setColor(QtGui.QPalette.Base, QtGui.QColor('#ffffff'))
        pal.setColor(QtGui.QPalette.AlternateBase, QtGui.QColor('#f8fafc'))
        pal.setColor(QtGui.QPalette.Text, QtGui.QColor('#0f172a'))
        pal.setColor(QtGui.QPalette.Button, QtGui.QColor('#e2e8f0'))
        pal.setColor(QtGui.QPalette.ButtonText, QtGui.QColor('#0f172a'))
        pal.setColor(QtGui.QPalette.Highlight, QtGui.QColor('#0f766e'))
        pal.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor('#ffffff'))
        pal.setColor(QtGui.QPalette.PlaceholderText, QtGui.QColor('#64748b'))
        pal.setColor(QtGui.QPalette.ToolTipBase, QtGui.QColor('#0f172a'))
        pal.setColor(QtGui.QPalette.ToolTipText, QtGui.QColor('#f8fafc'))
    return pal


class TaskRunner(QtCore.QThread):
    progress = QtCore.Signal(int, int, str)
    finished_ok = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            result = self.fn(self.emit_progress)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))

    def emit_progress(self, done, total, message):
        self.progress.emit(done, total, message)


class BookTableModel(QtCore.QAbstractTableModel):
    COLUMNS = [
        ('book_id', 'ID'),
        ('book_title', 'Book Title'),
        ('author', 'Author'),
        ('category_path', 'Category Path'),
        ('page_count', 'Pages'),
        ('total_headings', 'Headings'),
        ('pdf_filename', 'PDF Filename'),
        ('language', 'Lang'),
        ('has_text', 'Text'),
    ]

    def __init__(self, books=None, parent=None):
        super().__init__(parent)
        self._books = list(books or [])

    def set_books(self, books):
        self.beginResetModel()
        self._books = list(books)
        self.endResetModel()

    def book_at(self, row):
        if 0 <= row < len(self._books):
            return self._books[row]
        return None

    def rowCount(self, parent=QtCore.QModelIndex()):
        return 0 if parent.isValid() else len(self._books)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return self.COLUMNS[section][1]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        book = self._books[index.row()]
        key = self.COLUMNS[index.column()][0]
        if role == Qt.DisplayRole:
            if key == 'has_text':
                return 'Yes' if book.get('has_text') else 'No'
            return str(book.get(key, ''))
        if role == Qt.TextAlignmentRole:
            if key in ('book_id', 'page_count', 'total_headings', 'language', 'has_text'):
                return int(Qt.AlignCenter)
            return int(Qt.AlignVCenter | Qt.AlignLeft)
        return None

    def sort(self, column, order=Qt.AscendingOrder):
        key = self.COLUMNS[column][0]
        reverse = order == Qt.DescendingOrder
        self.layoutAboutToBeChanged.emit()
        if key in ('book_id', 'page_count', 'total_headings'):
            def sort_key(b):
                try:
                    return int(b.get(key, 0) or 0)
                except Exception:
                    return 0
        elif key == 'has_text':
            sort_key = lambda b: 1 if b.get('has_text') else 0
        else:
            sort_key = lambda b: str(b.get(key, '')).lower()
        self._books.sort(key=sort_key, reverse=reverse)
        self.layoutChanged.emit()


class BookPickerDialog(QtWidgets.QDialog):
    """Searchable checklist used to pick exactly which books get exported."""

    def __init__(self, books, selected_ids=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Choose Books to Export')
        self.resize(980, 720)
        self.setModal(True)
        self._books = list(books)
        selected_ids = set(selected_ids or ())

        lay = QtWidgets.QVBoxLayout(self)
        lay.setSpacing(8)

        bar = QtWidgets.QHBoxLayout()
        self.ed_search = QtWidgets.QLineEdit()
        self.ed_search.setPlaceholderText('Search by ID, title, author, publisher, category or PDF...')
        self.ed_search.textChanged.connect(self._apply_filter)

        self.cmb_cat = QtWidgets.QComboBox()
        self.cmb_cat.setMinimumWidth(180)
        self.cmb_lang = QtWidgets.QComboBox()
        self.cmb_pdf = QtWidgets.QComboBox()
        self.cmb_pdf.addItems(['PDF: All', 'Has PDF', 'No PDF'])
        self.cmb_text = QtWidgets.QComboBox()
        self.cmb_text.addItems(['Text: All', 'Has Text', 'No Text'])
        for cmb in (self.cmb_cat, self.cmb_lang, self.cmb_pdf, self.cmb_text):
            cmb.currentIndexChanged.connect(self._apply_filter)

        cats = sorted({c for b in self._books for c in b.get('categories', [])})
        langs = sorted({(b.get('language') or '').strip() for b in self._books if (b.get('language') or '').strip()})
        self.cmb_cat.addItems(['All Categories', *cats])
        self.cmb_lang.addItems(['All Languages', *langs])

        bar.addWidget(self.ed_search, 2)
        bar.addWidget(self.cmb_cat, 1)
        bar.addWidget(self.cmb_lang)
        bar.addWidget(self.cmb_pdf)
        bar.addWidget(self.cmb_text)
        lay.addLayout(bar)

        self.lst_books = QtWidgets.QListWidget()
        self.lst_books.setAlternatingRowColors(True)
        self.lst_books.setUniformItemSizes(True)
        self.lst_books.itemChanged.connect(self._refresh_count)
        lay.addWidget(self.lst_books, 1)

        for book in self._books:
            bid = str(book.get('book_id', ''))
            title = book.get('book_title', '') or '(untitled)'
            text = f"{bid}  |  {title}  |  {book.get('author', '')}  |  {book.get('category_path', '')}"
            item = QtWidgets.QListWidgetItem(text)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if bid in selected_ids else Qt.Unchecked)
            item.setData(Qt.UserRole, bid)
            item.setData(Qt.UserRole + 1, ' '.join([
                bid, title, book.get('author', ''), book.get('publisher', ''),
                book.get('category_path', ''), book.get('pdf_filename', ''),
            ]).lower())
            item.setData(Qt.UserRole + 2, bool(book.get('has_text')))
            item.setData(Qt.UserRole + 3, bool((book.get('pdf_filename') or '').strip()))
            item.setData(Qt.UserRole + 4, (book.get('language') or '').strip())
            item.setData(Qt.UserRole + 5, set(book.get('categories', []) or []))
            self.lst_books.addItem(item)

        btns = QtWidgets.QHBoxLayout()
        for label, handler in [
            ('Check All', lambda: self._set_visible_checks(Qt.Checked)),
            ('Uncheck All', lambda: self._set_visible_checks(Qt.Unchecked)),
            ('Invert Visible', self._invert_visible),
        ]:
            b = QtWidgets.QPushButton(label)
            b.clicked.connect(handler)
            btns.addWidget(b)
        btns.addStretch(1)
        self.lbl_count = QtWidgets.QLabel('0 of 0 selected')
        btns.addWidget(self.lbl_count)
        lay.addLayout(btns)

        std = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        std.accepted.connect(self.accept)
        std.rejected.connect(self.reject)
        lay.addWidget(std)

        self._refresh_count()

    def _apply_filter(self):
        if not hasattr(self, 'lst_books'):
            return
        query = self.ed_search.text().strip().lower()
        cat = self.cmb_cat.currentText()
        lang = self.cmb_lang.currentText()
        pdf_mode = self.cmb_pdf.currentText()
        txt_mode = self.cmb_text.currentText()
        self.lst_books.setUpdatesEnabled(False)
        try:
            for row in range(self.lst_books.count()):
                item = self.lst_books.item(row)
                visible = True
                if query and query not in item.data(Qt.UserRole + 1):
                    visible = False
                if visible and cat != 'All Categories' and cat not in item.data(Qt.UserRole + 5):
                    visible = False
                if visible and lang != 'All Languages' and item.data(Qt.UserRole + 4) != lang:
                    visible = False
                if visible and pdf_mode == 'Has PDF' and not item.data(Qt.UserRole + 3):
                    visible = False
                if visible and pdf_mode == 'No PDF' and item.data(Qt.UserRole + 3):
                    visible = False
                if visible and txt_mode == 'Has Text' and not item.data(Qt.UserRole + 2):
                    visible = False
                if visible and txt_mode == 'No Text' and item.data(Qt.UserRole + 2):
                    visible = False
                item.setHidden(not visible)
        finally:
            self.lst_books.setUpdatesEnabled(True)
        self._refresh_count()

    def _set_visible_checks(self, state):
        self.lst_books.blockSignals(True)
        try:
            for row in range(self.lst_books.count()):
                item = self.lst_books.item(row)
                if not item.isHidden():
                    item.setCheckState(state)
        finally:
            self.lst_books.blockSignals(False)
        self._refresh_count()

    def _invert_visible(self):
        self.lst_books.blockSignals(True)
        try:
            for row in range(self.lst_books.count()):
                item = self.lst_books.item(row)
                if not item.isHidden():
                    item.setCheckState(
                        Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked
                    )
        finally:
            self.lst_books.blockSignals(False)
        self._refresh_count()

    def _refresh_count(self, *_args):
        total = self.lst_books.count()
        checked = sum(
            1 for row in range(total) if self.lst_books.item(row).checkState() == Qt.Checked
        )
        visible = sum(1 for row in range(total) if not self.lst_books.item(row).isHidden())
        self.lbl_count.setText(f'{checked:,} of {total:,} selected | {visible:,} visible')

    def selected_ids(self):
        return {
            self.lst_books.item(row).data(Qt.UserRole)
            for row in range(self.lst_books.count())
            if self.lst_books.item(row).checkState() == Qt.Checked
        }


def make_kpi_card(title, initial='0'):
    card = QtWidgets.QFrame()
    card.setObjectName('Card')
    lay = QtWidgets.QVBoxLayout(card)
    lay.setContentsMargins(14, 12, 14, 12)
    lbl_title = QtWidgets.QLabel(title)
    lbl_title.setObjectName('KpiTitle')
    lbl_val = QtWidgets.QLabel(initial)
    lbl_val.setObjectName('KpiValue')
    lay.addWidget(lbl_title)
    lay.addWidget(lbl_val)
    return card, lbl_val


class MaktabaJibreelMainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Maktaba Jibreel Data Extract Software')
        self.resize(1440, 900)
        self.setMinimumSize(1160, 740)

        self.books = []
        self.filtered_books = []
        self.book_by_id = {}
        self.selected_book = None
        self.selected_book_pages = []
        self.selected_book_page_map = {}
        self.selected_book_toc_ids = []
        self.search_results = []
        self.pdf_preview_rows = []
        self.audit_issues = []
        self.pending_highlight = ''
        self.ce_selected_ids = set()

        self.cancel_event = threading.Event()
        self.active_runner = None
        self._detail_runners = set()
        self._detail_req_id = 0
        self.theme = 'light'
        self.reader_font_size = 13
        self._busy_active = False
        self._busy_return_index = 0
        self._task_start = 0.0
        self.last_scanned_dir = ''
        self.catalog_path = ''
        self.catalog_info = {}
        self.toc_in_memory = True

        self._load_settings()
        self._build_ui()
        self._apply_theme(self.theme)
        self._setup_shortcuts()
        if os.path.isdir(self.settings.get('input_dir', '')):
            self._show_busy(
                'Loading Library',
                f"Reading .mjbz catalogue from {self.settings['input_dir']} …",
            )
        QtCore.QTimer.singleShot(150, self.start_scan_library)

    def _default_pdf_dir(self):
        candidates = [
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', '..', 'PDF')),
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', '..', 'PDF')),
            os.path.abspath(os.path.join(SCRIPT_DIR, '..', 'PDF')),
        ]
        return next((p for p in candidates if os.path.isdir(p)), candidates[0])

    def _default_input_dir(self):
        """Find a sensible .mjbz library folder (works for the standalone .exe too)."""
        candidates = [
            SCRIPT_DIR,
            os.path.join(SCRIPT_DIR, 'books'),
            DEFAULT_MJBZ_DIR,
            os.path.join(DEFAULT_MJBZ_DIR, 'books'),
        ]
        for candidate in candidates:
            try:
                for entry in os.scandir(candidate):
                    if entry.is_file() and entry.name.endswith('.mjbz'):
                        return candidate
            except OSError:
                continue
        return DEFAULT_MJBZ_DIR

    def _load_settings(self):
        self.settings = {
            'input_dir': self._default_input_dir(),
            'output_dir': DEFAULT_OUTPUT_DIR,
            'pdf_dir': self._default_pdf_dir(),
            'workers': min(32, (os.cpu_count() or 4) * 2),
            'theme': 'light',
            'reader_font_size': 13,
            'pdf_keywords': 'فتاوی, فتوی, فقہ',
        }
        if os.path.isfile(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, encoding='utf-8') as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    self.settings.update(loaded)
            except Exception:
                pass
        self.theme = self.settings.get('theme', 'light')
        self.reader_font_size = int(self.settings.get('reader_font_size', 13))

    def _save_settings(self):
        data = {
            'input_dir': self.ed_input_dir.text().strip(),
            'output_dir': self.ed_output_dir.text().strip(),
            'pdf_dir': self.ed_pdf_dir.text().strip(),
            'workers': self.spn_workers.value(),
            'theme': self.theme,
            'reader_font_size': self.reader_font_size,
            'pdf_keywords': self.ed_pdf_keywords.text().strip(),
        }
        try:
            with open(SETTINGS_PATH, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def closeEvent(self, event):
        self._save_settings()
        if self.active_runner and self.active_runner.isRunning():
            self.cancel_event.set()
            self.active_runner.wait(1500)
        for r in list(self._detail_runners):
            if r.isRunning():
                r.wait(500)
        super().closeEvent(event)

    def _build_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        root_lay = QtWidgets.QHBoxLayout(central)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        sidebar = QtWidgets.QFrame()
        sidebar.setObjectName('Sidebar')
        sidebar.setFixedWidth(220)
        side_lay = QtWidgets.QVBoxLayout(sidebar)
        side_lay.setContentsMargins(12, 16, 12, 14)
        side_lay.setSpacing(6)

        lbl_brand = QtWidgets.QLabel('Maktaba Jibreel')
        lbl_brand.setObjectName('SidebarTitle')
        lbl_sub = QtWidgets.QLabel('Data Extraction Suite')
        lbl_sub.setObjectName('SidebarSub')
        side_lay.addWidget(lbl_brand)
        side_lay.addWidget(lbl_sub)
        side_lay.addSpacing(12)

        self.nav_buttons = []
        nav_items = [
            'Dashboard',
            'Library && Reader',
            'Category Tree',
            'Batch Exporter',
            'Custom Export',
            'HTML Builder',
            'PDF Manager',
            'Full-Text Search',
            'Audit && SQLite',
            'Logs && Reference',
        ]
        for idx, title in enumerate(nav_items):
            btn = QtWidgets.QPushButton(title)
            btn.setObjectName('NavBtn')
            btn.setProperty('active', idx == 0)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            side_lay.addWidget(btn)
            self.nav_buttons.append(btn)

        side_lay.addStretch(1)
        self.btn_theme = QtWidgets.QPushButton('Switch to Dark Theme')
        self.btn_theme.clicked.connect(self._toggle_theme)
        side_lay.addWidget(self.btn_theme)
        root_lay.addWidget(sidebar)

        main_area = QtWidgets.QWidget()
        main_lay = QtWidgets.QVBoxLayout(main_area)
        main_lay.setContentsMargins(14, 12, 14, 10)
        main_lay.setSpacing(10)

        top_bar = QtWidgets.QFrame()
        top_bar.setObjectName('TopBar')
        top_grid = QtWidgets.QGridLayout(top_bar)
        top_grid.setContentsMargins(12, 10, 12, 10)
        top_grid.setHorizontalSpacing(8)
        top_grid.setVerticalSpacing(6)

        self.ed_input_dir = QtWidgets.QLineEdit(self.settings['input_dir'])
        self.ed_input_dir.setToolTip('Folder containing the .mjbz book databases. Changing it starts a new scan automatically.')
        self.ed_input_dir.editingFinished.connect(self._maybe_rescan_input_dir)
        self.ed_output_dir = QtWidgets.QLineEdit(self.settings['output_dir'])
        self.ed_pdf_dir = QtWidgets.QLineEdit(self.settings['pdf_dir'])
        for ed in (self.ed_input_dir, self.ed_output_dir, self.ed_pdf_dir):
            ed.setCursorPosition(0)
        self.spn_workers = QtWidgets.QSpinBox()
        self.spn_workers.setRange(1, 64)
        self.spn_workers.setValue(int(self.settings['workers']))

        btn_in_browse = QtWidgets.QPushButton('Browse')
        btn_in_browse.setToolTip('Pick the .mjbz folder and load it immediately')
        btn_in_browse.clicked.connect(lambda: self._browse_folder(self.ed_input_dir, auto_scan=True))
        btn_out_browse = QtWidgets.QPushButton('Browse')
        btn_out_browse.clicked.connect(lambda: self._browse_folder(self.ed_output_dir))
        btn_out_open = QtWidgets.QPushButton('Open')
        btn_out_open.clicked.connect(self._open_output_folder)
        btn_pdf_browse = QtWidgets.QPushButton('Browse')
        btn_pdf_browse.clicked.connect(lambda: self._browse_folder(self.ed_pdf_dir))

        self.btn_scan = QtWidgets.QPushButton('Scan / Reload')
        self.btn_scan.setObjectName('PrimaryBtn')
        self.btn_scan.clicked.connect(self.start_scan_library)
        self.btn_cancel = QtWidgets.QPushButton('Cancel')
        self.btn_cancel.setObjectName('DangerBtn')
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_task)

        top_grid.addWidget(QtWidgets.QLabel('.mjbz Folder:'), 0, 0)
        top_grid.addWidget(self.ed_input_dir, 0, 1)
        top_grid.addWidget(btn_in_browse, 0, 2)
        top_grid.addWidget(QtWidgets.QLabel('Output Folder:'), 0, 3)
        top_grid.addWidget(self.ed_output_dir, 0, 4)
        top_grid.addWidget(btn_out_browse, 0, 5)
        top_grid.addWidget(btn_out_open, 0, 6)

        top_grid.addWidget(QtWidgets.QLabel('PDF Folder:'), 1, 0)
        top_grid.addWidget(self.ed_pdf_dir, 1, 1)
        top_grid.addWidget(btn_pdf_browse, 1, 2)
        top_grid.addWidget(QtWidgets.QLabel('Threads:'), 1, 3)

        ctrl_box = QtWidgets.QHBoxLayout()
        ctrl_box.addWidget(self.spn_workers)
        ctrl_box.addStretch(1)
        ctrl_box.addWidget(self.btn_scan)
        ctrl_box.addWidget(self.btn_cancel)
        top_grid.addLayout(ctrl_box, 1, 4, 1, 3)

        top_grid.setColumnStretch(1, 1)
        top_grid.setColumnStretch(4, 1)
        main_lay.addWidget(top_bar)

        self.stack = QtWidgets.QStackedWidget()
        self.stack.addWidget(self._build_page_dashboard())
        self.stack.addWidget(self._build_page_explorer())
        self.stack.addWidget(self._build_page_categories())
        self.stack.addWidget(self._build_page_batch())
        self.stack.addWidget(self._build_page_custom_export())
        self.stack.addWidget(self._build_page_html())
        self.stack.addWidget(self._build_page_pdf())
        self.stack.addWidget(self._build_page_search())
        self.stack.addWidget(self._build_page_audit_sql())
        self.stack.addWidget(self._build_page_logs())
        self.busy_page = self._build_busy_page()
        self.stack.addWidget(self.busy_page)
        main_lay.addWidget(self.stack, 1)

        bottom_bar = QtWidgets.QHBoxLayout()
        self.lbl_status = QtWidgets.QLabel('Ready')
        self.progress = QtWidgets.QProgressBar()
        self.progress.setFixedWidth(280)
        self.progress.setFormat('%p%')
        self.progress.setTextVisible(True)
        self.progress.setValue(0)
        bottom_bar.addWidget(self.lbl_status, 1)
        bottom_bar.addWidget(self.progress)
        main_lay.addLayout(bottom_bar)

        root_lay.addWidget(main_area, 1)

    def _build_page_dashboard(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        lay.setSpacing(12)

        kpi_grid = QtWidgets.QHBoxLayout()
        kpi_grid.setSpacing(10)
        self.kpi_cards = {}
        for key, label in [
            ('books', 'Total Books (.mjbz)'),
            ('pages', 'Total Pages'),
            ('headings', 'Indexed Headings'),
            ('categories', 'Unique Categories'),
            ('pdfs', 'Books w/ PDF Link'),
            ('texts', 'Books w/ Text Content'),
        ]:
            card, val_lbl = make_kpi_card(label)
            self.kpi_cards[key] = val_lbl
            kpi_grid.addWidget(card)
        lay.addLayout(kpi_grid)

        quick_box = QtWidgets.QGroupBox('Quick Actions')
        quick_lay = QtWidgets.QGridLayout(quick_box)
        quick_lay.setHorizontalSpacing(8)
        quick_lay.setVerticalSpacing(6)
        actions = [
            ('Export JSON Bundle (metadata + manifest)', self._quick_export_json),
            ('Export Excel CSVs', self._quick_export_csv),
            ('Custom Export (choose books && formats)', lambda: self._switch_page(4)),
            ('Open Library Explorer', lambda: self._switch_page(1)),
            ('Run Health Audit', self._quick_audit),
            ('Open Output Folder', self._open_output_folder),
        ]
        for idx, (label, handler) in enumerate(actions):
            btn = QtWidgets.QPushButton(label)
            if 'JSON' in label:
                btn.setObjectName('PrimaryBtn')
            btn.clicked.connect(handler)
            quick_lay.addWidget(btn, idx // 3, idx % 3)
        lay.addWidget(quick_box)

        cat_box = QtWidgets.QGroupBox('Library Catalogue Database')
        cat_lay = QtWidgets.QHBoxLayout(cat_box)
        self.lbl_catalog = QtWidgets.QLabel(
            'No catalogue yet — it is built automatically on the first scan and reused on every later start.'
        )
        self.lbl_catalog.setWordWrap(True)
        self.lbl_catalog.setTextInteractionFlags(Qt.TextSelectableByMouse)
        btn_cat_open = QtWidgets.QPushButton('Open Catalogue DB')
        btn_cat_open.setToolTip('Open the catalogue .sqlite file (books, categories, table of contents)')
        btn_cat_open.clicked.connect(self._open_catalog_db)
        btn_cat_rebuild = QtWidgets.QPushButton('Rebuild Catalogue')
        btn_cat_rebuild.setToolTip('Re-read every .mjbz file and refresh the catalogue')
        btn_cat_rebuild.clicked.connect(lambda: self.start_scan_library(rebuild_catalog=True))
        cat_lay.addWidget(self.lbl_catalog, 1)
        cat_lay.addWidget(btn_cat_open)
        cat_lay.addWidget(btn_cat_rebuild)
        lay.addWidget(cat_box)

        split = QtWidgets.QSplitter(Qt.Horizontal)
        self.tbl_dash_cats = self._make_readonly_table(['Category (Root / Leaf)', 'Books'])
        self.tbl_dash_authors = self._make_readonly_table(['Author', 'Books'])
        self.tbl_dash_langs = self._make_readonly_table(['Language', 'Books', 'With Text', 'With PDF'])
        for tbl, stretch_cols in [
            (self.tbl_dash_cats, (0,)),
            (self.tbl_dash_authors, (0,)),
            (self.tbl_dash_langs, (0,)),
        ]:
            header = tbl.horizontalHeader()
            header.setStretchLastSection(False)
            for col in stretch_cols:
                header.setSectionResizeMode(col, QtWidgets.QHeaderView.Stretch)

        for title, tbl in [
            ('Top Categories', self.tbl_dash_cats),
            ('Top Authors', self.tbl_dash_authors),
            ('Languages Breakdown', self.tbl_dash_langs),
        ]:
            box = QtWidgets.QGroupBox(title)
            b_lay = QtWidgets.QVBoxLayout(box)
            b_lay.addWidget(tbl)
            split.addWidget(box)

        lay.addWidget(split, 1)
        return page

    def _build_page_explorer(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        lay.setSpacing(8)

        flt = QtWidgets.QHBoxLayout()
        self.ed_filter_text = QtWidgets.QLineEdit()
        self.ed_filter_text.setPlaceholderText('Filter by ID, Title, Author, Publisher, Category, or PDF...')
        self.ed_filter_text.textChanged.connect(self.apply_book_filters)

        self.cmb_filter_cat = QtWidgets.QComboBox()
        self.cmb_filter_cat.setMinimumWidth(200)
        self.cmb_filter_cat.currentIndexChanged.connect(self.apply_book_filters)

        self.cmb_filter_lang = QtWidgets.QComboBox()
        self.cmb_filter_lang.currentIndexChanged.connect(self.apply_book_filters)

        self.cmb_filter_pdf = QtWidgets.QComboBox()
        self.cmb_filter_pdf.addItems(['PDF: All', 'Has PDF', 'No PDF'])
        self.cmb_filter_pdf.currentIndexChanged.connect(self.apply_book_filters)

        self.cmb_filter_text = QtWidgets.QComboBox()
        self.cmb_filter_text.addItems(['Text: All', 'Has Text', 'No Text'])
        self.cmb_filter_text.currentIndexChanged.connect(self.apply_book_filters)

        btn_reset = QtWidgets.QPushButton('Reset')
        btn_reset.clicked.connect(self._reset_explorer_filters)
        btn_export_sel = QtWidgets.QPushButton('Export Selected...')
        btn_export_sel.setToolTip('Send the highlighted books (Ctrl+click / Shift+click for many) to the Custom Export screen')
        btn_export_sel.clicked.connect(self._export_selected_books)
        self.lbl_explorer_count = QtWidgets.QLabel('0 books')

        flt.addWidget(self.ed_filter_text, 2)
        flt.addWidget(self.cmb_filter_cat, 1)
        flt.addWidget(self.cmb_filter_lang)
        flt.addWidget(self.cmb_filter_pdf)
        flt.addWidget(self.cmb_filter_text)
        flt.addWidget(btn_export_sel)
        flt.addWidget(btn_reset)
        flt.addWidget(self.lbl_explorer_count)
        lay.addLayout(flt)

        splitter = QtWidgets.QSplitter(Qt.Horizontal)

        self.book_model = BookTableModel()
        self.tbl_books = QtWidgets.QTableView()
        self.tbl_books.setModel(self.book_model)
        self.tbl_books.setSortingEnabled(True)
        self.tbl_books.setAlternatingRowColors(True)
        self.tbl_books.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_books.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.tbl_books.verticalHeader().setVisible(False)
        self.tbl_books.selectionModel().selectionChanged.connect(self._on_book_table_selected)
        hdr = self.tbl_books.horizontalHeader()
        for col, width in [(0, 58), (1, 220), (2, 150), (3, 190), (4, 58), (5, 68), (6, 165), (7, 48), (8, 48)]:
            hdr.resizeSection(col, width)
        splitter.addWidget(self.tbl_books)

        self.inspector_tabs = QtWidgets.QTabWidget()

        tab_info = QtWidgets.QWidget()
        info_lay = QtWidgets.QVBoxLayout(tab_info)
        self.tbl_info = self._make_readonly_table(['Field', 'Value'])
        self.tbl_info.horizontalHeader().resizeSection(0, 140)
        info_lay.addWidget(self.tbl_info, 1)

        info_btns = QtWidgets.QHBoxLayout()
        self.btn_open_pdf = QtWidgets.QPushButton('Open Linked PDF')
        self.btn_open_pdf.setObjectName('PrimaryBtn')
        self.btn_open_pdf.clicked.connect(self._open_selected_pdf)
        btn_exp_json = QtWidgets.QPushButton('Export JSON')
        btn_exp_json.clicked.connect(lambda: self._export_single_book('json'))
        btn_exp_html = QtWidgets.QPushButton('Export HTML')
        btn_exp_html.clicked.connect(lambda: self._export_single_book('html'))
        btn_exp_md = QtWidgets.QPushButton('Export MD')
        btn_exp_md.clicked.connect(lambda: self._export_single_book('md'))
        btn_exp_txt = QtWidgets.QPushButton('Export TXT')
        btn_exp_txt.clicked.connect(lambda: self._export_single_book('txt'))
        for b in (self.btn_open_pdf, btn_exp_json, btn_exp_html, btn_exp_md, btn_exp_txt):
            info_btns.addWidget(b)
        info_lay.addLayout(info_btns)
        self.inspector_tabs.addTab(tab_info, 'Details')

        tab_toc = QtWidgets.QWidget()
        toc_lay = QtWidgets.QVBoxLayout(tab_toc)
        toc_top = QtWidgets.QHBoxLayout()
        self.ed_toc_filter = QtWidgets.QLineEdit()
        self.ed_toc_filter.setPlaceholderText('Filter headings in this book...')
        self.ed_toc_filter.textChanged.connect(self._refresh_toc_tree)
        btn_exp_all = QtWidgets.QPushButton('Expand')
        btn_exp_all.clicked.connect(lambda: self.tree_toc.expandAll())
        btn_col_all = QtWidgets.QPushButton('Collapse')
        btn_col_all.clicked.connect(lambda: self.tree_toc.collapseAll())
        toc_top.addWidget(self.ed_toc_filter, 1)
        toc_top.addWidget(btn_exp_all)
        toc_top.addWidget(btn_col_all)
        toc_lay.addLayout(toc_top)

        self.tree_toc = QtWidgets.QTreeWidget()
        self.tree_toc.setHeaderLabels(['Heading', 'Page', 'PDF Anchor'])
        self.tree_toc.setAlternatingRowColors(True)
        self.tree_toc.header().resizeSection(0, 270)
        self.tree_toc.header().resizeSection(1, 55)
        self.tree_toc.itemDoubleClicked.connect(self._on_toc_item_activated)
        toc_lay.addWidget(self.tree_toc, 1)
        self.inspector_tabs.addTab(tab_toc, 'Table of Contents')

        tab_reader = QtWidgets.QWidget()
        r_lay = QtWidgets.QVBoxLayout(tab_reader)
        r_bar = QtWidgets.QHBoxLayout()
        btn_prev = QtWidgets.QPushButton('< Prev')
        btn_prev.clicked.connect(self._reader_prev)
        self.spn_page = QtWidgets.QSpinBox()
        self.spn_page.setRange(1, 99999)
        self.spn_page.valueChanged.connect(self._reader_show_page)
        btn_next = QtWidgets.QPushButton('Next >')
        btn_next.clicked.connect(self._reader_next)
        btn_rtl = QtWidgets.QPushButton('RTL/LTR')
        btn_rtl.clicked.connect(self._reader_toggle_dir)
        btn_zoom_out = QtWidgets.QPushButton('A-')
        btn_zoom_out.clicked.connect(lambda: self._reader_zoom(-1))
        btn_zoom_in = QtWidgets.QPushButton('A+')
        btn_zoom_in.clicked.connect(lambda: self._reader_zoom(1))
        btn_copy_page = QtWidgets.QPushButton('Copy')
        btn_copy_page.clicked.connect(self._reader_copy)
        self.lbl_reader_pages = QtWidgets.QLabel('0 pages')
        for w in (btn_prev, QtWidgets.QLabel('Page:'), self.spn_page, btn_next, btn_rtl, btn_zoom_out, btn_zoom_in, btn_copy_page):
            r_bar.addWidget(w)
        r_bar.addStretch(1)
        r_bar.addWidget(self.lbl_reader_pages)
        r_lay.addLayout(r_bar)

        self.txt_reader = QtWidgets.QTextEdit()
        self.txt_reader.setReadOnly(True)
        self.txt_reader.setLayoutDirection(Qt.RightToLeft)
        self.txt_reader.setFont(QtGui.QFont('Segoe UI', self.reader_font_size))
        r_lay.addWidget(self.txt_reader, 1)
        self.inspector_tabs.addTab(tab_reader, 'Page Reader')

        splitter.addWidget(self.inspector_tabs)
        splitter.setSizes([760, 480])
        lay.addWidget(splitter, 1)
        return page

    def _build_page_categories(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        top = QtWidgets.QHBoxLayout()
        self.ed_cat_search = QtWidgets.QLineEdit()
        self.ed_cat_search.setPlaceholderText('Filter category tree...')
        self.ed_cat_search.textChanged.connect(self._filter_category_tree)
        btn_e = QtWidgets.QPushButton('Expand All')
        btn_e.clicked.connect(lambda: self.tree_categories.expandAll())
        btn_c = QtWidgets.QPushButton('Collapse All')
        btn_c.clicked.connect(lambda: self.tree_categories.collapseAll())
        top.addWidget(self.ed_cat_search, 1)
        top.addWidget(btn_e)
        top.addWidget(btn_c)
        lay.addLayout(top)

        split = QtWidgets.QSplitter(Qt.Horizontal)
        self.tree_categories = QtWidgets.QTreeWidget()
        self.tree_categories.setHeaderLabels(['Category Hierarchy', 'Books'])
        self.tree_categories.setAlternatingRowColors(True)
        self.tree_categories.header().resizeSection(0, 360)
        self.tree_categories.itemSelectionChanged.connect(self._on_category_tree_selected)
        split.addWidget(self.tree_categories)

        self.tbl_cat_books = self._make_readonly_table(['ID', 'Book Title', 'Author', 'Pages', 'Headings', 'PDF'])
        self.tbl_cat_books.itemDoubleClicked.connect(self._on_cat_book_double_click)
        split.addWidget(self.tbl_cat_books)
        split.setSizes([450, 700])
        lay.addWidget(split, 1)
        return page

    def _build_page_batch(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)

        grp_fmt = QtWidgets.QGroupBox('Output Formats')
        f_lay = QtWidgets.QVBoxLayout(grp_fmt)
        self.chk_metadata = QtWidgets.QCheckBox('metadata.json — Full book details, raw_information && table of contents')
        self.chk_metadata.setChecked(True)
        self.chk_manifest = QtWidgets.QCheckBox('manifest.json — Dataset summary, unique categories && book index')
        self.chk_manifest.setChecked(True)
        self.chk_jsonl = QtWidgets.QCheckBox('books.jsonl — Streaming JSON Lines (1 book per line, ideal for LLM/RAG)')
        self.chk_csv = QtWidgets.QCheckBox('books_summary.csv && toc_index.csv — Excel-compatible UTF-8 BOM CSVs')
        self.chk_csv.setChecked(True)
        self.chk_md_books = QtWidgets.QCheckBox('Markdown Books (md_books/*.md) — Full page text organized by category')
        self.chk_txt_books = QtWidgets.QCheckBox('Plain Text Books (txt_books/*.txt) — Full page text organized by category')
        for w in (self.chk_metadata, self.chk_manifest, self.chk_jsonl, self.chk_csv, self.chk_md_books, self.chk_txt_books):
            f_lay.addWidget(w)
        lay.addWidget(grp_fmt)

        grp_opt = QtWidgets.QGroupBox('Extraction Options && Filters')
        o_lay = QtWidgets.QVBoxLayout(grp_opt)
        self.chk_inc_content = QtWidgets.QCheckBox('Include full SQLite Content pages inside metadata.json / books.jsonl')
        self.chk_inc_toc_ids = QtWidgets.QCheckBox('Include hierarchical TOC IDs (title_id, parent_id, sort_key)')
        self.chk_compact = QtWidgets.QCheckBox('Compact JSON (minified without indentation — faster && smaller)')
        self.chk_use_filtered = QtWidgets.QCheckBox('Export only books currently filtered in Library && Reader')
        self.chk_skip_empty_txt = QtWidgets.QCheckBox('Skip PDF-only books with empty Content text when exporting MD/TXT')
        self.chk_skip_empty_txt.setChecked(True)
        self.chk_nested_txt = QtWidgets.QCheckBox('Organize MD/TXT book exports into nested category folders')
        self.chk_nested_txt.setChecked(True)
        for w in (self.chk_inc_content, self.chk_inc_toc_ids, self.chk_compact, self.chk_use_filtered, self.chk_skip_empty_txt, self.chk_nested_txt):
            o_lay.addWidget(w)

        kw_row = QtWidgets.QHBoxLayout()
        kw_row.addWidget(QtWidgets.QLabel('Optional Keyword Filter (comma-separated):'))
        self.ed_batch_kw = QtWidgets.QLineEdit()
        kw_row.addWidget(self.ed_batch_kw, 1)
        o_lay.addLayout(kw_row)
        lay.addWidget(grp_opt)

        btn_run = QtWidgets.QPushButton('Run Batch Extraction')
        btn_run.setObjectName('PrimaryBtn')
        btn_run.clicked.connect(self.start_batch_export)
        lay.addWidget(btn_run, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return page

    def _build_page_custom_export(self):
        page = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(page)
        outer.setSpacing(8)

        header = QtWidgets.QLabel(
            'Build your own export: choose the exact books, the exact data sections/fields, and one or '
            'more output formats. Missing optional dependencies are detected automatically.'
        )
        header.setWordWrap(True)
        outer.addWidget(header)

        split = QtWidgets.QSplitter(Qt.Horizontal)

        # ------------------------------------------------------------------
        # Left column: books + data selection
        # ------------------------------------------------------------------
        left = QtWidgets.QWidget()
        l_lay = QtWidgets.QVBoxLayout(left)
        l_lay.setContentsMargins(0, 0, 0, 0)
        l_lay.setSpacing(10)

        grp_books = QtWidgets.QGroupBox('1. Choose Which Books to Extract')
        b_lay = QtWidgets.QVBoxLayout(grp_books)
        self.rb_ce_all = QtWidgets.QRadioButton('All books in the loaded library')
        self.rb_ce_filtered = QtWidgets.QRadioButton('Only books matching the current Library && Reader filters')
        self.rb_ce_selected = QtWidgets.QRadioButton('Only the books I pick manually')
        self.rb_ce_all.setChecked(True)
        for rb in (self.rb_ce_all, self.rb_ce_filtered, self.rb_ce_selected):
            rb.toggled.connect(self._ce_update_summary)
            b_lay.addWidget(rb)

        pick_row = QtWidgets.QHBoxLayout()
        self.btn_ce_choose = QtWidgets.QPushButton('Choose Books...')
        self.btn_ce_choose.clicked.connect(self._ce_choose_books)
        self.lbl_ce_selected = QtWidgets.QLabel('0 manually selected')
        pick_row.addWidget(self.btn_ce_choose)
        pick_row.addWidget(self.lbl_ce_selected)
        pick_row.addStretch(1)
        b_lay.addLayout(pick_row)

        self.lbl_ce_summary = QtWidgets.QLabel('')
        self.lbl_ce_summary.setWordWrap(True)
        b_lay.addWidget(self.lbl_ce_summary)
        l_lay.addWidget(grp_books)

        grp_data = QtWidgets.QGroupBox('2. Choose Which Data to Extract')
        d_lay = QtWidgets.QVBoxLayout(grp_data)
        self.ce_section_checks = {}
        for key, label, default in mjx.SECTIONS:
            chk = QtWidgets.QCheckBox(label)
            chk.setChecked(default)
            chk.toggled.connect(self._ce_update_summary)
            self.ce_section_checks[key] = chk
            d_lay.addWidget(chk)

        d_lay.addWidget(QtWidgets.QLabel('Metadata fields (used by JSON / CSV / Excel / SQLite / XML / YAML / Parquet):'))
        self.ce_field_list = QtWidgets.QListWidget()
        self.ce_field_list.setMaximumHeight(210)
        self.ce_field_list.setAlternatingRowColors(True)
        for key, label, default in mjx.FIELD_DEFS:
            item = QtWidgets.QListWidgetItem(f'{label}   ({key})')
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if default else Qt.Unchecked)
            item.setData(Qt.UserRole, key)
            self.ce_field_list.addItem(item)
        d_lay.addWidget(self.ce_field_list)

        f_btns = QtWidgets.QHBoxLayout()
        for label, mode in [('Select All', 'all'), ('Defaults', 'default'), ('None', 'none')]:
            b = QtWidgets.QPushButton(label)
            b.clicked.connect(lambda _=False, m=mode: self._ce_set_fields(m))
            f_btns.addWidget(b)
        f_btns.addStretch(1)
        d_lay.addLayout(f_btns)

        self.chk_ce_internal = QtWidgets.QCheckBox(
            'Include internal fields (file path, has_text, TOC TitleIDs, plain text layer)'
        )
        d_lay.addWidget(self.chk_ce_internal)
        l_lay.addWidget(grp_data)
        l_lay.addStretch(1)

        # ------------------------------------------------------------------
        # Right column: formats + options + run
        # ------------------------------------------------------------------
        right = QtWidgets.QWidget()
        r_lay = QtWidgets.QVBoxLayout(right)
        r_lay.setContentsMargins(0, 0, 0, 0)
        r_lay.setSpacing(10)

        grp_fmt = QtWidgets.QGroupBox('3. Choose Output Format(s)')
        fmt_lay = QtWidgets.QVBoxLayout(grp_fmt)
        self.ce_format_list = QtWidgets.QListWidget()
        self.ce_format_list.setAlternatingRowColors(True)
        for fid, label, ext, _dep, desc in mjx.FORMATS:
            missing = mjx.missing_dependency(fid)
            item = QtWidgets.QListWidgetItem(f'{label}   (.{ext})')
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if fid in ('json', 'csv') else Qt.Unchecked)
            item.setData(Qt.UserRole, fid)
            tip = desc
            if missing:
                tip += f'\n\nNot available: install "{missing}" (pip install {missing})'
                item.setForeground(QtGui.QBrush(QtGui.QColor('#b91c1c')))
            else:
                tip += '\n\nReady to use.'
            item.setToolTip(tip)
            self.ce_format_list.addItem(item)
        r_lay.addWidget(self.ce_format_list)

        fmt_btns = QtWidgets.QHBoxLayout()
        for label, mode in [('All Available', 'all'), ('Core (JSON+CSV)', 'core'), ('None', 'none')]:
            b = QtWidgets.QPushButton(label)
            b.clicked.connect(lambda _=False, m=mode: self._ce_set_formats(m))
            fmt_btns.addWidget(b)
        fmt_btns.addStretch(1)
        r_lay.addLayout(fmt_btns)

        grp_opt = QtWidgets.QGroupBox('4. Output Options')
        grid = QtWidgets.QGridLayout(grp_opt)
        self.ed_ce_subdir = QtWidgets.QLineEdit('mj_export')
        self.ed_ce_subdir.textChanged.connect(self._ce_update_output_label)
        self.chk_ce_per_book = QtWidgets.QCheckBox('One file per book (JSON / HTML)')
        self.chk_ce_compact = QtWidgets.QCheckBox('Compact / minified JSON')
        self.chk_ce_nested = QtWidgets.QCheckBox('Nest MD / TXT folders by category')
        self.chk_ce_nested.setChecked(True)
        self.chk_ce_overwrite = QtWidgets.QCheckBox('Overwrite existing output files')
        self.chk_ce_overwrite.setChecked(True)

        grid.addWidget(QtWidgets.QLabel('Subfolder inside Output Folder:'), 0, 0)
        grid.addWidget(self.ed_ce_subdir, 0, 1)
        grid.addWidget(self.chk_ce_per_book, 1, 0, 1, 2)
        grid.addWidget(self.chk_ce_compact, 2, 0, 1, 2)
        grid.addWidget(self.chk_ce_nested, 3, 0, 1, 2)
        grid.addWidget(self.chk_ce_overwrite, 4, 0, 1, 2)
        grid.setColumnStretch(1, 1)
        r_lay.addWidget(grp_opt)

        self.btn_ce_run = QtWidgets.QPushButton('Run Custom Export')
        self.btn_ce_run.setObjectName('PrimaryBtn')
        self.btn_ce_run.clicked.connect(self.start_custom_export)
        self.btn_ce_open = QtWidgets.QPushButton('Open Output Folder')
        self.btn_ce_open.clicked.connect(self._ce_open_output)
        run_row = QtWidgets.QHBoxLayout()
        run_row.addWidget(self.btn_ce_run)
        run_row.addWidget(self.btn_ce_open)
        run_row.addStretch(1)
        r_lay.addLayout(run_row)

        self.lbl_ce_output = QtWidgets.QLabel('')
        self.lbl_ce_output.setWordWrap(True)
        r_lay.addWidget(self.lbl_ce_output)
        r_lay.addStretch(1)

        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([700, 720])
        outer.addWidget(split, 1)

        self.ed_output_dir.textChanged.connect(self._ce_update_output_label)
        self._ce_update_summary()
        return page

    # ------------------------------------------------------------------
    # Custom Export helpers
    # ------------------------------------------------------------------
    def _ce_checked_fields(self):
        return {
            self.ce_field_list.item(row).data(Qt.UserRole)
            for row in range(self.ce_field_list.count())
            if self.ce_field_list.item(row).checkState() == Qt.Checked
        }

    def _ce_set_fields(self, mode):
        for row in range(self.ce_field_list.count()):
            item = self.ce_field_list.item(row)
            key = item.data(Qt.UserRole)
            if mode == 'all':
                item.setCheckState(Qt.Checked)
            elif mode == 'none':
                item.setCheckState(Qt.Unchecked)
            else:
                default = dict((k, d) for k, _l, d in mjx.FIELD_DEFS)[key]
                item.setCheckState(Qt.Checked if default else Qt.Unchecked)

    def _ce_set_formats(self, mode):
        for row in range(self.ce_format_list.count()):
            item = self.ce_format_list.item(row)
            fid = item.data(Qt.UserRole)
            if mode == 'all':
                item.setCheckState(Qt.Unchecked if mjx.missing_dependency(fid) else Qt.Checked)
            elif mode == 'core':
                item.setCheckState(Qt.Checked if fid in ('json', 'csv') else Qt.Unchecked)
            else:
                item.setCheckState(Qt.Unchecked)

    def _ce_checked_formats(self):
        found = []
        for row in range(self.ce_format_list.count()):
            item = self.ce_format_list.item(row)
            if item.checkState() == Qt.Checked:
                found.append(item.data(Qt.UserRole))
        return found

    def _ce_books(self):
        if self.rb_ce_filtered.isChecked():
            return list(self.filtered_books)
        if self.rb_ce_selected.isChecked():
            return [b for b in self.books if b.get('book_id') in self.ce_selected_ids]
        return list(self.books)

    def _ce_update_output_label(self, *_args):
        if not hasattr(self, 'lbl_ce_output'):
            return
        base = self.ed_output_dir.text().strip() or SCRIPT_DIR
        sub = self.ed_ce_subdir.text().strip()
        target = os.path.join(base, sub) if sub else base
        self.lbl_ce_output.setText(f'Output folder: {target}')

    def _ce_update_summary(self, *_args):
        if not hasattr(self, 'lbl_ce_summary'):
            return
        books = self._ce_books()
        if self.rb_ce_filtered.isChecked():
            scope = 'current Library filters'
        elif self.rb_ce_selected.isChecked():
            scope = 'manual selection'
        else:
            scope = 'whole library'
        self.lbl_ce_summary.setText(f'Scope: {scope} \u2192 {len(books):,} book(s) will be exported.')
        self.lbl_ce_selected.setText(f'{len(self.ce_selected_ids):,} manually selected')
        if hasattr(self, 'ce_field_list'):
            self.ce_field_list.setEnabled(self.ce_section_checks['information'].isChecked())
        self._ce_update_output_label()

    def _ce_choose_books(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        dlg = BookPickerDialog(self.books, self.ce_selected_ids, self)
        if dlg.exec() == QtWidgets.QDialog.Accepted:
            self.ce_selected_ids = dlg.selected_ids()
            if self.ce_selected_ids:
                self.rb_ce_selected.setChecked(True)
            self._ce_update_summary()
            self._log(f'Custom Export: {len(self.ce_selected_ids):,} book(s) checked in the book picker.')

    def _ce_open_output(self):
        base = self.ed_output_dir.text().strip() or SCRIPT_DIR
        sub = self.ed_ce_subdir.text().strip()
        target = os.path.join(base, sub) if sub else base
        os.makedirs(target, exist_ok=True)
        self._open_path(target)

    def _export_selected_books(self):
        indexes = self.tbl_books.selectionModel().selectedRows()
        ids = set()
        for index in indexes:
            book = self.book_model.book_at(index.row())
            if book:
                ids.add(book.get('book_id'))
        if not ids:
            QtWidgets.QMessageBox.information(
                self, 'Nothing Selected',
                'Select one or more books in the table (Ctrl+click / Shift+click) first.'
            )
            return
        self.ce_selected_ids = ids
        self.rb_ce_selected.setChecked(True)
        self._ce_update_summary()
        self._switch_page(4)
        self._log(f'Custom Export staged with {len(ids):,} book(s) from the Library table selection.')

    def start_custom_export(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        books = self._ce_books()
        if not books:
            QtWidgets.QMessageBox.warning(
                self, 'No Books', 'The current scope contains no books. Pick another scope or choose books.'
            )
            return

        sections = {k for k, chk in self.ce_section_checks.items() if chk.isChecked()}
        if not sections:
            QtWidgets.QMessageBox.warning(self, 'No Data Selected', 'Select at least one data section to extract.')
            return

        fields = self._ce_checked_fields()
        if 'information' in sections and not fields:
            QtWidgets.QMessageBox.warning(
                self, 'No Fields Selected', 'Pick at least one metadata field (or uncheck the Information section).'
            )
            return

        formats = self._ce_checked_formats()
        if not formats:
            QtWidgets.QMessageBox.warning(self, 'No Format Selected', 'Select at least one output format.')
            return

        unavailable = [(f, mjx.missing_dependency(f)) for f in formats if mjx.missing_dependency(f)]
        usable = [f for f in formats if f not in {u[0] for u in unavailable}]
        if not usable:
            detail = ', '.join(f'{f.upper()} needs {dep}' for f, dep in unavailable)
            QtWidgets.QMessageBox.warning(
                self, 'Dependencies Missing',
                f'None of the selected formats can run yet.\n\n{detail}\n\n'
                f'Install them with: pip install ' + ' '.join(sorted({dep for _f, dep in unavailable}))
            )
            return
        if unavailable:
            detail = '\n'.join(f'- {f.upper()} needs "{dep}" (pip install {dep})' for f, dep in unavailable)
            answer = QtWidgets.QMessageBox.question(
                self, 'Some Formats Unavailable',
                f'These selected formats will be skipped because a package is missing:\n\n{detail}\n\n'
                f'Continue with the remaining {len(usable)} format(s)?',
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            )
            if answer != QtWidgets.QMessageBox.Yes:
                return
            formats = usable

        opts = mjx.ExportOptions(
            output_dir=self.ed_output_dir.text().strip() or SCRIPT_DIR,
            subfolder=self.ed_ce_subdir.text().strip(),
            sections=sections,
            fields=fields,
            formats=set(formats),
            include_internal=self.chk_ce_internal.isChecked(),
            one_file_per_book=self.chk_ce_per_book.isChecked(),
            compact=self.chk_ce_compact.isChecked(),
            nested_folders=self.chk_ce_nested.isChecked(),
            overwrite=self.chk_ce_overwrite.isChecked(),
        )
        snapshot = list(books)

        def job(emit_prog):
            if 'table_of_contents' in opts.sections and self.catalog_path and not self.toc_in_memory:
                mj_catalog.attach_toc(
                    snapshot,
                    self.catalog_path,
                    progress_cb=lambda d, tot, msg: emit_prog(d, tot, msg),
                    cancel_event=self.cancel_event,
                )
            return mjx.run_export(
                snapshot, opts, progress_cb=emit_prog, cancel_event=self.cancel_event
            )

        self._save_settings()
        self._run_task('Custom Export', job, self._on_custom_export_done)

    def _on_custom_export_done(self, summary):
        files = summary.get('files', [])
        names = [os.path.basename(p.rstrip('\\/')) or p for p in files]
        lines = [
            f"{summary['books']:,} book(s) exported in {summary['elapsed']:.2f}s",
            f"Output: {summary['output_dir']}",
        ]
        if names:
            preview = ', '.join(names[:12])
            if len(names) > 12:
                preview += f' (+{len(names) - 12} more)'
            lines.append(f'Files: {preview}')
        for warn in summary.get('warnings', []):
            lines.append(f'WARNING: {warn}')
            self._log(f'WARNING: {warn}')
        for err in summary.get('errors', []):
            lines.append(f'ERROR: {err}')
            self._log(f'ERROR: {err}')
        if summary.get('cancelled'):
            lines.append('Export was cancelled before all formats finished.')

        msg = '\n'.join(lines)
        self._set_busy(False, 'Custom export finished')
        self._log(f"Custom export finished: {summary['books']:,} books, {len(files)} artefact(s) -> {summary['output_dir']}")
        QtWidgets.QMessageBox.information(self, 'Custom Export Complete', msg)

    def _build_page_html(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        grp = QtWidgets.QGroupBox('HTML Folder Tree Settings')
        g = QtWidgets.QFormLayout(grp)

        self.ed_html_subdir = QtWidgets.QLineEdit('html_output')
        self.ed_html_pdf_base = QtWidgets.QLineEdit('../PDF/')
        self.cmb_html_style = QtWidgets.QComboBox()
        self.cmb_html_style.addItems(['styled', 'with_book_page', 'simple'])
        self.ed_html_kw = QtWidgets.QLineEdit()
        self.chk_html_nested = QtWidgets.QCheckBox('Organize HTML files into nested Category subfolders')
        self.chk_html_nested.setChecked(True)
        self.chk_html_no_pdf = QtWidgets.QCheckBox('Include books without PDF filename or category')

        g.addRow('Output Subfolder Name:', self.ed_html_subdir)
        g.addRow('PDF Relative Base Path:', self.ed_html_pdf_base)
        g.addRow('HTML Link Style:', self.cmb_html_style)
        g.addRow('Optional Keyword Filter:', self.ed_html_kw)
        g.addRow('', self.chk_html_nested)
        g.addRow('', self.chk_html_no_pdf)
        lay.addWidget(grp)

        btn = QtWidgets.QPushButton('Generate HTML Files')
        btn.setObjectName('PrimaryBtn')
        btn.clicked.connect(self.start_html_export)
        lay.addWidget(btn, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return page

    def _build_page_pdf(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)

        grp = QtWidgets.QGroupBox('PDF Filter && Copy Rules')
        grid = QtWidgets.QGridLayout(grp)
        self.ed_pdf_keywords = QtWidgets.QLineEdit(self.settings['pdf_keywords'])
        self.cmb_pdf_scope = QtWidgets.QComboBox()
        self.cmb_pdf_scope.addItems(['categories', 'title', 'author', 'all'])
        self.ed_pdf_dest = QtWidgets.QLineEdit('fatawa and fiqh books only')
        self.chk_pdf_all = QtWidgets.QCheckBox('Match ALL keywords (AND)')
        self.chk_pdf_org = QtWidgets.QCheckBox('Organize into category subfolders')
        self.chk_pdf_overwrite = QtWidgets.QCheckBox('Overwrite existing PDFs')
        self.chk_pdf_overwrite.setChecked(True)

        grid.addWidget(QtWidgets.QLabel('Keywords (comma-separated):'), 0, 0)
        grid.addWidget(self.ed_pdf_keywords, 0, 1)
        grid.addWidget(QtWidgets.QLabel('Scope:'), 0, 2)
        grid.addWidget(self.cmb_pdf_scope, 0, 3)
        grid.addWidget(QtWidgets.QLabel('Destination Subfolder:'), 1, 0)
        grid.addWidget(self.ed_pdf_dest, 1, 1)

        opts = QtWidgets.QHBoxLayout()
        opts.addWidget(self.chk_pdf_all)
        opts.addWidget(self.chk_pdf_org)
        opts.addWidget(self.chk_pdf_overwrite)
        grid.addLayout(opts, 1, 2, 1, 2)
        grid.setColumnStretch(1, 1)
        lay.addWidget(grp)

        bar = QtWidgets.QHBoxLayout()
        btn_prev = QtWidgets.QPushButton('Preview Matching PDFs')
        btn_prev.clicked.connect(self.start_pdf_preview)
        btn_copy = QtWidgets.QPushButton('Copy Matching PDFs')
        btn_copy.setObjectName('PrimaryBtn')
        btn_copy.clicked.connect(self.start_pdf_copy)
        self.cmb_pdf_status_flt = QtWidgets.QComboBox()
        self.cmb_pdf_status_flt.addItems(['All Statuses', 'Found', 'Missing on Disk', 'No PDF Field'])
        self.cmb_pdf_status_flt.currentIndexChanged.connect(self._render_pdf_preview_table)
        self.lbl_pdf_summary = QtWidgets.QLabel('No preview loaded')
        bar.addWidget(btn_prev)
        bar.addWidget(btn_copy)
        bar.addWidget(self.cmb_pdf_status_flt)
        bar.addStretch(1)
        bar.addWidget(self.lbl_pdf_summary)
        lay.addLayout(bar)

        self.tbl_pdf = self._make_readonly_table(['ID', 'Book Title', 'Category Path', 'PDF Filename', 'Status'])
        self.tbl_pdf.itemDoubleClicked.connect(self._on_pdf_row_double_click)
        lay.addWidget(self.tbl_pdf, 1)
        return page

    def _build_page_search(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)

        grp = QtWidgets.QGroupBox('Search Library')
        g = QtWidgets.QGridLayout(grp)
        self.ed_search_q = QtWidgets.QLineEdit()
        self.ed_search_q.setPlaceholderText('Enter Urdu, Arabic, or English query...')
        self.ed_search_q.returnPressed.connect(self.start_search)
        self.cmb_search_mode = QtWidgets.QComboBox()
        self.cmb_search_mode.addItems(['TOC Headings (Instant)', 'Full Page Content (Multi-Threaded)'])
        self.cmb_search_cat = QtWidgets.QComboBox()
        self.chk_search_case = QtWidgets.QCheckBox('Case sensitive')
        self.chk_search_regex = QtWidgets.QCheckBox('Regex')
        self.spn_search_limit = QtWidgets.QSpinBox()
        self.spn_search_limit.setRange(50, 10000)
        self.spn_search_limit.setSingleStep(100)
        self.spn_search_limit.setValue(500)

        g.addWidget(QtWidgets.QLabel('Query:'), 0, 0)
        g.addWidget(self.ed_search_q, 0, 1)
        g.addWidget(QtWidgets.QLabel('Mode:'), 0, 2)
        g.addWidget(self.cmb_search_mode, 0, 3)
        g.addWidget(QtWidgets.QLabel('Category:'), 1, 0)
        g.addWidget(self.cmb_search_cat, 1, 1)
        opts = QtWidgets.QHBoxLayout()
        opts.addWidget(self.chk_search_case)
        opts.addWidget(self.chk_search_regex)
        opts.addWidget(QtWidgets.QLabel('Max:'))
        opts.addWidget(self.spn_search_limit)
        g.addLayout(opts, 1, 2, 1, 2)
        g.setColumnStretch(1, 1)
        lay.addWidget(grp)

        bar = QtWidgets.QHBoxLayout()
        btn_go = QtWidgets.QPushButton('Run Search')
        btn_go.setObjectName('PrimaryBtn')
        btn_go.clicked.connect(self.start_search)
        btn_csv = QtWidgets.QPushButton('Export CSV')
        btn_csv.clicked.connect(lambda: self._export_search_results('csv'))
        btn_json = QtWidgets.QPushButton('Export JSON')
        btn_json.clicked.connect(lambda: self._export_search_results('json'))
        self.lbl_search_count = QtWidgets.QLabel('0 matches')
        bar.addWidget(btn_go)
        bar.addWidget(btn_csv)
        bar.addWidget(btn_json)
        bar.addStretch(1)
        bar.addWidget(self.lbl_search_count)
        lay.addLayout(bar)

        self.tbl_search = self._make_readonly_table(['ID', 'Book Title', 'Category', 'Page', 'Matched Heading / Snippet', 'PDF Anchor'])
        self.tbl_search.horizontalHeader().resizeSection(4, 420)
        self.tbl_search.itemDoubleClicked.connect(self._on_search_double_click)
        lay.addWidget(self.tbl_search, 1)
        return page

    def _build_page_audit_sql(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        tabs = QtWidgets.QTabWidget()

        tab_audit = QtWidgets.QWidget()
        a_lay = QtWidgets.QVBoxLayout(tab_audit)
        a_bar = QtWidgets.QHBoxLayout()
        btn_run_audit = QtWidgets.QPushButton('Run Library Health Audit')
        btn_run_audit.setObjectName('PrimaryBtn')
        btn_run_audit.clicked.connect(self.run_health_audit)
        self.cmb_audit_filter = QtWidgets.QComboBox()
        self.cmb_audit_filter.addItems(['All Issue Types'])
        self.cmb_audit_filter.currentIndexChanged.connect(self._render_audit_table)
        btn_exp_audit_csv = QtWidgets.QPushButton('Export Audit CSV')
        btn_exp_audit_csv.clicked.connect(lambda: self._export_audit('csv'))
        btn_exp_audit_json = QtWidgets.QPushButton('Export Audit JSON')
        btn_exp_audit_json.clicked.connect(lambda: self._export_audit('json'))
        self.lbl_audit_summary = QtWidgets.QLabel('Run audit to inspect missing PDFs, empty TOCs, duplicates && text coverage')
        a_bar.addWidget(btn_run_audit)
        a_bar.addWidget(self.cmb_audit_filter)
        a_bar.addWidget(btn_exp_audit_csv)
        a_bar.addWidget(btn_exp_audit_json)
        a_bar.addStretch(1)
        a_bar.addWidget(self.lbl_audit_summary)
        a_lay.addLayout(a_bar)

        self.tbl_audit = self._make_readonly_table(['Book ID', 'Book Title', 'Issue Type', 'Details'])
        self.tbl_audit.horizontalHeader().resizeSection(1, 280)
        self.tbl_audit.horizontalHeader().resizeSection(3, 360)
        self.tbl_audit.itemDoubleClicked.connect(self._on_audit_double_click)
        a_lay.addWidget(self.tbl_audit, 1)
        tabs.addTab(tab_audit, 'Health && Integrity Auditor')

        tab_sql = QtWidgets.QWidget()
        s_lay = QtWidgets.QVBoxLayout(tab_sql)
        s_top = QtWidgets.QHBoxLayout()
        self.ed_sql_db = QtWidgets.QLineEdit()
        self.ed_sql_db.setPlaceholderText('Select a .mjbz database path or double-click a book...')
        btn_sql_pick = QtWidgets.QPushButton('Browse .mjbz')
        btn_sql_pick.clicked.connect(self._browse_sql_db)
        btn_sql_use_sel = QtWidgets.QPushButton('Use Selected Book')
        btn_sql_use_sel.clicked.connect(self._use_selected_book_for_sql)
        s_top.addWidget(QtWidgets.QLabel('Database:'))
        s_top.addWidget(self.ed_sql_db, 1)
        s_top.addWidget(btn_sql_pick)
        s_top.addWidget(btn_sql_use_sel)
        s_lay.addLayout(s_top)

        q_btns = QtWidgets.QHBoxLayout()
        for label, sql in [
            ('Information', 'SELECT * FROM Information'),
            ('Category', 'SELECT * FROM Category'),
            ('Title (50)', 'SELECT * FROM Title ORDER BY SortKey, TitleID LIMIT 50'),
            ('Content (25)', 'SELECT ContentID, PageNo, length(ContentP) AS LenP, substr(ContentP,1,200) AS Preview FROM Content ORDER BY PageNo LIMIT 25'),
            ('Tables', "SELECT name, sql FROM sqlite_master WHERE type='table'"),
        ]:
            b = QtWidgets.QPushButton(label)
            b.clicked.connect(lambda _=False, q=sql: self._run_quick_sql(q))
            q_btns.addWidget(b)
        q_btns.addStretch(1)
        s_lay.addLayout(q_btns)

        q_row = QtWidgets.QHBoxLayout()
        self.ed_sql_query = QtWidgets.QLineEdit('SELECT * FROM Information')
        self.ed_sql_query.returnPressed.connect(self._execute_sql_query)
        btn_exec = QtWidgets.QPushButton('Execute Read-Only SQL')
        btn_exec.setObjectName('PrimaryBtn')
        btn_exec.clicked.connect(self._execute_sql_query)
        q_row.addWidget(self.ed_sql_query, 1)
        q_row.addWidget(btn_exec)
        s_lay.addLayout(q_row)

        self.tbl_sql = QtWidgets.QTableWidget()
        self.tbl_sql.setAlternatingRowColors(True)
        self.tbl_sql.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_sql.verticalHeader().setVisible(False)
        s_lay.addWidget(self.tbl_sql, 1)
        tabs.addTab(tab_sql, 'SQLite Inspector')

        lay.addWidget(tabs, 1)
        return page

    def _build_page_logs(self):
        page = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(page)
        split = QtWidgets.QSplitter(Qt.Horizontal)

        log_box = QtWidgets.QGroupBox('Activity Log')
        l_lay = QtWidgets.QVBoxLayout(log_box)
        l_btns = QtWidgets.QHBoxLayout()
        btn_clr = QtWidgets.QPushButton('Clear Log')
        btn_clr.clicked.connect(lambda: self.txt_log.clear())
        btn_save = QtWidgets.QPushButton('Save Log')
        btn_save.clicked.connect(self._save_log)
        l_btns.addWidget(btn_clr)
        l_btns.addWidget(btn_save)
        l_btns.addStretch(1)
        l_lay.addLayout(l_btns)

        self.txt_log = QtWidgets.QPlainTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setFont(QtGui.QFont('Consolas', 9))
        l_lay.addWidget(self.txt_log, 1)
        split.addWidget(log_box)

        ref_box = QtWidgets.QGroupBox('.mjbz Schema && CLI Reference')
        r_lay = QtWidgets.QVBoxLayout(ref_box)
        ref = QtWidgets.QPlainTextEdit()
        ref.setReadOnly(True)
        ref.setPlainText(
            'Maktaba Jibreel (.mjbz) SQLite Tables\n'
            '----------------------------------------\n'
            '- Information(Key, Value): Name, ANAME, PNAME, PDF, PageCount, Language, Description, Version, MJBN, MJAN, MJCN, MJPN, MJBT\n'
            '- Category(MJCN, Name, P_MJCN, SortKey): Hierarchical category path walked root -> leaf\n'
            '- Title(TitleID, Title, PageNo, ParentID, SortKey): Hierarchical TOC ordered by SortKey, TitleID\n'
            '- Content(ContentID, PageNo, ContentF, ContentP): Full book page text\n\n'
            'Custom Export (tab 5) - Pick books, data & format\n'
            '----------------------------------------\n'
            '- Book scope : all / current filters / manual checklist picker\n'
            '- Sections   : information, categories, TOC, page text, raw dump\n'
            '- Fields     : choose any metadata column individually\n'
            '- Formats    : CSV, TSV, JSON, JSONL, XLSX, SQLite, XML,\n'
            '               YAML, HTML, Markdown, TXT, Parquet (optional)\n\n'
            'Keyboard Shortcuts\n'
            '----------------------------------------\n'
            '- F5 / Ctrl+R : Scan / Reload Library\n'
            '- Esc         : Cancel running task\n\n'
            'CLI Usage (extract_mjbz_json.py)\n'
            '----------------------------------------\n'
            'python extract_mjbz_json.py\n'
            'python extract_mjbz_json.py --mode jsonl --include-content\n'
            'python extract_mjbz_json.py --mode csv\n'
            'python extract_mjbz_json.py --mode html\n'
            'python extract_mjbz_json.py --mode md\n'
            'python extract_mjbz_json.py --mode pdf-copy --keywords "فتاوی,فقہ" --pdf-dir "<PDF_DIR>"\n'
            'python extract_mjbz_json.py --mode audit --pdf-dir "<PDF_DIR>"\n'
        )
        r_lay.addWidget(ref, 1)
        split.addWidget(ref_box)
        split.setSizes([720, 480])
        lay.addWidget(split, 1)
        return page

    def _build_busy_page(self):
        page = QtWidgets.QWidget()
        outer = QtWidgets.QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addStretch(1)

        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        panel = QtWidgets.QFrame()
        panel.setObjectName('BusyPanel')
        panel.setFixedWidth(680)
        p_lay = QtWidgets.QVBoxLayout(panel)
        p_lay.setContentsMargins(30, 28, 30, 24)
        p_lay.setSpacing(12)

        self.lbl_busy_title = QtWidgets.QLabel('Loading Library')
        self.lbl_busy_title.setObjectName('BusyTitle')
        self.lbl_busy_detail = QtWidgets.QLabel('Please wait…')
        self.lbl_busy_detail.setObjectName('BusyDetail')
        self.lbl_busy_detail.setWordWrap(True)

        self.bar_busy = QtWidgets.QProgressBar()
        self.bar_busy.setObjectName('BusyBar')
        self.bar_busy.setRange(0, 0)
        self.bar_busy.setValue(0)

        self.lbl_busy_count = QtWidgets.QLabel('')
        self.lbl_busy_count.setObjectName('BusyCount')
        self.lbl_busy_elapsed = QtWidgets.QLabel('')
        self.lbl_busy_elapsed.setObjectName('BusyElapsed')

        bottom = QtWidgets.QHBoxLayout()
        bottom.addWidget(self.lbl_busy_elapsed)
        bottom.addStretch(1)
        btn_cancel = QtWidgets.QPushButton('Cancel')
        btn_cancel.setObjectName('DangerBtn')
        btn_cancel.clicked.connect(self._cancel_task)
        bottom.addWidget(btn_cancel)

        p_lay.addWidget(self.lbl_busy_title)
        p_lay.addWidget(self.lbl_busy_detail)
        p_lay.addWidget(self.bar_busy)
        p_lay.addWidget(self.lbl_busy_count)
        p_lay.addLayout(bottom)

        row.addWidget(panel)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addStretch(1)
        return page

    def _mark_nav_active(self, index):
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty('active', i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _show_busy(self, title, detail=''):
        title = str(title or 'Working').rstrip('.').strip() or 'Working'
        busy_index = self.stack.indexOf(self.busy_page)
        if not self._busy_active:
            current = self.stack.currentIndex()
            self._busy_return_index = current if current != busy_index else 0
        self._busy_active = True
        self.lbl_busy_title.setText(title)
        self.lbl_busy_detail.setText(detail or 'Please wait…')
        self.bar_busy.setRange(0, 0)
        self.bar_busy.setValue(0)
        self.lbl_busy_count.setText('')
        self.lbl_busy_elapsed.setText('')
        for btn in self.nav_buttons:
            btn.setEnabled(False)
        self.stack.setCurrentWidget(self.busy_page)
        self.setWindowTitle(f'Maktaba Jibreel Data Extract \u2014 {title}')

    def _hide_busy(self):
        if not self._busy_active:
            return
        self._busy_active = False
        for btn in self.nav_buttons:
            btn.setEnabled(True)
        busy_index = self.stack.indexOf(self.busy_page)
        target = self._busy_return_index
        if target < 0 or target == busy_index:
            target = 0
        self.stack.setCurrentIndex(target)
        self._mark_nav_active(target)
        self.setWindowTitle('Maktaba Jibreel Data Extract Software')

    def _make_readonly_table(self, headers):
        tbl = QtWidgets.QTableWidget(0, len(headers))
        tbl.setHorizontalHeaderLabels(headers)
        tbl.setAlternatingRowColors(True)
        tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        tbl.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        tbl.verticalHeader().setVisible(False)
        tbl.horizontalHeader().setStretchLastSection(True)
        return tbl

    def _setup_shortcuts(self):
        QtGui.QShortcut(QtGui.QKeySequence('F5'), self).activated.connect(self.start_scan_library)
        QtGui.QShortcut(QtGui.QKeySequence('Ctrl+R'), self).activated.connect(self.start_scan_library)
        QtGui.QShortcut(QtGui.QKeySequence('Escape'), self).activated.connect(self._cancel_task)

    def _switch_page(self, index):
        if self._busy_active:
            return
        self.stack.setCurrentIndex(index)
        self._mark_nav_active(index)

    def _toggle_theme(self):
        self._apply_theme('dark' if self.theme == 'light' else 'light')
        self._save_settings()

    def _apply_theme(self, theme):
        self.theme = theme
        app = QtWidgets.QApplication.instance()
        app.setStyle('Fusion')
        app.setPalette(build_app_palette(theme))
        app.setStyleSheet(DARK_QSS if theme == 'dark' else LIGHT_QSS)
        self.btn_theme.setText('Switch to Light Theme' if theme == 'dark' else 'Switch to Dark Theme')

    def _browse_folder(self, line_edit, auto_scan=False):
        start_dir = line_edit.text().strip()
        if not os.path.isdir(start_dir):
            start_dir = SCRIPT_DIR
        chosen = QtWidgets.QFileDialog.getExistingDirectory(self, 'Select Folder', start_dir)
        if chosen:
            line_edit.setText(chosen)
            line_edit.setCursorPosition(0)
            self._save_settings()
            if auto_scan:
                self.start_scan_library()

    def _maybe_rescan_input_dir(self):
        path = self.ed_input_dir.text().strip()
        if not path or path == self.last_scanned_dir or not os.path.isdir(path):
            return
        if self.active_runner and self.active_runner.isRunning():
            return
        self.start_scan_library()

    def _open_output_folder(self):
        out_dir = self.ed_output_dir.text().strip()
        os.makedirs(out_dir, exist_ok=True)
        self._open_path(out_dir)

    def _update_catalog_label(self):
        if not hasattr(self, 'lbl_catalog'):
            return
        info = getattr(self, 'catalog_info', {}) or {}
        path = info.get('path') or getattr(self, 'catalog_path', '')
        if path and os.path.isfile(path):
            size_mb = os.path.getsize(path) / (1024 * 1024)
            state = 'loaded from cache' if info.get('source') == 'catalog' else 'built just now'
            self.lbl_catalog.setText(
                f'{path}  \u2022  {size_mb:,.0f} MB  \u2022  {len(self.books):,} books  \u2022  {state}'
            )
        else:
            self.lbl_catalog.setText(
                'No catalogue yet \u2014 it is built automatically on the first scan and reused afterwards.'
            )

    def _open_catalog_db(self):
        path = getattr(self, 'catalog_path', '') or (self.catalog_info or {}).get('path', '')
        if path and os.path.isfile(path):
            self._open_path(path)
        else:
            QtWidgets.QMessageBox.information(
                self, 'No Catalogue',
                'The catalogue database does not exist yet. Scan the library once and it will be created '
                'next to the .mjbz files.'
            )

    def _open_path(self, path):
        if sys.platform.startswith('win'):
            os.startfile(path)
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', path])
        else:
            subprocess.Popen(['xdg-open', path])

    def _log(self, msg):
        ts = time.strftime('%H:%M:%S')
        self.txt_log.appendPlainText(f'[{ts}] {msg}')

    def _save_log(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save Log', SCRIPT_DIR, 'Text Files (*.txt)')
        if path:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.txt_log.toPlainText())
            self._log(f'Log saved to {path}')

    def _set_busy(self, busy, status_text=''):
        self.btn_scan.setEnabled(not busy)
        self.btn_cancel.setEnabled(busy)
        if busy:
            self._task_start = time.perf_counter()
            self._show_busy(status_text or 'Working…')
        else:
            self.progress.setValue(0)
            self.progress.setFormat('%p%')
            self._hide_busy()
        if status_text:
            self.lbl_status.setText(status_text)

    def _cancel_task(self):
        if self.active_runner and self.active_runner.isRunning():
            self.cancel_event.set()
            self.lbl_status.setText('Cancelling current task...')
            self._log('Cancellation requested by user.')

    def _run_task(self, title, fn, on_done, detail=''):
        if self.active_runner and self.active_runner.isRunning():
            QtWidgets.QMessageBox.information(self, 'Task Running', 'Wait for the current task to finish or click Cancel.')
            return
        self.cancel_event.clear()
        self._set_busy(True, f'{title}...')
        if detail and self._busy_active:
            self.lbl_busy_detail.setText(detail)
        self._log(f'Started: {title}')

        runner = TaskRunner(fn, self)
        runner.progress.connect(self._on_task_progress)
        runner.finished_ok.connect(lambda res: self._on_task_finished(runner, res, on_done))
        runner.failed.connect(lambda err: self._on_task_failed(runner, err))
        self.active_runner = runner
        runner.start()

    def _on_task_progress(self, done, total, msg):
        done = max(int(done or 0), 0)
        total = max(int(total or 0), 1)
        pct = min(100, int(done / total * 100))
        self.progress.setValue(pct)
        self.lbl_status.setText(f'{msg} ({done:,}/{total:,})')
        if self._busy_active:
            self.bar_busy.setRange(0, total)
            self.bar_busy.setValue(done)
            if msg:
                self.lbl_busy_detail.setText(msg)
            self.lbl_busy_count.setText(f'{done:,} of {total:,} completed  \u2022  {pct}%')
            elapsed = time.perf_counter() - (self._task_start or time.perf_counter())
            self.lbl_busy_elapsed.setText(f'Elapsed {elapsed:,.0f}s')
            self.setWindowTitle(f'Maktaba Jibreel Data Extract \u2014 {pct}%  ({done:,}/{total:,})')

    def _on_task_finished(self, runner, result, on_done):
        if runner is self.active_runner:
            self.active_runner = None
        on_done(result)

    def _on_task_failed(self, runner, err_msg):
        if runner is self.active_runner:
            self.active_runner = None
        self._set_busy(False, 'Error occurred')
        self._log(f'ERROR: {err_msg}')
        QtWidgets.QMessageBox.critical(self, 'Error', err_msg)

    def start_scan_library(self, rebuild_catalog=False):
        input_dir = self.ed_input_dir.text().strip()
        if not os.path.isdir(input_dir):
            QtWidgets.QMessageBox.warning(self, 'Invalid Folder', f'.mjbz directory not found:\n{input_dir}')
            return
        workers = self.spn_workers.value()
        self._save_settings()
        self.last_scanned_dir = input_dir

        def job(emit_prog):
            t0 = time.perf_counter()
            books, info = mj_catalog.load_or_build(
                input_dir,
                workers=workers,
                progress_cb=lambda d, tot, msg: emit_prog(d, tot, msg),
                cancel_event=self.cancel_event,
                force_rebuild=rebuild_catalog,
            )
            return books, time.perf_counter() - t0, info

        if rebuild_catalog:
            self._run_task(
                'Rebuilding Library Catalogue',
                job,
                self._on_scan_complete,
                detail=f'Re-reading every .mjbz file in {input_dir} …',
            )
        else:
            self._run_task(
                'Loading Library',
                job,
                self._on_scan_complete,
                detail=f'Using the catalogue for {input_dir} (first run builds it) …',
            )

    def _on_scan_complete(self, payload):
        books, elapsed, info = payload
        self.catalog_info = info or {}
        self.catalog_path = self.catalog_info.get('path', '')
        self.toc_in_memory = self.catalog_info.get('source') != 'catalog'
        self.books = books
        self.book_by_id = {b['book_id']: b for b in books}

        total_pages = sum(b.get('page_count', 0) for b in books)
        total_headings = sum(b.get('total_headings', 0) for b in books)
        cats = sorted({c for b in books for c in b.get('categories', [])})
        langs = sorted({b.get('language', '').strip() for b in books if b.get('language', '').strip()})
        with_pdf = sum(1 for b in books if b.get('pdf_filename', '').strip())
        with_text = sum(1 for b in books if b.get('has_text'))

        self.kpi_cards['books'].setText(f'{len(books):,}')
        self.kpi_cards['pages'].setText(f'{total_pages:,}')
        self.kpi_cards['headings'].setText(f'{total_headings:,}')
        self.kpi_cards['categories'].setText(f'{len(cats):,}')
        self.kpi_cards['pdfs'].setText(f'{with_pdf:,}')
        self.kpi_cards['texts'].setText(f'{with_text:,}')

        self._populate_dashboard_breakdowns(books)
        self._populate_category_tree(books)

        for cmb, default_label, items in [
            (self.cmb_filter_cat, 'All Categories', cats),
            (self.cmb_search_cat, 'All Categories', cats),
            (self.cmb_filter_lang, 'All Languages', langs),
        ]:
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItems([default_label, *items])
            cmb.blockSignals(False)

        self.apply_book_filters()
        self._ce_update_summary()
        self._update_catalog_label()
        if info and info.get('source') == 'catalog':
            msg = (f'Loaded {len(books):,} books ({total_headings:,} headings) from the catalogue '
                   f'in {elapsed:.2f}s — no rescan needed')
        elif info and info.get('cancelled'):
            msg = f'Catalogue build cancelled after {len(books):,} books'
        else:
            msg = (f'Catalogue built for {len(books):,} books ({total_headings:,} headings) '
                   f'in {elapsed:.2f}s — next launches load instantly')
        self._set_busy(False, msg)
        self._log(msg)

    def _populate_dashboard_breakdowns(self, books):
        cat_counts = {}
        author_counts = {}
        lang_stats = {}

        for b in books:
            cat = b.get('category_path', '') or 'Uncategorized'
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
            auth = b.get('author', '').strip() or 'Unknown'
            author_counts[auth] = author_counts.get(auth, 0) + 1
            lang = b.get('language', '').strip() or 'unknown'
            st = lang_stats.setdefault(lang, [0, 0, 0])
            st[0] += 1
            if b.get('has_text'):
                st[1] += 1
            if b.get('pdf_filename', '').strip():
                st[2] += 1

        self._fill_simple_table(
            self.tbl_dash_cats,
            [(k, str(v)) for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])[:40]],
        )
        self._fill_simple_table(
            self.tbl_dash_authors,
            [(k, str(v)) for k, v in sorted(author_counts.items(), key=lambda x: -x[1])[:40]],
        )
        self._fill_simple_table(
            self.tbl_dash_langs,
            [(k, str(v[0]), str(v[1]), str(v[2])) for k, v in sorted(lang_stats.items(), key=lambda x: -x[1][0])],
        )

    def _fill_simple_table(self, tbl, rows):
        tbl.setUpdatesEnabled(False)
        try:
            tbl.setRowCount(len(rows))
            for r_idx, row in enumerate(rows):
                for c_idx, val in enumerate(row):
                    tbl.setItem(r_idx, c_idx, QtWidgets.QTableWidgetItem(str(val)))
        finally:
            tbl.setUpdatesEnabled(True)

    def _populate_category_tree(self, books):
        self.tree_categories.clear()
        nodes_meta = {}
        children_map = {}
        root_ids = set()
        direct_books = {}

        for b in books:
            cnodes = b.get('category_nodes') or []
            if not cnodes:
                direct_books.setdefault(('__uncat__',), []).append(b)
                continue
            for idx, node in enumerate(cnodes):
                nid = node['mjcn']
                nodes_meta[nid] = node['name']
                pid = node['p_mjcn']
                if pid == 0 or pid == nid:
                    root_ids.add(nid)
                else:
                    children_map.setdefault(pid, set()).add(nid)
            leaf_id = cnodes[-1]['mjcn']
            direct_books.setdefault(leaf_id, []).append(b)

        all_nids = set(nodes_meta.keys())
        for pid in list(children_map.keys()):
            if pid not in all_nids:
                root_ids.update(children_map[pid])

        self.cat_subtree_books = {}
        visiting = set()

        def collect_books(nid):
            if nid in self.cat_subtree_books:
                return self.cat_subtree_books[nid]
            if nid in visiting:
                return []
            visiting.add(nid)
            res = list(direct_books.get(nid, []))
            for cid in children_map.get(nid, set()):
                res.extend(collect_books(cid))
            visiting.discard(nid)
            seen = set()
            unique_res = []
            for item in res:
                if item['book_id'] not in seen:
                    seen.add(item['book_id'])
                    unique_res.append(item)
            self.cat_subtree_books[nid] = unique_res
            return unique_res

        built_nids = set()

        def build_item(nid, parent_widget):
            if nid in built_nids:
                return
            built_nids.add(nid)
            sub_books = collect_books(nid)
            name = nodes_meta.get(nid, str(nid))
            item = QtWidgets.QTreeWidgetItem(parent_widget, [name, str(len(sub_books))])
            item.setData(0, Qt.UserRole, nid)
            kids = sorted(children_map.get(nid, set()), key=lambda x: nodes_meta.get(x, ''))
            for cid in kids:
                build_item(cid, item)

        for rid in sorted(root_ids, key=lambda x: nodes_meta.get(x, '')):
            build_item(rid, self.tree_categories)

        if ('__uncat__',) in direct_books:
            uncat = direct_books[('__uncat__',)]
            self.cat_subtree_books['__uncat__'] = uncat
            item = QtWidgets.QTreeWidgetItem(self.tree_categories, ['Uncategorized', str(len(uncat))])
            item.setData(0, Qt.UserRole, '__uncat__')

    def _filter_category_tree(self, text):
        q = text.strip().lower()

        def walk(item):
            match_self = not q or q in item.text(0).lower()
            child_match = False
            for i in range(item.childCount()):
                if walk(item.child(i)):
                    child_match = True
            visible = match_self or child_match
            item.setHidden(not visible)
            if q and child_match:
                item.setExpanded(True)
            return visible

        for i in range(self.tree_categories.topLevelItemCount()):
            walk(self.tree_categories.topLevelItem(i))

    def _on_category_tree_selected(self):
        items = self.tree_categories.selectedItems()
        if not items:
            return
        nid = items[0].data(0, Qt.UserRole)
        books = self.cat_subtree_books.get(nid, [])
        self._fill_simple_table(
            self.tbl_cat_books,
            [
                (
                    b.get('book_id', ''),
                    b.get('book_title', ''),
                    b.get('author', ''),
                    b.get('page_count', 0),
                    b.get('total_headings', 0),
                    b.get('pdf_filename', ''),
                )
                for b in books
            ],
        )

    def _on_cat_book_double_click(self, item):
        row = item.row()
        bid = self.tbl_cat_books.item(row, 0).text()
        self._jump_to_book(bid)

    def _reset_explorer_filters(self):
        self.ed_filter_text.clear()
        self.cmb_filter_cat.setCurrentIndex(0)
        self.cmb_filter_lang.setCurrentIndex(0)
        self.cmb_filter_pdf.setCurrentIndex(0)
        self.cmb_filter_text.setCurrentIndex(0)
        self.apply_book_filters()

    def apply_book_filters(self):
        q = self.ed_filter_text.text().strip().lower()
        cat = self.cmb_filter_cat.currentText()
        lang = self.cmb_filter_lang.currentText()
        pdf_mode = self.cmb_filter_pdf.currentText()
        txt_mode = self.cmb_filter_text.currentText()

        filtered = []
        for b in self.books:
            if cat and cat != 'All Categories' and cat not in b.get('categories', []):
                continue
            if lang and lang != 'All Languages' and b.get('language', '').strip() != lang:
                continue
            has_pdf = bool(b.get('pdf_filename', '').strip())
            if pdf_mode == 'Has PDF' and not has_pdf:
                continue
            if pdf_mode == 'No PDF' and has_pdf:
                continue
            has_txt = bool(b.get('has_text'))
            if txt_mode == 'Has Text' and not has_txt:
                continue
            if txt_mode == 'No Text' and has_txt:
                continue
            if q:
                hay = ' '.join([
                    b.get('book_id', ''),
                    b.get('book_title', ''),
                    b.get('author', ''),
                    b.get('publisher', ''),
                    b.get('category_path', ''),
                    b.get('pdf_filename', ''),
                ]).lower()
                if q not in hay:
                    continue
            filtered.append(b)

        self.filtered_books = filtered
        self.book_model.set_books(filtered)
        self.lbl_explorer_count.setText(f'{len(filtered):,} books')

    def _on_book_table_selected(self, selected, deselected):
        indexes = self.tbl_books.selectionModel().selectedRows()
        if not indexes:
            return
        book = self.book_model.book_at(indexes[0].row())
        if book:
            self._display_book(book)

    def _display_book(self, book, target_page=None, highlight=''):
        self.selected_book = book
        self.pending_highlight = highlight

        info_rows = [
            ('Book ID', book.get('book_id', '')),
            ('Title', book.get('book_title', '')),
            ('Author', book.get('author', '')),
            ('Publisher', book.get('publisher', '')),
            ('Language', book.get('language', '')),
            ('Page Count', book.get('page_count', 0)),
            ('Headings', book.get('total_headings', 0)),
            ('Has Text Content', 'Yes' if book.get('has_text') else 'No'),
            ('PDF Filename', book.get('pdf_filename', '')),
            ('Category Path', book.get('category_path', '')),
            ('Description', book.get('description', '')),
        ]
        for k, v in book.get('raw_information', {}).items():
            info_rows.append((f'raw:{k}', v))
        self._fill_simple_table(self.tbl_info, info_rows)

        pdf_name = book.get('pdf_filename', '').strip()
        pdf_path = os.path.join(self.ed_pdf_dir.text().strip(), pdf_name) if pdf_name else ''
        self.btn_open_pdf.setEnabled(bool(pdf_path and os.path.isfile(pdf_path)))

        db_path = book.get('file_path', '')
        self.ed_toc_filter.blockSignals(True)
        self.ed_toc_filter.clear()
        self.ed_toc_filter.blockSignals(False)

        self._detail_req_id += 1
        req_id = self._detail_req_id

        def load_details(_emit):
            pages = extract_book_pages(db_path) if db_path and os.path.isfile(db_path) else []
            toc_ids = extract_book_toc_with_ids(db_path, pdf_name) if db_path and os.path.isfile(db_path) else []
            return req_id, book['book_id'], pages, toc_ids, target_page

        runner = TaskRunner(load_details, self)
        self._detail_runners.add(runner)
        runner.finished_ok.connect(self._on_book_details_loaded)
        runner.finished.connect(lambda r=runner: self._detail_runners.discard(r))
        runner.start()

    def _on_book_details_loaded(self, payload):
        req_id, bid, pages, toc_ids, target_page = payload
        if req_id != self._detail_req_id or not self.selected_book or self.selected_book.get('book_id') != bid:
            return
        self.selected_book_pages = pages
        self.selected_book_page_map = {p['page']: p['text'] for p in pages}
        self.selected_book_toc_ids = toc_ids
        self._refresh_toc_tree()

        self.lbl_reader_pages.setText(f'{len(pages)} content pages')
        self.spn_page.blockSignals(True)
        if target_page is not None:
            self.spn_page.setValue(int(target_page))
        elif pages:
            self.spn_page.setValue(int(pages[0]['page']))
        else:
            self.spn_page.setValue(1)
        self.spn_page.blockSignals(False)
        self._reader_show_page()

    def _refresh_toc_tree(self):
        self.tree_toc.clear()
        q = self.ed_toc_filter.text().strip().lower()
        entries = self.selected_book_toc_ids or (self.selected_book.get('table_of_contents', []) if self.selected_book else [])
        if not entries:
            return

        if q or 'title_id' not in entries[0]:
            for e in entries:
                h = e.get('heading', '')
                if q and q not in h.lower():
                    continue
                item = QtWidgets.QTreeWidgetItem(self.tree_toc, [h, str(e.get('page', '')), e.get('pdf_anchor', '')])
                item.setData(0, Qt.UserRole, e.get('page', '1'))
            return

        node_items = {}
        raw_pairs = []
        for e in entries:
            item = QtWidgets.QTreeWidgetItem([e.get('heading', ''), str(e.get('page', '')), e.get('pdf_anchor', '')])
            item.setData(0, Qt.UserRole, e.get('page', '1'))
            tid = e.get('title_id')
            pid = e.get('parent_id', 0)
            if tid is not None and tid not in node_items:
                node_items[tid] = item
            raw_pairs.append((item, tid, pid))

        parent_lookup = {tid: pid for _, tid, pid in raw_pairs if tid is not None}

        def creates_cycle(tid, pid):
            seen = {tid} if tid is not None else set()
            cur = pid
            while cur in parent_lookup and cur != 0:
                if cur in seen:
                    return True
                seen.add(cur)
                cur = parent_lookup[cur]
            return False

        for item, tid, pid in raw_pairs:
            parent_item = node_items.get(pid)
            if parent_item is not None and parent_item is not item and not creates_cycle(tid, pid):
                parent_item.addChild(item)
            else:
                self.tree_toc.addTopLevelItem(item)

    def _on_toc_item_activated(self, item):
        page_str = item.data(0, Qt.UserRole) or item.text(1)
        try:
            p = max(1, int(str(page_str).strip()))
        except Exception:
            p = 1
        self.pending_highlight = ''
        self.spn_page.setValue(p)
        self.inspector_tabs.setCurrentIndex(2)

    def _reader_show_page(self):
        page_no = self.spn_page.value()
        text = self.selected_book_page_map.get(page_no, '')
        if not text:
            self.txt_reader.setPlainText(f'[No text content stored in Content table for page {page_no}]')
            return
        self.txt_reader.setPlainText(text)
        if self.pending_highlight:
            self._highlight_in_reader(self.pending_highlight)

    def _highlight_in_reader(self, term):
        if not term or not term.strip():
            return
        fmt = QtGui.QTextCharFormat()
        fmt.setBackground(QtGui.QColor('#fde047'))
        fmt.setForeground(QtGui.QColor('#0f172a'))
        doc = self.txt_reader.document()
        flags = QtGui.QTextDocument.FindFlag.FindCaseSensitively if self.chk_search_case.isChecked() else QtGui.QTextDocument.FindFlag(0)
        pos = 0
        first_cursor = None
        while True:
            found = doc.find(term, pos, flags)
            if found.isNull() or found.selectionEnd() <= pos:
                break
            found.mergeCharFormat(fmt)
            if first_cursor is None:
                first_cursor = found
            pos = found.selectionEnd()
        if first_cursor is not None:
            self.txt_reader.setTextCursor(first_cursor)
            self.txt_reader.ensureCursorVisible()

    def _reader_prev(self):
        if self.spn_page.value() > 1:
            self.pending_highlight = ''
            self.spn_page.setValue(self.spn_page.value() - 1)

    def _reader_next(self):
        self.pending_highlight = ''
        self.spn_page.setValue(self.spn_page.value() + 1)

    def _reader_toggle_dir(self):
        cur_dir = self.txt_reader.layoutDirection()
        self.txt_reader.setLayoutDirection(Qt.LeftToRight if cur_dir == Qt.RightToLeft else Qt.RightToLeft)

    def _reader_zoom(self, delta):
        self.reader_font_size = max(8, min(32, self.reader_font_size + delta))
        self.txt_reader.setFont(QtGui.QFont('Segoe UI', self.reader_font_size))

    def _reader_copy(self):
        QtWidgets.QApplication.clipboard().setText(self.txt_reader.toPlainText())
        self.lbl_status.setText('Page text copied to clipboard.')

    def _open_selected_pdf(self):
        if not self.selected_book:
            return
        pdf_name = self.selected_book.get('pdf_filename', '').strip()
        pdf_path = os.path.join(self.ed_pdf_dir.text().strip(), pdf_name)
        if os.path.isfile(pdf_path):
            self._open_path(pdf_path)
        else:
            QtWidgets.QMessageBox.warning(self, 'PDF Not Found', f'File does not exist:\n{pdf_path}')

    def _export_single_book(self, fmt):
        if not self.selected_book:
            QtWidgets.QMessageBox.information(self, 'No Selection', 'Select a book first.')
            return
        book = dict(self.selected_book)
        book['pages'] = list(self.selected_book_pages)
        if self.catalog_path and not book.get('table_of_contents'):
            mj_catalog.attach_toc([book], self.catalog_path)
        safe = sanitize_filename(book.get('book_title') or book.get('book_id'))
        out_dir = self.ed_output_dir.text().strip()
        os.makedirs(out_dir, exist_ok=True)

        if fmt == 'json':
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save JSON', os.path.join(out_dir, f'{safe}.json'), 'JSON (*.json)')
            if path:
                payload = {k: v for k, v in book.items() if k not in ('file_path', 'category_nodes', 'has_text')}
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False, indent=2)
                self._log(f'Exported JSON: {path}')
        elif fmt == 'html':
            stats = export_html_folders([book], out_dir, nested_folders=False, link_style='styled', include_no_pdf=True)
            self._log(f"Exported single HTML ({stats['written']} written) to {out_dir}")
            QtWidgets.QMessageBox.information(self, 'Done', f"Saved HTML to {os.path.join(out_dir, 'html_books')}")
        elif fmt in ('md', 'txt'):
            stats = export_text_books([book], os.path.join(out_dir, f'single_{fmt}'), fmt=fmt, nested_folders=False, skip_empty=False)
            self._log(f"Exported single {fmt.upper()} ({stats['written']} written)")
            QtWidgets.QMessageBox.information(self, 'Done', f"Saved {fmt.upper()} into {os.path.join(out_dir, f'single_{fmt}')}")

    def _jump_to_book(self, book_id, target_page=None, highlight=''):
        book = self.book_by_id.get(book_id)
        if not book:
            return
        self._switch_page(1)
        found_row = None
        for row in range(self.book_model.rowCount()):
            b = self.book_model.book_at(row)
            if b and b['book_id'] == book_id:
                found_row = row
                break
        if found_row is None:
            self._reset_explorer_filters()
            for row in range(self.book_model.rowCount()):
                b = self.book_model.book_at(row)
                if b and b['book_id'] == book_id:
                    found_row = row
                    break
        if found_row is not None:
            sel_model = self.tbl_books.selectionModel()
            sel_model.blockSignals(True)
            try:
                self.tbl_books.selectRow(found_row)
                self.tbl_books.scrollTo(self.book_model.index(found_row, 0))
            finally:
                sel_model.blockSignals(False)
        self._display_book(book, target_page=target_page, highlight=highlight)
        if target_page is not None:
            self.inspector_tabs.setCurrentIndex(2)

    def _quick_export_json(self):
        self.chk_metadata.setChecked(True)
        self.chk_manifest.setChecked(True)
        self.chk_jsonl.setChecked(False)
        self.chk_csv.setChecked(False)
        self.chk_md_books.setChecked(False)
        self.chk_txt_books.setChecked(False)
        self.start_batch_export()

    def _quick_export_csv(self):
        self.chk_metadata.setChecked(False)
        self.chk_manifest.setChecked(False)
        self.chk_jsonl.setChecked(False)
        self.chk_csv.setChecked(True)
        self.chk_md_books.setChecked(False)
        self.chk_txt_books.setChecked(False)
        self.start_batch_export()

    def _quick_audit(self):
        self._switch_page(8)
        self.run_health_audit()

    def start_batch_export(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return

        want_meta = self.chk_metadata.isChecked()
        want_manifest = self.chk_manifest.isChecked()
        want_jsonl = self.chk_jsonl.isChecked()
        want_csv = self.chk_csv.isChecked()
        want_md = self.chk_md_books.isChecked()
        want_txt = self.chk_txt_books.isChecked()

        if not any((want_meta, want_manifest, want_jsonl, want_csv, want_md, want_txt)):
            QtWidgets.QMessageBox.warning(self, 'No Format Selected', 'Select at least one output format.')
            return

        output_dir = self.ed_output_dir.text().strip()
        input_dir = self.ed_input_dir.text().strip()
        workers = self.spn_workers.value()
        inc_content = self.chk_inc_content.isChecked()
        inc_toc_ids = self.chk_inc_toc_ids.isChecked()
        compact = self.chk_compact.isChecked()
        use_filtered = self.chk_use_filtered.isChecked()
        skip_empty = self.chk_skip_empty_txt.isChecked()
        nested_txt = self.chk_nested_txt.isChecked()
        kw_raw = self.ed_batch_kw.text().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()] if kw_raw else None

        snapshot_books = list(self.filtered_books if use_filtered else self.books)
        allowed_ids = {b['book_id'] for b in snapshot_books}

        def job(emit_prog):
            t0 = time.perf_counter()
            if inc_content or inc_toc_ids:
                source_books = load_library(
                    input_dir,
                    workers=workers,
                    include_content=inc_content,
                    include_toc_ids=inc_toc_ids,
                    progress_cb=lambda d, tot: emit_prog(d, tot, 'Loading full book details'),
                    cancel_event=self.cancel_event,
                )
                if use_filtered:
                    source_books = [b for b in source_books if b['book_id'] in allowed_ids]
            else:
                source_books = snapshot_books

            if keywords:
                source_books = filter_books(source_books, keywords=keywords, scope='all')

            if (self.catalog_path and not self.toc_in_memory and not inc_toc_ids
                    and (want_meta or want_jsonl or want_csv)):
                mj_catalog.attach_toc(
                    source_books,
                    self.catalog_path,
                    progress_cb=lambda d, tot, msg: emit_prog(d, tot, msg),
                    cancel_event=self.cancel_event,
                )

            if self.cancel_event.is_set():
                return 'Batch extraction cancelled.'

            outputs = []
            if want_meta or want_manifest:
                emit_prog(1, 3, 'Writing JSON outputs')
                meta_p, man_p = export_json_bundle(
                    source_books,
                    output_dir,
                    compact=compact,
                    write_metadata=want_meta,
                    write_manifest=want_manifest,
                )
                if meta_p:
                    outputs.append(os.path.basename(meta_p))
                if man_p:
                    outputs.append(os.path.basename(man_p))

            if want_jsonl and not self.cancel_event.is_set():
                emit_prog(2, 3, 'Writing JSONL')
                jp = export_jsonl(source_books, os.path.join(output_dir, 'books.jsonl'))
                outputs.append(os.path.basename(jp))

            if want_csv and not self.cancel_event.is_set():
                emit_prog(3, 3, 'Writing CSVs')
                s_csv, t_csv = export_csv(source_books, output_dir, include_toc=True)
                outputs.append(os.path.basename(s_csv))
                if t_csv:
                    outputs.append(os.path.basename(t_csv))

            if want_md and not self.cancel_event.is_set():
                st = export_text_books(
                    source_books,
                    os.path.join(output_dir, 'md_books'),
                    fmt='md',
                    nested_folders=nested_txt,
                    skip_empty=skip_empty,
                    progress_cb=lambda d, tot: emit_prog(d, tot, 'Exporting Markdown books'),
                    cancel_event=self.cancel_event,
                )
                outputs.append(f"md_books ({st['written']} files)")

            if want_txt and not self.cancel_event.is_set():
                st = export_text_books(
                    source_books,
                    os.path.join(output_dir, 'txt_books'),
                    fmt='txt',
                    nested_folders=nested_txt,
                    skip_empty=skip_empty,
                    progress_cb=lambda d, tot: emit_prog(d, tot, 'Exporting TXT books'),
                    cancel_event=self.cancel_event,
                )
                outputs.append(f"txt_books ({st['written']} files)")

            elapsed = time.perf_counter() - t0
            return f"Batch export finished ({len(source_books)} books) in {elapsed:.2f}s -> {', '.join(outputs)}"

        self._run_task('Batch Extraction', job, self._on_simple_task_done)

    def start_html_export(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        sub = self.ed_html_subdir.text().strip() or 'html_output'
        out_dir = os.path.join(self.ed_output_dir.text().strip(), sub)
        nested = self.chk_html_nested.isChecked()
        style = self.cmb_html_style.currentText()
        inc_no_pdf = self.chk_html_no_pdf.isChecked()
        pdf_base = self.ed_html_pdf_base.text().strip()
        kw_raw = self.ed_html_kw.text().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()] if kw_raw else None
        source_books = filter_books(self.books, keywords=keywords, scope='all') if keywords else list(self.books)

        def job(emit_prog):
            t0 = time.perf_counter()
            if self.catalog_path and not self.toc_in_memory:
                mj_catalog.attach_toc(
                    source_books,
                    self.catalog_path,
                    progress_cb=lambda d, tot, msg: emit_prog(d, tot, msg),
                    cancel_event=self.cancel_event,
                )
            stats = export_html_folders(
                source_books,
                output_dir=out_dir,
                nested_folders=nested,
                link_style=style,
                include_no_pdf=inc_no_pdf,
                pdf_base=pdf_base,
                progress_cb=lambda d, tot: emit_prog(d, tot, 'Writing HTML files'),
                cancel_event=self.cancel_event,
            )
            elapsed = time.perf_counter() - t0
            return (
                f"HTML export finished in {elapsed:.2f}s: {stats['written']} written, "
                f"{stats['skipped']} skipped, {len(stats['errors'])} errors -> {out_dir}"
            )

        self._run_task('HTML Folder Export', job, self._on_simple_task_done)

    def _pdf_params(self):
        kw_raw = self.ed_pdf_keywords.text().strip()
        keywords = [k.strip() for k in kw_raw.split(',') if k.strip()]
        return (
            keywords,
            self.cmb_pdf_scope.currentText(),
            self.chk_pdf_all.isChecked(),
            self.chk_pdf_org.isChecked(),
            self.chk_pdf_overwrite.isChecked(),
            self.ed_pdf_dir.text().strip(),
            os.path.join(self.ed_output_dir.text().strip(), self.ed_pdf_dest.text().strip() or 'filtered_pdfs'),
        )

    def start_pdf_preview(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        keywords, scope, match_all, _, _, pdf_dir, _ = self._pdf_params()
        snapshot = list(self.books)

        def job(_emit):
            return preview_matching_pdfs(snapshot, pdf_dir, keywords, scope=scope, match_all=match_all)

        self._run_task('Previewing Matching PDFs', job, self._on_pdf_preview_done)

    def _on_pdf_preview_done(self, rows):
        self.pdf_preview_rows = rows
        found = sum(1 for r in rows if r['exists'])
        no_pdf = sum(1 for r in rows if not r['pdf_filename'])
        missing = len(rows) - found - no_pdf
        summary = f'Matched: {len(rows)} | Found: {found} | Missing: {missing} | No PDF: {no_pdf}'
        self.lbl_pdf_summary.setText(summary)
        self._render_pdf_preview_table()
        self._set_busy(False, f'PDF Preview -> {summary}')
        self._log(f'PDF Preview -> {summary}')

    def _render_pdf_preview_table(self):
        flt = self.cmb_pdf_status_flt.currentText()
        rows = []
        for item in self.pdf_preview_rows:
            if not item['pdf_filename']:
                st = 'No PDF Field'
            elif item['exists']:
                st = 'Found'
            else:
                st = 'Missing on Disk'
            if flt != 'All Statuses' and st != flt:
                continue
            rows.append((item['book_id'], item['book_title'], item['category_path'], item['pdf_filename'], st, item['src_path']))

        self.tbl_pdf.setRowCount(len(rows))
        for r_idx, r in enumerate(rows):
            for c_idx in range(5):
                cell = QtWidgets.QTableWidgetItem(str(r[c_idx]))
                cell.setData(Qt.UserRole, r[5])
                self.tbl_pdf.setItem(r_idx, c_idx, cell)

    def _on_pdf_row_double_click(self, item):
        src = item.data(Qt.UserRole)
        if src and os.path.isfile(src):
            self._open_path(src)

    def start_pdf_copy(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        keywords, scope, match_all, org_cat, overwrite, pdf_dir, dest_dir = self._pdf_params()
        if not os.path.isdir(pdf_dir):
            QtWidgets.QMessageBox.warning(self, 'PDF Folder Missing', f'PDF source folder not found:\n{pdf_dir}')
            return
        snapshot = list(self.books)

        def job(emit_prog):
            t0 = time.perf_counter()
            stats = copy_matching_pdfs(
                snapshot,
                pdf_source_dir=pdf_dir,
                dest_dir=dest_dir,
                keywords=keywords,
                scope=scope,
                match_all=match_all,
                organize_by_category=org_cat,
                overwrite=overwrite,
                progress_cb=lambda d, tot: emit_prog(d, tot, 'Copying matching PDFs'),
                cancel_event=self.cancel_event,
            )
            elapsed = time.perf_counter() - t0
            return (
                f"PDF copy finished in {elapsed:.2f}s: {stats['copied']} copied, "
                f"{stats['skipped_existing']} skipped existing, {stats['missing']} missing, "
                f"{stats['no_pdf']} without PDF -> {dest_dir}"
            )

        self._run_task('Copying Matching PDFs', job, self._on_simple_task_done)

    def start_search(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        query = self.ed_search_q.text().strip()
        if not query:
            QtWidgets.QMessageBox.warning(self, 'Empty Query', 'Enter a search query first.')
            return

        is_content = 'Content' in self.cmb_search_mode.currentText()
        cat = self.cmb_search_cat.currentText()
        case_sens = self.chk_search_case.isChecked()
        use_regex = self.chk_search_regex.isChecked()
        limit = self.spn_search_limit.value()
        workers = self.spn_workers.value()
        target_books = [b for b in self.books if cat == 'All Categories' or cat in b.get('categories', [])]

        if use_regex:
            try:
                re.compile(query, 0 if case_sens else re.IGNORECASE)
            except re.error as err:
                QtWidgets.QMessageBox.warning(self, 'Invalid Regex', f'Regular expression error:\n{err}')
                return

        if not is_content:
            if self.catalog_path and os.path.isfile(self.catalog_path) and not self.toc_in_memory:
                catalog_path = self.catalog_path

                def job(emit_prog):
                    t0 = time.perf_counter()
                    hits = mj_catalog.search_toc(
                        catalog_path,
                        query=query,
                        limit=limit,
                        case_sensitive=case_sens,
                        use_regex=use_regex,
                        category=cat,
                        progress_cb=lambda d, tot, msg: emit_prog(d, tot, msg),
                        cancel_event=self.cancel_event,
                    )
                    return hits, time.perf_counter() - t0, query

                self._run_task('Searching Catalogue Headings', job, self._on_search_done,
                               detail='Querying the catalogue database …')
                return

            t0 = time.perf_counter()
            rx = re.compile(query, 0 if case_sens else re.IGNORECASE) if use_regex else None
            needle = query if case_sens else query.lower()
            hits = []
            for b in target_books:
                for entry in b.get('table_of_contents', []):
                    h = entry.get('heading', '')
                    matched = bool(rx.search(h)) if rx else (needle in (h if case_sens else h.lower()))
                    if matched:
                        hits.append({
                            'book_id': b.get('book_id', ''),
                            'book_title': b.get('book_title', ''),
                            'category_path': b.get('category_path', ''),
                            'page': entry.get('page', '1'),
                            'snippet': h,
                            'pdf_anchor': entry.get('pdf_anchor', ''),
                        })
                        if len(hits) >= limit:
                            break
                if len(hits) >= limit:
                    break
            self._on_search_done((hits, time.perf_counter() - t0, query))
            return

        def job(emit_prog):
            t0 = time.perf_counter()
            hits = search_content_across_books(
                target_books,
                query=query,
                case_sensitive=case_sens,
                use_regex=use_regex,
                max_results=limit,
                workers=workers,
                progress_cb=lambda d, tot: emit_prog(d, tot, 'Searching page content'),
                cancel_event=self.cancel_event,
            )
            return hits, time.perf_counter() - t0, query

        self._run_task('Full-Text Content Search', job, self._on_search_done)

    def _on_search_done(self, payload):
        hits, elapsed, query = payload
        self.search_results = hits
        self.last_search_query = query
        self._fill_simple_table(
            self.tbl_search,
            [
                (
                    r.get('book_id', ''),
                    r.get('book_title', ''),
                    r.get('category_path', ''),
                    r.get('page', ''),
                    r.get('snippet', ''),
                    r.get('pdf_anchor', ''),
                )
                for r in hits
            ],
        )
        msg = f'Search complete: {len(hits)} matches in {elapsed:.2f}s'
        self.lbl_search_count.setText(f'{len(hits)} matches ({elapsed:.2f}s)')
        self._set_busy(False, msg)
        self._log(msg)

    def _on_search_double_click(self, item):
        row = item.row()
        if 0 <= row < len(self.search_results):
            hit = self.search_results[row]
            hl = '' if self.chk_search_regex.isChecked() else getattr(self, 'last_search_query', '')
            self._jump_to_book(hit['book_id'], target_page=hit.get('page', 1), highlight=hl)

    def _export_search_results(self, fmt):
        if not self.search_results:
            QtWidgets.QMessageBox.information(self, 'No Results', 'Run a search first.')
            return
        out_dir = self.ed_output_dir.text().strip()
        os.makedirs(out_dir, exist_ok=True)
        if fmt == 'csv':
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save CSV', os.path.join(out_dir, 'search_results.csv'), 'CSV (*.csv)')
            if path:
                with open(path, 'w', encoding='utf-8-sig', newline='') as f:
                    w = csv.writer(f)
                    w.writerow(['book_id', 'book_title', 'category_path', 'page', 'match', 'pdf_anchor'])
                    for r in self.search_results:
                        w.writerow([r['book_id'], r['book_title'], r['category_path'], r['page'], r['snippet'], r['pdf_anchor']])
                self._log(f'Exported search results CSV: {path}')
        else:
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save JSON', os.path.join(out_dir, 'search_results.json'), 'JSON (*.json)')
            if path:
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(self.search_results, f, ensure_ascii=False, indent=2)
                self._log(f'Exported search results JSON: {path}')

    def run_health_audit(self):
        if not self.books:
            QtWidgets.QMessageBox.information(self, 'No Library Loaded', 'Scan a .mjbz library first.')
            return
        snapshot = list(self.books)
        pdf_dir = self.ed_pdf_dir.text().strip()

        def job(_emit):
            return audit_library(snapshot, pdf_dir=pdf_dir)

        self._run_task('Running Library Health Audit', job, self._on_audit_done)

    def _on_audit_done(self, payload):
        summary, issues = payload
        self.audit_issues = issues
        issue_types = sorted({i['issue_type'] for i in issues})
        self.cmb_audit_filter.blockSignals(True)
        self.cmb_audit_filter.clear()
        self.cmb_audit_filter.addItems(['All Issue Types', *issue_types])
        self.cmb_audit_filter.blockSignals(False)
        self._render_audit_table()
        msg = (
            f"No PDF: {summary['missing_pdf_field']} | Missing on Disk: {summary['missing_pdf_on_disk']} | "
            f"Empty TOC: {summary['no_toc_headings']} | No Text: {summary['no_content_text']} | "
            f"Dup Titles: {summary['duplicate_titles']}"
        )
        self.lbl_audit_summary.setText(msg)
        self._set_busy(False, 'Health audit complete')
        self._log(f'Audit complete -> {msg}')

    def _render_audit_table(self):
        flt = self.cmb_audit_filter.currentText()
        rows = [
            (i['book_id'], i['book_title'], i['issue_type'], i['detail'])
            for i in self.audit_issues
            if flt == 'All Issue Types' or i['issue_type'] == flt
        ]
        self._fill_simple_table(self.tbl_audit, rows)

    def _on_audit_double_click(self, item):
        bid = self.tbl_audit.item(item.row(), 0).text().split(',')[0].strip()
        if bid in self.book_by_id:
            self._jump_to_book(bid)

    def _export_audit(self, fmt):
        if not self.audit_issues:
            QtWidgets.QMessageBox.information(self, 'No Audit Data', 'Run Health Audit first.')
            return
        out_dir = self.ed_output_dir.text().strip()
        os.makedirs(out_dir, exist_ok=True)
        if fmt == 'csv':
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save Audit CSV', os.path.join(out_dir, 'library_audit.csv'), 'CSV (*.csv)')
            if path:
                with open(path, 'w', encoding='utf-8-sig', newline='') as f:
                    w = csv.writer(f)
                    w.writerow(['book_id', 'book_title', 'issue_type', 'detail'])
                    for i in self.audit_issues:
                        w.writerow([i['book_id'], i['book_title'], i['issue_type'], i['detail']])
                self._log(f'Audit CSV saved: {path}')
        else:
            path, _ = QtWidgets.QFileDialog.getSaveFileName(self, 'Save Audit JSON', os.path.join(out_dir, 'library_audit.json'), 'JSON (*.json)')
            if path:
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(self.audit_issues, f, ensure_ascii=False, indent=2)
                self._log(f'Audit JSON saved: {path}')

    def _browse_sql_db(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            'Select .mjbz File',
            self.ed_input_dir.text().strip(),
            'MJBZ Databases (*.mjbz);;All Files (*.*)',
        )
        if path:
            self.ed_sql_db.setText(path)

    def _use_selected_book_for_sql(self):
        if self.selected_book and self.selected_book.get('file_path'):
            self.ed_sql_db.setText(self.selected_book['file_path'])
            self._execute_sql_query()
        else:
            QtWidgets.QMessageBox.information(self, 'No Selection', 'Select a book in Library & Reader first.')

    def _run_quick_sql(self, sql):
        self.ed_sql_query.setText(sql)
        if not self.ed_sql_db.text().strip() and self.selected_book and self.selected_book.get('file_path'):
            self.ed_sql_db.setText(self.selected_book['file_path'])
        self._execute_sql_query()

    def _execute_sql_query(self):
        db_path = self.ed_sql_db.text().strip()
        sql = self.ed_sql_query.text().strip()
        if not db_path or not os.path.isfile(db_path):
            QtWidgets.QMessageBox.warning(self, 'Database Missing', 'Select a valid .mjbz file first.')
            return
        if not sql:
            return
        try:
            cols, rows = run_readonly_sql(db_path, sql)
            self.tbl_sql.clear()
            self.tbl_sql.setRowCount(0)
            self.tbl_sql.setColumnCount(len(cols))
            self.tbl_sql.setHorizontalHeaderLabels(cols)
            self._fill_simple_table(self.tbl_sql, [[str(v) if v is not None else '' for v in r] for r in rows])
            self.lbl_status.setText(f'SQL returned {len(rows)} rows')
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, 'SQL Error', str(exc))

    def _on_simple_task_done(self, msg):
        self._set_busy(False, msg)
        self._log(msg)
        QtWidgets.QMessageBox.information(self, 'Completed', msg)


def _close_splash():
    """Dismiss the PyInstaller splash screen (only present in the frozen build)."""
    try:
        import pyi_splash  # type: ignore
        pyi_splash.close()
    except Exception:
        pass


def main():
    selftest = '--selftest' in sys.argv[1:]
    if selftest:
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle('Fusion')
    win = MaktabaJibreelMainWindow()
    win.show()
    _close_splash()
    if selftest:
        QtCore.QTimer.singleShot(60, app.quit)
        app.exec()

        export_result = 'skipped'
        export_failed = False
        try:
            sample = {
                'book_id': 'selftest',
                'book_title': 'Selftest Book',
                'author': 'Author',
                'publisher': 'Publisher',
                'language': 'ur',
                'page_count': 1,
                'description': '',
                'version': '1',
                'file_name': 'selftest.mjbz',
                'pdf_filename': '',
                'has_text': True,
                'categories': ['Selftest Category'],
                'category_path': 'Selftest Category',
                'category_nodes': [{'mjcn': 1, 'name': 'Selftest Category', 'p_mjcn': 0, 'sort_key': 1}],
                'table_of_contents': [{'heading': 'Heading', 'page': '1', 'pdf_anchor': '#page=1'}],
                'raw_information': {'Name': 'Selftest Book'},
            }
            out_dir = os.path.join(tempfile.gettempdir(), 'maktaba_jibreel_selftest_export')
            options = mjx.ExportOptions(
                output_dir=out_dir,
                subfolder='',
                sections={'information', 'categories', 'table_of_contents', 'raw_information'},
                fields={'book_id', 'book_title'},
                formats={'csv', 'json', 'xlsx', 'yaml', 'xml', 'sqlite', 'html'},
            )
            summary = mjx.run_export([sample], options)
            export_result = (
                f"files={len(summary['files'])} "
                f"errors={summary['errors']} warnings={summary['warnings']}"
            )
            export_failed = bool(summary['errors'])
        except Exception as exc:  # noqa: BLE001 - report any bundling problem
            export_result = f'ERROR {exc}'
            export_failed = True

        result = (
            f'SELFTEST {"FAIL" if export_failed else "OK"} pages={win.stack.count()} '
            f'nav={len(win.nav_buttons)} formats={win.ce_format_list.count()} '
            f'fields={win.ce_field_list.count()} frozen={getattr(sys, "frozen", False)} '
            f'dir={SCRIPT_DIR} export[{export_result}]'
        )
        try:
            with open(os.path.join(tempfile.gettempdir(), 'maktaba_jibreel_selftest.log'), 'w', encoding='utf-8') as f:
                f.write(result + '\n')
        except Exception:
            pass
        try:
            print(result)
        except Exception:
            pass
        sys.exit(1 if export_failed else 0)
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
