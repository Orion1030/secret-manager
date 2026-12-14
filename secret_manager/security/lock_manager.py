"""Lock manager - handles auto-lock on inactivity"""

import time
import threading
from typing import Optional, Callable


class LockManager:
    """Manages vault auto-lock on inactivity"""
    
    def __init__(
        self,
        inactivity_timeout: int = 300,
        on_lock_callback: Optional[Callable] = None,
    ):
        """
        Initialize lock manager.
        
        Args:
            inactivity_timeout: Seconds of inactivity before auto-lock (default: 300 = 5 min)
            on_lock_callback: Optional callback function called when vault locks
        """
        self.inactivity_timeout = inactivity_timeout
        self.on_lock_callback = on_lock_callback
        
        self.last_activity_time = time.time()
        self.is_locked = False
        self.lock_timer: Optional[threading.Timer] = None
        self._lock = threading.Lock()
    
    def record_activity(self) -> None:
        """Record user activity (extends inactivity timeout)"""
        with self._lock:
            self.last_activity_time = time.time()
            self._restart_lock_timer()
    
    def _restart_lock_timer(self) -> None:
        """Internal: Restart the lock timer"""
        # Cancel existing timer
        if self.lock_timer is not None:
            self.lock_timer.cancel()
        
        # Start new timer
        self.lock_timer = threading.Timer(
            self.inactivity_timeout,
            self._trigger_lock
        )
        self.lock_timer.daemon = True
        self.lock_timer.start()
    
    def _trigger_lock(self) -> None:
        """Internal: Trigger auto-lock"""
        with self._lock:
            self.is_locked = True
        
        if self.on_lock_callback:
            self.on_lock_callback()
    
    def lock_now(self) -> None:
        """Force immediate lock"""
        with self._lock:
            self.is_locked = True
            if self.lock_timer is not None:
                self.lock_timer.cancel()
                self.lock_timer = None
        
        if self.on_lock_callback:
            self.on_lock_callback()
    
    def unlock(self) -> None:
        """Unlock vault (typically after successful re-authentication)"""
        with self._lock:
            self.is_locked = False
            self.last_activity_time = time.time()
            self._restart_lock_timer()
    
    def is_locked_now(self) -> bool:
        """Check if vault is currently locked"""
        with self._lock:
            return self.is_locked
    
    def get_seconds_until_lock(self) -> int:
        """Get approximate seconds until auto-lock (if still active)"""
        with self._lock:
            if self.is_locked:
                return 0
            
            elapsed = time.time() - self.last_activity_time
            remaining = max(0, self.inactivity_timeout - int(elapsed))
            return remaining
    
    def shutdown(self) -> None:
        """Clean up and shut down lock manager"""
        with self._lock:
            if self.lock_timer is not None:
                self.lock_timer.cancel()
                self.lock_timer = None
