-- DuckDB tables

CREATE TABLE IF NOT EXISTS sessions (
    session_id VARCHAR PRIMARY KEY,
    user_id VARCHAR,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ended_at TIMESTAMP,
    total_turns INTEGER DEFAULT 0,
    resolved BOOLEAN,
    escalated BOOLEAN DEFAULT FALSE,
    intent VARCHAR
);

CREATE TABLE IF NOT EXISTS messages (
    id VARCHAR PRIMARY KEY,
    session_id VARCHAR,
    turn INTEGER,
    role VARCHAR,
    content TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS policy_violations (
    id VARCHAR PRIMARY KEY,
    session_id VARCHAR,
    turn INTEGER,
    policy_id VARCHAR,
    policy_name VARCHAR,
    user_message TEXT,
    blocked_response TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS guardrail_triggers (
    id VARCHAR PRIMARY KEY,
    session_id VARCHAR,
    turn INTEGER,
    trigger_reason VARCHAR,
    blocked_content TEXT,
    retry_count INTEGER DEFAULT 0,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS session_evals (
    id VARCHAR PRIMARY KEY,
    session_id VARCHAR,
    resolved VARCHAR,
    policy_compliance BOOLEAN,
    accuracy_score INTEGER,
    escalation_triggered BOOLEAN,
    eval_notes TEXT,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS improvement_suggestions (
    id VARCHAR PRIMARY KEY,
    suggestion TEXT,
    source_session_ids VARCHAR,
    status VARCHAR DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP
);
