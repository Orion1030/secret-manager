"""Login dialog for master password entry"""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
    QFileDialog
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIcon, QFont

from secret_manager.core.config import Config


class LoginDialog(QDialog):
    """Dialog for master password authentication"""
    
    login_success = Signal()  # Emitted when login succeeds
    db_path_changed = Signal(str)  # Emitted when the user picks a new vault DB location
    
    def __init__(self, parent=None, is_first_setup: bool = False):
        """
        Initialize login dialog.
        
        Args:
            parent: Parent widget
            is_first_setup: True if this is first vault setup (show confirmation field)
        """
        super().__init__(parent)
        self.is_first_setup = is_first_setup
        self.master_password = ""
        self.setup_ui()
    
    def setup_ui(self):
        """Set up UI components"""
        self.setWindowTitle("Secret Manager - Login")
        self.setModal(True)
        self.setMinimumWidth(400)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        
        layout = QVBoxLayout()
        
        # Title
        title_label = QLabel("Secret Manager")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title_label.setFont(title_font)
        layout.addWidget(title_label)
        
        # Subtitle
        if self.is_first_setup:
            subtitle = QLabel("Create Master Password")
        else:
            subtitle = QLabel("Enter Master Password")
        layout.addWidget(subtitle)
        
        layout.addSpacing(20)
        
        # Password field
        layout.addWidget(QLabel("Master Password:"))
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setMinimumHeight(35)
        self.password_input.returnPressed.connect(self.validate_and_login)
        layout.addWidget(self.password_input)
        
        # Confirmation field (for first setup)
        if self.is_first_setup:
            layout.addWidget(QLabel("Confirm Password:"))
            self.confirm_input = QLineEdit()
            self.confirm_input.setEchoMode(QLineEdit.Password)
            self.confirm_input.setMinimumHeight(35)
            self.confirm_input.returnPressed.connect(self.validate_and_login)
            layout.addWidget(self.confirm_input)
            
            # Password requirements
            requirements = QLabel(
                "Requirements:\n"
                "• At least 8 characters\n"
                "• Mix of letters, numbers, and symbols recommended"
            )
            requirements.setStyleSheet("color: #666; font-size: 11px;")
            layout.addWidget(requirements)
        
        layout.addSpacing(20)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        if not self.is_first_setup:
            cancel_btn = QPushButton("Cancel")
            cancel_btn.clicked.connect(self.reject)
            button_layout.addWidget(cancel_btn)
        
        login_btn = QPushButton("Login" if not self.is_first_setup else "Create Vault")
        login_btn.setMinimumHeight(35)
        login_btn.clicked.connect(self.validate_and_login)
        button_layout.addWidget(login_btn)
        
        layout.addLayout(button_layout)
        
        # Database location (lets the user point the app at a DB file anywhere,
        # e.g. a synced folder or removable drive)
        layout.addSpacing(10)
        db_layout = QVBoxLayout()
        current_path = str(Config.get_db_path())
        self.db_path_label = QLabel(f"Database: {current_path}")
        self.db_path_label.setStyleSheet("color: #666; font-size: 10px;")
        self.db_path_label.setWordWrap(True)
        db_layout.addWidget(self.db_path_label)
        
        change_db_btn = QPushButton("Change Database Location...")
        change_db_btn.clicked.connect(self.on_change_db_location)
        db_layout.addWidget(change_db_btn)
        layout.addLayout(db_layout)
        
        self.setLayout(layout)
    
    def on_change_db_location(self):
        """Let the user choose (or create) a vault database file at a custom location"""
        current_path = str(Config.get_db_path())
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Choose Vault Database File",
            current_path,
            "SQLite Database (*.db);;All Files (*)",
            options=QFileDialog.DontConfirmOverwrite,
        )
        if not path:
            return
        
        Config.set_custom_db_path(path)
        self.db_path_label.setText(f"Database: {path}")
        self.db_path_changed.emit(path)
    
    def validate_and_login(self):
        """Validate password and emit login signal"""
        password = self.password_input.text()
        
        # Validation
        if not password:
            QMessageBox.warning(self, "Error", "Password cannot be empty")
            return
        
        if self.is_first_setup:
            # Validate first setup
            confirm = self.confirm_input.text()
            
            if password != confirm:
                QMessageBox.warning(self, "Error", "Passwords do not match")
                self.confirm_input.clear()
                return
            
            if len(password) < 8:
                QMessageBox.warning(
                    self,
                    "Error",
                    "Master password must be at least 8 characters"
                )
                return
        
        # Store password
        self.master_password = password
        
        # Emit signal and accept
        self.login_success.emit()
        self.accept()
    
    def get_password(self) -> str:
        """Get entered master password"""
        return self.master_password
    
    def reject(self):
        """Override reject to confirm exit"""
        reply = QMessageBox.question(
            self,
            "Exit",
            "Are you sure you want to exit?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            super().reject()
