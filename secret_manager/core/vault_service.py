"""Main vault service - CRUD operations and fake vault generation"""

import time
import random
from typing import List, Optional
from secret_manager.db.connection import DatabaseConnection
from secret_manager.db.repository import EntryRepository
from secret_manager.db.schema import Entry
from secret_manager.crypto.kdf import DerivedKeys
from secret_manager.crypto.aes_gcm import encrypt, decrypt, EncryptedData
from secret_manager.crypto.hmac_index import make_index, normalize_string
from secret_manager.core.config import Config


# Common placeholder data for fake vault entries
FAKE_GROUPS = [
    "Email", "Social Media", "Banking", "Shopping", "Cloud Services",
    "Entertainment", "Work", "Gaming", "Health", "Finance"
]

FAKE_NAMES = [
    "Gmail", "Outlook", "Facebook", "Twitter", "LinkedIn", "GitHub",
    "Amazon", "eBay", "PayPal", "Chase Bank", "Bank of America",
    "Netflix", "Disney+", "Spotify", "Steam", "Epic Games",
    "Dropbox", "Google Drive", "OneDrive"
]

FAKE_DOMAINS = [
    "gmail.com", "outlook.com", "yahoo.com", "protonmail.com",
    "hotmail.com", "company.com", "work.com"
]


