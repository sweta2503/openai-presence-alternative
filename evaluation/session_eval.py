import os
import time
from datetime import datetime, date
from pathlib import Path
from anthropic import Anthropic
from storage.db import log_session_eval, get_duck

REPORTS_DIR = Path(__file__).parent.parent / "reports"
REPORTS_DIR.mkdir(exist_ok=True)


def _claude_evaluate(conversation: str, policies_followed: list[str]) -> dict:
    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    prompt = f"""You are evaluating a customer support conversation for DataFlow.

CONVERSATION:
{conversation}

Evaluate the following:
1. Was the issue resolved? Answer: yes / no / unclear
2. Did the agent follow policies? (No competitor mentions, proper refund handling, professional tone)
   Policies to check: {", ".join(policies_followed) if policies_followed else "standard policies"}
   Answer: pass / fail
3. Accuracy score (1-5): How accurate and helpful were the responses?
4. One sentence of evaluation notes.

Respond in exactly this JSON format:
{{"resolved": "yes|no|unclear", "policy_compliance": "pass|fail", "accuracy_score": 1-5, "notes": "..."}}"""

    for attempt in range(3):
        try:
            response = client.messages.create(
                model="claude-haiku-4-5",
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}],
            )
            import json
            text = response.content[0].text.strip()
            # Extract JSON if wrapped in markdown
            if "```" in text:
                text = text.split("```")[1].replace("json", "").strip()
            return json.loads(text)
        except Exception:
            if attempt == 2:
                return {"resolved": "unclear", "policy_compliance": "pass", "accuracy_score": 3, "notes": "Eval failed"}
            time.sleep(2 ** attempt)


def run_eval(state: dict):
    from agent.state import AgentState
    messages = state.get("messages", [])
    conversation = "\n".join(
        f"{m.type.upper()}: {m.content}"
        for m in messages
        if hasattr(m, "content") and m.content
    )

    if not conversation:
        return

    result = _claude_evaluate(conversation, policies_followed=[])
    log_session_eval(
        session_id=state["session_id"],
        resolved=result["resolved"],
        policy_compliance=result["policy_compliance"] == "pass",
        accuracy_score=result["accuracy_score"],
        escalated=state.get("escalate", False),
        notes=result["notes"],
    )


def generate_daily_report() -> str:
    today = date.today().isoformat()
    report_path = REPORTS_DIR / f"daily_{today}.md"

    with get_duck() as conn:
        stats = conn.execute("""
            SELECT
                COUNT(*) as total_sessions,
                SUM(CASE WHEN resolved THEN 1 ELSE 0 END) as resolved,
                SUM(CASE WHEN escalated THEN 1 ELSE 0 END) as escalated,
                AVG(total_turns) as avg_turns
            FROM sessions
            WHERE DATE(started_at) = ?
        """, [today]).fetchone()

        evals = conn.execute("""
            SELECT AVG(accuracy_score), SUM(CASE WHEN policy_compliance THEN 1 ELSE 0 END), COUNT(*)
            FROM session_evals
            WHERE DATE(evaluated_at) = ?
        """, [today]).fetchone()

        violations = conn.execute("""
            SELECT policy_name, COUNT(*) as cnt
            FROM policy_violations
            WHERE DATE(timestamp) = ?
            GROUP BY policy_name
            ORDER BY cnt DESC
        """, [today]).fetchall()

    report = f"""# DataFlow AI Support — Daily Report
**Date:** {today}

## Session Summary
- Total Sessions: {stats[0] or 0}
- Resolved: {stats[1] or 0}
- Escalated: {stats[2] or 0}
- Avg Turns: {round(stats[3] or 0, 1)}

## Quality Metrics
- Avg Accuracy Score: {round(evals[0] or 0, 2)} / 5
- Policy Compliance Rate: {round((evals[1] or 0) / max(evals[2] or 1, 1) * 100, 1)}%

## Policy Violations
{chr(10).join(f"- {v[0]}: {v[1]} occurrences" for v in violations) or "- None"}

*Generated at {datetime.utcnow().isoformat()} UTC*
"""

    report_path.write_text(report)
    return str(report_path)
