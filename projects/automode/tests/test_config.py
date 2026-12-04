"""Tests for configuration."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from automode.core.config import (
    APISettings,
    EvaluationSettings,
    LLMSettings,
    Settings,
    VectorDBSettings,
    get_settings,
    reset_settings,
)


class TestLLMSettings:
    def test_defaults(self) -> None:
        s = LLMSettings()
        assert s.provider == "openai"
        assert s.model == "gpt-4o-mini"
        assert s.temperature == 0.2

    def test_custom_values(self) -> None:
        s = LLMSettings(provider="anthropic", model="claude-3-haiku", temperature=0.5)
        assert s.provider == "anthropic"
        assert s.model == "claude-3-haiku"
        assert s.temperature == 0.5

    def test_invalid_provider(self) -> None:
        with pytest.raises(ValidationError):
            LLMSettings(provider="invalid")


class TestVectorDBSettings:
    def test_defaults(self) -> None:
        s = VectorDBSettings()
        assert s.provider == "chroma"
        assert s.collection_name == "automode_docs"
        assert s.embedding_model == "sentence-transformers/all-MiniLM-L6-v2"

    def test_path_handling(self) -> None:
        s = VectorDBSettings(persist_dir=Path("/custom/path"))
        assert s.persist_dir == Path("/custom/path")


class TestSettings:
    def test_nested_settings(self) -> None:
        s = Settings()
        assert isinstance(s.llm, LLMSettings)
        assert isinstance(s.vector_db, VectorDBSettings)
        assert isinstance(s.evaluation, EvaluationSettings)
        assert isinstance(s.api, APISettings)

    def test_env_override(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("LLM_PROVIDER", "anthropic")
        monkeypatch.setenv("LLM_MODEL", "claude-3-opus")
        monkeypatch.setenv("API_PORT", "9000")

        reset_settings()
        s = get_settings()
        assert s.llm.provider == "anthropic"
        assert s.llm.model == "claude-3-opus"
        assert s.api.port == 9000


class TestSettingsSingleton:
    def test_singleton_behavior(self) -> None:
        reset_settings()
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2

    def test_reset(self) -> None:
        reset_settings()
        s1 = get_settings()
        reset_settings()
        s2 = get_settings()
        assert s1 is not s2