class VaultService:
    """Main application service for vault operations"""
    
    def __init__(
        self,
        db_connection: DatabaseConnection,
        keys: DerivedKeys,
        is_fake: bool = False,
    ):
        """
        Initialize vault service.
        
        Args:
            db_connection: DatabaseConnection instance
            keys: Derived encryption keys (master_key, hmac_key)
            is_fake: True if this is a fake vault (wrong password scenario)
        """
        self.db = db_connection
        self.keys = keys
        self.is_fake = is_fake
        self.repository = EntryRepository(db_connection)
        self.fake_entries: List[Entry] = []
        
        if is_fake:
            self._generate_fake_vault()
    
    def _generate_fake_vault(self) -> None:
        """Generate fake vault entries (for wrong password scenario)"""
        random.seed(int(time.time()))  # Use current time for variation
        
        for i in range(Config.FAKE_VAULT_ENTRY_COUNT):
            group = random.choice(FAKE_GROUPS)
            name = random.choice(FAKE_NAMES)
            user = f"user{random.randint(1000, 9999)}@{random.choice(FAKE_DOMAINS)}"
            password = self._generate_fake_password()
            note = random.choice([
                "Important account",
                "Personal use",
                "Work account",
                "",
                "To be updated",
            ])
            
            entry = Entry(
                group=group,
                name=name,
                user=user,
                password=password,
                note=note,
                entry_id=i + 1,
                created_at=int(time.time()) - random.randint(86400, 86400 * 365),
                updated_at=int(time.time()) - random.randint(0, 86400 * 30),
            )
            
            self.fake_entries.append(entry)
    
    @staticmethod
    def _generate_fake_password(length: int = 16) -> str:
        """Generate a fake but realistic-looking password"""
        import string
        chars = string.ascii_letters + string.digits + "!@#$%^&*"
        return "".join(random.choices(chars, k=length))
    
    def create_entry(
        self,
        group: str,
        name: str,
        user: str,
        password: str,
        note: str = "",
    ) -> "Entry":
        """
        Create a new vault entry.
        
        Args:
            group: Entry group/category
            name: Entry name
            user: Username or email
            password: Password
            note: Optional note
            
        Returns:
            The newly created Entry (decrypted, with id set)
            
        Raises:
            RuntimeError: If vault is fake or operation fails
        """
        if self.is_fake:
            raise RuntimeError("Cannot modify fake vault")
        
        # Encrypt group
        group_cipher = encrypt(group.encode('utf-8'), self.keys.master_key)
        group_hmac = make_index(group, self.keys.hmac_key)
        
        # Encrypt name
        name_cipher = encrypt(name.encode('utf-8'), self.keys.master_key)
        name_hmac = make_index(name, self.keys.hmac_key)
        
        # Encrypt user
        user_cipher = encrypt(user.encode('utf-8'), self.keys.master_key)
        user_hmac = make_index(user, self.keys.hmac_key)
        
        # Encrypt password
        pwd_cipher = encrypt(password.encode('utf-8'), self.keys.master_key)
        
        # Encrypt note
        note_cipher = encrypt(note.encode('utf-8'), self.keys.master_key)
        
        # Store in database
        entry_id = self.repository.create_entry(
            group_cipher, group_hmac,
            name_cipher, name_hmac,
            user_cipher, user_hmac,
            pwd_cipher, note_cipher,
        )
        
        entry = self.get_entry_by_id(entry_id)
        if entry is None:
            # Fallback: build directly (shouldn't normally happen)
            entry = Entry(
                entry_id=entry_id, group=group, name=name,
                user=user, password=password, note=note,
            )
        return entry
    
    # Friendly aliases matching the app-level API surface
    def add_entry(self, group: str, name: str, user: str, password: str, note: str = "") -> "Entry":
        """Alias for create_entry()."""
        return self.create_entry(group, name, user, password, note)
    
    def get_entries(self, limit: int = None, offset: int = 0) -> List[Entry]:
        """
        Get all vault entries (decrypted).
        
        Args:
            limit: Maximum entries to return (default: Config.TABLE_ROWS_PER_PAGE)
            offset: Number of entries to skip
            
        Returns:
            List of Entry objects
        """
        if self.is_fake:
            # Return fake entries
            return self.fake_entries[offset:offset + (limit or Config.TABLE_ROWS_PER_PAGE)]
        
        if limit is None:
            limit = Config.TABLE_ROWS_PER_PAGE
        
        # Fetch encrypted entries from DB
        encrypted_entries = self.repository.get_all_entries(limit, offset)
        
        # Decrypt each entry
        entries = []
        for enc_entry in encrypted_entries:
            entry = self._decrypt_entry(enc_entry)
            entries.append(entry)
        
        return entries
    
    def get_entry_by_id(self, entry_id: int) -> Optional[Entry]:
        """
        Get a single entry by ID.
        
        Args:
            entry_id: Entry ID
            
        Returns:
            Entry object or None if not found
        """
        if self.is_fake:
            for entry in self.fake_entries:
                if entry.id == entry_id:
                    return entry
            return None
        
        enc_entry = self.repository.get_entry_by_id(entry_id)
        if enc_entry is None:
            return None
        
        return self._decrypt_entry(enc_entry)
    
    def get_entry(self, entry_id: int) -> Optional[Entry]:
        """Alias for get_entry_by_id()."""
        return self.get_entry_by_id(entry_id)
    
    def search_entries(self, query: str) -> List[Entry]:
        """
        Search vault entries by group, name, or user.
        
        Args:
            query: Search term
            
        Returns:
            List of matching Entry objects
        """
        if self.is_fake:
            # Simple fake search
            query_lower = query.lower()
            results = []
            for entry in self.fake_entries:
                if (query_lower in entry.group.lower() or
                    query_lower in entry.name.lower() or
                    query_lower in entry.user.lower()):
                    results.append(entry)
            return results
        
        # Compute HMAC indexes for search
        query_index = make_index(query, self.keys.hmac_key)
        
        # Search in database
        group_results = self.repository.search_by_group_hmac(query_index)
        name_results = self.repository.search_by_name_hmac(query_index)
        user_results = self.repository.search_by_user_hmac(query_index)
        
        # Combine and deduplicate
        seen_ids = set()
        entries = []
        
        for enc_entry in group_results + name_results + user_results:
            if enc_entry["id"] not in seen_ids:
                seen_ids.add(enc_entry["id"])
                entry = self._decrypt_entry(enc_entry)
                entries.append(entry)
        
        return entries
    
    def search(self, query: str) -> List[Entry]:
        """Alias for search_entries()."""
        return self.search_entries(query)
    
    def update_entry(
        self,
        entry_id: int,
        group: Optional[str] = None,
        name: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        note: Optional[str] = None,
    ) -> bool:
        """
        Update a vault entry.
        
        Args:
            entry_id: Entry ID to update
            group: New group (optional)
            name: New name (optional)
            user: New user (optional)
            password: New password (optional)
            note: New note (optional)
            
        Returns:
            True if entry was updated, False if not found
            
        Raises:
            RuntimeError: If vault is fake or operation fails
        """
        if self.is_fake:
            raise RuntimeError("Cannot modify fake vault")
        
        # Build update parameters
        group_cipher = None
        group_hmac = None
        if group is not None:
            group_cipher = encrypt(group.encode('utf-8'), self.keys.master_key)
            group_hmac = make_index(group, self.keys.hmac_key)
        
        name_cipher = None
        name_hmac = None
        if name is not None:
            name_cipher = encrypt(name.encode('utf-8'), self.keys.master_key)
            name_hmac = make_index(name, self.keys.hmac_key)
        
        user_cipher = None
        user_hmac = None
        if user is not None:
            user_cipher = encrypt(user.encode('utf-8'), self.keys.master_key)
            user_hmac = make_index(user, self.keys.hmac_key)
        
        pwd_cipher = None
        if password is not None:
            pwd_cipher = encrypt(password.encode('utf-8'), self.keys.master_key)
        
        note_cipher = None
        if note is not None:
            note_cipher = encrypt(note.encode('utf-8'), self.keys.master_key)
        
        # Update in database
        return self.repository.update_entry(
            entry_id,
            group_cipher, group_hmac,
            name_cipher, name_hmac,
            user_cipher, user_hmac,
            pwd_cipher, note_cipher,
        )
    
    def delete_entry(self, entry_id: int) -> bool:
        """
        Delete a vault entry.
        
        Args:
            entry_id: Entry ID to delete
            
        Returns:
            True if entry was deleted, False if not found
            
        Raises:
            RuntimeError: If vault is fake
        """
        if self.is_fake:
            raise RuntimeError("Cannot modify fake vault")
        
        return self.repository.delete_entry(entry_id)
    
    def delete_entries(self, entry_ids: List[int]) -> int:
        """
        Delete multiple vault entries.
        
        Args:
            entry_ids: List of entry IDs to delete
            
        Returns:
            Number of entries deleted
            
        Raises:
            RuntimeError: If vault is fake
        """
        if self.is_fake:
            raise RuntimeError("Cannot modify fake vault")
        
        return self.repository.delete_entries(entry_ids)
    
    def get_entry_count(self) -> int:
        """Get total number of entries"""
        if self.is_fake:
            return len(self.fake_entries)
        
        return self.repository.count_entries()
    
    def _decrypt_entry(self, enc_entry: dict) -> Entry:
        """
        Decrypt an encrypted entry from database.
        
        Args:
            enc_entry: Dict with encrypted field data from repository
            
        Returns:
            Decrypted Entry object
        """
        # Fields are stored as a single blob: ciphertext || 16-byte GCM tag,
        # with the nonce kept in a separate column. Split the tag back off
        # before handing the data to decrypt().
        def _split(blob: bytes) -> tuple:
            return blob[:-16], blob[-16:]
        
        group_ct, group_tag = _split(enc_entry["group_cipher"])
        name_ct, name_tag = _split(enc_entry["name_cipher"])
        user_ct, user_tag = _split(enc_entry["user_cipher"])
        pwd_ct, pwd_tag = _split(enc_entry["pwd_cipher"])
        note_ct, note_tag = _split(enc_entry["note_cipher"])
        
        group = decrypt(
            EncryptedData(nonce=enc_entry["group_nonce"], ciphertext=group_ct, tag=group_tag),
            self.keys.master_key
        ).decode('utf-8')
        
        name = decrypt(
            EncryptedData(nonce=enc_entry["name_nonce"], ciphertext=name_ct, tag=name_tag),
            self.keys.master_key
        ).decode('utf-8')
        
        user = decrypt(
            EncryptedData(nonce=enc_entry["user_nonce"], ciphertext=user_ct, tag=user_tag),
            self.keys.master_key
        ).decode('utf-8')
        
        password = decrypt(
            EncryptedData(nonce=enc_entry["pwd_nonce"], ciphertext=pwd_ct, tag=pwd_tag),
            self.keys.master_key
        ).decode('utf-8')
        
        note = decrypt(
            EncryptedData(nonce=enc_entry["note_nonce"], ciphertext=note_ct, tag=note_tag),
            self.keys.master_key
        ).decode('utf-8')
        
        return Entry(
            entry_id=enc_entry["id"],
            group=group,
            name=name,
            user=user,
            password=password,
            note=note,
            created_at=enc_entry["created_at"],
            updated_at=enc_entry["updated_at"],
        )
