"""Main application window with vault table and toolbar"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QLineEdit, QPushButton, QStatusBar, QHeaderView, QMessageBox, QApplication, QLabel
)
from PySide6.QtCore import Qt, QTimer, Signal, QEvent
from PySide6.QtGui import QFont
from typing import Optional, List, Dict, Any

from secret_manager.core.clipboard_service import ClipboardService
from secret_manager.core.config import Config


# Column indices
COL_SELECT = 0
COL_GROUP = 1
COL_NAME = 2
COL_USER = 3
COL_PASSWORD = 4
COL_NOTE = 5

REVEAL_DURATION_MS = 8000  # How long a revealed password/note stays visible


class MainWindow(QMainWindow):
    """Main application window with vault entries table"""

    # Signals consumed by the application controller (app.py)
    lock_requested = Signal()
    logout_requested = Signal()
    add_entry_requested = Signal()
    edit_entry_requested = Signal(int)          # entry_id
    delete_entries_requested = Signal(list)     # list[int] of entry_ids
    search_requested = Signal(str)
    activity_detected = Signal()                # any user interaction (for auto-lock)

    def __init__(self, parent=None, clipboard_service: Optional[ClipboardService] = None):
        """Initialize main window"""
        super().__init__(parent)
        self.setWindowTitle("Secret Manager")
        self.setMinimumSize(1000, 600)

        # Data
        self.entries: List[Dict[str, Any]] = []
        self._revealed_rows: set = set()  # rows currently showing plaintext password/note

        self.clipboard_service = clipboard_service or ClipboardService(
            clear_timeout=Config.CLIPBOARD_CLEAR_TIMEOUT
        )

        # Setup UI
        self.setup_ui()

        # Any mouse/keyboard activity in the window resets the auto-lock timer
        self.installEventFilter(self)

        # Debounce search input so we don't hammer the DB on every keystroke
        self._search_debounce = QTimer(self)
        self._search_debounce.setSingleShot(True)
        self._search_debounce.setInterval(300)
        self._search_debounce.timeout.connect(self._emit_search)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def setup_ui(self):
        """Set up UI components"""
        central_widget = QWidget()
        main_layout = QVBoxLayout()

        # Top toolbar section
        toolbar = self.create_toolbar()
        main_layout.addLayout(toolbar)

        # Search bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by group, name, or email...")
        self.search_input.textChanged.connect(self.on_search_changed)
        search_layout.addWidget(self.search_input)
        main_layout.addLayout(search_layout)

        # Entries table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Select", "Group", "Name", "User/Email", "Password", "Note"
        ])

        # Configure table
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_SELECT, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_GROUP, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_NAME, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_USER, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_PASSWORD, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_NOTE, QHeaderView.ResizeToContents)

        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.cellClicked.connect(self.on_cell_clicked)
        self.table.cellDoubleClicked.connect(self.on_cell_double_clicked)

        main_layout.addWidget(self.table)

        # Status bar
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready")

        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

    def create_toolbar(self) -> QHBoxLayout:
        """Create toolbar with buttons"""
        layout = QHBoxLayout()

        add_btn = QPushButton("+ Add Entry")
        add_btn.clicked.connect(self.on_add_entry)
        layout.addWidget(add_btn)

        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self.on_edit_entry)
        layout.addWidget(edit_btn)

        delete_btn = QPushButton("Delete Selected")
        delete_btn.setStyleSheet("QPushButton { background-color: #ff4444; color: white; }")
        delete_btn.clicked.connect(self.on_delete_selected)
        layout.addWidget(delete_btn)

        layout.addSpacing(20)

        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self.on_select_all)
        layout.addWidget(select_all_btn)

        clear_sel_btn = QPushButton("Clear Selection")
        clear_sel_btn.clicked.connect(self.on_clear_selection)
        layout.addWidget(clear_sel_btn)

        layout.addSpacing(20)

        lock_btn = QPushButton("🔒 Lock")
        lock_btn.clicked.connect(self.on_lock_vault)
        layout.addWidget(lock_btn)

        exit_btn = QPushButton("Exit")
        exit_btn.clicked.connect(self.on_exit)
        layout.addWidget(exit_btn)

        layout.addStretch()

        return layout

    # ------------------------------------------------------------------
    # Data population
    # ------------------------------------------------------------------
    def populate_entries(self, entries: List[Dict[str, Any]]) -> None:
        """
        Populate table with entries.

        Args:
            entries: List of entry dicts with fields: id, group, name, user, password, note
        """
        self.entries = entries
        self._revealed_rows.clear()
        self.table.setRowCount(0)

        for row_idx, entry in enumerate(entries):
            self.table.insertRow(row_idx)

            # Checkbox column (drives multi-select for bulk delete)
            checkbox_item = QTableWidgetItem("")
            checkbox_item.setFlags(
                Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable
            )
            checkbox_item.setCheckState(Qt.Unchecked)
            checkbox_item.setData(Qt.UserRole, entry.get("id"))
            self.table.setItem(row_idx, COL_SELECT, checkbox_item)

            # Group
            group_item = QTableWidgetItem(entry.get("group", ""))
            group_item.setFlags(group_item.flags() & ~Qt.ItemIsEditable)
            group_item.setData(Qt.UserRole, entry.get("id"))
            self.table.setItem(row_idx, COL_GROUP, group_item)

            # Name
            name_item = QTableWidgetItem(entry.get("name", ""))
            name_item.setFlags(name_item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(row_idx, COL_NAME, name_item)

            # User/Email (click to copy)
            user_item = QTableWidgetItem(entry.get("user", ""))
            user_item.setFlags(user_item.flags() & ~Qt.ItemIsEditable)
            user_item.setData(Qt.UserRole + 1, "copy_user")
            user_item.setToolTip("Click to copy")
            self.table.setItem(row_idx, COL_USER, user_item)

            # Password (masked, click to copy, double-click to reveal)
            pwd_item = QTableWidgetItem("•" * 10)
            pwd_item.setFlags(pwd_item.flags() & ~Qt.ItemIsEditable)
            pwd_item.setData(Qt.UserRole + 1, "copy_pwd")
            pwd_item.setData(Qt.UserRole + 2, entry.get("password", ""))
            pwd_item.setToolTip("Click to copy, double-click to reveal")
            self.table.setItem(row_idx, COL_PASSWORD, pwd_item)

            # Note (masked, double-click to reveal)
            note = entry.get("note", "")
            note_display = ("•" * 5) if note else ""
            note_item = QTableWidgetItem(note_display)
            note_item.setFlags(note_item.flags() & ~Qt.ItemIsEditable)
            note_item.setData(Qt.UserRole + 1, "reveal_note")
            note_item.setData(Qt.UserRole + 2, note)
            note_item.setToolTip("Double-click to reveal" if note else "")
            self.table.setItem(row_idx, COL_NOTE, note_item)

        self.statusBar().showMessage(f"{len(entries)} entr{'y' if len(entries) == 1 else 'ies'}")

    # ------------------------------------------------------------------
    # Table interactions
    # ------------------------------------------------------------------
    def on_cell_clicked(self, row: int, col: int):
        """Handle single-click cell actions (copy)"""
        self.activity_detected.emit()
        item = self.table.item(row, col)
        if item is None:
            return
        action = item.data(Qt.UserRole + 1)

        if action == "copy_user":
            self.copy_to_clipboard(item.text(), "username/email")
        elif action == "copy_pwd":
            value = item.data(Qt.UserRole + 2)
            self.copy_to_clipboard(value, "password")

    def on_cell_double_clicked(self, row: int, col: int):
        """Handle double-click cell actions (reveal password/note inline)"""
        self.activity_detected.emit()
        item = self.table.item(row, col)
        if item is None:
            return
        action = item.data(Qt.UserRole + 1)

        if action == "copy_pwd":
            self._reveal_cell(row, COL_PASSWORD, item.data(Qt.UserRole + 2), mask_char="•" * 10)
        elif action == "reveal_note":
            value = item.data(Qt.UserRole + 2)
            if value:
                self._reveal_cell(row, COL_NOTE, value, mask_char="•" * 5)

    def _reveal_cell(self, row: int, col: int, plaintext: str, mask_char: str):
        """Temporarily show plaintext in a cell, then revert to masked display"""
        item = self.table.item(row, col)
        if item is None:
            return
        item.setText(plaintext)
        self._revealed_rows.add((row, col))

        def _hide():
            # Guard against the table having been repopulated in the meantime
            current_item = self.table.item(row, col)
            if current_item is not None and (row, col) in self._revealed_rows:
                current_item.setText(mask_char)
                self._revealed_rows.discard((row, col))

        QTimer.singleShot(REVEAL_DURATION_MS, _hide)

    def copy_to_clipboard(self, text: str, label: str = "value"):
        """Copy text to clipboard via the shared ClipboardService (auto-clears)"""
        if not text:
            return
        try:
            self.clipboard_service.copy_to_clipboard(text)
            timeout = getattr(self.clipboard_service, "clear_timeout", 30)
            self.statusBar().showMessage(
                f"Copied {label} to clipboard (clears in {timeout}s)", 4000
            )
        except Exception as e:
            QMessageBox.warning(self, "Clipboard Error", f"Failed to copy to clipboard:\n{e}")

    # ------------------------------------------------------------------
    # Selection helpers (checkbox-driven)
    # ------------------------------------------------------------------
    def get_selected_entry_ids(self) -> List[int]:
        """Return entry IDs whose checkbox is checked"""
        ids = []
        for row in range(self.table.rowCount()):
            item = self.table.item(row, COL_SELECT)
            if item is not None and item.checkState() == Qt.Checked:
                entry_id = item.data(Qt.UserRole)
                if entry_id is not None:
                    ids.append(entry_id)
        return ids

    def get_current_entry_id(self) -> Optional[int]:
        """Return the entry ID for the currently highlighted row (for Edit)"""
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, COL_GROUP)
        if item is None:
            return None
        return item.data(Qt.UserRole)

    def on_select_all(self):
        """Check every row's selection checkbox"""
        self.activity_detected.emit()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, COL_SELECT)
            if item is not None:
                item.setCheckState(Qt.Checked)

    def on_clear_selection(self):
        """Uncheck every row's selection checkbox"""
        self.activity_detected.emit()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, COL_SELECT)
            if item is not None:
                item.setCheckState(Qt.Unchecked)
        self.table.clearSelection()

    # ------------------------------------------------------------------
    # Toolbar actions -> signals for the application controller
    # ------------------------------------------------------------------
    def on_search_changed(self, text: str):
        """Debounce search input, then emit search_requested"""
        self.activity_detected.emit()
        self._search_debounce.start()

    def _emit_search(self):
        self.search_requested.emit(self.search_input.text())

    def on_add_entry(self):
        self.activity_detected.emit()
        self.add_entry_requested.emit()

    def on_edit_entry(self):
        self.activity_detected.emit()
        entry_id = self.get_current_entry_id()
        if entry_id is None:
            QMessageBox.warning(self, "Edit Entry", "Please select a row to edit.")
            return
        self.edit_entry_requested.emit(entry_id)

    def on_delete_selected(self):
        self.activity_detected.emit()
        entry_ids = self.get_selected_entry_ids()
        if not entry_ids:
            QMessageBox.warning(self, "Delete Entries", "Please check one or more entries to delete.")
            return
        self.delete_entries_requested.emit(entry_ids)

    def on_lock_vault(self):
        self.lock_requested.emit()

    def on_exit(self):
        reply = QMessageBox.question(
            self,
            "Exit",
            "Are you sure you want to exit?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.logout_requested.emit()
            self.close()

    # ------------------------------------------------------------------
    # Activity tracking (feeds LockManager.record_activity via app.py)
    # ------------------------------------------------------------------
    def eventFilter(self, obj, event):
        """Detect any mouse/keyboard interaction with the window to reset auto-lock"""
        if event.type() in (
            QEvent.MouseButtonPress,
            QEvent.MouseMove,
            QEvent.KeyPress,
            QEvent.Wheel,
        ):
            self.activity_detected.emit()
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        """Ensure clipboard is cleared when the window is closed"""
        try:
            self.clipboard_service.clear_now()
        except Exception:
            pass
        super().closeEvent(event)
