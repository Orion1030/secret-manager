# QUICKSTART.md - Get Secret Manager Running in 5 Minutes

## Fastest Way to Get Started

### 1. **Install Python Dependencies** (30 seconds)

```bash
cd path\to\Secret-Manager\Win-App

# Create and activate virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. **Run the Application** (10 seconds)

```bash
python -m secret_manager.app
```

### 3. **Create Your Master Password** (1 minute)

On first run:

- **Create a strong password** (8+ characters, mix of letters/numbers/symbols)
- **Confirm it** by re-entering
- **Click "Create Vault"**

### 4. **Add Your First Entry** (2 minutes)

1. Click **"+ Add Entry"**
2. Fill in:
   - Group: "Email"
   - Name: "Gmail"
   - Username: your.email@gmail.com
   - Password: your password
3. Click **"Save"**

**Done!** Your password is now encrypted and stored.

---

## What's Installed

✅ **Crypto**: AES-256-GCM + Argon2id key derivation  
✅ **Database**: SQLite with encrypted entries  
✅ **Security**: Auto-lock + clipboard auto-clear + audit logging  
✅ **UI**: PySide6 desktop application

---

## Common Tasks

### Copy a Password

Click on the password field → Auto-copies to clipboard (clears after 30 seconds)

### Search for an Entry

Type in search bar → Results filter in real-time

### Lock the Vault

Click **"🔒 Lock"** → Vault locks automatically after 5 minutes of inactivity too

### Delete an Entry

Select entry → Click **"Delete Selected"** → Confirm

---

## File Locations

- **Database**: `C:\Users\YourUsername\AppData\Roaming\SecretManager\vault.db`
- **Audit Log**: `C:\Users\YourUsername\AppData\Roaming\SecretManager\logs\audit.log`

---

## Build Windows Executable

```bash
# Install PyInstaller
pip install pyinstaller

# Build executable
python build.py

# Result: dist/Secret Manager.exe
```

Share the .exe with others - no Python installation needed!

---

## Run Tests

```bash
# Test crypto layer
pytest tests/test_crypto.py -v

# All tests with coverage
pytest tests/ --cov=secret_manager
```

---

## Troubleshooting

**"Module not found"?**

```bash
# Activate virtual environment first
venv\Scripts\activate
```

**App won't start?**

```bash
# Delete database and start fresh
del %APPDATA%\SecretManager\vault.db

# Restart app
python -m secret_manager.app
```

**Can't copy passwords?**

```bash
# Install clipboard support
pip install pyperclip
```

---

## Next Steps

1. ✅ Read [README.md](README.md) for full documentation
2. ✅ Check [DEVELOPMENT.md](DEVELOPMENT.md) for architecture details
3. ✅ Run tests: `pytest tests/ -v`
4. ✅ Build executable: `python build.py`

---

**You're all set! 🔐**

For detailed information, see the full [README.md](README.md).
