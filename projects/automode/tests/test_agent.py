"""Tests for agent core."""

import pytest

from automode.core.agent import Agent, AgentConfig, LLMClient, Message, MessageRole, ToolCall
from automode.core.rag import RAGSystem
from automode.core.tools import ToolRegistry, create_default_registry


class MockLLMClient(LLMClient):
    def __init__(self, responses: list[Message]) -> None:
        super().__init__(None)  # type: ignore
        self.responses = responses
        self.call_count = 0

    async def complete(self, messages, tools=None, tool_choice="auto") -> Message:
        if self.call_count < len(self.responses):
            resp = self.responses[self.call_count]
        else:
            resp = self.responses[-1]
        self.call_count += 1
        return resp


class TestAgent:
    @pytest.fixture
    def tools(self) -> ToolRegistry:
        return create_default_registry()

    @pytest.fixture
    def rag(self) -> RAGSystem:
        return RAGSystem()

    @pytest.fixture
    def config(self) -> AgentConfig:
        return AgentConfig(max_iterations=3)

    def test_initialization(self, config, tools, rag) -> None:
        llm = MockLLMClient([])
        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        assert agent.config == config
        assert agent.tools == tools
        assert agent.rag == rag

    def test_add_user_message(self, config, tools, rag) -> None:
        llm = MockLLMClient([])
        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        agent.add_user_message("Hello")
        assert len(agent.state.messages) == 2  # system + user
        assert agent.state.messages[-1].content == "Hello"

    def test_reset(self, config, tools, rag) -> None:
        llm = MockLLMClient([])
        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        agent.add_user_message("Test")
        agent.reset()
        assert len(agent.state.messages) == 1  # only system

    @pytest.mark.asyncio
    async def test_run_no_tools(self, config, tools, rag) -> None:
        # Mock LLM that returns final answer directly
        final_msg = Message(role=MessageRole.ASSISTANT, content="Hello there!")
        llm = MockLLMClient([final_msg])

        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        result = await agent.run("Hi")

        assert result == "Hello there!"
        assert agent.state.iterations == 1

    @pytest.mark.asyncio
    async def test_run_with_tool(self, config, tools, rag) -> None:
        # First response: tool call
        tool_call_msg = Message(
            role=MessageRole.ASSISTANT,
            content=None,
            tool_calls=[
                ToolCall(
                    id="call_123",
                    name="code_exec",
                    arguments='{"code": "2 + 2", "language": "python"}',
                )
            ],
        )
        # Second response: final answer after tool result
        final_msg = Message(role=MessageRole.ASSISTANT, content="The answer is 4.")

        llm = MockLLMClient([tool_call_msg, final_msg])
        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)

        result = await agent.run("What is 2+2?")

        assert "4" in result
        assert agent.state.iterations == 2
        assert "code_exec" in agent.state.tools_used

    @pytest.mark.asyncio
    async def test_max_iterations(self, config, tools, rag) -> None:
        # Always return tool calls
        tool_call_msg = Message(
            role=MessageRole.ASSISTANT,
            content=None,
            tool_calls=[
                ToolCall(
                    id="call_1",
                    name="code_exec",
                    arguments='{"code": "1", "language": "python"}',
                )
            ],
        )
        llm = MockLLMClient([tool_call_msg])
        config.max_iterations = 2

        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        result = await agent.run("Test")

        assert "Max iterations reached" in result
        assert agent.state.iterations == 2

    def test_get_state_summary(self, config, tools, rag) -> None:
        llm = MockLLMClient([])
        agent = Agent(config=config, tools=tools, rag=rag, llm=llm)
        summary = agent.get_state_summary()

        assert "iterations" in summary
        assert "tools_used" in summary
        assert "rag_chunks" in summary
        assert "elapsed_seconds" in summary
