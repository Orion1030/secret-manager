"""Authentication service with fake vault support"""

import time
import os
from typing import Optional, Tuple
from secret_manager.db.connection import DatabaseConnection
from secret_manager.db.schema import DatabaseSchema
from secret_manager.crypto.kdf import (
    generate_salt, derive_keys, DerivedKeys, KDFParams
)
from secret_manager.crypto.aes_gcm import encrypt, decrypt
from secret_manager.core.config import Config


# Magic constant to verify correct password
VAULT_MAGIC = b"VAULT_SECRET_OK"


class AuthService:
    """Handles vault authentication and login flow"""
    
    def __init__(self, db_connection: DatabaseConnection):
        """
        Initialize authentication service.
        
        Args:
            db_connection: DatabaseConnection instance
        """
        self.db = db_connection
    
    def initialize_vault(self, master_password: str) -> Tuple[DerivedKeys, str]:
        """
        Initialize a new vault with master password.
        
        Called on first setup. Stores KDF salt and encrypted verification magic.
        
        Args:
            master_password: Master password (plaintext)
            
        Returns:
            Tuple of (DerivedKeys, kdf_params_json)
            
        Raises:
            RuntimeError: If vault already exists or initialization fails
        """
        # Check if vault already exists
        cursor = self.db.connect()
        existing = cursor.execute("SELECT id FROM vault_meta").fetchone()
        if existing:
            raise RuntimeError("Vault already initialized")
        
        # Generate KDF salt
        salt = generate_salt(16)
        
        # Derive keys
        kdf_params = KDFParams(
            memory=Config.KDF_MEMORY,
            iterations=Config.KDF_ITERATIONS,
            parallelism=Config.KDF_PARALLELISM,
        )
        keys = derive_keys(master_password, salt, kdf_params)
        
        # Encrypt verification magic
        encrypted_magic = encrypt(VAULT_MAGIC, keys.master_key)
        
        # Store vault metadata
        params_json = DatabaseSchema.serialize_kdf_params({
            "memory": kdf_params.memory,
            "iterations": kdf_params.iterations,
            "parallelism": kdf_params.parallelism,
        })
        
        now = int(time.time())
        cursor.execute("""
            INSERT INTO vault_meta (
                id, kdf_salt, kdf_params, magic_cipher, magic_nonce, magic_tag,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            1,  # Single row ID
            salt,
            params_json,
            encrypted_magic.ciphertext,
            encrypted_magic.nonce,
            encrypted_magic.tag,
            now,
            now,
        ))
        
        self.db.commit()
        
        return keys, params_json
    
    def authenticate(self, master_password: str) -> Optional[DerivedKeys]:
        """
        Authenticate user with master password.
        
        Verifies password by decrypting the magic constant. If decryption succeeds,
        user entered correct password. If decryption fails, user entered wrong password.
        
        Args:
            master_password: Master password (plaintext)
            
        Returns:
            DerivedKeys if authentication succeeds, None if password is wrong
        """
        try:
            cursor = self.db.connect()
            
            # Fetch vault metadata
            meta = cursor.execute("""
                SELECT kdf_salt, kdf_params, magic_cipher, magic_nonce, magic_tag
                FROM vault_meta WHERE id = 1
            """).fetchone()
            
            if not meta:
                # Vault not initialized
                return None
            
            salt, params_json, cipher, nonce, tag = meta
            
            # Parse KDF params
            params_dict = DatabaseSchema.deserialize_kdf_params(params_json)
            kdf_params = KDFParams(
                memory=params_dict["memory"],
                iterations=params_dict["iterations"],
                parallelism=params_dict["parallelism"],
            )
            
            # Derive keys from password
            keys = derive_keys(master_password, salt, kdf_params)
            
            # Try to decrypt verification magic
            try:
                from secret_manager.crypto.aes_gcm import EncryptedData
                encrypted_magic = EncryptedData(
                    nonce=nonce,
                    ciphertext=cipher,
                    tag=tag,
                )
                decrypted = decrypt(encrypted_magic, keys.master_key)
                
                # Check if decrypted data matches magic
                if decrypted == VAULT_MAGIC:
                    return keys  # Correct password!
                else:
                    return None  # Wrong decryption
            
            except Exception:
                # Decryption failed (wrong password)
                return None
        
        except Exception as e:
            raise RuntimeError(f"Authentication error: {e}")
    
    def vault_exists(self) -> bool:
        """
        Check if vault has been initialized.
        
        Returns:
            True if vault exists, False otherwise
        """
        try:
            cursor = self.db.connect()
            result = cursor.execute("SELECT id FROM vault_meta").fetchone()
            return result is not None
        except Exception:
            return False
    
    def change_master_password(
        self,
        current_password: str,
        new_password: str,
    ) -> bool:
        """
        Change vault master password.
        
        Re-encrypts all entries with new derived keys.
        
        Args:
            current_password: Current master password for verification
            new_password: New master password
            
        Returns:
            True if password changed successfully, False if current password is wrong
        """
        # Verify current password
        current_keys = self.authenticate(current_password)
        if current_keys is None:
            return False  # Current password incorrect
        
        try:
            from secret_manager.db.repository import EntryRepository
            from secret_manager.crypto.hmac_index import make_index

            cursor = self.db.connect()

            # Generate new salt and derive new keys
            new_salt = generate_salt(16)
            kdf_params = KDFParams(
                memory=Config.KDF_MEMORY,
                iterations=Config.KDF_ITERATIONS,
                parallelism=Config.KDF_PARALLELISM,
            )
            new_keys = derive_keys(new_password, new_salt, kdf_params)

            # Decrypt every entry with the current (old) keys, then
            # re-encrypt and re-index with the new keys.
            repo = EntryRepository(self.db)
            all_encrypted = repo.get_all_entries(limit=1_000_000, offset=0)

            from secret_manager.core.vault_service import VaultService
            old_vault = VaultService(self.db, current_keys, is_fake=False)

            plaintext_entries = []
            for enc_entry in all_encrypted:
                entry = old_vault._decrypt_entry(enc_entry)
                plaintext_entries.append(entry)

            for entry in plaintext_entries:
                group_cipher = encrypt(entry.group.encode("utf-8"), new_keys.master_key)
                group_hmac = make_index(entry.group, new_keys.hmac_key)
                name_cipher = encrypt(entry.name.encode("utf-8"), new_keys.master_key)
                name_hmac = make_index(entry.name, new_keys.hmac_key)
                user_cipher = encrypt(entry.user.encode("utf-8"), new_keys.master_key)
                user_hmac = make_index(entry.user, new_keys.hmac_key)
                pwd_cipher = encrypt(entry.password.encode("utf-8"), new_keys.master_key)
                note_cipher = encrypt((entry.note or "").encode("utf-8"), new_keys.master_key)

                repo.update_entry(
                    entry.id,
                    group_cipher, group_hmac,
                    name_cipher, name_hmac,
                    user_cipher, user_hmac,
                    pwd_cipher, note_cipher,
                )

            # Update vault metadata with new salt + new verification magic
            params_json = DatabaseSchema.serialize_kdf_params({
                "memory": kdf_params.memory,
                "iterations": kdf_params.iterations,
                "parallelism": kdf_params.parallelism,
            })

            encrypted_magic = encrypt(VAULT_MAGIC, new_keys.master_key)

            now = int(time.time())
            cursor.execute("""
                UPDATE vault_meta SET
                    kdf_salt = ?, kdf_params = ?,
                    magic_cipher = ?, magic_nonce = ?, magic_tag = ?,
                    updated_at = ?
                WHERE id = 1
            """, (
                new_salt,
                params_json,
                encrypted_magic.ciphertext,
                encrypted_magic.nonce,
                encrypted_magic.tag,
                now,
            ))

            self.db.commit()
            return True

        except Exception as e:
            self.db.rollback()
            raise RuntimeError(f"Failed to change password: {e}")
