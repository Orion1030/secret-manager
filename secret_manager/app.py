"""Main application entry point"""

import sys
import time
import traceback
from typing import Optional
from PySide6.QtWidgets import QApplication, QMessageBox
from PySide6.QtCore import QTimer, Qt

from secret_manager.core.config import Config
from secret_manager.db.connection import DatabaseConnection
from secret_manager.db.schema import DatabaseSchema
from secret_manager.core.auth_service import AuthService
from secret_manager.core.vault_service import VaultService
from secret_manager.core.clipboard_service import ClipboardService
from secret_manager.security.lock_manager import LockManager
from secret_manager.security.audit_log import AuditLog
from secret_manager.ui.login_dialog import LoginDialog
from secret_manager.ui.main_window import MainWindow
from secret_manager.ui.edit_dialogs import EditEntryDialog


class SecretManagerApp:
    """Main application controller"""
    
    def __init__(self):
        """Initialize application"""
        self.app = QApplication.instance() or QApplication(sys.argv)
        
        # Initialize config and directories
        Config.initialize_directories()
        
        # Core services
        self.db_connection: Optional[DatabaseConnection] = None
        self.auth_service: Optional[AuthService] = None
        self.vault_service: Optional[VaultService] = None
        self.clipboard_service = ClipboardService(
            clear_timeout=Config.CLIPBOARD_CLEAR_TIMEOUT,
            on_clear_callback=self.on_clipboard_cleared,
        )
        self.lock_manager = LockManager(
            inactivity_timeout=Config.AUTO_LOCK_TIMEOUT,
            on_lock_callback=self.on_auto_lock,
        )
        self.audit_log = AuditLog(Config.get_log_path())
        
        # UI
        self.login_dialog: Optional[LoginDialog] = None
        self.main_window: Optional[MainWindow] = None
        
        # Timers
        self.activity_timer = QTimer()
        self.activity_timer.timeout.connect(self.check_inactivity)
        self.activity_timer.start(1000)  # Check every second
    
    def run(self) -> int:
        """Run the application"""
        try:
            # Initialize database
            self.db_connection = DatabaseConnection(Config.get_db_path())
            self.auth_service = AuthService(self.db_connection)
            
            # Initialize database schema
            schema = DatabaseSchema(self.db_connection)
            schema.initialize()
            
            # Check if vault exists
            if self.auth_service.vault_exists():
                # Show login dialog
                self.show_login_dialog()
            else:
                # Show first-time setup
                self.show_first_setup_dialog()
            
            return self.app.exec()
        
        except Exception as e:
            QMessageBox.critical(
                None,
                "Initialization Error",
                f"Failed to initialize application:\n{str(e)}\n\n{traceback.format_exc()}"
            )
            return 1
    
    def show_login_dialog(self):
        """Show login dialog"""
        self.login_dialog = LoginDialog(is_first_setup=False)
        self.login_dialog.login_success.connect(self.on_login_success)
        self.login_dialog.db_path_changed.connect(self.on_db_path_changed)
        
        if self.login_dialog.exec() == LoginDialog.Rejected:
            self.app.quit()
    
    def show_first_setup_dialog(self):
        """Show first-time setup dialog"""
        self.login_dialog = LoginDialog(is_first_setup=True)
        self.login_dialog.login_success.connect(self.on_first_setup_complete)
        self.login_dialog.db_path_changed.connect(self.on_db_path_changed)
        
        if self.login_dialog.exec() == LoginDialog.Rejected:
            self.app.quit()
    
    def on_db_path_changed(self, new_path: str):
        """
        Re-point the app at a different vault database file.
        
        Closes the current DB connection, opens the new one, ensures its
        schema is initialized, and re-shows the correct dialog (login vs.
        first-time setup) based on whether a vault already exists there.
        """
        try:
            if self.db_connection is not None:
                self.db_connection.close()
            
            self.db_connection = DatabaseConnection(Config.get_db_path())
            self.auth_service = AuthService(self.db_connection)
            
            schema = DatabaseSchema(self.db_connection)
            schema.initialize()
            
            if self.login_dialog is not None:
                self.login_dialog.reject()
            
            if self.auth_service.vault_exists():
                self.show_login_dialog()
            else:
                self.show_first_setup_dialog()
        
        except Exception as e:
            QMessageBox.critical(
                None,
                "Database Error",
                f"Failed to switch database location:\n{str(e)}"
            )
    
    def on_login_success(self):
        """Handle successful login"""
        try:
            password = self.login_dialog.get_password()
            
            # Authenticate
            keys = self.auth_service.authenticate(password)
            
            if keys is None:
                # Wrong password - show fake vault
                self.audit_log.log_login_failure("Wrong password")
                
                reply = QMessageBox.warning(
                    self.login_dialog,
                    "Wrong Password",
                    "The password you entered is incorrect.",
                    QMessageBox.Retry | QMessageBox.Exit
                )
                
                if reply == QMessageBox.Retry:
                    self.show_login_dialog()
                else:
                    self.app.quit()
                return
            
            # Create vault service with real keys
            self.vault_service = VaultService(self.db_connection, keys, is_fake=False)
            
            self.audit_log.log_login_success()
            self.lock_manager.unlock()
            
            # Show main window
            self.show_main_window()
        
        except Exception as e:
            QMessageBox.critical(
                self.login_dialog,
                "Login Error",
                f"Login failed:\n{str(e)}"
            )
            self.show_login_dialog()
    
    def on_first_setup_complete(self):
        """Handle first-time vault setup completion"""
        try:
            password = self.login_dialog.get_password()
            
            # Initialize vault
            keys, _ = self.auth_service.initialize_vault(password)
            
            # Create vault service
            self.vault_service = VaultService(self.db_connection, keys, is_fake=False)
            
            self.audit_log.log_login_success()
            self.lock_manager.unlock()
            
            # Show main window
            self.show_main_window()
        
        except Exception as e:
            QMessageBox.critical(
                self.login_dialog,
                "Setup Error",
                f"Failed to setup vault:\n{str(e)}"
            )
            self.show_first_setup_dialog()
    
    def show_main_window(self):
        """Show main application window"""
        self.main_window = MainWindow(clipboard_service=self.clipboard_service)
        self.main_window.lock_requested.connect(self.on_lock_vault)
        self.main_window.logout_requested.connect(self.on_logout)
        self.main_window.add_entry_requested.connect(self.handle_add_entry)
        self.main_window.edit_entry_requested.connect(self.handle_edit_entry)
        self.main_window.delete_entries_requested.connect(self.handle_delete_entries)
        self.main_window.search_requested.connect(self.handle_search)
        self.main_window.activity_detected.connect(self.lock_manager.record_activity)
        
        # Load and display entries
        self.refresh_entries()
        
        self.main_window.show()
        self.lock_manager.unlock()
    
    def refresh_entries(self):
        """Refresh and display vault entries"""
        if not self.vault_service or not self.main_window:
            return
        
        try:
            entries = self.vault_service.get_entries()
            
            # Convert to display format
            display_entries = []
            for entry in entries:
                display_entries.append({
                    "id": entry.id,
                    "group": entry.group,
                    "name": entry.name,
                    "user": entry.user,
                    "password": entry.password,
                    "note": entry.note,
                })
            
            self.main_window.populate_entries(display_entries)
            self.main_window.statusBar().showMessage(
                f"Loaded {len(display_entries)} entries"
            )
        
        except Exception as e:
            QMessageBox.warning(
                self.main_window,
                "Error",
                f"Failed to load entries:\n{str(e)}"
            )
    
    def on_lock_vault(self):
        """Handle vault lock request"""
        self.lock_manager.lock_now()
        self.audit_log.log_vault_locked()
        
        if self.main_window:
            self.main_window.hide()
        
        self.show_login_dialog()
    
    def on_auto_lock(self):
        """Handle automatic lock due to inactivity"""
        self.audit_log.log_vault_locked()
        
        if self.main_window:
            self.main_window.hide()
        
        QMessageBox.information(
            None,
            "Vault Locked",
            "Vault automatically locked due to inactivity."
        )
        
        self.show_login_dialog()
    
    def on_logout(self):
        """Handle logout"""
        self.audit_log.log_logout()
        self.lock_manager.lock_now()
        self.clipboard_service.clear_now()
        
        if self.main_window:
            self.main_window.hide()
        
        self.app.quit()
    
    def on_clipboard_cleared(self):
        """Callback when clipboard is auto-cleared"""
        self.audit_log.log_clipboard_clear()
    
    def check_inactivity(self):
        """
        Periodic tick (called every second).
        
        Actual inactivity tracking is timer-based inside LockManager itself
        (restarted on every MainWindow.activity_detected signal). This tick
        is kept as a hook for future UI feedback (e.g. a lock countdown).
        """
        pass
    
    def handle_add_entry(self):
        """Handle add entry request from main window"""
        if not self.main_window or not self.vault_service:
            return
        
        try:
            # Get list of existing groups
            entries = self.vault_service.get_entries()
            groups = sorted(set(e.group for e in entries if e.group))
            
            # Show add dialog
            dialog = EditEntryDialog(
                parent=self.main_window,
                entry=None,
                groups=groups
            )
            dialog.entry_saved.connect(self.on_entry_saved)
            dialog.exec()
        
        except Exception as e:
            QMessageBox.critical(
                self.main_window,
                "Error",
                f"Failed to open add dialog:\n{str(e)}"
            )
    
    def handle_edit_entry(self, entry_id: int):
        """Handle edit entry request"""
        if not self.main_window or not self.vault_service:
            return
        
        try:
            # Get entry details
            entry = self.vault_service.get_entry(entry_id)
            if not entry:
                QMessageBox.warning(self.main_window, "Error", "Entry not found")
                return
            
            # Get list of existing groups
            entries = self.vault_service.get_entries()
            groups = sorted(set(e.group for e in entries if e.group))
            
            # Show edit dialog
            entry_dict = {
                "id": entry.id,
                "group": entry.group,
                "name": entry.name,
                "user": entry.user,
                "password": entry.password,
                "note": entry.note,
            }
            
            dialog = EditEntryDialog(
                parent=self.main_window,
                entry=entry_dict,
                groups=groups
            )
            dialog.entry_saved.connect(self.on_entry_saved)
            dialog.exec()
        
        except Exception as e:
            QMessageBox.critical(
                self.main_window,
                "Error",
                f"Failed to open edit dialog:\n{str(e)}"
            )
    
    def handle_delete_entries(self, entry_ids: list):
        """Handle delete entries request"""
        if not self.main_window or not self.vault_service:
            return
        
        try:
            count = len(entry_ids)
            reply = QMessageBox.question(
                self.main_window,
                "Confirm Delete",
                f"Delete {count} entry(ies)? This cannot be undone.",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                for entry_id in entry_ids:
                    self.vault_service.delete_entry(entry_id)
                self.audit_log.log_entries_deleted(count, entry_ids)
                
                self.refresh_entries()
                self.main_window.statusBar().showMessage(
                    f"Deleted {count} entry(ies)",
                    3000
                )
        
        except Exception as e:
            QMessageBox.critical(
                self.main_window,
                "Error",
                f"Failed to delete entries:\n{str(e)}"
            )
    
    def handle_search(self, query: str):
        """Handle search request"""
        if not self.main_window or not self.vault_service:
            return
        
        try:
            if not query.strip():
                # Empty search - show all
                self.refresh_entries()
                return
            
            # Search by group, name, or user
            entries = self.vault_service.search(query)
            
            # Convert to display format
            display_entries = []
            for entry in entries:
                display_entries.append({
                    "id": entry.id,
                    "group": entry.group,
                    "name": entry.name,
                    "user": entry.user,
                    "password": entry.password,
                    "note": entry.note,
                })
            
            self.main_window.populate_entries(display_entries)
            self.main_window.statusBar().showMessage(
                f"Found {len(display_entries)} entry(ies)"
            )
        
        except Exception as e:
            QMessageBox.critical(
                self.main_window,
                "Search Error",
                f"Search failed:\n{str(e)}"
            )
    
    def on_entry_saved(self, entry_data: dict):
        """Handle entry saved from dialog"""
        if not self.vault_service:
            return
        
        try:
            if entry_data.get("id"):
                # Update existing
                self.vault_service.update_entry(
                    entry_data["id"],
                    entry_data["group"],
                    entry_data["name"],
                    entry_data["user"],
                    entry_data["password"],
                    entry_data.get("note", "")
                )
                self.audit_log.log_entry_modified(entry_data["id"], entry_data["name"])
            else:
                # Add new
                entry = self.vault_service.add_entry(
                    entry_data["group"],
                    entry_data["name"],
                    entry_data["user"],
                    entry_data["password"],
                    entry_data.get("note", "")
                )
                self.audit_log.log_entry_created(entry.id, entry.name)
            
            self.refresh_entries()
            
            if self.main_window:
                self.main_window.statusBar().showMessage(
                    "Entry saved successfully",
                    3000
                )
        
        except Exception as e:
            QMessageBox.critical(
                self.main_window,
                "Save Error",
                f"Failed to save entry:\n{str(e)}"
            )



def main():
    """Entry point for the application"""
    app = SecretManagerApp()
    sys.exit(app.run())


if __name__ == "__main__":
    main()
