"""AES-256-GCM encryption primitives"""

import os
from typing import NamedTuple
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes


class EncryptedData(NamedTuple):
    """Container for encrypted data components"""
    nonce: bytes        # 12 bytes for GCM
    ciphertext: bytes   # Encrypted plaintext
    tag: bytes          # Authentication tag (16 bytes)


def generate_nonce(length: int = 12) -> bytes:
    """
    Generate a cryptographically secure random nonce.
    
    Args:
        length: Length of nonce in bytes (default: 12 for AES-GCM)
        
    Returns:
        Random bytes of specified length
    """
    return os.urandom(length)


def encrypt(plaintext: bytes, key: bytes, associated_data: bytes | None = None) -> EncryptedData:
    """
    Encrypt plaintext using AES-256-GCM.
    
    Args:
        plaintext: Data to encrypt
        key: Encryption key (32 bytes for AES-256)
        associated_data: Optional additional authenticated data (AAD)
        
    Returns:
        EncryptedData containing nonce, ciphertext, and authentication tag
        
    Raises:
        ValueError: If key length is invalid
    """
    if len(key) != 32:
        raise ValueError(f"Key must be 32 bytes, got {len(key)}")
    
    nonce = generate_nonce()
    cipher = AESGCM(key)
    
    # AES-GCM encrypt returns ciphertext || tag
    ciphertext_with_tag = cipher.encrypt(nonce, plaintext, associated_data)
    
    # Split: last 16 bytes are the tag
    ciphertext = ciphertext_with_tag[:-16]
    tag = ciphertext_with_tag[-16:]
    
    return EncryptedData(
        nonce=nonce,
        ciphertext=ciphertext,
        tag=tag,
    )


def decrypt(
    encrypted_data: EncryptedData,
    key: bytes,
    associated_data: bytes | None = None,
) -> bytes:
    """
    Decrypt AES-256-GCM encrypted data.
    
    Args:
        encrypted_data: EncryptedData containing nonce, ciphertext, and tag
        key: Decryption key (32 bytes for AES-256)
        associated_data: Optional additional authenticated data (must match encryption)
        
    Returns:
        Decrypted plaintext
        
    Raises:
        ValueError: If key length is invalid
        cryptography.hazmat.primitives.ciphers.InvalidTag: If authentication fails
    """
    if len(key) != 32:
        raise ValueError(f"Key must be 32 bytes, got {len(key)}")
    
    cipher = AESGCM(key)
    
    # Combine ciphertext and tag for decrypt
    ciphertext_with_tag = encrypted_data.ciphertext + encrypted_data.tag
    
    plaintext = cipher.decrypt(encrypted_data.nonce, ciphertext_with_tag, associated_data)
    
    return plaintext


def encrypt_to_bytes(plaintext: bytes, key: bytes, associated_data: bytes | None = None) -> bytes:
    """
    Encrypt data and pack into a single byte blob: nonce (12) || ciphertext || tag (16).
    
    Useful for storing encrypted data in a single DB column.
    
    Args:
        plaintext: Data to encrypt
        key: Encryption key (32 bytes)
        associated_data: Optional AAD
        
    Returns:
        Packed bytes: nonce || ciphertext || tag
    """
    encrypted = encrypt(plaintext, key, associated_data)
    return encrypted.nonce + encrypted.ciphertext + encrypted.tag


def decrypt_from_bytes(data: bytes, key: bytes, associated_data: bytes | None = None) -> bytes:
    """
    Decrypt data from a packed byte blob: nonce (12) || ciphertext || tag (16).
    
    Args:
        data: Packed encrypted bytes
        key: Decryption key (32 bytes)
        associated_data: Optional AAD
        
    Returns:
        Decrypted plaintext
        
    Raises:
        ValueError: If data is too short
    """
    if len(data) < 28:  # 12 (nonce) + 0 (min ciphertext) + 16 (tag)
        raise ValueError("Encrypted data too short")
    
    nonce = data[:12]
    ciphertext_and_tag = data[12:]
    ciphertext = ciphertext_and_tag[:-16]
    tag = ciphertext_and_tag[-16:]
    
    encrypted_data = EncryptedData(
        nonce=nonce,
        ciphertext=ciphertext,
        tag=tag,
    )
    
    return decrypt(encrypted_data, key, associated_data)
