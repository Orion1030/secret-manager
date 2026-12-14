"""Tests for cryptographic primitives"""

import pytest
import os
from secret_manager.crypto.kdf import (
    generate_salt, derive_keys, DEFAULT_KDF_PARAMS, DerivedKeys
)
from secret_manager.crypto.aes_gcm import (
    encrypt, decrypt, generate_nonce, encrypt_to_bytes, decrypt_from_bytes, EncryptedData
)
from secret_manager.crypto.hmac_index import (
    make_index, verify_index, compute_search_index, normalize_string, compare_indexes
)


class TestKDF:
    """Tests for key derivation functions"""
    
    def test_generate_salt(self):
        """Test salt generation produces random bytes"""
        salt1 = generate_salt(16)
        salt2 = generate_salt(16)
        
        assert len(salt1) == 16
        assert len(salt2) == 16
        assert salt1 != salt2  # Should be random
    
    def test_derive_keys_basic(self):
        """Test basic key derivation"""
        password = "my_master_password"
        salt = generate_salt(16)
        
        keys = derive_keys(password, salt)
        
        assert isinstance(keys, DerivedKeys)
        assert len(keys.master_key) == 32
        assert len(keys.hmac_key) == 32
        assert keys.master_key != keys.hmac_key
    
    def test_derive_keys_deterministic(self):
        """Test that same password+salt produces same keys"""
        password = "test_password"
        salt = generate_salt(16)
        
        keys1 = derive_keys(password, salt)
        keys2 = derive_keys(password, salt)
        
        assert keys1.master_key == keys2.master_key
        assert keys1.hmac_key == keys2.hmac_key
    
    def test_derive_keys_different_passwords(self):
        """Test different passwords produce different keys"""
        salt = generate_salt(16)
        
        keys1 = derive_keys("password1", salt)
        keys2 = derive_keys("password2", salt)
        
        assert keys1.master_key != keys2.master_key
        assert keys1.hmac_key != keys2.hmac_key
    
    def test_derive_keys_different_salts(self):
        """Test different salts produce different keys"""
        password = "same_password"
        
        keys1 = derive_keys(password, generate_salt(16))
        keys2 = derive_keys(password, generate_salt(16))
        
        assert keys1.master_key != keys2.master_key
        assert keys1.hmac_key != keys2.hmac_key


class TestAESGCM:
    """Tests for AES-256-GCM encryption"""
    
    def test_encrypt_decrypt_basic(self):
        """Test basic encryption and decryption"""
        plaintext = b"my secret data"
        key = os.urandom(32)
        
        encrypted = encrypt(plaintext, key)
        decrypted = decrypt(encrypted, key)
        
        assert decrypted == plaintext
        assert len(encrypted.nonce) == 12
        assert len(encrypted.tag) == 16
    
    def test_encrypt_produces_different_ciphertexts(self):
        """Test that same plaintext produces different ciphertexts (random nonce)"""
        plaintext = b"test"
        key = os.urandom(32)
        
        encrypted1 = encrypt(plaintext, key)
        encrypted2 = encrypt(plaintext, key)
        
        # Different nonces should produce different ciphertexts
        assert encrypted1.nonce != encrypted2.nonce
        assert encrypted1.ciphertext != encrypted2.ciphertext
        # But both should decrypt to same plaintext
        assert decrypt(encrypted1, key) == plaintext
        assert decrypt(encrypted2, key) == plaintext
    
    def test_encrypt_with_aad(self):
        """Test encryption with additional authenticated data"""
        plaintext = b"secret"
        key = os.urandom(32)
        aad = b"context_data"
        
        encrypted = encrypt(plaintext, key, aad)
        decrypted = decrypt(encrypted, key, aad)
        
        assert decrypted == plaintext
    
    def test_decrypt_fails_with_wrong_aad(self):
        """Test that decryption fails if AAD doesn't match"""
        plaintext = b"secret"
        key = os.urandom(32)
        aad1 = b"correct_aad"
        aad2 = b"wrong_aad"
        
        encrypted = encrypt(plaintext, key, aad1)
        
        with pytest.raises(Exception):  # InvalidTag
            decrypt(encrypted, key, aad2)
    
    def test_decrypt_fails_with_tampered_ciphertext(self):
        """Test that decryption fails if ciphertext is tampered"""
        plaintext = b"secret"
        key = os.urandom(32)
        
        encrypted = encrypt(plaintext, key)
        
        # Tamper with ciphertext
        tampered = EncryptedData(
            nonce=encrypted.nonce,
            ciphertext=bytes([encrypted.ciphertext[0] ^ 0xFF]) + encrypted.ciphertext[1:],
            tag=encrypted.tag,
        )
        
        with pytest.raises(Exception):  # InvalidTag
            decrypt(tampered, key)
    
    def test_invalid_key_length(self):
        """Test that invalid key length raises error"""
        plaintext = b"secret"
        bad_key = os.urandom(16)  # Should be 32 bytes
        
        with pytest.raises(ValueError):
            encrypt(plaintext, bad_key)
    
    def test_encrypt_to_bytes_roundtrip(self):
        """Test packed encryption/decryption"""
        plaintext = b"test data"
        key = os.urandom(32)
        
        packed = encrypt_to_bytes(plaintext, key)
        decrypted = decrypt_from_bytes(packed, key)
        
        assert decrypted == plaintext
        # Verify structure: 12 bytes nonce + data + 16 bytes tag
        assert len(packed) == 12 + len(plaintext) + 16
    
    def test_encrypt_empty_plaintext(self):
        """Test encryption of empty plaintext"""
        plaintext = b""
        key = os.urandom(32)
        
        encrypted = encrypt(plaintext, key)
        decrypted = decrypt(encrypted, key)
        
        assert decrypted == b""


