"""
Log Fetcher — Fetch logs from AWS CloudWatch Logs
Supports: list log groups, list streams, fetch events, live tail, filter
"""

import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
import pandas as pd


class LogFetcher:
    def __init__(self, aws_client):
        self.client = aws_client

    # ── Log Groups ────────────────────────────────────────────────────────────
    def list_log_groups(self, prefix: str = "") -> List[str]:
        """List all CloudWatch log groups, optionally filtered by prefix."""
        groups = []
        kwargs = {}
        if prefix:
            kwargs["logGroupNamePrefix"] = prefix
        try:
            paginator = self.client.logs.get_paginator("describe_log_groups")
            for page in paginator.paginate(**kwargs):
                for group in page.get("logGroups", []):
                    groups.append(group["logGroupName"])
        except Exception as e:
            groups = [f"[Error: {str(e)}]"]
        return sorted(groups)

    # ── Log Streams ───────────────────────────────────────────────────────────
    def list_log_streams(self, log_group: str, limit: int = 20) -> List[Dict]:
        """List most recent log streams in a log group."""
        try:
            resp = self.client.logs.describe_log_streams(
                logGroupName=log_group,
                orderBy="LastEventTime",
                descending=True,
                limit=limit,
            )
            return resp.get("logStreams", [])
        except Exception as e:
            return [{"logStreamName": f"Error: {str(e)}"}]

    # ── Fetch Log Events ──────────────────────────────────────────────────────
    def fetch_logs(
        self,
        log_group: str,
        log_stream: Optional[str] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        filter_pattern: str = "",
        limit: int = 200,
    ) -> pd.DataFrame:
        """Fetch log events and return as DataFrame."""
        if start_time is None:
            start_time = datetime.utcnow() - timedelta(hours=1)
        if end_time is None:
            end_time = datetime.utcnow()

        start_ms = int(start_time.replace(tzinfo=timezone.utc).timestamp() * 1000)
        end_ms = int(end_time.replace(tzinfo=timezone.utc).timestamp() * 1000)

        events = []
        try:
            kwargs = {
                "logGroupName": log_group,
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": limit,
            }
            if log_stream:
                kwargs["logStreamNames"] = [log_stream]
            if filter_pattern:
                kwargs["filterPattern"] = filter_pattern

            paginator = self.client.logs.get_paginator("filter_log_events")
            for page in paginator.paginate(**kwargs):
                for event in page.get("events", []):
                    ts = datetime.utcfromtimestamp(event["timestamp"] / 1000)
                    message = event.get("message", "")
                    level = self._detect_level(message)
                    events.append({
                        "timestamp": ts,
                        "level": level,
                        "message": message.strip(),
                        "stream": event.get("logStreamName", ""),
                    })
                if len(events) >= limit:
                    break
        except Exception as e:
            events.append({
                "timestamp": datetime.utcnow(),
                "level": "ERROR",
                "message": f"[Fetch Error] {str(e)}",
                "stream": "",
            })

        df = pd.DataFrame(events, columns=["timestamp", "level", "message", "stream"])
        if not df.empty:
            df = df.sort_values("timestamp", ascending=False).reset_index(drop=True)
        return df

    # ── Live Tail ─────────────────────────────────────────────────────────────
    def tail_logs(self, log_group: str, since_seconds: int = 30) -> pd.DataFrame:
        """Get most recent N seconds of logs (for live tail)."""
        start_time = datetime.utcnow() - timedelta(seconds=since_seconds)
        return self.fetch_logs(log_group, start_time=start_time, limit=50)

    # ── Metric Stats ──────────────────────────────────────────────────────────
    def get_error_rate(self, log_group: str, hours: int = 1) -> Dict:
        """Count ERROR / WARN / INFO in last N hours."""
        start = datetime.utcnow() - timedelta(hours=hours)
        df = self.fetch_logs(log_group, start_time=start, limit=1000)
        if df.empty:
            return {"ERROR": 0, "WARN": 0, "INFO": 0, "total": 0}
        counts = df["level"].value_counts().to_dict()
        counts["total"] = len(df)
        return counts

    def get_log_volume_over_time(self, log_group: str, hours: int = 24) -> pd.DataFrame:
        """Get log volume per hour for trend charts."""
        start = datetime.utcnow() - timedelta(hours=hours)
        df = self.fetch_logs(log_group, start_time=start, limit=2000)
        if df.empty:
            return pd.DataFrame(columns=["hour", "count", "errors"])
        df["hour"] = df["timestamp"].dt.floor("H")
        volume = df.groupby("hour").size().reset_index(name="count")
        errors = df[df["level"] == "ERROR"].groupby("hour").size().reset_index(name="errors")
        result = volume.merge(errors, on="hour", how="left").fillna(0)
        return result

    # ── Helpers ───────────────────────────────────────────────────────────────
    @staticmethod
    def _detect_level(message: str) -> str:
        msg_upper = message.upper()
        if "ERROR" in msg_upper or "EXCEPTION" in msg_upper or "FATAL" in msg_upper:
            return "ERROR"
        elif "WARN" in msg_upper or "WARNING" in msg_upper:
            return "WARN"
        elif "DEBUG" in msg_upper:
            return "DEBUG"
        else:
            return "INFO"


# ── Demo / Mock Data ──────────────────────────────────────────────────────────
def generate_demo_logs(n: int = 100) -> pd.DataFrame:
    """Generate realistic demo logs when AWS is not connected."""
    import random
    import numpy as np

    levels = ["INFO", "INFO", "INFO", "WARN", "ERROR", "DEBUG"]
    messages = {
        "INFO": [
            "Server started on port 3000",
            "Request handled successfully — GET /api/health 200 (45ms)",
            "Database query completed in 12ms",
            "Cache hit for key: user_session_abc123",
            "Background job completed: email_digest",
            "User login successful: user_id=4821",
        ],
        "WARN": [
            "High memory usage detected: 84%",
            "Slow query detected: SELECT * FROM orders took 2100ms",
            "Rate limit approaching for API key: sk_live_***",
            "Retry attempt 2/3 for external service call",
            "Connection pool nearing capacity: 48/50",
        ],
        "ERROR": [
            "Database connection timeout after 30s",
            "Unhandled exception in /api/checkout: NullPointerException",
            "Failed to send email: SMTP connection refused",
            "Lambda invocation failed: Function timeout",
            "S3 PutObject failed: Access Denied",
        ],
        "DEBUG": [
            "Middleware chain executed in 2ms",
            "Cache miss for key: product_catalog_v2",
            "Event dispatched: order.created",
        ],
    }
    streams = ["ec2-instance-1", "ec2-instance-2", "ecs-task-abc"]

    rows = []
    now = datetime.utcnow()
    for i in range(n):
        level = random.choice(levels)
        ts = now - timedelta(minutes=random.randint(0, 60 * 24))
        rows.append({
            "timestamp": ts,
            "level": level,
            "message": random.choice(messages[level]),
            "stream": random.choice(streams),
        })

    df = pd.DataFrame(rows).sort_values("timestamp", ascending=False).reset_index(drop=True)
    return df
