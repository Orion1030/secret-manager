"""Configuration and settings for Secret Manager"""

import os
import json
from pathlib import Path
from typing import Optional


class Config:
    """Application configuration settings"""
    
    # Database configuration
    DB_DIR = Path(os.getenv("APPDATA", os.path.expanduser("~"))) / "SecretManager"
    DB_PATH = DB_DIR / "vault.db"
    USE_DB_ENCRYPTION = False  # Field-level encryption is primary
    
    # App-level settings file (stores user preferences like a custom DB location).
    # This file is NEVER encrypted and never stores secrets - only the path
    # to the vault database the app should use on next launch.
    SETTINGS_FILE = DB_DIR / "settings.json"
    _custom_db_path: Optional[Path] = None
    
    # KDF (Key Derivation Function) settings
    KDF_MEMORY = 65540      # ~64MB
    KDF_ITERATIONS = 3      # Time cost
    KDF_PARALLELISM = 4     # Parallelism degree
    
    # Security settings
    AUTO_LOCK_TIMEOUT = 300  # 5 minutes in seconds
    CLIPBOARD_CLEAR_TIMEOUT = 30  # 30 seconds
    CLIPBOARD_CLEAR_ENABLED = True
    
    # Fake vault settings (when wrong password is entered)
    FAKE_VAULT_ENTRY_COUNT = 10  # Number of fake entries to generate
    
    # UI settings
    WINDOW_WIDTH = 1200
    WINDOW_HEIGHT = 600
    WINDOW_MIN_WIDTH = 800
    WINDOW_MIN_HEIGHT = 400
    TABLE_ROWS_PER_PAGE = 50
    
    # Logging
    LOG_DIR = DB_DIR / "logs"
    LOG_LEVEL = "INFO"
    AUDIT_LOG_ENABLED = True
    
    @classmethod
    def initialize_directories(cls) -> None:
        """Create necessary directories if they don't exist"""
        cls.DB_DIR.mkdir(parents=True, exist_ok=True)
        cls.LOG_DIR.mkdir(parents=True, exist_ok=True)
        db_path = cls.get_db_path()
        db_path.parent.mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def _load_settings(cls) -> dict:
        """Load the local (non-secret) app settings file"""
        try:
            if cls.SETTINGS_FILE.exists():
                with open(cls.SETTINGS_FILE, "r") as f:
                    return json.load(f)
        except Exception:
            pass
        return {}
    
    @classmethod
    def _save_settings(cls, settings: dict) -> None:
        """Persist the local (non-secret) app settings file"""
        cls.DB_DIR.mkdir(parents=True, exist_ok=True)
        with open(cls.SETTINGS_FILE, "w") as f:
            json.dump(settings, f, indent=2)
    
    @classmethod
    def get_custom_db_path(cls) -> Optional[Path]:
        """Return the user-configured vault DB path, if one was set"""
        if cls._custom_db_path is not None:
            return cls._custom_db_path
        settings = cls._load_settings()
        custom_path = settings.get("db_path")
        if custom_path:
            cls._custom_db_path = Path(custom_path)
            return cls._custom_db_path
        return None
    
    @classmethod
    def set_custom_db_path(cls, path) -> None:
        """
        Set (and persist) a custom vault database location.
        
        The app will read from / write to this path's database on
        subsequent launches, instead of the default APPDATA location.
        
        Args:
            path: Path (str or Path) to the desired vault .db file
        """
        path = Path(path)
        settings = cls._load_settings()
        settings["db_path"] = str(path)
        cls._save_settings(settings)
        cls._custom_db_path = path
    
    @classmethod
    def clear_custom_db_path(cls) -> None:
        """Reset to the default vault database location"""
        settings = cls._load_settings()
        settings.pop("db_path", None)
        cls._save_settings(settings)
        cls._custom_db_path = None
    
    @classmethod
    def get_db_path(cls) -> Path:
        """Get database file path (custom location if configured, else default)"""
        custom = cls.get_custom_db_path()
        db_path = custom if custom is not None else cls.DB_PATH
        db_path.parent.mkdir(parents=True, exist_ok=True)
        return db_path
    
    @classmethod
    def get_log_path(cls) -> Path:
        """Get audit log file path"""
        cls.initialize_directories()
        return cls.LOG_DIR / "audit.log"
