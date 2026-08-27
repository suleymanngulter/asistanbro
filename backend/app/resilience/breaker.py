"""In-process circuit breaker — single-worker assumption (ADR-003)."""

from __future__ import annotations

import threading
import time

from .errors import CircuitOpenError


class CircuitBreaker:
    """In-process breaker. Multi-worker requires Redis (separate ADR)."""

    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        cooldown_seconds: float = 30.0,
    ):
        self.name = name
        self.failure_threshold = failure_threshold
        self.cooldown = cooldown_seconds
        self._lock = threading.Lock()
        self._state = self.CLOSED
        self._consecutive_failures = 0
        self._opened_at = 0.0
        self._half_open_taken = False

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def consecutive_failures(self) -> int:
        with self._lock:
            return self._consecutive_failures

    def before_call(self) -> None:
        """Gate before a logical call. OPEN / probe taken → CircuitOpenError."""
        with self._lock:
            if self._state == self.CLOSED:
                return
            elapsed = time.monotonic() - self._opened_at
            if self._state == self.OPEN:
                if elapsed < self.cooldown:
                    raise CircuitOpenError(
                        self.name, self.cooldown - elapsed
                    )
                self._state = self.HALF_OPEN
                self._half_open_taken = False
            if self._state == self.HALF_OPEN:
                if self._half_open_taken:
                    raise CircuitOpenError(
                        self.name,
                        0.0,
                        reason="half-open probe in progress",
                    )
                self._half_open_taken = True

    def record_success(self) -> None:
        with self._lock:
            self._state = self.CLOSED
            self._consecutive_failures = 0
            self._half_open_taken = False

    def record_ignored(self) -> None:
        """Auth-like errors: intentional no-op (state and counter unchanged)."""
        return

    def record_failure(self) -> None:
        with self._lock:
            if self._state == self.HALF_OPEN:
                self._open()
                return
            self._consecutive_failures += 1
            if self._consecutive_failures >= self.failure_threshold:
                self._open()

    def _open(self) -> None:
        self._state = self.OPEN
        self._opened_at = time.monotonic()
        self._consecutive_failures = 0
        self._half_open_taken = False
