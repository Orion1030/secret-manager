"""
PyInstaller build script for Secret Manager Windows executable

Usage:
    python build.py
    
This will create:
    - dist/Secret-Manager.exe (single executable file)
    - dist/Secret Manager/ (directory with all dependencies)
"""

import PyInstaller.__main__
import sys
import os
from pathlib import Path


def build_executable():
    """Build Secret Manager Windows executable"""
    
    project_root = Path(__file__).parent
    app_entry = project_root / "secret_manager" / "app.py"
    
    # PyInstaller arguments
    args = [
        # Input
        str(app_entry),
        
        # Output configuration
        "--name=Secret Manager",
        f"--distpath={project_root / 'dist'}",
        f"--buildpath={project_root / 'build'}",
        f"--specpath={project_root}",
        
        # Single executable file
        "--onefile",
        
        # GUI (no console window)
        "--windowed",
        
        # Collect all imports
        "--collect-all=secret_manager",
        "--collect-all=PySide6",
        "--collect-all=cryptography",
        "--collect-all=argon2",
        
        # Hide imports (optional)
        # "--hidden-import=secret_manager.core",
        # "--hidden-import=secret_manager.crypto",
        # "--hidden-import=secret_manager.db",
        # "--hidden-import=secret_manager.security",
        # "--hidden-import=secret_manager.ui",
        
        # Icon (if available)
        # f"--icon={project_root / 'secret_manager' / 'ui' / 'icons' / 'app.ico'}",
        
        # Additional options
        "--noupx",  # Don't compress with UPX
        
        # Optimization
        "--noconfirm",  # Don't ask for confirmation
    ]
    
    print("Building Secret Manager executable...")
    print(f"Command: pyinstaller {' '.join(args)}")
    print()
    
    PyInstaller.__main__.run(args)
    
    print()
    print("✓ Build complete!")
    print(f"✓ Executable: {project_root / 'dist' / 'Secret Manager.exe'}")
    print(f"✓ Distribution folder: {project_root / 'dist'}")


if __name__ == "__main__":
    try:
        build_executable()
    except Exception as e:
        print(f"Build failed: {e}")
        sys.exit(1)
