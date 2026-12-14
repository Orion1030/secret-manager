"""Entry point for running the Secret Manager application"""

import sys
from secret_manager.app import SecretManagerApp


if __name__ == "__main__":
    app = SecretManagerApp()
    sys.exit(app.run())
