"""Database repository for vault entries - CRUD and search operations"""

import time
from typing import List, Optional, Tuple
from secret_manager.db.connection import DatabaseConnection
from secret_manager.db.schema import Entry
from secret_manager.crypto.aes_gcm import EncryptedData


class EntryRepository:
    """Handles all database operations for vault entries"""
    
    def __init__(self, db_connection: DatabaseConnection):
        """
        Initialize repository.
        
        Args:
            db_connection: DatabaseConnection instance
        """
        self.db = db_connection
    
    def create_entry(
        self,
        group_encrypted: EncryptedData,
        group_hmac: bytes,
        name_encrypted: EncryptedData,
        name_hmac: bytes,
        user_encrypted: EncryptedData,
        user_hmac: bytes,
        pwd_encrypted: EncryptedData,
        note_encrypted: EncryptedData,
    ) -> int:
        """
        Create a new encrypted entry.
        
        Args:
            group_encrypted: Encrypted group name (with nonce, tag)
            group_hmac: HMAC index of group
            name_encrypted: Encrypted entry name
            name_hmac: HMAC index of name
            user_encrypted: Encrypted user/email
            user_hmac: HMAC index of user
            pwd_encrypted: Encrypted password
            note_encrypted: Encrypted note
            
        Returns:
            New entry ID
        """
        cursor = self.db.connect()
        now = int(time.time())
        
        result = cursor.execute("""
            INSERT INTO entries (
                group_hmac, group_cipher, group_nonce,
                name_hmac, name_cipher, name_nonce,
                user_hmac, user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            group_hmac, group_encrypted.ciphertext + group_encrypted.tag, group_encrypted.nonce,
            name_hmac, name_encrypted.ciphertext + name_encrypted.tag, name_encrypted.nonce,
            user_hmac, user_encrypted.ciphertext + user_encrypted.tag, user_encrypted.nonce,
            pwd_encrypted.ciphertext + pwd_encrypted.tag, pwd_encrypted.nonce,
            note_encrypted.ciphertext + note_encrypted.tag, note_encrypted.nonce,
            now, now,
        ))
        
        self.db.commit()
        return result.lastrowid
    
    def get_entry_by_id(self, entry_id: int) -> Optional[dict]:
        """
        Retrieve encrypted entry by ID.
        
        Returns dict with encrypted field data and metadata, suitable for
        decryption by vault_service.
        
        Args:
            entry_id: Entry ID
            
        Returns:
            Dict with encrypted data or None if not found
        """
        cursor = self.db.connect()
        row = cursor.execute("""
            SELECT 
                id,
                group_cipher, group_nonce,
                name_cipher, name_nonce,
                user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            FROM entries WHERE id = ?
        """, (entry_id,)).fetchone()
        
        if row is None:
            return None
        
        return {
            "id": row[0],
            "group_cipher": row[1],
            "group_nonce": row[2],
            "name_cipher": row[3],
            "name_nonce": row[4],
            "user_cipher": row[5],
            "user_nonce": row[6],
            "pwd_cipher": row[7],
            "pwd_nonce": row[8],
            "note_cipher": row[9],
            "note_nonce": row[10],
            "created_at": row[11],
            "updated_at": row[12],
        }
    
    def get_all_entries(self, limit: int = 1000, offset: int = 0) -> List[dict]:
        """
        Retrieve all encrypted entries (paginated).
        
        Args:
            limit: Maximum number of entries to return
            offset: Number of entries to skip
            
        Returns:
            List of dicts with encrypted entry data
        """
        cursor = self.db.connect()
        rows = cursor.execute("""
            SELECT 
                id,
                group_cipher, group_nonce,
                name_cipher, name_nonce,
                user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            FROM entries
            ORDER BY updated_at DESC
            LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()
        
        entries = []
        for row in rows:
            entries.append({
                "id": row[0],
                "group_cipher": row[1],
                "group_nonce": row[2],
                "name_cipher": row[3],
                "name_nonce": row[4],
                "user_cipher": row[5],
                "user_nonce": row[6],
                "pwd_cipher": row[7],
                "pwd_nonce": row[8],
                "note_cipher": row[9],
                "note_nonce": row[10],
                "created_at": row[11],
                "updated_at": row[12],
            })
        
        return entries
    
    def search_by_group_hmac(self, group_hmac: bytes) -> List[dict]:
        """
        Search entries by group HMAC.
        
        Args:
            group_hmac: HMAC index of group to search for
            
        Returns:
            List of matching entries
        """
        cursor = self.db.connect()
        rows = cursor.execute("""
            SELECT 
                id,
                group_cipher, group_nonce,
                name_cipher, name_nonce,
                user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            FROM entries
            WHERE group_hmac = ?
            ORDER BY name_hmac
        """, (group_hmac,)).fetchall()
        
        entries = []
        for row in rows:
            entries.append({
                "id": row[0],
                "group_cipher": row[1],
                "group_nonce": row[2],
                "name_cipher": row[3],
                "name_nonce": row[4],
                "user_cipher": row[5],
                "user_nonce": row[6],
                "pwd_cipher": row[7],
                "pwd_nonce": row[8],
                "note_cipher": row[9],
                "note_nonce": row[10],
                "created_at": row[11],
                "updated_at": row[12],
            })
        
        return entries
    
    def search_by_name_hmac(self, name_hmac: bytes) -> List[dict]:
        """
        Search entries by name HMAC.
        
        Args:
            name_hmac: HMAC index of name to search for
            
        Returns:
            List of matching entries
        """
        cursor = self.db.connect()
        rows = cursor.execute("""
            SELECT 
                id,
                group_cipher, group_nonce,
                name_cipher, name_nonce,
                user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            FROM entries
            WHERE name_hmac = ?
        """, (name_hmac,)).fetchall()
        
        entries = []
        for row in rows:
            entries.append({
                "id": row[0],
                "group_cipher": row[1],
                "group_nonce": row[2],
                "name_cipher": row[3],
                "name_nonce": row[4],
                "user_cipher": row[5],
                "user_nonce": row[6],
                "pwd_cipher": row[7],
                "pwd_nonce": row[8],
                "note_cipher": row[9],
                "note_nonce": row[10],
                "created_at": row[11],
                "updated_at": row[12],
            })
        
        return entries
    
    def search_by_user_hmac(self, user_hmac: bytes) -> List[dict]:
        """
        Search entries by user/email HMAC.
        
        Args:
            user_hmac: HMAC index of user to search for
            
        Returns:
            List of matching entries
        """
        cursor = self.db.connect()
        rows = cursor.execute("""
            SELECT 
                id,
                group_cipher, group_nonce,
                name_cipher, name_nonce,
                user_cipher, user_nonce,
                pwd_cipher, pwd_nonce,
                note_cipher, note_nonce,
                created_at, updated_at
            FROM entries
            WHERE user_hmac = ?
        """, (user_hmac,)).fetchall()
        
        entries = []
        for row in rows:
            entries.append({
                "id": row[0],
                "group_cipher": row[1],
                "group_nonce": row[2],
                "name_cipher": row[3],
                "name_nonce": row[4],
                "user_cipher": row[5],
                "user_nonce": row[6],
                "pwd_cipher": row[7],
                "pwd_nonce": row[8],
                "note_cipher": row[9],
                "note_nonce": row[10],
                "created_at": row[11],
                "updated_at": row[12],
            })
        
        return entries
    
    def update_entry(
        self,
        entry_id: int,
        group_encrypted: Optional[EncryptedData] = None,
        group_hmac: Optional[bytes] = None,
        name_encrypted: Optional[EncryptedData] = None,
        name_hmac: Optional[bytes] = None,
        user_encrypted: Optional[EncryptedData] = None,
        user_hmac: Optional[bytes] = None,
        pwd_encrypted: Optional[EncryptedData] = None,
        note_encrypted: Optional[EncryptedData] = None,
    ) -> bool:
        """
        Update an encrypted entry (partial updates supported).
        
        Args:
            entry_id: ID of entry to update
            group_encrypted: New encrypted group (optional)
            group_hmac: New group HMAC (optional)
            name_encrypted: New encrypted name (optional)
            name_hmac: New name HMAC (optional)
            user_encrypted: New encrypted user (optional)
            user_hmac: New user HMAC (optional)
            pwd_encrypted: New encrypted password (optional)
            note_encrypted: New encrypted note (optional)
            
        Returns:
            True if entry was updated, False if not found
        """
        cursor = self.db.connect()
        
        # Build dynamic update query
        updates = []
        params = []
        
        if group_encrypted is not None:
            updates.append("group_cipher = ?, group_nonce = ?")
            params.extend([group_encrypted.ciphertext + group_encrypted.tag, group_encrypted.nonce])
        
        if group_hmac is not None:
            updates.append("group_hmac = ?")
            params.append(group_hmac)
        
        if name_encrypted is not None:
            updates.append("name_cipher = ?, name_nonce = ?")
            params.extend([name_encrypted.ciphertext + name_encrypted.tag, name_encrypted.nonce])
        
        if name_hmac is not None:
            updates.append("name_hmac = ?")
            params.append(name_hmac)
        
        if user_encrypted is not None:
            updates.append("user_cipher = ?, user_nonce = ?")
            params.extend([user_encrypted.ciphertext + user_encrypted.tag, user_encrypted.nonce])
        
        if user_hmac is not None:
            updates.append("user_hmac = ?")
            params.append(user_hmac)
        
        if pwd_encrypted is not None:
            updates.append("pwd_cipher = ?, pwd_nonce = ?")
            params.extend([pwd_encrypted.ciphertext + pwd_encrypted.tag, pwd_encrypted.nonce])
        
        if note_encrypted is not None:
            updates.append("note_cipher = ?, note_nonce = ?")
            params.extend([note_encrypted.ciphertext + note_encrypted.tag, note_encrypted.nonce])
        
        if not updates:
            return True  # Nothing to update
        
        # Always update timestamp
        updates.append("updated_at = ?")
        params.append(int(time.time()))
        
        # Add entry ID at end
        params.append(entry_id)
        
        query = f"""
            UPDATE entries
            SET {', '.join(updates)}
            WHERE id = ?
        """
        
        result = cursor.execute(query, params)
        self.db.commit()
        
        return result.rowcount > 0
    
    def delete_entry(self, entry_id: int) -> bool:
        """
        Delete an entry.
        
        Args:
            entry_id: ID of entry to delete
            
        Returns:
            True if entry was deleted, False if not found
        """
        cursor = self.db.connect()
        result = cursor.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
        self.db.commit()
        
        return result.rowcount > 0
    
    def delete_entries(self, entry_ids: List[int]) -> int:
        """
        Delete multiple entries.
        
        Args:
            entry_ids: List of entry IDs to delete
            
        Returns:
            Number of entries deleted
        """
        if not entry_ids:
            return 0
        
        cursor = self.db.connect()
        placeholders = ",".join("?" * len(entry_ids))
        result = cursor.execute(
            f"DELETE FROM entries WHERE id IN ({placeholders})",
            entry_ids
        )
        self.db.commit()
        
        return result.rowcount
    
    def count_entries(self) -> int:
        """
        Get total number of entries.
        
        Returns:
            Entry count
        """
        cursor = self.db.connect()
        result = cursor.execute("SELECT COUNT(*) FROM entries").fetchone()
        return result[0] if result else 0
    
    def clear_all_entries(self) -> int:
        """
        Delete all entries (use with caution!).
        
        Returns:
            Number of entries deleted
        """
        cursor = self.db.connect()
        result = cursor.execute("DELETE FROM entries")
        self.db.commit()
        return result.rowcount
