from __future__ import annotations

import time

import pytest

from app.circuit_breaker import CircuitBreaker, State, get_breaker


def test_initial_state():
    cb = CircuitBreaker(name="test")
    assert cb.state == State.CLOSED
    assert cb.allow_request()


def test_opens_after_threshold():
    cb = CircuitBreaker(name="test2", failure_threshold=3)
    for _ in range(3):
        cb.record_failure()
    assert cb.state == State.OPEN
    assert not cb.allow_request()


def test_resets_on_success():
    cb = CircuitBreaker(name="test3", failure_threshold=2)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == State.OPEN
    # Force recovery (mock time)
    cb._opened_at = time.monotonic() - 100  # 100s ago
    assert cb.state == State.HALF_OPEN
    cb.record_success()
    assert cb.state == State.CLOSED


def test_get_breaker_singleton():
    b1 = get_breaker("my_service")
    b2 = get_breaker("my_service")
    assert b1 is b2
