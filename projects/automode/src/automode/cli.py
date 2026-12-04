"""CLI entry point for automode."""

from __future__ import annotations

import asyncio
from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt

from automode.core.agent import Agent, AgentConfig
from automode.core.config import get_settings, reset_settings
from automode.core.rag import RAGSystem
from automode.core.tools import create_default_registry

app = typer.Typer(name="automode", help="Production-grade AI agent framework")
console = Console()


@app.command()
def chat(
    session: str | None = typer.Option(None, "--session", "-s", help="Session ID"),
    no_rag: bool = typer.Option(False, "--no-rag", help="Disable RAG"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override model"),
) -> None:
    """Start interactive chat session."""
    asyncio.run(_chat_session(session, no_rag, model))


async def _chat_session(session_id: str | None, no_rag: bool, model_override: str | None) -> None:
    settings = get_settings()
    if model_override:
        settings.llm.model = model_override
        reset_settings()

    tools = create_default_registry()
    rag = RAGSystem() if not no_rag else None
    config = AgentConfig(enable_rag=not no_rag)
    agent = Agent(config=config, tools=tools, rag=rag)

    console.print(
        Panel.fit(
            "[bold green]automode[/bold green] - Interactive Chat\n"
            "Type 'exit' or 'quit' to end session",
            border_style="green",
        )
    )

    while True:
        try:
            user_input = Prompt.ask("\n[bold cyan]You[/bold cyan]")
            if user_input.lower() in ("exit", "quit", "q"):
                break

            with console.status("[bold green]Thinking...[/bold green]"):
                response = await agent.run(user_input)

            console.print(Markdown(response))
            state = agent.get_state_summary()
            console.print(
                f"[dim]Iterations: {state['iterations']} | "
                f"Tools: {', '.join(state['tools_used']) or 'none'} | "
                f"RAG chunks: {state['rag_chunks']}[/dim]"
            )

        except KeyboardInterrupt:
            break
        except Exception as e:
            console.print(f"[bold red]Error:[/bold red] {e}")

    console.print("\n[bold green]Session ended.[/bold green]")


@app.command()
def ingest(
    path: Path = typer.Argument(..., help="File or directory to ingest"),
    recursive: bool = typer.Option(False, "--recursive", "-r", help="Recurse directories"),
) -> None:
    """Ingest documents into RAG knowledge base."""
    rag = RAGSystem()
    count = 0

    if path.is_file():
        doc_ids = rag.add_file(path)
        count = len(doc_ids)
    elif path.is_dir() and recursive:
        for file_path in path.rglob("*"):
            if file_path.is_file() and file_path.suffix in (".txt", ".md", ".py", ".json"):
                doc_ids = rag.add_file(file_path)
                count += len(doc_ids)
    else:
        console.print("[red]Path must be a file or use --recursive for directories[/red]")
        raise typer.Exit(1)

    console.print(f"[green]Ingested {count} chunks from {path}[/green]")


@app.command()
def serve(
    host: str = typer.Option("0.0.0.0", "--host"),
    port: int = typer.Option(8000, "--port"),
    reload: bool = typer.Option(False, "--reload"),
) -> None:
    """Start API server."""
    import uvicorn

    console.print(f"[green]Starting server on {host}:{port}[/green]")
    uvicorn.run(
        "automode.api.server:create_app",
        factory=True,
        host=host,
        port=port,
        reload=reload,
    )


@app.command()
def eval(
    test_file: Path = typer.Argument(..., help="JSON file with test cases"),
) -> None:
    """Run evaluation suite."""
    import json

    from automode.core.eval import TestCase, quick_eval

    with open(test_file) as f:
        data = json.load(f)

    test_cases = [TestCase(**tc) for tc in data]

    tools = create_default_registry()
    rag = RAGSystem()
    agent = Agent(tools=tools, rag=rag)

    console.print(f"[green]Running {len(test_cases)} test cases...[/green]")
    reports = asyncio.run(quick_eval(agent, test_cases))

    passed = sum(1 for r in reports if r.overall_passed)
    console.print(f"\n[bold]Results: {passed}/{len(reports)} passed[/bold]")

    for r in reports:
        status = "✓" if r.overall_passed else "✗"
        console.print(f"  {status} {r.test_case_id}: {r.overall_score:.2f} ({r.latency_ms:.0f}ms)")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    version: bool = typer.Option(False, "--version", "-v"),
) -> None:
    """automode - Production-grade AI agent framework."""
    if version:
        from automode import __version__

        console.print(f"automode v{__version__}")
        return

    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())


if __name__ == "__main__":
    app()
