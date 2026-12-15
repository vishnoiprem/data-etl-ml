"""automode - Production-grade AI agent framework."""

from automode.api.server import create_app
from automode.core.agent import Agent, AgentConfig, MockLLMClient
from automode.core.eval import EvalConfig, Evaluator
from automode.core.rag import RAGConfig, RAGSystem
from automode.core.tools import Tool, ToolRegistry

__version__ = "0.1.0"
__all__ = [
    "Agent",
    "AgentConfig",
    "EvalConfig",
    "Evaluator",
    "MockLLMClient",
    "RAGConfig",
    "RAGSystem",
    "Tool",
    "ToolRegistry",
    "create_app",
]
