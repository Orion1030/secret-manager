"""Database schema definition and migration management"""

import sqlite3
import json
import time
from typing import Optional, Dict, Any
from secret_manager.db.connection import DatabaseConnection


# Current schema version
SCHEMA_VERSION = 1


class DatabaseSchema:
    """Manages database schema creation and migrations"""
    
    def __init__(self, db_connection: DatabaseConnection):
        """
        Initialize schema manager.
        
        Args:
            db_connection: DatabaseConnection instance
        """
        self.db = db_connection
    
    def initialize(self) -> bool:
        """
        Initialize database schema.
        
        Creates tables if they don't exist. Idempotent operation.
        
        Returns:
            True if initialization succeeded
        """
        try:
            cursor = self.db.connect()
            
            # Create version table to track schema version
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    created_at INTEGER NOT NULL
                )
            """)
            
            # Check current version
            result = cursor.execute("SELECT version FROM schema_version").fetchone()
            current_version = result[0] if result else 0
            
            # Apply migrations
            if current_version < 1:
                self._migrate_to_v1()
                cursor.execute("DELETE FROM schema_version")
                cursor.execute("INSERT INTO schema_version (version, created_at) VALUES (?, ?)",
                             (SCHEMA_VERSION, int(time.time())))
                self.db.commit()
            
            return True
        except Exception as e:
            raise RuntimeError(f"Failed to initialize database schema: {e}")
    
    def _migrate_to_v1(self):
        """Create schema version 1 tables"""
        cursor = self.db.connect()
        
        # vault_meta table: stores encryption parameters and verification data
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vault_meta (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                kdf_salt BLOB NOT NULL,
                kdf_params TEXT NOT NULL,
                magic_cipher BLOB NOT NULL,
                magic_nonce BLOB NOT NULL,
                magic_tag BLOB NOT NULL,
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            )
        """)
        
        # entries table: stores encrypted vault entries
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                
                -- Group (searchable)
                group_hmac BLOB NOT NULL,
                group_cipher BLOB NOT NULL,
                group_nonce BLOB NOT NULL,
                
                -- Name (searchable)
                name_hmac BLOB NOT NULL,
                name_cipher BLOB NOT NULL,
                name_nonce BLOB NOT NULL,
                
                -- User/Email (searchable, copy)
                user_hmac BLOB NOT NULL,
                user_cipher BLOB NOT NULL,
                user_nonce BLOB NOT NULL,
                
                -- Password (not searchable, copy with reveal)
                pwd_cipher BLOB NOT NULL,
                pwd_nonce BLOB NOT NULL,
                
                -- Note (not searchable, reveal)
                note_cipher BLOB NOT NULL,
                note_nonce BLOB NOT NULL,
                
                -- Metadata
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL,
                
                CONSTRAINT valid_data CHECK (
                    length(group_hmac) = 32 AND
                    length(name_hmac) = 32 AND
                    length(user_hmac) = 32
                )
            )
        """)
        
        # Create indexes for searchable fields
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entries_group_hmac 
            ON entries(group_hmac)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entries_name_hmac 
            ON entries(name_hmac)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entries_user_hmac 
            ON entries(user_hmac)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_entries_updated_at 
            ON entries(updated_at)
        """)
    
    @staticmethod
    def get_default_kdf_params() -> Dict[str, Any]:
        """
        Get default KDF parameters as dictionary.
        
        Returns:
            Dict with keys: memory, iterations, parallelism
        """
        return {
            "memory": 65540,      # ~64MB
            "iterations": 3,
            "parallelism": 4,
        }
    
    @staticmethod
    def serialize_kdf_params(params: Dict[str, int]) -> str:
        """
        Serialize KDF parameters to JSON.
        
        Args:
            params: KDF parameters dict
            
        Returns:
            JSON string
        """
        return json.dumps(params)
    
    @staticmethod
    def deserialize_kdf_params(params_json: str) -> Dict[str, int]:
        """
        Deserialize KDF parameters from JSON.
        
        Args:
            params_json: JSON string from DB
            
        Returns:
            Parsed parameters dict
        """
        return json.loads(params_json)


class Entry:
    """Represents a decrypted vault entry"""
    
    def __init__(
        self,
        group: str,
        name: str,
        user: str,
        password: str,
        note: str = "",
        entry_id: Optional[int] = None,
        created_at: Optional[int] = None,
        updated_at: Optional[int] = None,
    ):
        """
        Initialize entry.
        
        Args:
            group: Entry group/category
            name: Entry name
            user: Username or email
            password: Password
            note: Optional note
            entry_id: Database ID (for existing entries)
            created_at: Unix timestamp of creation
            updated_at: Unix timestamp of last update
        """
        self.id = entry_id
        self.group = group
        self.name = name
        self.user = user
        self.password = password
        self.note = note
        self.created_at = created_at or int(time.time())
        self.updated_at = updated_at or int(time.time())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert entry to dictionary"""
        return {
            "id": self.id,
            "group": self.group,
            "name": self.name,
            "user": self.user,
            "password": self.password,
            "note": self.note,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
    
    @staticmethod
    def from_dict(data: Dict[str, Any]) -> "Entry":
        """Create entry from dictionary"""
        return Entry(
            group=data["group"],
            name=data["name"],
            user=data["user"],
            password=data["password"],
            note=data.get("note", ""),
            entry_id=data.get("id"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
        )
