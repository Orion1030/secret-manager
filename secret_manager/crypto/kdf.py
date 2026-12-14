"""Key Derivation Function using Argon2id"""

import os
from typing import NamedTuple
from argon2 import PasswordHasher, low_level, Type
import hmac
import hashlib


class DerivedKeys(NamedTuple):
    """Container for derived cryptographic keys"""
    master_key: bytes  # 32 bytes for AES-256-GCM
    hmac_key: bytes    # 32 bytes for HMAC-SHA256 indexing


class KDFParams(NamedTuple):
    """Argon2id parameters"""
    memory: int        # KiB
    iterations: int    # time cost
    parallelism: int   # degree of parallelism


# Default secure parameters for Argon2id
DEFAULT_KDF_PARAMS = KDFParams(
    memory=65540,      # ~64MB
    iterations=3,
    parallelism=4,
)


def generate_salt(length: int = 16) -> bytes:
    """
    Generate a cryptographically secure random salt.
    
    Args:
        length: Length of salt in bytes (default: 16)
        
    Returns:
        Random bytes of specified length
    """
    return os.urandom(length)


def derive_keys(
    password: str,
    salt: bytes,
    params: KDFParams = DEFAULT_KDF_PARAMS,
) -> DerivedKeys:
    """
    Derive encryption and HMAC keys from a master password using Argon2id.
    
    Args:
        password: Master password string
        salt: KDF salt (typically stored in vault_meta.kdf_salt)
        params: Argon2id parameters (memory, iterations, parallelism)
        
    Returns:
        DerivedKeys containing master_key (32 bytes) and hmac_key (32 bytes)
        
    Raises:
        ValueError: If derivation fails
    """
    try:
        # Derive keys using Argon2id directly with raw output
        password_bytes = password.encode('utf-8')
        
        # Hash using Argon2id: produces raw 64 bytes that we split into two keys
        derived_64 = low_level.hash_secret_raw(
            password_bytes,
            salt,
            time_cost=params.iterations,
            memory_cost=params.memory,
            parallelism=params.parallelism,
            hash_len=64,
            type=Type.ID,
        )
        
        # Split the 64-byte output into two 32-byte keys
        master_key = derived_64[:32]
        hmac_key = derived_64[32:64]
        
        return DerivedKeys(
            master_key=master_key,
            hmac_key=hmac_key,
        )
    except Exception as e:
        raise ValueError(f"Key derivation failed: {e}")


def verify_password(password: str, hash_string: str) -> bool:
    """
    Verify a password against its Argon2id hash.
    
    Args:
        password: Password to verify
        hash_string: Argon2id hash string (from password hashing during setup)
        
    Returns:
        True if password matches, False otherwise
    """
    hasher = PasswordHasher()
    try:
        hasher.verify(hash_string, password)
        return True
    except Exception:
        return False


def hash_password(password: str, params: KDFParams = DEFAULT_KDF_PARAMS) -> str:
    """
    Hash a password using Argon2id (for reference/storage only, not for encryption).
    
    Args:
        password: Password to hash
        params: Argon2id parameters
        
    Returns:
        Argon2id hash string
    """
    hasher = PasswordHasher(
        memory_cost=params.memory,
        time_cost=params.iterations,
        parallelism=params.parallelism,
    )
    return hasher.hash(password)
