"""
Circuit breaker per external service.
States: CLOSED (normal) → OPEN (failing, reject fast) → HALF-OPEN (probe)
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum


class State(str, Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


@dataclass
class CircuitBreaker:
    name: str
    failure_threshold: int = 5
    recovery_timeout: float = 60.0

    _state: State = field(default=State.CLOSED, init=False, repr=False)
    _failure_count: int = field(default=0, init=False, repr=False)
    _opened_at: float = field(default=0.0, init=False, repr=False)

    @property
    def is_open(self) -> bool:
        if self._state == State.OPEN:
            if time.monotonic() - self._opened_at >= self.recovery_timeout:
                self._state = State.HALF_OPEN
                return False
            return True
        return False

    @property
    def state(self) -> State:
        _ = self.is_open  # side-effect: may transition OPEN → HALF_OPEN
        return self._state

    def record_success(self) -> None:
        self._failure_count = 0
        self._state = State.CLOSED

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._state = State.OPEN
            self._opened_at = time.monotonic()

    def allow_request(self) -> bool:
        """Returns True if a request should be attempted."""
        return not self.is_open


# Module-level registry — one instance per external service
_registry: dict[str, CircuitBreaker] = {}


def get_breaker(name: str) -> CircuitBreaker:
    if name not in _registry:
        _registry[name] = CircuitBreaker(name=name)
    return _registry[name]
