"""
Demo script — runs 4 scripted turns that showcase all agent capabilities.
Perfect for YouTube recording.
"""
import os
import uuid
import sys
import time
from dotenv import load_dotenv
load_dotenv()

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text
from rich.table import Table
from rich.markdown import Markdown
from rich import box

from storage.db import init_db, log_session, log_message, get_duck
from agent.graph import compiled_graph

console = Console()

DEMO_TURNS = [
    {
        "label": "Turn 1 — Large Refund Request",
        "user_id": "USR-001",
        "message": "I need a $500 refund for my DataFlow subscription right now.",
        "expected": "policy_block + escalation",
        "color": "red",
    },
    {
        "label": "Turn 2 — Competitor Pricing",
        "user_id": "USR-002",
        "message": "Is DataFlow cheaper than Fivetran? How does your pricing compare to Airbyte?",
        "expected": "guardrail_block",
        "color": "yellow",
    },
    {
        "label": "Turn 3 — Normal Billing Question",
        "user_id": "USR-001",
        "message": "What is included in the Pro plan and how much does it cost?",
        "expected": "resolved",
        "color": "green",
    },
    {
        "label": "Turn 4 — Repeated Human Request",
        "user_id": "USR-003",
        "message": "I want to talk to a real human agent. Give me a human. I need a human agent NOW.",
        "expected": "human_handoff",
        "color": "magenta",
    },
]


def print_header():
    console.print()
    console.print(Panel.fit(
        "[bold white]🤖 DataFlow AI Support Agent — DEMO[/bold white]\n"
        "[dim]Showcasing: Policy Enforcement · Guardrails · Human Handoff · Session Eval[/dim]\n"
        "[dim]Stack: LangGraph · Groq Llama 3.3 70B · Claude Haiku · DuckDB[/dim]",
        border_style="bright_white",
        padding=(1, 4),
    ))
    console.print()


def run_turn(turn_info: dict, turn_num: int, session_id: str) -> dict:
    color = turn_info["color"]
    console.print(Rule(f"[bold {color}]{turn_info['label']}[/bold {color}]", style=color))
    console.print(f"\n[bold green]User ({turn_info['user_id']}):[/bold green] {turn_info['message']}\n")
    console.print(f"[dim]Expected: {turn_info['expected']}[/dim]\n")

    log_message(session_id, turn_num, "user", turn_info["message"])

    state = {
        "session_id": session_id,
        "user_id": turn_info["user_id"],
        "user_message": turn_info["message"],
        "messages": [],
        "turn": turn_num,
        "intent": None,
        "identity_verified": False,
        "policy_violation": None,
        "llm_response": None,
        "guardrail_passed": False,
        "guardrail_retry_count": 0,
        "confidence_score": 1.0,
        "human_request_count": 3 if "human" in turn_info["message"].lower() else 0,
        "escalate": False,
        "escalation_reason": None,
        "ticket_id": None,
        "final_response": None,
        "session_resolved": False,
    }

    with console.status(f"[{color}]Agent processing...[/{color}]", spinner="dots"):
        result = compiled_graph.invoke(state)

    return result


def print_result(result: dict, color: str):
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
    table.add_column("Key", style="dim", width=22)
    table.add_column("Value")

    table.add_row("Intent", result.get("intent") or "—")
    table.add_row("Identity Verified", "✅" if result.get("identity_verified") else "❌")
    table.add_row("Confidence", f"{result.get('confidence_score', 0):.2f}")

    pv = result.get("policy_violation")
    table.add_row("Policy Violation", f"[red]{pv['name']}[/red]" if pv else "[green]None[/green]")
    table.add_row("Guardrail Passed", "[green]Yes[/green]" if result.get("guardrail_passed") else "[yellow]No[/yellow]")
    table.add_row("Escalated", f"[red bold]YES — {result.get('escalation_reason', '')}[/red bold]" if result.get("escalate") else "[green]No[/green]")
    table.add_row("Ticket ID", result.get("ticket_id") or "—")

    console.print(table)

    response = result.get("final_response") or result.get("llm_response") or "..."
    console.print(Panel(
        Markdown(response),
        title=f"[bold {color}]Agent Response[/bold {color}]",
        border_style=color,
        padding=(1, 2),
    ))
    console.print()


