# automode

> Production-grade AI agent framework with RAG, tool use, and evaluation built-in.

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Ruff](https://img.shields.io/badge/lint-ruff-orange.svg)](https://astral.sh/ruff)
[![MyPy](https://img.shields.io/badge/type-mypy-blue.svg)](https://mypy-lang.org)

## Features

- **ReAct Agent** — Reasoning + Acting loop with tool use
- **RAG System** — Vector search with ChromaDB, sentence transformers
- **Multi-LLM Support** — OpenAI, Anthropic, local models
- **Evaluation Framework** — LLM-as-a-judge for correctness, relevance, hallucination
- **FastAPI Server** — REST API with sessions, streaming, CORS
- **CLI** — Chat, ingest, serve, evaluate commands
- **Type-Safe** — Full Pydantic v2 + MyPy strict mode
- **Observable** — Structured logging, Weave integration ready

## Quick Start

```bash
# Install
pip install -e ".[dev,api]"

# Set up environment
cp .env.example .env
# Edit .env with your API keys

# Ingest some knowledge
automode ingest ./docs --recursive

# Chat in terminal
automode chat

# Or start API server
automode serve
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        User Input                           │
└─────────────────────┬───────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                      RAG Retrieval                          │
│  (ChromaDB + sentence-transformers)                         │
└─────────────────────┬───────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                      ReAct Agent                            │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │   Reason    │─▶│    Act      │─▶│    Observe          │  │
│  │  (LLM)      │  │  (Tools)    │  │  (Tool Results)     │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└─────────────────────┬───────────────────────────────────────┘
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                      Response                               │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
automode/
├── src/automode/
│   ├── core/
│   │   ├── agent.py      # ReAct agent implementation
│   │   ├── config.py     # Pydantic settings management
│   │   ├── rag.py        # RAG pipeline (ingest, retrieve)
│   │   ├── tools.py      # Tool registry & built-ins
│   │   └── eval.py       # Evaluation framework
│   ├── api/
│   │   └── server.py     # FastAPI REST server
│   └── cli.py            # Typer CLI entry point
├── tests/                # Pytest test suite
├── scripts/              # Utility scripts
├── docs/                 # Documentation
├── config/               # Config templates
├── pyproject.toml        # Project config
└── README.md
```

## Configuration

All settings via environment variables or `.env`:

```env
# LLM
LLM_PROVIDER=openai          # openai, anthropic, local
LLM_MODEL=gpt-4o-mini
LLM_API_KEY=sk-...
LLM_TEMPERATURE=0.2

# Vector DB
VECTOR_PROVIDER=chroma
VECTOR_PERSIST_DIR=./data/chroma
VECTOR_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2

# Evaluation
EVAL_ENABLED=true
EVAL_JUDGE_MODEL=gpt-4o-mini

# API
API_HOST=0.0.0.0
API_PORT=8000
```

## Built-in Tools

| Tool | Description |
|------|-------------|
| `code_exec` | Execute Python code in sandbox |
| `web_search` | Search web (requires API key) |

Add custom tools:

```python
from automode.core.tools import ToolRegistry, FunctionTool
from pydantic import BaseModel


class WeatherArgs(BaseModel):
    location: str


class WeatherResult(BaseModel):
    temperature: float
    condition: str


async def get_weather(args: WeatherArgs) -> WeatherResult:
    # Your implementation
    return WeatherResult(temperature=22.0, condition="sunny")


registry = ToolRegistry()
registry.register(FunctionTool.from_function(get_weather))
```

## Evaluation

Run evaluation suite:

```bash
automode eval tests/eval_cases.json
```

Test case format:

```json
[
  {
    "id": "factual_qa_1",
    "input": "What is the capital of France?",
    "expected": "Paris",
    "expected_tools": [],
    "expected_rag_sources": ["wikipedia_france"]
  }
]
```

Metrics evaluated:
- **Correctness** — Factual accuracy vs expected
- **Relevance** — Addresses the question
- **Hallucination** — Claims grounded in context
- **Tool Use** — Appropriate tool selection
- **RAG Quality** — Retrieved relevant sources

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/chat` | Chat with agent |
| POST | `/ingest` | Ingest text to RAG |
| GET | `/stats` | RAG statistics |
| DELETE | `/sessions/{id}` | Delete session |

Example chat request:

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What is RAG?", "use_rag": true}'
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint
ruff check .
ruff format .

# Type check
mypy src/

# Pre-commit
pre-commit install
```

## Docker

```bash
# Build
docker build -t automode .

# Run
docker run -p 8000:8000 --env-file .env automode
```

Or with docker-compose:

```bash
docker-compose up -d
```

## Roadmap

- [ ] Streaming responses (SSE)
- [ ] Multi-agent orchestration
- [ ] Prompt versioning
- [ ] Human-in-the-loop approvals
- [ ] Kubernetes deployment manifests
- [ ] OpenTelemetry tracing

## License

MIT License — see [LICENSE](LICENSE) for details.