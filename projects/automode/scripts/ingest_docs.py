#!/usr/bin/env python3
"""Script to ingest documentation into RAG."""

import asyncio
from pathlib import Path

from automode.core.rag import RAGSystem


async def main():
    rag = RAGSystem()

    docs_dir = Path("docs")
    if not docs_dir.exists():
        print(f"Docs directory not found: {docs_dir}")
        return

    extensions = {".md", ".txt", ".py", ".json", ".yaml", ".yml"}
    files = [f for f in docs_dir.rglob("*") if f.suffix in extensions]

    print(f"Found {len(files)} files to ingest")

    total_chunks = 0
    for file_path in files:
        try:
            doc_ids = rag.add_file(file_path, {"source_dir": "docs"})
            total_chunks += len(doc_ids)
            print(f"  ✓ {file_path.relative_to(docs_dir)}: {len(doc_ids)} chunks")
        except Exception as e:
            print(f"  ✗ {file_path.relative_to(docs_dir)}: {e}")

    print(f"\nTotal chunks ingested: {total_chunks}")
    print(f"Stats: {rag.get_stats()}")


if __name__ == "__main__":
    asyncio.run(main())
