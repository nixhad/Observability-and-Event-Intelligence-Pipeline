"""
Alert Engine — Rule-based alert evaluation on top of CloudWatch logs
Integrates with Isolation Forest anomaly scores
"""

import sqlite3
import json
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "cloudwatch_monitor.db")


def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Initialize SQLite database schema."""
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS alert_rules (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            description TEXT,
            log_group   TEXT NOT NULL,
            condition   TEXT NOT NULL,   -- 'keyword' | 'error_rate' | 'regex' | 'anomaly'
            value       TEXT NOT NULL,   -- keyword string / threshold / regex pattern
            severity    TEXT NOT NULL,   -- 'critical' | 'warning' | 'info'
            channels    TEXT NOT NULL,   -- JSON list: ['sns', 'slack']
            cooldown    INTEGER DEFAULT 15,
            enabled     INTEGER DEFAULT 1,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            rule_id      INTEGER,
            rule_name    TEXT,
            log_group    TEXT,
            severity     TEXT,
            message      TEXT,
            details      TEXT,           -- JSON extra info
            status       TEXT DEFAULT 'active',  -- active | acknowledged | resolved
            acknowledged_by TEXT,
            resolution   TEXT,
            fired_at     TEXT DEFAULT (datetime('now')),
            resolved_at  TEXT
        );

        CREATE TABLE IF NOT EXISTS resolution_history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_id     INTEGER,
            runbook      TEXT,
            target       TEXT,
            status       TEXT,           -- success | failed | running
            output       TEXT,
            executed_at  TEXT DEFAULT (datetime('now'))
        );
        """)
        
        # Safe migration for new column
        try:
            conn.execute("ALTER TABLE alert_rules ADD COLUMN auto_resolve TEXT")
        except sqlite3.OperationalError:
            pass


# ── Rule CRUD ─────────────────────────────────────────────────────────────────
def create_rule(name, description, log_group, condition, value, severity, channels, cooldown=15, auto_resolve="") -> int:
    init_db()
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO alert_rules (name, description, log_group, condition, value, severity, channels, cooldown, auto_resolve)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (name, description, log_group, condition, value, severity, json.dumps(channels), cooldown, auto_resolve),
        )
        return cur.lastrowid


def get_rules(enabled_only: bool = True) -> List[Dict]:
    init_db()
    with get_db() as conn:
        query = "SELECT * FROM alert_rules"
        if enabled_only:
            query += " WHERE enabled = 1"
        rows = conn.execute(query + " ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]


def delete_rule(rule_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))


def toggle_rule(rule_id: int, enabled: bool):
    with get_db() as conn:
        conn.execute("UPDATE alert_rules SET enabled = ? WHERE id = ?", (1 if enabled else 0, rule_id))


