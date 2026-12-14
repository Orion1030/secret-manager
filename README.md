# Secret Manager - Windows Desktop Password Vault

A secure, desktop password manager for Windows built with Python, featuring AES-256-GCM encryption, Argon2id key derivation, and a fake vault system for enhanced security.

## Features

- **Military-Grade Encryption**: AES-256-GCM authenticated encryption for all vault entries
- **Secure Key Derivation**: Argon2id with configurable memory, iterations, and parallelism
- **Searchable Encryption**: HMAC-based deterministic indexing for searching encrypted fields without decryption
- **Fake Vault**: On incorrect password entry, displays plausible fake data to prevent detection of vault presence
- **Auto-Lock**: Automatic vault lock after configurable inactivity period (default: 5 minutes)
- **Clipboard Security**: Auto-clear clipboard after copying sensitive data (default: 30 seconds)
- **Audit Logging**: Local audit trail of all vault operations
- **Desktop GUI**: Clean, intuitive PySide6-based interface with inline editing and bulk operations

## Project Structure

```
secret_manager/
├── app.py                 # Main entry point
├── core/                  # Application core services
│   ├── auth_service.py    # Authentication and login
│   ├── vault_service.py   # CRUD operations and fake vault
│   ├── clipboard_service.py # Clipboard management
│   └── config.py          # Configuration settings
├── crypto/                # Cryptographic primitives
│   ├── kdf.py            # Argon2id key derivation
│   ├── aes_gcm.py        # AES-256-GCM encryption
│   └── hmac_index.py     # Deterministic HMAC indexing
├── db/                    # Database layer
│   ├── connection.py     # SQLite connection management
│   ├── schema.py         # Database schema and migrations
│   └── repository.py     # CRUD operations
├── security/              # Security features
│   ├── lock_manager.py   # Auto-lock on inactivity
│   └── audit_log.py      # Audit logging
└── ui/                    # User interface
    ├── login_dialog.py    # Master password dialog
    ├── main_window.py     # Main application window
    └── edit_dialogs.py    # Entry editing dialogs
```

## Installation & Setup

### Prerequisites

- Python 3.10 or higher
- Windows OS (tested on Windows 10/11)

### Step 1: Clone and Set Up Virtual Environment

```bash
# Navigate to project directory
cd path\to\Secret-Manager\Win-App

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
```

### Step 2: Install Dependencies

```bash
# Upgrade pip
python -m pip install --upgrade pip

# Install required packages
pip install -r requirements.txt
```

### Step 3: Run the Application

```bash
# Run directly from Python
python -m secret_manager.app

# Or using setup.py
python setup.py install
secret-manager
```

## First-Time Setup

1. **Launch the application** - On first run, you'll be prompted to create a master password
2. **Create Master Password** - Choose a strong password (minimum 8 characters, mix of letters/numbers/symbols recommended)
3. **Confirm Password** - Re-enter to confirm
4. **Access Vault** - After setup, your encrypted vault is created and ready to use

## Usage Guide

### Adding Entries

1. Click **"+ Add Entry"** button
2. Fill in fields:
   - **Group**: Category (e.g., "Email", "Banking", "Social Media")
   - **Entry Name**: Service name (e.g., "Gmail", "PayPal")
   - **Username/Email**: Your username or email for the service
   - **Password**: The password to store
   - **Notes**: Optional additional information
3. Click **"Save"**

### Searching

- Use the search bar to find entries by group, name, or username
- Search is case-insensitive and matches partial strings

### Copying Credentials

- **Click on "User/Email" field** to copy to clipboard
- **Click on "Password" field** to copy password to clipboard
- **Clipboard auto-clears after 30 seconds** for security
- Note displays will revert to masked after viewing

### Deleting Entries

1. Select one or more entries (checkboxes in first column)
2. Click **"Delete Selected"**
3. Confirm deletion

### Vault Security

- **Lock Vault**: Click **"🔒 Lock"** to manually lock the vault
- **Auto-Lock**: Vault automatically locks after 5 minutes of inactivity
- **Upon Lock**: You'll be prompted to re-enter master password

### Exiting the Application

- Click **"Exit"** button or close the window
- Application will prompt to confirm exit
- Vault is automatically locked when exiting

## Data Storage

### Database Location

- **Windows**: `%APPDATA%\SecretManager\vault.db`
- **Full Path Example**: `C:\Users\YourUsername\AppData\Roaming\SecretManager\vault.db`

### Data Format

All entry data is encrypted:

- **Group, Name, Username/Email**: Encrypted with AES-256-GCM
- **Passwords, Notes**: Encrypted with AES-256-GCM
- **HMAC Indexes**: Deterministic hashes for searchable fields (enables search without decryption)
- **Master Password**: Never stored; only salt and verification magic are persisted

### Audit Log

- **Location**: `%APPDATA%\SecretManager\logs\audit.log`
- **Contents**: JSON log entries recording:
  - Login success/failure
  - Entry add/modify/delete operations
  - Clipboard copy events
  - Vault lock/unlock times
  - Password changes

## Security Architecture

### Encryption Flow

1. **Master Password Input** → Argon2id Key Derivation (salt-based)
2. **Derived Keys**:
   - `master_key` (32 bytes) - for AES-256-GCM entry encryption
   - `hmac_key` (32 bytes) - for deterministic HMAC indexing
