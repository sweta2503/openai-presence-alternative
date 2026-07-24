import duckdb
import sqlite3
import os
import uuid
from datetime import datetime
from pathlib import Path

DB_DIR = Path(__file__).parent
DUCKDB_PATH = str(DB_DIR / "presence.duckdb")
SQLITE_PATH = str(DB_DIR / "handoff_queue.db")


def get_duck() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(DUCKDB_PATH)


def get_sqlite() -> sqlite3.Connection:
    conn = sqlite3.connect(SQLITE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    schema_path = Path(__file__).parent / "schema.sql"
    sql = schema_path.read_text()

    with get_duck() as conn:
        for statement in sql.strip().split(";"):
            s = statement.strip()
            if s:
                conn.execute(s)

    with get_sqlite() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS handoff_tickets (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                user_id TEXT,
                issue_summary TEXT,
                priority TEXT DEFAULT 'normal',
                conversation_context TEXT,
                status TEXT DEFAULT 'open',
                created_at TEXT,
                resolved_at TEXT
            )
        """)
        conn.commit()


def log_session(session_id: str, user_id: str, intent: str = None):
    with get_duck() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO sessions (session_id, user_id, intent, started_at) VALUES (?, ?, ?, ?)",
            [session_id, user_id, intent, datetime.utcnow().isoformat()],
        )


def log_message(session_id: str, turn: int, role: str, content: str):
    with get_duck() as conn:
        conn.execute(
            "INSERT INTO messages (id, session_id, turn, role, content, timestamp) VALUES (?, ?, ?, ?, ?, ?)",
            [str(uuid.uuid4()), session_id, turn, role, content, datetime.utcnow().isoformat()],
        )


def log_policy_violation(session_id: str, turn: int, policy_id: str, policy_name: str, user_msg: str, blocked: str):
    with get_duck() as conn:
        conn.execute(
            "INSERT INTO policy_violations (id, session_id, turn, policy_id, policy_name, user_message, blocked_response, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [str(uuid.uuid4()), session_id, turn, policy_id, policy_name, user_msg, blocked, datetime.utcnow().isoformat()],
        )


def log_guardrail_trigger(session_id: str, turn: int, reason: str, blocked_content: str, retry_count: int = 0):
    with get_duck() as conn:
        conn.execute(
            "INSERT INTO guardrail_triggers (id, session_id, turn, trigger_reason, blocked_content, retry_count, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [str(uuid.uuid4()), session_id, turn, reason, blocked_content, retry_count, datetime.utcnow().isoformat()],
        )


def log_session_eval(session_id: str, resolved: str, policy_compliance: bool, accuracy_score: int, escalated: bool, notes: str):
    with get_duck() as conn:
        conn.execute(
            "INSERT INTO session_evals (id, session_id, resolved, policy_compliance, accuracy_score, escalation_triggered, eval_notes, evaluated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [str(uuid.uuid4()), session_id, resolved, policy_compliance, accuracy_score, escalated, notes, datetime.utcnow().isoformat()],
        )
        conn.execute(
            "UPDATE sessions SET ended_at=?, resolved=?, escalated=? WHERE session_id=?",
            [datetime.utcnow().isoformat(), resolved == "yes", escalated, session_id],
        )


def create_handoff_ticket(session_id: str, user_id: str, issue_summary: str, priority: str, context: str) -> str:
    ticket_id = str(uuid.uuid4())[:8].upper()
    with get_sqlite() as conn:
        conn.execute(
            "INSERT INTO handoff_tickets (id, session_id, user_id, issue_summary, priority, conversation_context, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            [ticket_id, session_id, user_id, issue_summary, priority, context, datetime.utcnow().isoformat()],
        )
        conn.commit()
    return ticket_id


def get_recent_failures(limit: int = 50) -> list[dict]:
    results = []
    with get_duck() as conn:
        rows = conn.execute(
            "SELECT pv.session_id, pv.policy_name, pv.user_message, gt.trigger_reason FROM policy_violations pv LEFT JOIN guardrail_triggers gt ON pv.session_id = gt.session_id ORDER BY pv.timestamp DESC LIMIT ?",
            [limit],
        ).fetchall()
        for r in rows:
            results.append({"session_id": r[0], "policy_name": r[1], "user_message": r[2], "trigger_reason": r[3]})
    return results


def save_improvement_suggestion(suggestion: str, session_ids: list[str]):
    with get_duck() as conn:
        conn.execute(
            "INSERT INTO improvement_suggestions (id, suggestion, source_session_ids, created_at) VALUES (?, ?, ?, ?)",
            [str(uuid.uuid4()), suggestion, ",".join(session_ids), datetime.utcnow().isoformat()],
        )
