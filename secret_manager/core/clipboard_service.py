"""Clipboard service with automatic clearing"""

from typing import Optional, Callable

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QApplication


class ClipboardService(QObject):
    """
    Manages clipboard operations with automatic clearing for security.

    Uses Qt's QClipboard directly (via QApplication.clipboard()) so it stays
    on the Qt event loop thread and does not require any extra third-party
    clipboard dependency.
    """

    def __init__(self, clear_timeout: int = 30, on_clear_callback: Optional[Callable] = None, parent=None):
        """
        Initialize clipboard service.

        Args:
            clear_timeout: Seconds before clipboard is automatically cleared
            on_clear_callback: Optional callback function called when clipboard is cleared
            parent: Optional QObject parent
        """
        super().__init__(parent)
        self.clear_timeout = clear_timeout
        self.on_clear_callback = on_clear_callback
        self._clipboard_content: Optional[str] = None

        self._clear_timer = QTimer(self)
        self._clear_timer.setSingleShot(True)
        self._clear_timer.timeout.connect(self._auto_clear)

    def copy_to_clipboard(self, text: str) -> None:
        """
        Copy text to clipboard and schedule auto-clear.

        Args:
            text: Text to copy to clipboard
        """
        clipboard = QApplication.clipboard()
        if clipboard is None:
            raise RuntimeError("No QApplication clipboard available")

        clipboard.setText(text)
        self._clipboard_content = text

        # Restart the auto-clear countdown
        self._clear_timer.stop()
        if self.clear_timeout and self.clear_timeout > 0:
            self._clear_timer.start(self.clear_timeout * 1000)

    def _auto_clear(self) -> None:
        """Automatically clear clipboard (only if we still own the content we set)"""
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            # Only clear if the clipboard still holds what we copied - avoid
            # wiping something the user copied from elsewhere in the meantime.
            if self._clipboard_content is not None and clipboard.text() == self._clipboard_content:
                clipboard.clear()

        self._clipboard_content = None

        if self.on_clear_callback:
            self.on_clear_callback()

    def clear_now(self) -> None:
        """Manually clear clipboard immediately"""
        self._clear_timer.stop()
        self._auto_clear()

    def is_cleared(self) -> bool:
        """Check if clipboard has been cleared"""
        return self._clipboard_content is None

    def shutdown(self) -> None:
        """Clean up and shut down clipboard service"""
        self._clear_timer.stop()
        self.clear_now()
