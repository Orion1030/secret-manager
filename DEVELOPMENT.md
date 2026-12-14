# Development Guide - Secret Manager

## Architecture Overview

### Layer 1: Cryptography (`secret_manager/crypto/`)

**Responsibility**: Low-level cryptographic primitives

- **kdf.py**: Key Derivation using Argon2id
  - `derive_keys()` - Main function, returns 64 bytes split into master_key (32) + hmac_key (32)
  - `DerivedKeys` - NamedTuple for (master_key, hmac_key)
  - `DEFAULT_KDF_PARAMS` - Configurable Argon2id parameters

- **aes_gcm.py**: AES-256-GCM Authenticated Encryption
  - `encrypt()` - Returns EncryptedData(nonce, ciphertext, tag)
  - `decrypt()` - Verifies authentication tag and returns plaintext
  - `EncryptedData` - NamedTuple for structured encrypted output
  - Supports optional Additional Authenticated Data (AAD)

- **hmac_index.py**: Deterministic HMAC Indexing for Searchable Encryption
  - `make_index()` - Creates HMAC-SHA256 of normalized string
  - `normalize_string()` - Case-insensitive, Unicode-normalized
  - `compute_search_index()` - For queries
  - `compare_indexes()` - Constant-time comparison

### Layer 2: Database (`secret_manager/db/`)

**Responsibility**: Persistent storage and CRUD operations

- **connection.py**: SQLite Connection Management
  - `DatabaseConnection` class - Context manager for DB operations
  - Enables foreign keys, WAL journal mode
  - Handles connection lifecycle

- **schema.py**: Database Schema and Migrations
  - `vault_meta` table - KDF salt, parameters, magic verification
  - `entries` table - Encrypted vault entries with HMAC indexes
  - `DatabaseSchema` - Handles schema initialization and migrations
  - `Entry` - NamedTuple for decrypted entry data

- **repository.py**: Data Access Layer (CRUD)
  - `EntryRepository` class - All vault operations
  - Methods: create, get, search (by HMAC), update, delete, bulk_delete
  - Indexes on group_hmac, name_hmac, user_hmac for fast search

### Layer 3: Core Services (`secret_manager/core/`)

**Responsibility**: Business logic and application services

- **config.py**: Application Configuration
  - Centralized settings for crypto, UI, security, database
  - `Config.initialize_directories()` - Creates %APPDATA% structure

- **auth_service.py**: Authentication and Login
  - `initialize_vault()` - First-time setup with KDF salt
  - `authenticate()` - Verify password and derive keys
  - Uses encrypted "magic" constant to verify correct password
  - Returns None if password is wrong (enables fake vault)

- **vault_service.py**: High-Level Vault Operations
  - `VaultService` class - Main API for vault operations
  - `create_entry()` - Encrypt and store entry
  - `get_entries()` - Fetch and decrypt entries
  - `search_entries()` - Find by group/name/user using HMAC indexes
  - `update_entry()`, `delete_entry()` - Modify vault
  - `is_fake` flag - True when wrong password entered
  - Fake vault generation with plausible random data

- **clipboard_service.py**: Clipboard Management
  - `copy_to_clipboard()` - Copy with auto-clear timer
  - Uses `pyperclip` library with tkinter fallback
  - Configurable clear timeout
  - Callback on clipboard clear event

### Layer 4: Security (`secret_manager/security/`)

**Responsibility**: Inactivity, locking, and audit trails

- **lock_manager.py**: Auto-Lock on Inactivity
  - `LockManager` class - Tracks user activity
  - Configurable inactivity timeout (default: 5 min)
  - `is_locked_now()` - Check lock status
  - `record_activity()` - Extend timeout
  - Callback when lock triggered

- **audit_log.py**: Local Audit Trail
  - `AuditLog` class - JSON audit log writer
  - `AuditEventType` enum - All event types (login, copy, delete, etc.)
  - `log_event()` - Generic logging with details
  - `read_logs()` - Retrieve recent logs
  - Helps track vault activity and detect anomalies

### Layer 5: UI (`secret_manager/ui/`)

**Responsibility**: User interface

- **login_dialog.py**: Master Password Entry
  - `LoginDialog` class - QDialog for authentication
  - First-time setup mode with confirmation field
  - `login_success` Signal emitted on success
  - Password validation (min 8 chars for setup)

