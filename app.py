"""Interactive CLI entrypoint for the Business Swarm Multi-Agent Assistant."""

import argparse
import sys
import uuid
from pathlib import Path
from typing import Optional

from src.graph import create_chat_app, run_swarm

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel

    _CONSOLE: Optional[Console] = Console()
    HAS_RICH = True
except ImportError:
    _CONSOLE = None
    HAS_RICH = False


HELP_TEXT = """
Commands:
  /help   Show this help message
  /files  List available files in knowledge/ and current directory
  /new    Start a new conversation thread
  /exit   Quit the application

Example Prompts:
  - "Calculate annual income for $18,500/mo revenue, $9,200/mo expenses, 15% tax, 12% growth."
  - "Read knowledge/returns_and_refunds.md and calculate annual cost for 40 returns/month at $75 + $8 shipping."
  - "Search recent e-commerce return rate benchmarks and tell me what we should do vs avoid."
"""


def _print_info(msg: str) -> None:
    if HAS_RICH and _CONSOLE is not None:
        _CONSOLE.print(msg)
    else:
        print(msg)


def _print_answer(answer: str, agents_visited: list[str], active_agent: str) -> None:
    meta = f"Active: {active_agent}"
    if agents_visited:
        meta = f"Swarm path: {' -> '.join(agents_visited)} | {meta}"
    if HAS_RICH and _CONSOLE is not None:
        _CONSOLE.print(f"[dim]{meta}[/dim]")
        _CONSOLE.print(Panel(Markdown(answer), title="Business Swarm Assistant", border_style="cyan"))
    else:
        print(f"[{meta}]")
        print("\n=== Business Swarm Assistant ===")
        print(answer)
        print("================================\n")


def _list_project_files() -> None:
    root = Path(__file__).resolve().parent
    files = [
        str(path.relative_to(root))
        for path in sorted(root.rglob("*"))
        if path.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in path.parts)
    ]
    _print_info("Project files:\n" + "\n".join(f"  - {file_path}" for file_path in files))


def main() -> int:
    parser = argparse.ArgumentParser(description="Business Swarm Multi-Agent Assistant (OpenRouter)")
    parser.add_argument("-q", "--query", type=str, help="Run a single query and exit.")
    parser.add_argument("--thread", type=str, default=None, help="Conversation thread ID.")
    args = parser.parse_args()

    try:
        swarm_app = create_chat_app()
    except Exception as exc:
        print(f"Failed to initialize Swarm app: {exc}")
        return 1

    thread_id = args.thread or str(uuid.uuid4())[:8]

    if args.query:
        try:
            answer, visited, active = run_swarm(args.query, thread_id=thread_id, swarm_app=swarm_app)
            _print_answer(answer, visited, active)
            return 0
        except Exception as exc:
            print(f"Error running query (check OPENROUTER_API_KEY and your free quota): {exc}")
            return 1

    _print_info(
        "Business Swarm Multi-Agent Assistant (OpenRouter)\n"
        "Type your business question, or /help for commands. (Tip: run `python server.py` for Open WebUI)"
    )

    while True:
        try:
            user_input = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            _print_info("\nGoodbye!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in {"/exit", "/quit", "exit", "quit"}:
            _print_info("Goodbye!")
            break
        if cmd == "/help":
            _print_info(HELP_TEXT)
            continue
        if cmd == "/files":
            _list_project_files()
            continue
        if cmd == "/new":
            thread_id = str(uuid.uuid4())[:8]
            _print_info(f"Started new conversation thread: {thread_id}")
            continue

        try:
            answer, visited, active = run_swarm(user_input, thread_id=thread_id, swarm_app=swarm_app)
            _print_answer(answer, visited, active)
        except Exception as exc:
            _print_info(
                f"Execution error: {exc}\n"
                "Check OPENROUTER_API_KEY and your free daily quota."
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())