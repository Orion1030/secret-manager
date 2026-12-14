"""Database connection management"""

import sqlite3
from pathlib import Path
from typing import Optional
import os


class DatabaseConnection:
    """Manages SQLite database connection with optional encryption (SQLCipher)"""
    
    def __init__(self, db_path: str | Path, use_encryption: bool = False):
        """
        Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file
            use_encryption: Whether to use SQLCipher for DB-level encryption
                          (currently disabled; field-level encryption is used)
        """
        self.db_path = Path(db_path)
        self.use_encryption = use_encryption
        self.connection: Optional[sqlite3.Connection] = None
    
    def connect(self) -> sqlite3.Connection:
        """
        Open database connection.
        
        Returns:
            sqlite3.Connection object
        """
        if self.connection is None:
            # Ensure directory exists
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create connection
            self.connection = sqlite3.connect(str(self.db_path))
            
            # Enable foreign keys
            self.connection.execute("PRAGMA foreign_keys = ON")
            
            # Set journal mode to WAL for better concurrency
            self.connection.execute("PRAGMA journal_mode = WAL")
            
            # If SQLCipher is available and requested
            if self.use_encryption:
                try:
                    import sqlcipher3
                    # Note: SQLCipher integration would require pysqlcipher3
                    # For now, field-level encryption is sufficient
                except ImportError:
                    pass  # Fall back to plain SQLite
        
        return self.connection
    
    def close(self):
        """Close database connection"""
        if self.connection is not None:
            self.connection.close()
            self.connection = None
    
    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        """
        Execute a query on the database.
        
        Args:
            query: SQL query string
            params: Query parameters
            
        Returns:
            sqlite3.Cursor with results
        """
        if self.connection is None:
            self.connect()
        
        return self.connection.execute(query, params)
    
    def executemany(self, query: str, params_list: list) -> sqlite3.Cursor:
        """
        Execute multiple queries on the database.
        
        Args:
            query: SQL query string
            params_list: List of parameter tuples
            
        Returns:
            sqlite3.Cursor
        """
        if self.connection is None:
            self.connect()
        
        return self.connection.executemany(query, params_list)
    
    def commit(self):
        """Commit current transaction"""
        if self.connection is not None:
            self.connection.commit()
    
    def rollback(self):
        """Rollback current transaction"""
        if self.connection is not None:
            self.connection.rollback()
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        self.close()
