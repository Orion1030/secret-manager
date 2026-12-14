**See my thinking**

### High-level architecture

| Layer            | Responsibility                                     | Tech                         |
| ---------------- | -------------------------------------------------- | ---------------------------- |
| UI               | Desktop app, table, inline edit, copy, reveal      | PySide6 / PyQt6              |
| Application core | Vault logic, auth, fake vault, clipboard, policies | Pure Python modules          |
| Crypto           | KDF, AES-GCM, HMAC, random, secure key handling    | `cryptography`,`argon2-cffi` |
| Persistence      | SQLite/SQLCipher, schema, migrations               | `sqlite3`/`sqlcipher`        |

### 1. Modules and package layout

**text**

```
secret_manager/
  app.py                # Entry point, app bootstrap
  ui/
    main_window.py      # Main window, table, toolbar
    login_dialog.py     # Master password prompt
    edit_dialogs.py     # Optional detailed edit dialogs
    icons/              # Copy, eye, lock icons
  core/
    vault_service.py    # High-level vault API (open, fake, CRUD)
    clipboard_service.py# Copy + auto-clear
    auth_service.py     # Login flow, fake vault decision
    config.py           # Paths, settings, KDF params, timeouts
  crypto/
    kdf.py              # Argon2id key derivation
    aes_gcm.py          # Encrypt/decrypt primitives
    hmac_index.py       # Deterministic hashes for searchable fields
  db/
    connection.py       # SQLite/SQLCipher connection
    schema.py           # Table definitions, migrations
    repository.py       # CRUD, search, pagination
  security/
    lock_manager.py     # Auto-lock, inactivity tracking
    audit_log.py        # Local audit log (optional)
  tests/
    ...                 # Unit tests per module
```

### 2. Data model and database schema

#### 2.1 Core tables

**Table: **`vault_meta`

- **id** **: integer PK**
- **kdf_salt** **: blob**
- **kdf_params** **: json/text (memory, iterations, parallelism)**
- **created_at** **: integer (timestamp, can be encrypted)**

**Table: **`entries`

- **id** **: integer PK**
- **group_hmac** **: blob (for search/sort on column a)**
- **group_cipher** **: blob**
- **name_hmac** **: blob (column b)**
- **name_cipher** **: blob**
- **user_hmac** **: blob (column c)**
- **user_cipher** **: blob**
- **pwd_cipher** **: blob (column d)**
- **note_cipher** **: blob (column e)**
- **pwd_nonce** **: blob**
- **note_nonce** **: blob**
- **group_nonce** **: blob**
- **name_nonce** **: blob**
- **user_nonce** **: blob**
- **created_at** **: integer**
- **updated_at** **: integer**

> **HMAC fields are deterministic hashes of plaintext under a separate HMAC key, used for search/sort without storing plaintext.**

### 3. Crypto architecture

#### 3.1 Key derivation (`crypto/kdf.py`)

- **Input:** master password (string), `kdf_salt` from `vault_meta`
- **Algorithm:** Argon2id
- **Output:**
  - `master_key` (32 bytes) for AES-256-GCM
  - `hmac_key` (32 bytes) for HMAC indexing

#### 3.2 Encryption (`crypto/aes_gcm.py`)

- **Function:** `encrypt(plaintext: bytes, key: bytes) -> (nonce, ciphertext, tag)`
- **Function:** `decrypt(nonce, ciphertext, tag, key) -> plaintext`

**Store **`(nonce, ciphertext, tag)` together in the DB (you can pack them into a single blob or separate columns).

#### 3.3 Search/index (`crypto/hmac_index.py`)

- **Function:** `make_index(value: str, hmac_key: bytes) -> bytes`
  - **HMAC-SHA256 over normalized value**
  - **Used for equality search and sort (you can sort by HMAC if you accept non-human ordering, or store an additional **`sort_token` if needed).

### 4. Application core flows

#### 4.1 Login and fake vault (`core/auth_service.py`, `core/vault_service.py`)

**Flow:**

