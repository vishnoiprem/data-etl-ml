"""Evaluation framework for agent outputs."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from automode.core.agent import Agent
from automode.core.config import get_settings

T = TypeVar("T")


class EvalMetric(StrEnum):
    """Evaluation metric types."""

    CORRECTNESS = "correctness"
    RELEVANCE = "relevance"
    HALLUCINATION = "hallucination"
    TOOL_USE = "tool_use"
    RAG_QUALITY = "rag_quality"
    LATENCY = "latency"
    TOKEN_USAGE = "token_usage"


class EvalResult(BaseModel):
    """Single evaluation result."""

    metric: EvalMetric
    score: float  # 0-1
    passed: bool
    details: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class TestCase(BaseModel, Generic[T]):
    """Test case for evaluation."""

    id: str
    input: str
    expected: T | None = None
    expected_tools: list[str] | None = None
    expected_rag_sources: list[str] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvalConfig(BaseModel):
    """Evaluation configuration."""

    judge_model: str = "gpt-4o-mini"
    temperature: float = 0.0
    max_concurrent: int = 5
    thresholds: dict[EvalMetric, float] = Field(
        default_factory=lambda: {
            EvalMetric.CORRECTNESS: 0.8,
            EvalMetric.RELEVANCE: 0.7,
            EvalMetric.HALLUCINATION: 0.9,  # Lower is better for hallucination
            EvalMetric.TOOL_USE: 0.8,
            EvalMetric.RAG_QUALITY: 0.7,
        }
    )


@dataclass
class EvaluationReport:
    """Complete evaluation report."""

    test_case_id: str
    input: str
    output: str
    results: list[EvalResult]
    overall_passed: bool
    overall_score: float
    latency_ms: float
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict[str, Any] = field(default_factory=dict)


class LLMJudge:
    """LLM-as-a-judge evaluator."""

    def __init__(self, config: EvalConfig | None = None) -> None:
        self.config = config or EvalConfig()
        from openai import AsyncOpenAI

        settings = get_settings().llm
        self.client = AsyncOpenAI(
            api_key=settings.api_key,
            base_url=settings.base_url,
        )

    async def judge(
        self,
        prompt: str,
        criteria: str,
        output: str,
        expected: str | None = None,
    ) -> tuple[float, str]:
        """Get score and reasoning from LLM judge."""
        system = (
            "You are an expert evaluator. Score the output on a scale of 0-1 "
            "based on the criteria. Return JSON with 'score' (float) and 'reasoning' (string)."
        )

        user = f"""Criteria: {criteria}

