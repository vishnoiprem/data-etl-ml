"""Pytest configuration and fixtures."""

import tempfile
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def temp_dir() -> Path:
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture(autouse=True)
def reset_settings():
    """Reset settings before each test."""
    from automode.core.config import reset_settings

    reset_settings()
    yield
    reset_settings()


@pytest.fixture
def mock_env(monkeypatch):
    """Mock environment variables for testing."""
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("VECTOR_PERSIST_DIR", "./test_data/chroma")
    monkeypatch.setenv("API_PORT", "8000")


# Async test support
pytest_plugins = ("pytest_asyncio",)
