"""Tests for tool system."""

import pytest
from pydantic import BaseModel

from automode.core.tools import (
    CodeExecutionTool,
    FunctionTool,
    ToolRegistry,
    WebSearchArgs,
    WebSearchTool,
    create_default_registry,
)


class TestArgs(BaseModel):
    value: int
    text: str = "default"


class TestResult(BaseModel):
    doubled: int
    upper: str


async def sample_func(args: TestArgs) -> TestResult:
    return TestResult(doubled=args.value * 2, upper=args.text.upper())


class TestToolRegistry:
    def test_register_and_get(self) -> None:
        registry = ToolRegistry()
        tool = FunctionTool.from_function(sample_func)
        registry.register(tool)

        assert registry.get("sample_func") is not None
        assert len(registry.list()) == 1

    def test_duplicate_registration_raises(self) -> None:
        registry = ToolRegistry()
        tool = FunctionTool.from_function(sample_func)
        registry.register(tool)

        with pytest.raises(ValueError, match="already registered"):
            registry.register(tool)

    def test_schemas(self) -> None:
        registry = ToolRegistry()
        tool = FunctionTool.from_function(sample_func)
        registry.register(tool)

        schemas = registry.schemas()
        assert len(schemas) == 1
        assert schemas[0].name == "sample_func"
        assert "value" in schemas[0].parameters["properties"]

    async def test_execute(self) -> None:
        registry = ToolRegistry()
        tool = FunctionTool.from_function(sample_func)
        registry.register(tool)

        result = await registry.execute("sample_func", {"value": 5, "text": "hello"})
        assert result.doubled == 10
        assert result.upper == "HELLO"

    async def test_execute_not_found(self) -> None:
        registry = ToolRegistry()
        with pytest.raises(ValueError, match="not found"):
            await registry.execute("nonexistent", {})


class TestFunctionTool:
    def test_from_function(self) -> None:
        tool = FunctionTool.from_function(sample_func)
        assert tool.name == "sample_func"
        assert tool.args_schema == TestArgs

    def test_custom_name_description(self) -> None:
        tool = FunctionTool.from_function(
            sample_func, name="custom_name", description="Custom description"
        )
        assert tool.name == "custom_name"
        assert tool.description == "Custom description"


class TestCodeExecutionTool:
    def test_initialization(self) -> None:
        tool = CodeExecutionTool()
        assert tool.name == "code_exec"
        assert tool.args_schema is not None


class TestWebSearchTool:
    def test_initialization(self) -> None:
        tool = WebSearchTool()
        assert tool.name == "web_search"
        assert tool.args_schema == WebSearchArgs


class TestDefaultRegistry:
    def test_create_default_registry(self) -> None:
        registry = create_default_registry()
        tools = registry.list()
        assert len(tools) >= 1
        assert any(t.name == "code_exec" for t in tools)
