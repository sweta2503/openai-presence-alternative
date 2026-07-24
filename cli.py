import os
import uuid
import sys
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown
from rich import print as rprint

from storage.db import init_db, log_session, log_message
from agent.graph import compiled_graph

console = Console()


def run_turn(session_id: str, user_id: str, message: str, turn: int, existing_messages: list) -> dict:
    log_message(session_id, turn, "user", message)

    state = {
        "session_id": session_id,
        "user_id": user_id,
        "user_message": message,
        "messages": existing_messages,
        "turn": turn,
        "intent": None,
        "identity_verified": False,
        "policy_violation": None,
        "llm_response": None,
        "guardrail_passed": False,
        "guardrail_retry_count": 0,
        "confidence_score": 1.0,
        "human_request_count": 0,
        "escalate": False,
        "escalation_reason": None,
        "ticket_id": None,
        "final_response": None,
        "session_resolved": False,
    }

    return compiled_graph.invoke(state)


def main():
    init_db()
    session_id = str(uuid.uuid4())
    user_id = "USR-001"
    turn = 0
    messages = []

    console.print(Panel.fit(
        "[bold cyan]🤖 DataFlow AI Support Agent[/bold cyan]\n"
        "[dim]LangGraph · Groq Llama 3.3 70B · Policy Enforcement · Human Handoff[/dim]",
        border_style="cyan",
    ))
    console.print(f"[dim]Session: {session_id[:8]} | User: {user_id}[/dim]\n")
    console.print("[dim]Type 'quit' to exit, 'reset' for new session[/dim]\n")

    log_session(session_id, user_id)

    while True:
        try:
            user_input = console.input("[bold green]You:[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Session ended.[/dim]")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            break
        if user_input.lower() == "reset":
            session_id = str(uuid.uuid4())
            turn = 0
            messages = []
            log_session(session_id, user_id)
            console.print(f"[dim]New session: {session_id[:8]}[/dim]\n")
            continue

        turn += 1

        with console.status("[cyan]Agent thinking...[/cyan]"):
            result = run_turn(session_id, user_id, user_input, turn, messages)

        messages = result.get("messages", [])

        # Status badges
        badges = []
        if result.get("intent"):
            badges.append(f"[blue]intent:{result['intent']}[/blue]")
        if result.get("policy_violation"):
            badges.append(f"[red]POLICY BLOCKED: {result['policy_violation']['name']}[/red]")
        if result.get("guardrail_passed") is False:
            badges.append("[yellow]GUARDRAIL TRIGGERED[/yellow]")
        if result.get("escalate"):
            badges.append(f"[red bold]ESCALATED → {result.get('ticket_id', 'queued')}[/red bold]")
        conf = result.get("confidence_score", 1.0)
        badges.append(f"[dim]conf:{conf:.2f}[/dim]")

        if badges:
            console.print("  " + " | ".join(badges))

        response = result.get("final_response") or result.get("llm_response") or "..."
        console.print(Panel(
            Markdown(response),
            title="[magenta]Agent[/magenta]",
            border_style="magenta",
        ))
        console.print()


if __name__ == "__main__":
    main()
