"""Tests for evaluation framework."""

from unittest.mock import AsyncMock

import pytest

from automode.core.agent import Agent, AgentConfig
from automode.core.eval import (
    EvalConfig,
    EvalMetric,
    EvaluationReport,
    Evaluator,
    TestCase,
)
from automode.core.rag import RAGSystem
from automode.core.tools import create_default_registry


class MockJudge:
    """Mock judge that doesn't require API keys."""

    def __init__(self, scores: dict[str, float]) -> None:
        self.scores = scores
        self.call_count = 0

    async def judge(self, prompt, criteria, output, expected=None):
        key = f"{self.call_count}"
        score = self.scores.get(key, 0.8)
        self.call_count += 1
        return score, f"Reasoning for {key}"


class TestEvalConfig:
    def test_defaults(self) -> None:
        config = EvalConfig()
        assert config.judge_model == "gpt-4o-mini"
        assert config.temperature == 0.0
        assert EvalMetric.CORRECTNESS in config.thresholds


class TestTestCase:
    def test_creation(self) -> None:
        tc = TestCase(id="test_1", input="What is 2+2?", expected="4")
        assert tc.id == "test_1"
        assert tc.input == "What is 2+2?"
        assert tc.expected == "4"

    def test_with_tools(self) -> None:
        tc = TestCase(
            id="test_2",
            input="Calculate 2+2",
            expected_tools=["code_exec"],
        )
        assert tc.expected_tools == ["code_exec"]


class TestEvaluator:
    @pytest.fixture
    def agent(self) -> Agent:
        from automode.core.agent import Message, MessageRole, MockLLMClient

        config = AgentConfig(max_iterations=3)
        tools = create_default_registry()
        rag = RAGSystem()
        # Use mock LLM client that returns a final answer directly
        mock_llm = MockLLMClient([Message(role=MessageRole.ASSISTANT, content="Test response")])
        return Agent(config=config, tools=tools, rag=rag, llm=mock_llm)

    @pytest.mark.asyncio
    async def test_evaluate_correctness_pass(self, agent) -> None:
        evaluator = Evaluator(agent, judge=MockJudge({"0": 0.9}))

        tc = TestCase(id="t1", input="Q", expected="A")
        result = await evaluator.evaluate_correctness(tc, "A")

        assert result.metric == EvalMetric.CORRECTNESS
        assert result.score == 0.9
        assert result.passed is True

    @pytest.mark.asyncio
    async def test_evaluate_correctness_fail(self, agent) -> None:
        evaluator = Evaluator(agent, judge=MockJudge({"0": 0.5}))

        tc = TestCase(id="t1", input="Q", expected="A")
        result = await evaluator.evaluate_correctness(tc, "Wrong")

        assert result.passed is False

    @pytest.mark.asyncio
    async def test_evaluate_tool_use(self, agent) -> None:
        evaluator = Evaluator(agent, judge=MockJudge({}))

        tc = TestCase(id="t1", input="Q", expected_tools=["code_exec"])
        result = await evaluator.evaluate_tool_use(tc, ["code_exec"])

        assert result.score == 1.0
        assert result.passed is True

    @pytest.mark.asyncio
    async def test_evaluate_tool_use_partial(self, agent) -> None:
        evaluator = Evaluator(agent, judge=MockJudge({}))

        tc = TestCase(id="t1", input="Q", expected_tools=["code_exec", "web_search"])
        result = await evaluator.evaluate_tool_use(tc, ["code_exec"])

        assert result.score == 0.5  # 1/2 overlap

    @pytest.mark.asyncio
    async def test_run_test_case(self, agent) -> None:
        # Mock agent.run to return fixed output
        agent.run = AsyncMock(return_value="The answer is 4.")

        evaluator = Evaluator(
            agent, judge=MockJudge({"0": 0.9, "1": 0.8, "2": 0.9, "3": 0.8, "4": 0.9})
        )

        tc = TestCase(
            id="t1",
            input="What is 2+2?",
            expected="4",
            expected_tools=["code_exec"],
        )

        report = await evaluator.run_test_case(tc)

        assert isinstance(report, EvaluationReport)
        assert report.test_case_id == "t1"
        assert report.output == "The answer is 4."
        assert len(report.results) == 5  # 5 metrics
        assert report.latency_ms > 0
