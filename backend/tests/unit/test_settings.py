from __future__ import annotations

import os

import pytest


def test_settings_load():
    """Settings should load without errors using defaults."""
    from app.config.settings import Settings

    s = Settings()
    assert s.app_env in ("development", "production")
    assert s.rag.chunk_size > 0
    assert s.rag.top_k_dense > 0
    assert s.rag.rrf_k == 60


def test_embedding_dimension_default():
    from app.config.settings import Settings

    s = Settings()
    assert s.embedding.dimension in (384, 1536, 3072)


def test_jwt_secret_accessible():
    from app.config.settings import Settings

    s = Settings()
    assert len(s.auth.secret_key) > 0