1. **User enters master password in **`login_dialog`.
2. `auth_service`:
   - **Reads **`vault_meta` from DB.
   - **Derives **`master_key` via Argon2id.
3. `vault_service` tries to decrypt a small known blob (e.g., encrypted “magic” string in `vault_meta`).
   - **If decryption succeeds:**
     - **Real vault is loaded; entries are fetched normally.**
   - **If decryption fails:**
     - **Generate an in-memory fake vault:**
       - **Random entries with plausible structure.**
       - **No indication to user that it’s fake.**
     - **Do \*\***not\*\* write fake entries to disk.

**This implements your “wrong password → fake data” idea safely.**

#### 4.2 CRUD operations (`core/vault_service.py`, `db/repository.py`)

- **Create entry:**
  - **UI collects a, b, c, d, e.**
  - `vault_service`:
    - **Encrypt each field with AES-GCM using **`master_key`.
    - **Generate HMAC indexes for a, b, c using **`hmac_key`.
  - `repository` inserts into `entries`.
- **Read/list entries:**
  - `repository` fetches rows with pagination.
  - `vault_service` decrypts a, b, c for display; d, e only when needed (eye icon or copy).
- **Update entry:**
  - **Inline edit triggers **`vault_service.update_entry`.
  - **Re-encrypt changed fields, recompute HMAC indexes.**
- **Delete entries:**
  - **UI select all / multi-select.**
  - `vault_service.delete_entries(ids)` → `repository.delete(ids)`.

### 5. UI architecture (PySide6 / PyQt6)

#### 5.1 Main window (`ui/main_window.py`)

- **Components:**
  - **Toolbar:**
    - **Select all / clear selection**
    - **Delete selected**
    - **Lock vault**
  - **Search bar:**
    - **Text input → filters by a/b/c via HMAC index queries.**
  - **Table (**`QTableView` + custom model):
    - **Columns:**
      - **[ ]** checkbox (selection)
      - **a** group (plaintext)
      - **b** name (plaintext)
      - **c** user/email (plaintext, copy icon)
      - **d** password (`*****`, copy icon)
      - **e** note (`*****`, eye icon)

#### 5.2 Inline editing

- **Use a custom **`QAbstractTableModel`:
  - `flags()` returns `Qt.ItemIsEditable` for a–e.
  - `setData()` calls `vault_service.update_entry` and refreshes row.

#### 5.3 Copy and reveal behavior

- **Copy icons (c, d):**
  - **On click:**
    - **Decrypt field (if needed).**
    - **Put value into clipboard via **`clipboard_service`.
    - **Start timer to clear clipboard after N seconds.**
- **Eye icon (e):**
  - **On click:**
    - **Decrypt note.**
    - **Temporarily show plaintext in the cell.**
    - **After N seconds, revert to **`*****`.

### 6. Security and session management

#### 6.1 Auto-lock (`security/lock_manager.py`)

- **Track last user interaction timestamp.**
- **If idle > configured threshold:**
  - **Clear keys from memory.**
  - **Hide table contents.**
  - **Show login dialog again.**

#### 6.2 Key handling

- **Keep **`master_key` and `hmac_key` in a dedicated object:
  - **Zero out bytearrays when locking or exiting.**
- **Never log plaintext or keys.**

#### 6.3 Audit log (optional) (`security/audit_log.py`)

- **Append local-only records:**
  - **Login success/failure**
  - **Entry add/update/delete**
  - **Clipboard copy events**

### 7. Configuration and deployment

#### 7.1 Config (`core/config.py`)

- **KDF params:** memory, iterations, parallelism.
- **Auto-lock timeout.**
- **Clipboard clear timeout.**
- **DB path:** e.g., `%APPDATA%/SecretManager/vault.db`.

#### 7.2 Packaging

- **Use **`PyInstaller` or `cx_Freeze` to build a Windows `.exe`.
- **Bundle icons and default config.**

**If you want, next step I can sketch concrete class interfaces (e.g., **`VaultService`, `EntryRepository`, `MainWindowModel`) so you can start coding with a clear contract surface.
