import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "../.env"))

import streamlit as st
import duckdb
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "storage" / "presence.duckdb"
SQLITE_PATH = Path(__file__).parent.parent / "storage" / "handoff_queue.db"

st.set_page_config(page_title="DataFlow AI Support Monitor", page_icon="🤖", layout="wide")

st.title("🤖 DataFlow AI Support — Live Monitor")
st.caption("Powered by LangGraph · Groq Llama 3.3 70B · Claude Haiku")

if not DB_PATH.exists():
    st.warning("No database found. Run demo.py first to generate data.")
    st.stop()


@st.cache_data(ttl=5)
def load_stats():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    total = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
    escalated = conn.execute("SELECT COUNT(*) FROM sessions WHERE escalated=true").fetchone()[0]
    violations = conn.execute("SELECT COUNT(*) FROM policy_violations").fetchone()[0]
    guardrails = conn.execute("SELECT COUNT(*) FROM guardrail_triggers").fetchone()[0]
    avg_score = conn.execute("SELECT AVG(accuracy_score) FROM session_evals").fetchone()[0]
    conn.close()
    return total, escalated, violations, guardrails, avg_score


@st.cache_data(ttl=5)
def load_sessions():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    rows = conn.execute("""
        SELECT s.session_id, s.user_id, s.intent, s.escalated, s.total_turns, s.started_at,
               e.resolved, e.accuracy_score
        FROM sessions s
        LEFT JOIN session_evals e ON s.session_id = e.session_id
        ORDER BY s.started_at DESC
        LIMIT 20
    """).fetchall()
    conn.close()
    return rows


@st.cache_data(ttl=5)
def load_violations():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    rows = conn.execute("""
        SELECT policy_name, COUNT(*) as cnt
        FROM policy_violations
        GROUP BY policy_name
        ORDER BY cnt DESC
    """).fetchall()
    conn.close()
    return rows


@st.cache_data(ttl=5)
def load_guardrails():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    rows = conn.execute("""
        SELECT trigger_reason, COUNT(*) as cnt
        FROM guardrail_triggers
        GROUP BY trigger_reason
        ORDER BY cnt DESC
    """).fetchall()
    conn.close()
    return rows


@st.cache_data(ttl=5)
def load_tickets():
    if not SQLITE_PATH.exists():
        return []
    conn = sqlite3.connect(str(SQLITE_PATH))
    rows = conn.execute("""
        SELECT id, user_id, issue_summary, priority, status, created_at
        FROM handoff_tickets
        ORDER BY created_at DESC
        LIMIT 10
    """).fetchall()
    conn.close()
    return rows


@st.cache_data(ttl=5)
def load_suggestions():
    conn = duckdb.connect(str(DB_PATH), read_only=True)
    rows = conn.execute("""
        SELECT suggestion, status, created_at
        FROM improvement_suggestions
        ORDER BY created_at DESC
        LIMIT 10
    """).fetchall()
    conn.close()
    return rows


# ── KPI Row ───────────────────────────────────────────────────────────────────

total, escalated, violations, guardrails, avg_score = load_stats()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Total Sessions", total)
col2.metric("Escalated", escalated, delta=f"{round(escalated/max(total,1)*100,1)}%")
col3.metric("Policy Violations", violations)
col4.metric("Guardrail Triggers", guardrails)
col5.metric("Avg Accuracy", f"{round(avg_score or 0, 1)}/5")

st.divider()

# ── Session Feed ──────────────────────────────────────────────────────────────

col_left, col_right = st.columns(2)

with col_left:
    st.subheader("📋 Recent Sessions")
    sessions = load_sessions()
    if sessions:
        for s in sessions:
            session_id, user_id, intent, esc, turns, started, resolved, score = s
            badge = "🔴" if esc else "🟢"
            with st.expander(f"{badge} {session_id[:8]} — {intent or 'unknown'} | User: {user_id or '—'}"):
                st.write(f"**Escalated:** {esc} | **Turns:** {turns or 0} | **Resolved:** {resolved or '—'} | **Score:** {score or '—'}/5")
                st.caption(f"Started: {started}")
    else:
        st.info("No sessions yet.")

with col_right:
    st.subheader("🎫 Handoff Queue")
    tickets = load_tickets()
    if tickets:
        for t in tickets:
            tid, uid, issue, priority, status, created = t
            issue = issue or "No summary"
            priority = priority or "normal"
            color = "🔴" if priority == "high" else "🟡"
            st.markdown(f"{color} **{tid}** — {issue[:60]}...")
            st.caption(f"User: {uid} | Status: {status} | {created}")
    else:
        st.info("No open tickets.")

st.divider()

# ── Policy & Guardrail Stats ──────────────────────────────────────────────────

col3, col4 = st.columns(2)

with col3:
    st.subheader("🚫 Policy Violations")
    pv = load_violations()
    if pv:
        for name, cnt in pv:
            st.metric(name, cnt)
    else:
        st.success("No violations recorded.")

with col4:
    st.subheader("🛡️ Guardrail Triggers")
    gt = load_guardrails()
    if gt:
        for reason, cnt in gt:
            st.metric(reason[:40], cnt)
    else:
        st.success("No guardrail triggers recorded.")

st.divider()

# ── Improvement Suggestions ───────────────────────────────────────────────────

st.subheader("💡 Improvement Suggestions")
suggestions = load_suggestions()
if suggestions:
    for s, status, created in suggestions:
        icon = "✅" if status == "approved" else "❌" if status == "rejected" else "⏳"
        st.markdown(f"{icon} **[{status.upper()}]** {s}")
        st.caption(created)
else:
    st.info("No suggestions yet. Run the improvement engine after collecting session data.")

st.divider()
st.caption("Auto-refreshes every 5 seconds. Run `streamlit run dashboard/app.py` from project root.")

# Auto-refresh
import time
time.sleep(5)
st.rerun()
