"""Tests for RAG system."""

import tempfile
from pathlib import Path

import pytest

from automode.core.rag import DocumentIngestor, RAGConfig, RAGSystem


class TestDocumentIngestor:
    def test_ingest_text(self) -> None:
        config = RAGConfig(chunk_size=100, chunk_overlap=20)
        ingestor = DocumentIngestor(config)

        text = "This is a test document. " * 10
        docs = ingestor.ingest_text(text, {"source": "test"})

        assert len(docs) > 1
        for i, doc in enumerate(docs):
            assert doc.metadata["chunk_index"] == i
            assert "doc_hash" in doc.metadata

    def test_ingest_file(self) -> None:
        config = RAGConfig(chunk_size=50, chunk_overlap=10)
        ingestor = DocumentIngestor(config)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
            f.write("Line 1\nLine 2\nLine 3\n" * 5)
            temp_path = Path(f.name)

        try:
            docs = ingestor.ingest_file(temp_path)
            assert len(docs) > 0
            assert docs[0].metadata["file_name"] == temp_path.name
        finally:
            temp_path.unlink()


class TestRAGSystem:
    @pytest.fixture
    def rag(self) -> RAGSystem:
        config = RAGConfig(chunk_size=200, chunk_overlap=50)
        return RAGSystem(config=config)

    def test_add_text_and_retrieve(self, rag: RAGSystem) -> None:
        text = "Python is a programming language. It is used for AI and data science."
        doc_ids = rag.add_text(text, {"topic": "programming"})

        assert len(doc_ids) > 0

        results = rag.retrieve("What is Python used for?")
        assert len(results) > 0
        assert any("Python" in r.content for r in results)
        assert all(r.score > 0 for r in results)

    def test_format_context(self, rag: RAGSystem) -> None:
        text = "Test content for formatting."
        rag.add_text(text)

        # Use low threshold to ensure retrieval works
        results = rag.retrieve("Test", threshold=0.0)
        context = rag.format_context(results)

        assert "Test content" in context
        assert "score:" in context

    def test_get_stats(self, rag: RAGSystem) -> None:
        stats = rag.get_stats()
        assert "document_count" in stats
        assert "embedding_model" in stats
        assert "collection" in stats