- **main_window.py**: Main Application Window
  - `MainWindow` class - QMainWindow with vault table
  - Table columns: Select, Group, Name, User, Password, Note
  - Toolbar: Add, Edit, Delete, Select All, Lock, Exit
  - Search bar for filtering entries
  - `populate_entries()` - Load decrypted entries into table
  - Copy/reveal actions on cell click

- **edit_dialogs.py**: Entry Editor
  - `EditEntryDialog` class - Add/edit entry dialog
  - Fields: Group, Name, User, Password, Note
  - Group dropdown with "Add New Group" option
  - Show/hide password toggle
  - Validation before save

### Layer 6: Application (`secret_manager/app.py`)

**Responsibility**: Application lifecycle and coordination

- `SecretManagerApp` class - Main controller
  - Initializes all services
  - Handles login flow (first setup vs. existing vault)
  - Manages window lifecycle
  - Coordinates authentication → vault service → UI updates
  - Handles lock, logout, inactivity

## Data Flow

### New User Setup Flow

```
User launches app
→ Check if vault.db exists
→ No: Show first-time setup dialog
→ User creates master password
→ Validate (min 8 chars, match)
→ auth_service.initialize_vault(password)
  → Generate KDF salt
  → Derive keys with Argon2id
  → Encrypt magic constant
  → Store vault_meta with salt and encrypted magic
→ Create VaultService with real keys
→ Show empty MainWindow
```

### Existing User Login Flow

```
User launches app
→ Check if vault.db exists
→ Yes: Show login dialog
→ User enters master password
→ auth_service.authenticate(password)
  → Fetch KDF salt from vault_meta
  → Derive keys with same Argon2id params
  → Try to decrypt magic constant
  → Success: return keys
  → Failure: return None
→ If keys: Load real vault
→ If None: Create fake vault service with random entries
→ Show MainWindow with entries
```

### Add Entry Flow

```
User clicks "Add Entry"
→ EditEntryDialog opens
→ User fills fields and clicks Save
→ Dialog validates and emits entry_saved signal
→ MainWindow calls vault_service.create_entry()
  → Encrypt group with AES-GCM
  → Compute HMAC index for group
  → Encrypt name, user, password, note
  → Compute HMAC indexes for searchable fields
  → Call repository.create_entry()
    → Insert into entries table
    → Return new entry ID
→ Refresh table display
```

### Search Flow

```
User types in search bar
→ on_search_changed() called
→ vault_service.search_entries(query)
  → Compute HMAC index of query
  → Query DB: WHERE group_hmac = index OR name_hmac = index OR user_hmac = index
  → Decrypt results
→ MainWindow.populate_entries() with filtered results
```

### Lock Flow

```
User clicks "Lock" or inactivity timeout
→ lock_manager.lock_now()
→ MainWindow hidden
→ Clipboard cleared
→ Show login dialog again
→ Master password required to unlock
```

## Database Schema

### vault_meta Table

```sql
CREATE TABLE vault_meta (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    kdf_salt BLOB NOT NULL,              -- 16 bytes random salt
    kdf_params TEXT NOT NULL,             -- JSON: {memory, iterations, parallelism}
    magic_cipher BLOB NOT NULL,           -- Encrypted "VAULT_SECRET_OK"
    magic_nonce BLOB NOT NULL,            -- 12-byte nonce
    magic_tag BLOB NOT NULL,              -- 16-byte authentication tag
    created_at INTEGER NOT NULL,          -- Unix timestamp
    updated_at INTEGER NOT NULL
)
```

### entries Table

```sql
CREATE TABLE entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    -- Group (searchable)
    group_hmac BLOB NOT NULL,             -- 32-byte HMAC-SHA256
    group_cipher BLOB NOT NULL,           -- AES-256-GCM ciphertext
    group_nonce BLOB NOT NULL,            -- 12-byte nonce

    -- Name (searchable)
    name_hmac BLOB NOT NULL,
    name_cipher BLOB NOT NULL,
    name_nonce BLOB NOT NULL,

    -- User/Email (searchable, copyable)
    user_hmac BLOB NOT NULL,
    user_cipher BLOB NOT NULL,
    user_nonce BLOB NOT NULL,

    -- Password (not searchable, copyable)
    pwd_cipher BLOB NOT NULL,
    pwd_nonce BLOB NOT NULL,

    -- Note (not searchable, revealable)
    note_cipher BLOB NOT NULL,
    note_nonce BLOB NOT NULL,

    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,

    INDEX idx_entries_group_hmac (group_hmac),
    INDEX idx_entries_name_hmac (name_hmac),
    INDEX idx_entries_user_hmac (user_hmac)
)
```