3. **Entry Encryption**: Each field encrypted separately with AES-256-GCM
4. **Storage**: Encrypted data + nonce + authentication tag stored in SQLite database

### Authentication Flow

1. User enters master password
2. System retrieves KDF salt from database
3. Argon2id derives keys from password+salt
4. System attempts to decrypt "magic" verification constant
5. **Success** → Correct password, real vault loaded
6. **Failure** → Wrong password, fake vault generated (in-memory, no persistence)

### Fake Vault Security

- On wrong password, **random plausible entries** are generated in memory
- **No indication** to user that vault is fake
- **No data persisted** - fake entries exist only during session
- **Prevents information leakage** - cannot determine if password is correct/incorrect by observing app behavior

## Configuration

Edit `secret_manager/core/config.py` to customize:

```python
# Inactivity timeout before auto-lock (seconds)
AUTO_LOCK_TIMEOUT = 300  # 5 minutes

# Clipboard clear timeout (seconds)
CLIPBOARD_CLEAR_TIMEOUT = 30

# Argon2id parameters
KDF_MEMORY = 65540      # ~64 MB
KDF_ITERATIONS = 3
KDF_PARALLELISM = 4

# UI settings
WINDOW_WIDTH = 1200
WINDOW_HEIGHT = 600
TABLE_ROWS_PER_PAGE = 50

# Database and logging
FAKE_VAULT_ENTRY_COUNT = 10  # Number of fake entries to generate
AUDIT_LOG_ENABLED = True
```

## Testing

### Run Crypto Tests

```bash
# Test encryption, key derivation, and HMAC indexing
pytest tests/test_crypto.py -v
```

### Test Coverage

```bash
pytest tests/ --cov=secret_manager --cov-report=html
```

## Building Windows Executable

### Using PyInstaller

```bash
# Install PyInstaller
pip install pyinstaller

# Build executable (one-file)
pyinstaller --onefile --windowed --name="Secret Manager" secret_manager/app.py

# Build directory will contain:
# - Secret-Manager.exe (executable)
# - secret_manager.spec (build config)
```

### Using cx_Freeze

```bash
# Install cx_Freeze
pip install cx_Freeze

# Build (see cxsetup.py if available)
python cxsetup.py build
```

## Troubleshooting

### "Module not found" errors

```bash
# Ensure virtual environment is activated
source venv/Scripts/activate  # Windows

# Reinstall dependencies
pip install --force-reinstall -r requirements.txt
```

### Clipboard operations fail

```bash
# Install fallback clipboard support
pip install pyperclip
```

### Database issues

```bash
# Delete and recreate vault (WARNING: DELETES ALL ENTRIES)
rm %APPDATA%\SecretManager\vault.db
# Restart application and create new vault
```

### UI scaling issues

- Application uses PySide6 native scaling
- Set `QT_AUTO_SCREEN_SCALE_FACTOR=1` in environment if needed

## Development

### Adding New Features

1. Implement in appropriate module (crypto/, db/, core/, security/, ui/)
2. Add unit tests to `tests/`
3. Update documentation
4. Test with: `pytest tests/ -v`

### Code Style

- Follow PEP 8
- Use type hints for function signatures
- Document classes and complex functions
- Keep functions focused and testable

## Known Limitations

1. **Single-threaded UI** - Long operations may block UI briefly
2. **No cloud sync** - Vault is local-only
3. **No password strength meter** - User must judge their own password strength
4. **No backup/recovery** - Losing master password means permanent vault loss
5. **No multi-user** - Single vault per Windows user account
6. **Limited to Windows** - Built specifically for Windows; macOS/Linux not supported

## Security Considerations

### Best Practices

✅ **DO:**

- Use a strong, unique master password
- Change master password periodically
- Regularly review audit logs
- Back up vault.db to secure location
- Lock vault when stepping away from computer
- Use on trusted Windows machine

❌ **DON'T:**

- Use weak or common passwords
- Share master password
- Leave vault unlocked unattended
- Use on public/untrusted computers
- Store vault backups in cloud unencrypted
- Modify database directly without understanding implications

### Security Testing

- Tested against common attack vectors
- Uses industry-standard cryptographic libraries (`cryptography` package)
- Field-level encryption prevents database compromise
- Argon2id resistant to GPU/ASIC brute-force attacks
- HMAC authentication prevents tampering

## Future Enhancements

- [ ] Export/Import encrypted backups
- [ ] Multi-user support with individual vaults
- [ ] Password strength generator and analyzer
- [ ] Browser integration for auto-fill
- [ ] Multi-factor authentication (TOTP)
- [ ] Cloud sync with end-to-end encryption
- [ ] Entry history and recovery
- [ ] Custom encryption parameters UI
- [ ] Touch ID / Windows Hello integration
- [ ] Entry templates for common services

## Dependencies

### Runtime

- **PySide6** - Qt6 Python bindings for GUI
- **cryptography** - Cryptographic primitives (AES, HMAC)
- **argon2-cffi** - Argon2id key derivation
- **sqlcipher3** - SQLite with encryption (optional)

### Development

- **pytest** - Testing framework
- **pytest-cov** - Coverage reporting
- **pytest-qt** - Qt testing utilities

## License

[Specify your license - e.g., MIT, GPL, proprietary]

## Support & Contact

For issues, feature requests, or security concerns:

1. Check existing documentation
2. Review issue tracker
3. Contact development team

---

**Built with Security in Mind** 🔐
