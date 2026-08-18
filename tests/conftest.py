"""Shared pytest fixtures for integration tests."""

import pytest


@pytest.fixture(scope="session", autouse=True)
def _load_embedding_model_for_tests():
    """Load embedding model + title vectors once so pipeline tests use real semantic scores."""
    try:
        from src.db.session import SessionLocal
        from src.engine.stage3_content_intelligence import load_embedding_model, load_title_embeddings

        load_embedding_model()
        with SessionLocal() as db:
            load_title_embeddings(db)
    except Exception:
        pass