class TestHMACIndex:
    """Tests for HMAC-based indexing"""
    
    def test_normalize_string(self):
        """Test string normalization"""
        assert normalize_string("Gmail") == "gmail"
        assert normalize_string("  example  ") == "example"
        assert normalize_string("UPPERCASE") == "uppercase"
    
    def test_make_index_basic(self):
        """Test index generation"""
        value = "test_value"
        hmac_key = os.urandom(32)
        
        index = make_index(value, hmac_key)
        
        assert len(index) == 32  # SHA256 produces 32 bytes
    
    def test_make_index_deterministic(self):
        """Test that same value produces same index"""
        value = "group_name"
        hmac_key = os.urandom(32)
        
        index1 = make_index(value, hmac_key)
        index2 = make_index(value, hmac_key)
        
        assert index1 == index2
    
    def test_make_index_different_values(self):
        """Test different values produce different indexes"""
        hmac_key = os.urandom(32)
        
        index1 = make_index("value1", hmac_key)
        index2 = make_index("value2", hmac_key)
        
        assert index1 != index2
    
    def test_make_index_case_insensitive(self):
        """Test that indexing is case-insensitive"""
        hmac_key = os.urandom(32)
        
        index1 = make_index("Gmail", hmac_key)
        index2 = make_index("gmail", hmac_key)
        
        assert index1 == index2
    
    def test_verify_index(self):
        """Test index verification"""
        plaintext = "my_email@example.com"
        hmac_key = os.urandom(32)
        
        index = make_index(plaintext, hmac_key)
        assert verify_index(plaintext, index, hmac_key)
        assert not verify_index("different@example.com", index, hmac_key)
    
    def test_compute_search_index(self):
        """Test search index computation"""
        search_term = "gmail"
        hmac_key = os.urandom(32)
        
        search_index = compute_search_index(search_term, hmac_key)
        value_index = make_index("gmail", hmac_key)
        
        # Search index for "gmail" should match stored index for "gmail"
        assert search_index == value_index
    
    def test_compare_indexes_constant_time(self):
        """Test constant-time index comparison"""
        hmac_key = os.urandom(32)
        index1 = make_index("value1", hmac_key)
        index2 = make_index("value1", hmac_key)
        index3 = make_index("value2", hmac_key)
        
        assert compare_indexes(index1, index2)
        assert not compare_indexes(index1, index3)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