## Encryption Details

### Field Encryption Structure

Each encrypted field is stored as: **nonce (12 bytes) || ciphertext || tag (16 bytes)**

Example: User field encryption

```python
plaintext = "john.doe@gmail.com"
key = master_key (32 bytes)

encrypted = encrypt(plaintext.encode(), key)
# Returns: EncryptedData(nonce=12b, ciphertext=Xb, tag=16b)

# Stored in DB:
user_nonce = encrypted.nonce         # 12 bytes
user_cipher = encrypted.ciphertext   # Variable length
# Tag is implicit in authentication
```

### Search Index Calculation

```python
# During entry creation:
user_plaintext = "john.doe@gmail.com"
normalized = normalize_string(user_plaintext)  # "john.doe@gmail.com"
user_hmac = hmac.sha256(hmac_key, normalized.encode())  # 32 bytes

# Stored in DB:
user_hmac → can be queried directly
```

### Query for Search

```python
# User searches for "gmail"
query_index = make_index("gmail", hmac_key)  # Compute HMAC

# SQL:
# SELECT * FROM entries WHERE user_hmac = query_index
# OR name_hmac = query_index
# OR group_hmac = query_index

# Results are encrypted, need decryption for display
```

## Testing Strategy

### Crypto Tests (`tests/test_crypto.py`)

- KDF: determinism, salt randomness, different passwords
- AES-GCM: encryption/decryption, authentication failure, empty plaintext
- HMAC: determinism, case-insensitivity, constant-time comparison

### Database Tests (To be added)

- Schema creation, migrations
- CRUD operations
- Search accuracy
- Index usage

### Integration Tests (To be added)

- Full login flow
- Fake vault on wrong password
- Entry encryption/decryption roundtrip
- Search with special characters

### UI Tests (To be added)

- Dialog input validation
- Table population
- Copy/reveal functionality
- Lock behavior

## Performance Considerations

### Argon2id Tuning

- Current: 64 MB memory, 3 iterations, 4 parallelism
- Trade-off: Security vs. login time (~1-2 seconds)
- Can be adjusted in `Config.KDF_*`

### Database Indexing

- HMAC indexes on group, name, user for fast search
- Created automatically during schema initialization
- Search is O(log n) with indexes

### Pagination

- Default: 50 entries per page
- Prevents loading all entries at once (important for large vaults)
- Implement in main_window.py for table

## Security Notes

### Threat Model

- Protect against: Database compromise, clipboard snooping, inactivity, brute-force
- Not protected against: Keyloggers, process inspection, cold boot attacks (would need mlock)

### Crypto Strengths

- AES-256-GCM: AEAD cipher, 256-bit keys, authenticated
- Argon2id: Memory-hard, resistant to GPU/ASIC attacks
- HMAC-SHA256: For deterministic indexing (not secrecy)
- Random nonces: Prevents ciphertext patterns

### Potential Improvements

1. Use mlock to prevent memory swapping (Windows: VirtualLock API)
2. Add TOTP support for 2FA
3. Implement encrypted field backups
4. Add password strength requirements

## Building & Deployment

### Development Build

```bash
python -m secret_manager.app
```

### Release Build

```bash
python build.py  # Creates dist/Secret Manager.exe
```

### Distribution

- Single executable for easy distribution
- All dependencies bundled (no Python installation needed)
- Windows 10/11 compatible

## Extending the Application

### Add New Entry Field

1. Add column to `entries` table schema in `db/schema.py`
2. Update `Entry` class in `db/schema.py`
3. Update encryption in `vault_service.py` create/update
4. Add UI field in `EditEntryDialog`
5. Add table column in `MainWindow`

### Add Custom Encryption Parameters

1. Add UI in settings dialog
2. Store in `vault_meta.kdf_params` JSON
3. Update `KDFParams` parsing in `auth_service.py`

### Add Cloud Sync (Future)

1. Create `sync_service.py`
2. Implement entry versioning
3. Add conflict resolution
4. Encrypt before uploading

---

**Last Updated**: July 2026
**Architecture Version**: 1.0
