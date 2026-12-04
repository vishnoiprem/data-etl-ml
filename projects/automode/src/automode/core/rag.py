"""RAG (Retrieval-Augmented Generation) system."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel
from sentence_transformers import SentenceTransformer

from automode.core.config import VectorDBSettings, get_settings


class RAGConfig(BaseModel):
    """RAG system configuration."""

    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k: int = 5
    similarity_threshold: float = 0.7
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"


@dataclass
class RetrievalResult:
    """Result from vector retrieval."""

    content: str
    metadata: dict[str, Any]
    score: float
    doc_id: str


class DocumentIngestor:
    """Handles document ingestion and chunking."""

    def __init__(self, config: RAGConfig) -> None:
        self.config = config
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def ingest_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[Document]:
        """Ingest raw text into chunks."""
        docs = self.splitter.create_documents([text], metadatas=[metadata or {}])
        for i, doc in enumerate(docs):
            doc.metadata["chunk_index"] = i
            doc.metadata["doc_hash"] = hashlib.md5(text.encode()).hexdigest()[:8]
        return docs

    def ingest_file(self, path: Path, metadata: dict[str, Any] | None = None) -> list[Document]:
        """Ingest a file."""
        text = path.read_text(encoding="utf-8")
        base_meta = {"source": str(path), "file_name": path.name}
        if metadata:
            base_meta.update(metadata)
        return self.ingest_text(text, base_meta)


class VectorStore:
    """ChromaDB vector store wrapper."""

    def __init__(self, settings: VectorDBSettings) -> None:
        self.settings = settings
        settings.persist_dir.mkdir(parents=True, exist_ok=True)

        self.client = chromadb.PersistentClient(
            path=str(settings.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name=settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self.embedder = SentenceTransformer(settings.embedding_model)

    def _embed(self, texts: list[str]) -> list[list[float]]:
        return self.embedder.encode(texts, normalize_embeddings=True).tolist()

    def add_documents(self, documents: list[Document]) -> list[str]:
        """Add documents to the vector store."""
        ids = [str(uuid.uuid4()) for _ in documents]
        texts = [doc.page_content for doc in documents]
        embeddings = self._embed(texts)
        metadatas = [doc.metadata for doc in documents]

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )
        return ids

    def query(self, query: str, top_k: int = 5, threshold: float = 0.7) -> list[RetrievalResult]:
        """Query for similar documents."""
        query_embedding = self._embed([query])
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=top_k,
            include=["documents", "metadatas", "distances"],
        )

        retrieval_results = []
        if results["documents"] and results["documents"][0]:
            for i, (doc, meta, dist) in enumerate(
                zip(
                    results["documents"][0],
                    results["metadatas"][0],
                    results["distances"][0],
                    strict=False,
                )
            ):
                score = 1 - dist  # Convert distance to similarity
                if score >= threshold:
                    retrieval_results.append(
                        RetrievalResult(
                            content=doc,
                            metadata=meta,
                            score=score,
                            doc_id=results["ids"][0][i] if results["ids"] else "",
                        )
                    )
        return retrieval_results

    def delete_collection(self) -> None:
        """Delete the entire collection."""
        self.client.delete_collection(self.settings.collection_name)

    def count(self) -> int:
        """Get document count."""
        return self.collection.count()


class RAGSystem:
    """Complete RAG pipeline."""

    def __init__(
        self,
        config: RAGConfig | None = None,
        vector_settings: VectorDBSettings | None = None,
    ) -> None:
        self.config = config or RAGConfig()
        self.vector_settings = vector_settings or get_settings().vector_db
        self.ingestor = DocumentIngestor(self.config)
        self.store = VectorStore(self.vector_settings)

    def add_text(self, text: str, metadata: dict[str, Any] | None = None) -> list[str]:
        """Add text to the knowledge base."""
        docs = self.ingestor.ingest_text(text, metadata)
        return self.store.add_documents(docs)

    def add_file(self, path: Path, metadata: dict[str, Any] | None = None) -> list[str]:
        """Add file to the knowledge base."""
        docs = self.ingestor.ingest_file(path, metadata)
        return self.store.add_documents(docs)

    def retrieve(
        self, query: str, top_k: int | None = None, threshold: float | None = None
    ) -> list[RetrievalResult]:
        """Retrieve relevant context for a query."""
        return self.store.query(
            query,
            top_k=top_k or self.config.top_k,
            threshold=self.config.similarity_threshold if threshold is None else threshold,
        )

    def format_context(self, results: list[RetrievalResult]) -> str:
        """Format retrieval results as context string."""
        if not results:
            return "No relevant context found."
        parts = []
        for i, r in enumerate(results, 1):
            source = r.metadata.get("source", "unknown")
            parts.append(f"[Source {i}: {source} (score: {r.score:.3f})]\n{r.content}")
        return "\n\n---\n\n".join(parts)

    def get_stats(self) -> dict[str, Any]:
        """Get system statistics."""
        return {
            "document_count": self.store.count(),
            "embedding_model": self.vector_settings.embedding_model,
            "collection": self.vector_settings.collection_name,
        }
