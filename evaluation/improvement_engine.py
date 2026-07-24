import os
import json
import time
from pathlib import Path
from datetime import datetime
from anthropic import Anthropic
from storage.db import get_recent_failures, save_improvement_suggestion

IMPROVEMENTS_PATH = Path(__file__).parent.parent / "improvements.md"


def generate_suggestions() -> list[str]:
    failures = get_recent_failures(limit=30)
    if not failures:
        return []

    failures_text = "\n".join(
        f"- Session {f['session_id']}: Policy '{f['policy_name']}' | "
        f"User said: '{f['user_message']}' | Guardrail: {f['trigger_reason']}"
        for f in failures
    )
    session_ids = list({f["session_id"] for f in failures})

    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    prompt = f"""You are reviewing failures from DataFlow's AI customer support agent.

RECENT FAILURES:
{failures_text}

Based on these failures, identify:
1. What policy gaps allowed these issues to occur?
2. What knowledge gaps caused incorrect responses?
3. What 3 specific improvements would prevent future failures?

Respond with exactly 3 numbered suggestions, each 2-3 sentences, actionable and specific."""

    for attempt in range(3):
        try:
            response = client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=600,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.content[0].text.strip()
            suggestions = [s.strip() for s in text.split("\n") if s.strip() and s[0].isdigit()]

            for suggestion in suggestions:
                save_improvement_suggestion(suggestion, session_ids)

            return suggestions
        except Exception:
            if attempt == 2:
                return []
            time.sleep(2 ** attempt)

    return []


def review_suggestions_cli():
    """Interactive CLI for human to review and approve/reject suggestions."""
    import json
    from storage.db import get_duck

    with get_duck() as conn:
        rows = conn.execute(
            "SELECT id, suggestion FROM improvement_suggestions WHERE status = 'pending' ORDER BY created_at"
        ).fetchall()

    if not rows:
        print("No pending suggestions.")
        return

    approved = []
    for row in rows:
        suggestion_id, suggestion = row[0], row[1]
        print(f"\n{'─'*60}")
        print(f"Suggestion: {suggestion}")
        choice = input("Approve? (y/n): ").strip().lower()

        with get_duck() as conn:
            status = "approved" if choice == "y" else "rejected"
            conn.execute(
                "UPDATE improvement_suggestions SET status=?, reviewed_at=? WHERE id=?",
                [status, datetime.utcnow().isoformat(), suggestion_id],
            )

        if choice == "y":
            approved.append(suggestion)

    if approved:
        _apply_approved_suggestions(approved)
        print(f"\n✅ Applied {len(approved)} improvements to improvements.md")


def _apply_approved_suggestions(suggestions: list[str]):
    existing = IMPROVEMENTS_PATH.read_text() if IMPROVEMENTS_PATH.exists() else ""
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    new_section = f"\n\n## Approved — {timestamp}\n" + "\n".join(f"- {s}" for s in suggestions)
    IMPROVEMENTS_PATH.write_text(existing + new_section)
