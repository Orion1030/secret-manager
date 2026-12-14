from setuptools import setup, find_packages

setup(
    name="secret-manager",
    version="1.0.0",
    description="Windows Desktop Secret Manager with AES-256-GCM encryption and fake vault",
    author="Your Name",
    author_email="your.email@example.com",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "PySide6>=6.7.1",
        "cryptography>=42.0.7",
        "argon2-cffi>=23.1.0",
        "sqlcipher3>=3.46.1",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.4",
            "pytest-cov>=4.1.0",
            "pytest-qt>=4.3.1",
        ],
    },
    entry_points={
        "console_scripts": [
            "secret-manager=secret_manager.app:main",
        ],
    },
)