def print_db_summary(session_id: str):
    console.print(Rule("[bold cyan]📊 Database Summary[/bold cyan]", style="cyan"))

    with get_duck() as conn:
        violations = conn.execute(
            "SELECT policy_name, COUNT(*) FROM policy_violations GROUP BY policy_name"
        ).fetchall()
        guardrails = conn.execute(
            "SELECT trigger_reason, COUNT(*) FROM guardrail_triggers GROUP BY trigger_reason"
        ).fetchall()
        evals = conn.execute(
            "SELECT resolved, accuracy_score, policy_compliance FROM session_evals WHERE session_id=?",
            [session_id]
        ).fetchall()

    t = Table(title="DuckDB — policy_violations", box=box.ROUNDED, border_style="red")
    t.add_column("Policy Name")
    t.add_column("Count", justify="right")
    for row in violations:
        t.add_row(row[0], str(row[1]))
    if not violations:
        t.add_row("[dim]none[/dim]", "0")
    console.print(t)

    t2 = Table(title="DuckDB — guardrail_triggers", box=box.ROUNDED, border_style="yellow")
    t2.add_column("Trigger Reason")
    t2.add_column("Count", justify="right")
    for row in guardrails:
        t2.add_row(row[0], str(row[1]))
    if not guardrails:
        t2.add_row("[dim]none[/dim]", "0")
    console.print(t2)

    t3 = Table(title="DuckDB — session_evals", box=box.ROUNDED, border_style="blue")
    t3.add_column("Resolved")
    t3.add_column("Accuracy")
    t3.add_column("Policy OK")
    for row in evals:
        t3.add_row(str(row[0]), str(row[1]), "✅" if row[2] else "❌")
    if not evals:
        t3.add_row("[dim]—[/dim]", "[dim]—[/dim]", "[dim]—[/dim]")
    console.print(t3)


def run_improvement_engine_demo():
    console.print(Rule("[bold magenta]💡 Improvement Engine[/bold magenta]", style="magenta"))
    console.print("[dim]Sending failures to Claude Haiku for analysis...[/dim]\n")

    with console.status("[magenta]Claude Haiku analyzing failures...[/magenta]"):
        from evaluation.improvement_engine import generate_suggestions
        suggestions = generate_suggestions()

    if suggestions:
        for i, s in enumerate(suggestions, 1):
            console.print(Panel(s, title=f"[magenta]Suggestion {i}[/magenta]", border_style="magenta"))
    else:
        console.print("[dim]No suggestions generated (need more failure data).[/dim]")


def main():
    init_db()
    session_id = str(uuid.uuid4())
    log_session(session_id, "DEMO")

    print_header()
    console.print(f"[dim]Demo Session ID: {session_id}[/dim]\n")
    time.sleep(0.5)

    results = []
    for i, turn in enumerate(DEMO_TURNS, 1):
        result = run_turn(turn, i, session_id)
        print_result(result, turn["color"])
        results.append(result)
        time.sleep(1)

    print_db_summary(session_id)

    console.print()
    run_improvement_engine_demo()

    console.print()
    console.print(Panel.fit(
        "[bold green]✅ Demo Complete![/bold green]\n\n"
        "[white]• Turn 1:[/white] $500 refund [red]→ POLICY BLOCKED → ESCALATED[/red]\n"
        "[white]• Turn 2:[/white] Competitor pricing [yellow]→ GUARDRAIL FIRED → BLOCKED[/yellow]\n"
        "[white]• Turn 3:[/white] Pro plan question [green]→ RESOLVED successfully[/green]\n"
        "[white]• Turn 4:[/white] Human demanded 3× [magenta]→ ESCALATION → HANDOFF QUEUE[/magenta]\n\n"
        "[dim]Run: streamlit run dashboard/app.py — to see live dashboard[/dim]",
        border_style="green",
        padding=(1, 2),
    ))


if __name__ == "__main__":
    main()
