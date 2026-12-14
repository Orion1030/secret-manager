"""Edit dialogs for creating and modifying vault entries"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QTextEdit, QPushButton,
    QMessageBox, QComboBox
)
from PySide6.QtCore import Qt, Signal
from typing import Optional, List, Dict, Any


class EditEntryDialog(QDialog):
    """Dialog for creating or editing a vault entry"""
    
    entry_saved = Signal(dict)  # Emitted with entry data when saved
    
    def __init__(
        self,
        parent=None,
        entry: Optional[Dict[str, Any]] = None,
        groups: Optional[List[str]] = None,
    ):
        """
        Initialize edit entry dialog.
        
        Args:
            parent: Parent widget
            entry: Entry data to edit (None for new entry)
            groups: List of existing groups for dropdown
        """
        super().__init__(parent)
        self.entry = entry or {}
        self.groups = groups or []
        self.is_new = entry is None
        
        self.setup_ui()
    
    def setup_ui(self):
        """Set up UI components"""
        self.setWindowTitle("New Entry" if self.is_new else "Edit Entry")
        self.setModal(True)
        self.setMinimumWidth(500)
        
        layout = QVBoxLayout()
        
        # Group field
        layout.addWidget(QLabel("Group:"))
        self.group_combo = QComboBox()
        self.group_combo.addItems(self.groups + ["Add New Group..."])
        if not self.is_new and "group" in self.entry:
            index = self.group_combo.findText(self.entry["group"])
            if index >= 0:
                self.group_combo.setCurrentIndex(index)
        layout.addWidget(self.group_combo)
        
        # Manual group input for new groups
        layout.addWidget(QLabel("Or Enter Custom Group:"))
        self.group_input = QLineEdit()
        self.group_input.setPlaceholderText("Leave blank to use dropdown selection")
        layout.addWidget(self.group_input)
        
        layout.addSpacing(10)
        
        # Name field
        layout.addWidget(QLabel("Entry Name:"))
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g., Gmail, Netflix, PayPal")
        if not self.is_new:
            self.name_input.setText(self.entry.get("name", ""))
        layout.addWidget(self.name_input)
        
        # User/Email field
        layout.addWidget(QLabel("Username or Email:"))
        self.user_input = QLineEdit()
        self.user_input.setPlaceholderText("e.g., john.doe@gmail.com")
        if not self.is_new:
            self.user_input.setText(self.entry.get("user", ""))
        layout.addWidget(self.user_input)
        
        # Password field
        layout.addWidget(QLabel("Password:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        if not self.is_new:
            self.password_input.setText(self.entry.get("password", ""))
        layout.addWidget(self.password_input)
        
        # Show password checkbox
        show_pwd_btn = QPushButton("Show Password")
        show_pwd_btn.setCheckable(True)
        show_pwd_btn.toggled.connect(self.on_toggle_password)
        layout.addWidget(show_pwd_btn)
        
        # Note field
        layout.addWidget(QLabel("Notes (Optional):"))
        self.note_input = QTextEdit()
        self.note_input.setPlaceholderText("Add any notes here...")
        self.note_input.setMinimumHeight(100)
        if not self.is_new:
            self.note_input.setPlainText(self.entry.get("note", ""))
        layout.addWidget(self.note_input)
        
        layout.addSpacing(20)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self.validate_and_save)
        button_layout.addWidget(save_btn)
        
        layout.addLayout(button_layout)
        
        self.setLayout(layout)
    
    def on_toggle_password(self, checked: bool):
        """Toggle password visibility"""
        if checked:
            self.password_input.setEchoMode(QLineEdit.Normal)
            self.sender().setText("Hide Password")
        else:
            self.password_input.setEchoMode(QLineEdit.Password)
            self.sender().setText("Show Password")
    
    def validate_and_save(self):
        """Validate input and save entry"""
        # Get group
        group = self.group_input.text().strip()
        if not group:
            group = self.group_combo.currentText()
            if group == "Add New Group...":
                QMessageBox.warning(self, "Error", "Please specify a group")
                return
        
        # Get other fields
        name = self.name_input.text().strip()
        user = self.user_input.text().strip()
        password = self.password_input.text()
        note = self.note_input.toPlainText().strip()
        
        # Validate required fields
        if not name:
            QMessageBox.warning(self, "Error", "Entry name is required")
            return
        
        if not user:
            QMessageBox.warning(self, "Error", "Username/email is required")
            return
        
        if not password:
            QMessageBox.warning(self, "Error", "Password is required")
            return
        
        # Build entry data
        entry_data = {
            "group": group,
            "name": name,
            "user": user,
            "password": password,
            "note": note,
        }
        
        if not self.is_new and "id" in self.entry:
            entry_data["id"] = self.entry["id"]
        
        # Emit signal and close
        self.entry_saved.emit(entry_data)
        self.accept()
