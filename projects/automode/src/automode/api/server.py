"""FastAPI server for automode."""

from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from automode.core.agent import Agent, AgentConfig
from automode.core.config import get_settings
from automode.core.rag import RAGSystem
from automode.core.tools import ToolRegistry, create_default_registry


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    use_rag: bool = True
    max_iterations: int | None = None


class ChatResponse(BaseModel):
    response: str
    session_id: str
    tools_used: list[str] = Field(default_factory=list)
    rag_chunks: int = 0
    latency_ms: float


class IngestRequest(BaseModel):
    text: str
    metadata: dict[str, Any] | None = None


class IngestResponse(BaseModel):
    doc_ids: list[str]
    chunks: int


class HealthResponse(BaseModel):
    status: str
    version: str
    components: dict[str, str]


# Global state
_agent: Agent | None = None
_rag: RAGSystem | None = None
_tools: ToolRegistry | None = None
_sessions: dict[str, Agent] = {}


def get_agent(session_id: str | None = None) -> Agent:
    """Get or create agent for session."""
    global _agent, _tools, _rag

    if session_id and session_id in _sessions:
        return _sessions[session_id]

    if _tools is None:
        _tools = create_default_registry()

    if _rag is None:
        _rag = RAGSystem()

    if _agent is None:
        config = AgentConfig()
        _agent = Agent(config=config, tools=_tools, rag=_rag)

    if session_id:
        # Create new agent instance for session
        session_agent = Agent(
            config=AgentConfig(),
            tools=_tools,
            rag=_rag,
        )
        _sessions[session_id] = session_agent
        return session_agent

    return _agent


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global _tools, _rag
    _tools = create_default_registry()
    _rag = RAGSystem()
    yield
    _sessions.clear()


def create_app() -> FastAPI:
    """Create FastAPI application."""
    settings = get_settings().api

    app = FastAPI(
        title="automode API",
        description="Production-grade AI agent with RAG and tool use",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(
            status="healthy",
            version="0.1.0",
            components={
                "llm": "configured",
                "vector_db": "connected",
                "tools": str(len(_tools.list()) if _tools else 0),
            },
        )

    @app.post("/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest) -> ChatResponse:
        import time

        session_id = request.session_id or str(uuid.uuid4())
        agent = get_agent(session_id)

        if request.max_iterations:
            agent.config.max_iterations = request.max_iterations
        agent.config.enable_rag = request.use_rag

        start = time.perf_counter()
        response = await agent.run(request.message)
        state = agent.get_state_summary()
        latency_ms = (time.perf_counter() - start) * 1000

        return ChatResponse(
            response=response,
            session_id=session_id,
            tools_used=state.get("tools_used", []),
            rag_chunks=state.get("rag_chunks", 0),
            latency_ms=latency_ms,
        )

    @app.post("/ingest", response_model=IngestResponse)
    async def ingest(request: IngestRequest) -> IngestResponse:
        if _rag is None:
            raise HTTPException(503, "RAG system not initialized")
        doc_ids = _rag.add_text(request.text, request.metadata)
        return IngestResponse(doc_ids=doc_ids, chunks=len(doc_ids))

    @app.get("/stats")
    async def stats() -> dict[str, Any]:
        if _rag is None:
            raise HTTPException(503, "RAG system not initialized")
        return _rag.get_stats()

    @app.delete("/sessions/{session_id}")
    async def delete_session(session_id: str) -> dict[str, str]:
        if session_id in _sessions:
            del _sessions[session_id]
            return {"status": "deleted"}
        raise HTTPException(404, "Session not found")

    return app


# For direct execution
if __name__ == "__main__":
    import uvicorn

    settings = get_settings().api
    uvicorn.run(
        "automode.api.server:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        workers=settings.workers,
        reload=settings.debug,
    )