# ── Alert CRUD ────────────────────────────────────────────────────────────────
def fire_alert(rule_id, rule_name, log_group, severity, message, details=None) -> int:
    init_db()
    with get_db() as conn:
        cur = conn.execute(
            """INSERT INTO alerts (rule_id, rule_name, log_group, severity, message, details)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (rule_id, rule_name, log_group, severity, message, json.dumps(details or {})),
        )
        return cur.lastrowid


def get_alerts(status: Optional[str] = None, limit: int = 100) -> List[Dict]:
    init_db()
    with get_db() as conn:
        query = "SELECT * FROM alerts"
        params = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY fired_at DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]


def acknowledge_alert(alert_id: int, by: str = "user"):
    with get_db() as conn:
        conn.execute(
            "UPDATE alerts SET status = 'acknowledged', acknowledged_by = ? WHERE id = ?",
            (by, alert_id),
        )


def resolve_alert(alert_id: int, resolution: str = ""):
    with get_db() as conn:
        conn.execute(
            "UPDATE alerts SET status = 'resolved', resolution = ?, resolved_at = datetime('now') WHERE id = ?",
            (resolution, alert_id),
        )


# ── Rule Evaluation Engine ────────────────────────────────────────────────────
def evaluate_rules(log_df, anomaly_score: float = 0.0) -> List[Dict]:
    """
    Evaluate all enabled rules against fresh log data.
    Returns list of triggered alerts.
    """
    rules = get_rules(enabled_only=True)
    triggered = []

    for rule in rules:
        fired = False
        match_message = ""
        
        # Check cooldown
        if rule.get("cooldown", 0) > 0:
            with get_db() as conn:
                last_alert = conn.execute(
                    "SELECT fired_at FROM alerts WHERE rule_id = ? ORDER BY fired_at DESC LIMIT 1",
                    (rule["id"],)
                ).fetchone()
                if last_alert:
                    fired_at = datetime.strptime(last_alert["fired_at"], "%Y-%m-%d %H:%M:%S")
                    if datetime.utcnow() < fired_at + timedelta(minutes=rule["cooldown"]):
                        continue  # Skip evaluation, cooldown active

        if rule["condition"] == "keyword":
            keyword = rule["value"]
            matches = log_df[log_df["message"].str.contains(keyword, case=False, na=False)]
            if not matches.empty:
                fired = True
                match_message = f"Keyword '{keyword}' found {len(matches)} time(s)"

        elif rule["condition"] == "error_rate":
            threshold = float(rule["value"])
            if not log_df.empty:
                error_ratio = (log_df["level"] == "ERROR").sum() / len(log_df)
                if error_ratio >= threshold:
                    fired = True
                    match_message = f"Error rate {error_ratio*100:.1f}% exceeds threshold {threshold*100:.0f}%"

        elif rule["condition"] == "regex":
            pattern = rule["value"]
            matches = log_df[log_df["message"].str.contains(pattern, regex=True, na=False)]
            if not matches.empty:
                fired = True
                match_message = f"Regex pattern matched {len(matches)} log line(s)"

        elif rule["condition"] == "anomaly":
            threshold = float(rule["value"])
            if anomaly_score >= threshold:
                fired = True
                match_message = f"Anomaly score {anomaly_score:.3f} exceeds threshold {threshold}"

        if fired:
            alert_id = fire_alert(
                rule["id"],
                rule["name"],
                rule["log_group"],
                rule["severity"],
                match_message,
                {"rule": rule, "anomaly_score": anomaly_score},
            )
            triggered.append({
                "alert_id": alert_id,
                "rule": rule,
                "message": match_message,
            })

    return triggered


# ── Demo data ─────────────────────────────────────────────────────────────────
def seed_demo_alerts():
    """Seed some demo alerts if DB is empty."""
    init_db()
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
        if count == 0:
            demo = [
                (0, "High Error Rate Rule", "myapp-production", "critical",
                 "Error rate 34.2% exceeds threshold 10%",
                 json.dumps({}), "active"),
                (0, "DB Timeout Keyword", "myapp-production", "warning",
                 "Keyword 'timeout' found 7 time(s)",
                 json.dumps({}), "acknowledged"),
                (0, "Anomaly Detected", "myapp-production", "critical",
                 "Anomaly score 0.87 exceeds threshold 0.70",
                 json.dumps({}), "resolved"),
            ]
            conn.executemany(
                """INSERT INTO alerts (rule_id, rule_name, log_group, severity, message, details, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                demo,
            )

def seed_demo_rules():
    """Seed demo rules if table is empty."""
    init_db()
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM alert_rules").fetchone()[0]
        if count == 0:
            demo = [
                ("High Error Rate", "Alert when error rate exceeds 10%", "myapp-production",
                 "error_rate", "0.10", "critical", json.dumps(["sns"]), 15),
                ("Database Timeout", "Alert on DB timeout keyword", "myapp-production",
                 "keyword", "timeout", "warning", json.dumps(["sns", "slack"]), 5),
                ("ML Anomaly", "Alert when Isolation Forest detects anomaly", "myapp-production",
                 "anomaly", "0.70", "critical", json.dumps(["sns"]), 10),
            ]
            conn.executemany(
                """INSERT INTO alert_rules (name, description, log_group, condition, value, severity, channels, cooldown)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                demo,
            )