Output to evaluate:
{output}"""

        if expected:
            user += f"\n\nExpected output:\n{expected}"

        response = await self.client.chat.completions.create(
            model=self.config.judge_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=self.config.temperature,
            response_format={"type": "json_object"},
        )

        result = json.loads(response.choices[0].message.content or "{}")
        return result.get("score", 0.0), result.get("reasoning", "")


class Evaluator:
    """Main evaluation orchestrator."""

    def __init__(
        self,
        agent: Agent,
        config: EvalConfig | None = None,
        judge: LLMJudge | None = None,
    ) -> None:
        self.agent = agent
        self.config = config or EvalConfig()
        self.judge = judge or LLMJudge(self.config)

    async def evaluate_correctness(self, test_case: TestCase, output: str) -> EvalResult:
        """Evaluate factual correctness."""
        if test_case.expected is None:
            return EvalResult(
                metric=EvalMetric.CORRECTNESS,
                score=1.0,
                passed=True,
                details="No expected output to compare",
            )

        score, reasoning = await self.judge.judge(
            prompt="Evaluate factual correctness",
            criteria=(
                "Does the output correctly answer the question? Check facts, numbers, and claims."
            ),
            output=output,
            expected=str(test_case.expected),
        )
        threshold = self.config.thresholds.get(EvalMetric.CORRECTNESS, 0.8)
        return EvalResult(
            metric=EvalMetric.CORRECTNESS,
            score=score,
            passed=score >= threshold,
            details=reasoning,
            metadata={"threshold": threshold},
        )

    async def evaluate_relevance(self, test_case: TestCase, output: str) -> EvalResult:
        """Evaluate relevance to the question."""
        score, reasoning = await self.judge.judge(
            prompt="Evaluate relevance",
            criteria="Does the output directly address the user's question? Is it on-topic?",
            output=output,
            expected=test_case.input,
        )
        threshold = self.config.thresholds.get(EvalMetric.RELEVANCE, 0.7)
        return EvalResult(
            metric=EvalMetric.RELEVANCE,
            score=score,
            passed=score >= threshold,
            details=reasoning,
            metadata={"threshold": threshold},
        )

    async def evaluate_hallucination(
        self, test_case: TestCase, output: str, rag_context: list[str]
    ) -> EvalResult:
        """Evaluate hallucination (lower score = more hallucination)."""
        if not rag_context:
            return EvalResult(
                metric=EvalMetric.HALLUCINATION,
                score=1.0,
                passed=True,
                details="No RAG context to verify against",
            )

        context = "\n\n".join(rag_context)
        score, reasoning = await self.judge.judge(
            prompt="Evaluate hallucination",
            criteria=(
                "Are all claims in the output supported by the provided context? "
                "Score 1=fully grounded, 0=hallucinated."
            ),
            output=output,
            expected=context,
        )
        # Invert: high score = grounded, low score = hallucinated
        threshold = self.config.thresholds.get(EvalMetric.HALLUCINATION, 0.9)
        return EvalResult(
            metric=EvalMetric.HALLUCINATION,
            score=score,
            passed=score >= threshold,
            details=reasoning,
            metadata={"threshold": threshold},
        )

    async def evaluate_tool_use(self, test_case: TestCase, tools_used: list[str]) -> EvalResult:
        """Evaluate appropriate tool usage."""
        if test_case.expected_tools is None:
            return EvalResult(
                metric=EvalMetric.TOOL_USE,
                score=1.0,
                passed=True,
                details="No expected tools specified",
            )

        expected = set(test_case.expected_tools)
        actual = set(tools_used)
        if not expected:
            score = 1.0 if not actual else 0.5
        else:
            score = len(expected & actual) / len(expected | actual) if expected | actual else 1.0

        threshold = self.config.thresholds.get(EvalMetric.TOOL_USE, 0.8)
        return EvalResult(
            metric=EvalMetric.TOOL_USE,
            score=score,
            passed=score >= threshold,
            details=f"Expected: {expected}, Actual: {actual}",
            metadata={"expected": list(expected), "actual": list(actual)},
        )

    async def evaluate_rag_quality(self, test_case: TestCase, rag_context: list[str]) -> EvalResult:
        """Evaluate RAG retrieval quality."""
        if test_case.expected_rag_sources is None:
            return EvalResult(
                metric=EvalMetric.RAG_QUALITY,
                score=1.0,
                passed=True,
                details="No expected sources specified",
            )

        # Simple check: do retrieved sources contain expected keywords
        expected = set(test_case.expected_rag_sources)
        found = 0
        for source in expected:
            if any(source.lower() in ctx.lower() for ctx in rag_context):
                found += 1

        score = found / len(expected) if expected else 1.0
        threshold = self.config.thresholds.get(EvalMetric.RAG_QUALITY, 0.7)
        return EvalResult(
            metric=EvalMetric.RAG_QUALITY,
            score=score,
            passed=score >= threshold,
            details=f"Found {found}/{len(expected)} expected sources",
            metadata={"expected": list(expected), "found": found},
        )

    async def run_test_case(self, test_case: TestCase) -> EvaluationReport:
        """Run full evaluation on a single test case."""
        import time

        start = time.perf_counter()

        # Reset agent state
        self.agent.reset()

        # Run agent
        output = await self.agent.run(test_case.input)

        # Collect state
        state = self.agent.get_state_summary()
        tools_used = state.get("tools_used", [])
        rag_context = []  # Would need to expose from agent

        latency_ms = (time.perf_counter() - start) * 1000

        # Run evaluations
        results = await asyncio.gather(
            self.evaluate_correctness(test_case, output),
            self.evaluate_relevance(test_case, output),
            self.evaluate_hallucination(test_case, output, rag_context),
            self.evaluate_tool_use(test_case, tools_used),
            self.evaluate_rag_quality(test_case, rag_context),
        )

        overall_score = sum(r.score for r in results) / len(results)
        overall_passed = all(r.passed for r in results)

        return EvaluationReport(
            test_case_id=test_case.id,
            input=test_case.input,
            output=output,
            results=list(results),
            overall_passed=overall_passed,
            overall_score=overall_score,
            latency_ms=latency_ms,
            metadata=test_case.metadata,
        )

    async def run_suite(self, test_cases: list[TestCase]) -> list[EvaluationReport]:
        """Run evaluation on multiple test cases."""
        import asyncio

        semaphore = asyncio.Semaphore(self.config.max_concurrent)

        async def run_one(tc: TestCase) -> EvaluationReport:
            async with semaphore:
                return await self.run_test_case(tc)

        return await asyncio.gather(*[run_one(tc) for tc in test_cases])


# Quick evaluation helpers
async def quick_eval(
    agent: Agent,
    test_cases: list[TestCase],
    config: EvalConfig | None = None,
) -> list[EvaluationReport]:
    """Quick evaluation entry point."""
    evaluator = Evaluator(agent, config)
    return await evaluator.run_suite(test_cases)
