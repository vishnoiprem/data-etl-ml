"""Core agent implementation with ReAct pattern."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel

from automode.core.config import LLMSettings, get_settings
from automode.core.rag import RAGSystem, RetrievalResult
from automode.core.tools import ToolRegistry, ToolSchema


class MessageRole(StrEnum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Message(BaseModel):
    role: MessageRole
    content: str | None = None
    tool_calls: list[ToolCall] | None = None
    tool_call_id: str | None = None
    name: str | None = None


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: str


class AgentConfig(BaseModel):
    """Agent configuration."""

    system_prompt: str = (
        "You are a helpful AI assistant with access to tools and a knowledge base. "
        "Use tools when needed to answer questions accurately."
    )
    model: str = "gpt-4o-mini"
    temperature: float = 0.2
    max_tokens: int = 4096
    max_iterations: int = 10
    enable_rag: bool = True
    rag_top_k: int = 5


@dataclass
class AgentState:
    """Current agent execution state."""

    messages: list[Message] = field(default_factory=list)
    iterations: int = 0
    tools_used: list[str] = field(default_factory=list)
    rag_context: list[RetrievalResult] = field(default_factory=list)
    total_tokens: int = 0
    start_time: float = field(default_factory=time.time)


class LLMClient:
    """Abstract LLM client interface."""

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema] | None = None,
        tool_choice: Literal["auto", "none", "required"] | dict = "auto",
    ) -> Message:
        raise NotImplementedError


class OpenAIClient(LLMClient):
    """OpenAI API client."""

    def __init__(self, settings: LLMSettings) -> None:
        super().__init__(settings)
        from openai import AsyncOpenAI

        self.client = AsyncOpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
        )

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema] | None = None,
        tool_choice: Literal["auto", "none", "required"] | dict = "auto",
    ) -> Message:
        formatted = [
            {
                "role": m.role.value,
                "content": m.content,
                "tool_calls": [tc.model_dump() for tc in m.tool_calls] if m.tool_calls else None,
                "tool_call_id": m.tool_call_id,
                "name": m.name,
            }
            for m in messages
        ]

        openai_tools = None
        if tools:
            openai_tools = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                        "strict": t.strict,
                    },
                }
                for t in tools
            ]

        response = await self.client.chat.completions.create(
            model=self.settings.model,
            messages=formatted,
            tools=openai_tools,
            tool_choice=tool_choice,
            temperature=self.settings.temperature,
            max_tokens=self.settings.max_tokens,
        )

        choice = response.choices[0]
        tool_calls = None
        if choice.message.tool_calls:
            tool_calls = [
                ToolCall(
                    id=tc.id,
                    name=tc.function.name,
                    arguments=tc.function.arguments,
                )
                for tc in choice.message.tool_calls
            ]

        return Message(
            role=MessageRole.ASSISTANT,
            content=choice.message.content,
            tool_calls=tool_calls,
        )


class AnthropicClient(LLMClient):
    """Anthropic API client."""

    def __init__(self, settings: LLMSettings) -> None:
        super().__init__(settings)
        from anthropic import AsyncAnthropic

        self.client = AsyncAnthropic(
            api_key=settings.api_key,
            timeout=settings.timeout,
            max_retries=settings.max_retries,
        )

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema] | None = None,
        tool_choice: Literal["auto", "none", "required"] | dict = "auto",
    ) -> Message:
        # Convert to Anthropic format
        system = ""
        anthropic_messages = []
        for m in messages:
            if m.role == MessageRole.SYSTEM:
                system = m.content or ""
            elif m.role == MessageRole.TOOL:
                anthropic_messages.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m.tool_call_id,
                                "content": m.content or "",
                            }
                        ],
                    }
                )
            elif m.tool_calls:
                anthropic_messages.append(
                    {
                        "role": "assistant",
                        "content": [
                            {
                                "type": "tool_use",
                                "id": tc.id,
                                "name": tc.name,
                                "input": json.loads(tc.arguments),
                            }
                            for tc in m.tool_calls
                        ],
                    }
                )
            else:
                anthropic_messages.append(
                    {
                        "role": m.role.value,
                        "content": m.content or "",
                    }
                )

        anthropic_tools = None
        if tools:
            anthropic_tools = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in tools
            ]

        response = await self.client.messages.create(
            model=self.settings.model,
            system=system,
            messages=anthropic_messages,
            tools=anthropic_tools,
            tool_choice={"type": "auto"} if tool_choice == "auto" else tool_choice,
            temperature=self.settings.temperature,
            max_tokens=self.settings.max_tokens,
        )

        content = ""
        tool_calls = None
        for block in response.content:
            if block.type == "text":
                content = block.text
            elif block.type == "tool_use":
                if tool_calls is None:
                    tool_calls = []
                tool_calls.append(
                    ToolCall(
                        id=block.id,
                        name=block.name,
                        arguments=json.dumps(block.input),
                    )
                )

        return Message(role=MessageRole.ASSISTANT, content=content, tool_calls=tool_calls)


def create_llm_client(settings: LLMSettings | None = None) -> LLMClient:
    """Factory for LLM client."""
    settings = settings or get_settings().llm
    if settings.provider == "openai":
        return OpenAIClient(settings)
    elif settings.provider == "anthropic":
        return AnthropicClient(settings)
    else:
        raise ValueError(f"Unknown provider: {settings.provider}")


class MockLLMClient(LLMClient):
    """Mock LLM client for testing."""

    def __init__(self, responses: list[Message]) -> None:
        super().__init__(None)  # type: ignore[arg-type]
        self.responses = responses
        self.call_count = 0

    async def complete(
        self,
        messages: list[Message],
        tools: list[ToolSchema] | None = None,
        tool_choice: Literal["auto", "none", "required"] | dict = "auto",
    ) -> Message:
        if self.call_count < len(self.responses):
            resp = self.responses[self.call_count]
        else:
            resp = self.responses[-1]
        self.call_count += 1
        return resp


class Agent:
    """ReAct agent with tool use and RAG."""

    def __init__(
        self,
        config: AgentConfig | None = None,
        tools: ToolRegistry | None = None,
        rag: RAGSystem | None = None,
        llm: LLMClient | None = None,
    ) -> None:
        self.config = config or AgentConfig()
        self.tools = tools
        self.rag = rag
        self.llm = llm or create_llm_client()
        self.state = AgentState()

        # Initialize with system prompt
        self.state.messages.append(
            Message(role=MessageRole.SYSTEM, content=self.config.system_prompt)
        )

    def add_user_message(self, content: str) -> None:
        """Add user message to history."""
        self.state.messages.append(Message(role=MessageRole.USER, content=content))

    def add_tool_result(self, tool_call_id: str, content: str) -> None:
        """Add tool execution result."""
        self.state.messages.append(
            Message(role=MessageRole.TOOL, content=content, tool_call_id=tool_call_id)
        )

    async def _retrieve_context(self, query: str) -> list[RetrievalResult]:
        """Retrieve RAG context if enabled."""
        if not self.config.enable_rag or not self.rag:
            return []
        results = self.rag.retrieve(query, top_k=self.config.rag_top_k)
        self.state.rag_context = results
        return results

    async def _format_context(self, results: list[RetrievalResult]) -> str:
        """Format RAG context for injection."""
        if not results:
            return ""
        context = self.rag.format_context(results)
        return f"\n\nRelevant context:\n{context}\n"

    async def run(self, user_input: str) -> str:
        """Run agent on user input."""
        self.add_user_message(user_input)

        # Retrieve RAG context
        rag_results = await self._retrieve_context(user_input)
        if rag_results:
            context_msg = await self._format_context(rag_results)
            # Inject context into last user message
            self.state.messages[-1] = Message(
                role=MessageRole.USER,
                content=user_input + context_msg,
            )

        tool_schemas = self.tools.schemas() if self.tools else None

        while self.state.iterations < self.config.max_iterations:
            self.state.iterations += 1

            # Get LLM response
            response = await self.llm.complete(
                self.state.messages,
                tools=tool_schemas,
            )
            self.state.messages.append(response)

            # Handle tool calls
            if response.tool_calls:
                for tool_call in response.tool_calls:
                    if not self.tools:
                        continue
                    try:
                        args = json.loads(tool_call.arguments)
                        result = await self.tools.execute(tool_call.name, args)
                        self.state.tools_used.append(tool_call.name)
                        self.add_tool_result(tool_call.id, json.dumps(result))
                    except Exception as e:
                        self.add_tool_result(tool_call.id, f"Error: {e}")
                continue

            # No tool calls, return final answer
            return response.content or ""

        return "Max iterations reached without completion."

    async def stream(self, user_input: str):
        """Stream agent execution (yields partial results)."""
        # Simplified streaming - full implementation would use async generators
        result = await self.run(user_input)
        yield result

    def reset(self) -> None:
        """Reset agent state."""
        system_prompt = (
            self.state.messages[0].content if self.state.messages else self.config.system_prompt
        )
        self.state = AgentState()
        self.state.messages.append(Message(role=MessageRole.SYSTEM, content=system_prompt))

    def get_state_summary(self) -> dict[str, Any]:
        """Get execution summary."""
        return {
            "iterations": self.state.iterations,
            "tools_used": self.state.tools_used,
            "rag_chunks": len(self.state.rag_context),
            "total_tokens": self.state.total_tokens,
            "elapsed_seconds": time.time() - self.state.start_time,
        }
