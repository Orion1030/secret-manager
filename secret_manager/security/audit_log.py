"""Audit logging - local audit trail of vault operations"""

import time
import json
from pathlib import Path
from typing import Dict, Any, Optional
from enum import Enum


class AuditEventType(Enum):
    """Types of audit events"""
    LOGIN_SUCCESS = "LOGIN_SUCCESS"
    LOGIN_FAILURE = "LOGIN_FAILURE"
    LOGOUT = "LOGOUT"
    ENTRY_CREATED = "ENTRY_CREATED"
    ENTRY_MODIFIED = "ENTRY_MODIFIED"
    ENTRY_DELETED = "ENTRY_DELETED"
    ENTRIES_DELETED = "ENTRIES_DELETED"
    CLIPBOARD_COPY = "CLIPBOARD_COPY"
    CLIPBOARD_CLEAR = "CLIPBOARD_CLEAR"
    PASSWORD_CHANGED = "PASSWORD_CHANGED"
    VAULT_LOCKED = "VAULT_LOCKED"
    VAULT_UNLOCKED = "VAULT_UNLOCKED"


class AuditLog:
    """Local audit log for security and accountability"""
    
    def __init__(self, log_file: Path):
        """
        Initialize audit log.
        
        Args:
            log_file: Path to audit log file
        """
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
    
    def log_event(
        self,
        event_type: AuditEventType,
        details: Optional[Dict[str, Any]] = None,
        success: bool = True,
    ) -> None:
        """
        Log an audit event.
        
        Args:
            event_type: Type of event
            details: Optional additional details (dict)
            success: Whether event succeeded
        """
        entry = {
            "timestamp": int(time.time()),
            "event_type": event_type.value,
            "success": success,
            "details": details or {},
        }
        
        try:
            with open(self.log_file, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception as e:
            # Silently fail - don't crash app if logging fails
            print(f"Warning: Failed to write audit log: {e}")
    
    def log_login_success(self) -> None:
        """Log successful login"""
        self.log_event(AuditEventType.LOGIN_SUCCESS)
    
    def log_login_failure(self, reason: str = "") -> None:
        """Log failed login attempt"""
        self.log_event(
            AuditEventType.LOGIN_FAILURE,
            {"reason": reason},
            success=False
        )
    
    def log_logout(self) -> None:
        """Log logout"""
        self.log_event(AuditEventType.LOGOUT)
    
    def log_entry_created(self, entry_id: int, entry_name: str = "") -> None:
        """Log entry creation"""
        self.log_event(
            AuditEventType.ENTRY_CREATED,
            {"entry_id": entry_id, "entry_name": entry_name}
        )
    
    def log_entry_modified(self, entry_id: int, entry_name: str = "", fields: Optional[list] = None) -> None:
        """Log entry modification"""
        self.log_event(
            AuditEventType.ENTRY_MODIFIED,
            {"entry_id": entry_id, "entry_name": entry_name, "fields": fields or []}
        )
    
    def log_entry_deleted(self, entry_id: int, entry_name: str = "") -> None:
        """Log entry deletion"""
        self.log_event(
            AuditEventType.ENTRY_DELETED,
            {"entry_id": entry_id, "entry_name": entry_name}
        )
    
    def log_entries_deleted(self, count: int, entry_ids: list) -> None:
        """Log bulk entry deletion"""
        self.log_event(
            AuditEventType.ENTRIES_DELETED,
            {"count": count, "entry_ids": entry_ids}
        )
    
    def log_clipboard_copy(self, field_type: str) -> None:
        """Log clipboard copy operation"""
        self.log_event(
            AuditEventType.CLIPBOARD_COPY,
            {"field_type": field_type}
        )
    
    def log_clipboard_clear(self) -> None:
        """Log clipboard clear"""
        self.log_event(AuditEventType.CLIPBOARD_CLEAR)
    
    def log_password_changed(self) -> None:
        """Log password change"""
        self.log_event(AuditEventType.PASSWORD_CHANGED)
    
    def log_vault_locked(self) -> None:
        """Log vault lock"""
        self.log_event(AuditEventType.VAULT_LOCKED)
    
    def log_vault_unlocked(self) -> None:
        """Log vault unlock"""
        self.log_event(AuditEventType.VAULT_UNLOCKED)
    
    def read_logs(self, limit: int = 100) -> list:
        """
        Read recent audit logs.
        
        Args:
            limit: Maximum number of log entries to read
            
        Returns:
            List of log entries (dicts) in reverse chronological order
        """
        if not self.log_file.exists():
            return []
        
        try:
            with open(self.log_file, "r") as f:
                lines = f.readlines()
            
            entries = []
            for line in reversed(lines[-limit:]):
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    pass  # Skip malformed lines
            
            return entries
        except Exception as e:
            print(f"Warning: Failed to read audit log: {e}")
            return []
    
    def clear_logs(self) -> None:
        """Clear all audit logs (use with caution!)"""
        try:
            if self.log_file.exists():
                self.log_file.unlink()
        except Exception as e:
            print(f"Warning: Failed to clear audit log: {e}")
