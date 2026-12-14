"""HMAC-based deterministic indexing for searchable encryption"""

import hmac
import hashlib
import unicodedata
from typing import Optional


def normalize_string(value: str) -> str:
    """
    Normalize string for consistent HMAC indexing.
    
    Handles:
    - Unicode normalization (NFC form)
    - Case normalization (lowercase)
    - Whitespace trimming
    
    Args:
        value: String to normalize
        
    Returns:
        Normalized string
    """
    # NFC normalization (canonical decomposition followed by canonical composition)
    normalized = unicodedata.normalize('NFC', value)
    # Convert to lowercase for case-insensitive search
    normalized = normalized.lower()
    # Strip leading/trailing whitespace
    normalized = normalized.strip()
    return normalized


def make_index(value: str, hmac_key: bytes) -> bytes:
    """
    Create a deterministic HMAC-SHA256 index for a searchable field.
    
    This allows searching on encrypted fields without decryption:
    - Store both encrypted value and its HMAC index in DB
    - Query by computing HMAC of search term
    - Results are deterministic (same plaintext always produces same index)
    - Index reveals nothing about plaintext (cryptographically secure)
    
    Args:
        value: Plaintext value to index (e.g., group name, username)
        hmac_key: HMAC key (32 bytes, derived during key derivation)
        
    Returns:
        HMAC-SHA256 digest (32 bytes)
    """
    if len(hmac_key) != 32:
        raise ValueError(f"HMAC key must be 32 bytes, got {len(hmac_key)}")
    
    normalized = normalize_string(value)
    index = hmac.new(hmac_key, normalized.encode('utf-8'), hashlib.sha256).digest()
    
    return index


def verify_index(plaintext: str, index: bytes, hmac_key: bytes) -> bool:
    """
    Verify that a plaintext matches its HMAC index.
    
    Args:
        plaintext: Plaintext value to verify
        index: HMAC index to compare against
        hmac_key: HMAC key
        
    Returns:
        True if plaintext matches index, False otherwise
    """
    computed_index = make_index(plaintext, hmac_key)
    return hmac.compare_digest(computed_index, index)


def compute_search_index(search_term: str, hmac_key: bytes) -> bytes:
    """
    Compute HMAC index for a search query.
    
    Use this to query the DB for entries matching a search term:
    
    ```python
    search_query_index = compute_search_index("gmail", hmac_key)
    results = db.query("SELECT * FROM entries WHERE group_hmac = ?", (search_query_index,))
    ```
    
    Args:
        search_term: Search query (e.g., "gmail", "john.doe")
        hmac_key: HMAC key
        
    Returns:
        HMAC index for the search term
    """
    return make_index(search_term, hmac_key)


def compare_indexes(index1: bytes, index2: bytes) -> bool:
    """
    Constant-time comparison of HMAC indexes.
    
    Always use this instead of == to prevent timing attacks.
    
    Args:
        index1: First index
        index2: Second index
        
    Returns:
        True if indexes match, False otherwise
    """
    return hmac.compare_digest(index1, index2)
