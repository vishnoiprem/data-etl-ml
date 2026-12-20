"""Tool system for agent function calling."""

from __future__ import annotations

import inspect
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)
R = TypeVar("R")


@dataclass
class ToolSchema:
    """OpenAI-compatible tool schema."""

    name: str
    description: str
    parameters: dict[str, Any]
    strict: bool = True


class Tool(BaseModel, ABC, Generic[T]):
    """Base tool class with input validation."""

    name: str
    description: str
    args_schema: type[T]
    return_schema: type[BaseModel] | None = None

    @abstractmethod
    async def execute(self, args: T) -> R:
        """Execute the tool with validated arguments."""
        ...

    def to_schema(self) -> ToolSchema:
        """Convert to OpenAI function schema."""
        return ToolSchema(
            name=self.name,
            description=self.description,
            parameters=self.args_schema.model_json_schema(),
        )


class FunctionTool(Tool[T]):
    """Tool wrapping an async function."""

    func: Callable[[T], Awaitable[R]] = Field(exclude=True)

    @classmethod
    def from_function(
        cls,
        func: Callable[[T], Awaitable[R]],
        name: str | None = None,
        description: str | None = None,
        args_schema: type[T] | None = None,
    ) -> FunctionTool[T]:
        """Create tool from async function with type hints."""
        sig = inspect.signature(func)
        params = list(sig.parameters.values())

        if args_schema is None:
            if len(params) != 1:
                raise ValueError("Function must have exactly one parameter for args_schema")
            args_schema = params[0].annotation

        return cls(
            name=name or func.__name__,
            description=description or (func.__doc__ or "").strip(),
            args_schema=args_schema,
            func=func,
        )

    async def execute(self, args: T) -> R:
        return await self.func(args)


class ToolRegistry:
    """Registry for managing available tools."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        """Register a tool."""
        if tool.name in self._tools:
            raise ValueError(f"Tool '{tool.name}' already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        """Get tool by name."""
        return self._tools.get(name)

    def list(self) -> list[Tool]:
        """List all registered tools."""
        return list(self._tools.values())

    def schemas(self) -> list[ToolSchema]:
        """Get all tool schemas for LLM function calling."""
        return [tool.to_schema() for tool in self._tools.values()]

    async def execute(self, name: str, args: dict[str, Any]) -> Any:
        """Execute a tool by name with raw args dict."""
        tool = self.get(name)
        if not tool:
            raise ValueError(f"Tool '{name}' not found")
        validated = tool.args_schema.model_validate(args)
        return await tool.execute(validated)


# Built-in tools
class WebSearchArgs(BaseModel):
    query: str
    max_results: int = 5


class WebSearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class WebSearchResponse(BaseModel):
    results: list[WebSearchResult]


class WebSearchTool(FunctionTool[WebSearchArgs]):
    """Web search tool (requires API key)."""

    api_key: str | None = None

    def __init__(self, api_key: str | None = None) -> None:
        super().__init__(
            name="web_search",
            description="Search the web for current information",
            args_schema=WebSearchArgs,
            return_schema=WebSearchResponse,
            func=self._search,
            api_key=api_key,
        )

    async def _search(self, args: WebSearchArgs) -> WebSearchResponse:
        # Placeholder - integrate with SerpAPI, Tavily, etc.
        return WebSearchResponse(results=[])


class CodeExecArgs(BaseModel):
    code: str
    language: str = "python"


class CodeExecResult(BaseModel):
    output: str
    error: str | None = None
    execution_time_ms: float


class CodeExecutionTool(FunctionTool[CodeExecArgs]):
    """Safe code execution tool."""

    def __init__(self) -> None:
        super().__init__(
            name="code_exec",
            description="Execute code in a sandboxed environment",
            args_schema=CodeExecArgs,
            return_schema=CodeExecResult,
            func=self._execute,
        )

    async def _execute(self, args: CodeExecArgs) -> CodeExecResult:
        # Placeholder - use subprocess with timeout, restricted environment
        import time

        start = time.perf_counter()
        try:
            # WARNING: In production, use a proper sandbox (e.g., firecracker, gvisor)
            result = eval(args.code) if "\n" not in args.code else exec(args.code)
            output = str(result) if result is not None else ""
            error = None
        except Exception as e:
            output = ""
            error = str(e)
        return CodeExecResult(
            output=output,
            error=error,
            execution_time_ms=(time.perf_counter() - start) * 1000,
        )


def create_default_registry() -> ToolRegistry:
    """Create registry with built-in tools."""
    registry = ToolRegistry()
    registry.register(CodeExecutionTool())
    return registry
