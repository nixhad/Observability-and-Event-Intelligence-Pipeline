"""
Page 1 — 📊 Dashboard
Overview with KPI cards, live log tail, and service health
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

from core.aws_client import get_aws_client, is_connected
from core.log_fetcher import LogFetcher, generate_demo_logs
from core.alert_engine import get_alerts, seed_demo_alerts

st.set_page_config(page_title="Dashboard — CloudWatch Monitor", page_icon="📊", layout="wide")


st.markdown("""
<style>
.stApp { background-color: #0d1117; }
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #161b22, #1c2128);
    border: 1px solid #30363d; border-radius: 12px; padding: 1rem;
}
h1, h2, h3 { color: #e6edf3 !important; }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("## 📊 Dashboard")
st.markdown(f"<span style='color:#8b949e;font-size:12px;'>Last updated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC · Auto-refreshes every 30s</span>", unsafe_allow_html=True)
st.markdown("---")

# ── Demo or Live ──────────────────────────────────────────────────────────────
demo_mode = not is_connected()
if demo_mode:
    st.info("🎮 **Demo Mode** — Connect to AWS in the sidebar for live data.")
    df = generate_demo_logs(200)
else:
    client = get_aws_client()
    fetcher = LogFetcher(client)
    log_group = st.session_state.get("selected_log_group", "flask-dummy-app-logs")
    df = fetcher.fetch_logs(log_group, limit=500)
    
    # Auto-evaluate rules and send notifications
    if not df.empty:
        from core.alert_engine import evaluate_rules, resolve_alert
        from core.notifier import Notifier
        from core.resolver import Resolver
        import os
        
        triggered = evaluate_rules(df)
        topic_arn = os.getenv("SNS_TOPIC_ARN")
        if triggered:
            notifier = Notifier(client)
            resolver = Resolver(client)
            for t in triggered:
                # Prepare alert dict for notifier
                alert_info = {
                    "rule_name": t["rule"]["name"],
                    "log_group": t["rule"]["log_group"],
                    "severity": t["rule"].get("severity", "warning"),
                    "message": t["message"]
                }
                
                # 1. Send Email Notification
                if topic_arn:
                    notifier.notify_alert(alert_info, topic_arn)
                    
                # 2. Auto-Resolutions
                auto_rb = t["rule"].get("auto_resolve")
                if auto_rb:
                    res = resolver.run_runbook(auto_rb, alert_id=t["alert_id"], params={"auto_triggered": True})
                    if res.get("success"):
                        resolve_alert(t["alert_id"], f"Auto-resolved via {auto_rb} lambda")

seed_demo_alerts()
alerts = get_alerts(status="active")

# ── KPI Cards ────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)

total_logs = len(df)
error_count = int((df["level"] == "ERROR").sum()) if not df.empty else 0
warn_count  = int((df["level"] == "WARN").sum())  if not df.empty else 0
error_rate  = round(error_count / max(total_logs, 1) * 100, 1)
active_alerts = len(alerts)

col1.metric("📋 Total Logs (1hr)", f"{total_logs:,}")
col2.metric("🔴 Errors", f"{error_count}", delta=None)
col3.metric("🟡 Warnings", f"{warn_count}", delta=None)
col4.metric("📉 Error Rate", f"{error_rate}%", delta=None)
col5.metric("🔔 Active Alerts", f"{active_alerts}", delta=None)

st.markdown("---")

# ── Charts Row ────────────────────────────────────────────────────────────────
col_left, col_right = st.columns([2, 1])

with col_left:
    st.markdown("### 📈 Log Volume Over Time")
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["minute"] = df["timestamp"].dt.floor("5min")
        volume = df.groupby(["minute", "level"]).size().reset_index(name="count")

        fig = px.bar(
            volume, x="minute", y="count", color="level",
            color_discrete_map={"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"},
            barmode="stack",
            template="plotly_dark",
        )
        fig.update_layout(
            paper_bgcolor="#161b22", plot_bgcolor="#161b22",
            margin=dict(l=0, r=0, t=10, b=0), height=280,
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
            xaxis_title="", yaxis_title="Log Count",
        )
        st.plotly_chart(fig, use_container_width=True)

with col_right:
    st.markdown("### 🧁 Log Level Breakdown")
    if not df.empty:
        level_counts = df["level"].value_counts()
        colors = {"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"}
        fig2 = go.Figure(go.Pie(
            labels=level_counts.index,
            values=level_counts.values,
            hole=0.55,
            marker_colors=[colors.get(l, "#8b949e") for l in level_counts.index],
        ))
        fig2.update_layout(
            paper_bgcolor="#161b22", plot_bgcolor="#161b22",
            margin=dict(l=0, r=0, t=10, b=0), height=280,
            showlegend=True,
            legend=dict(font=dict(color="#c9d1d9")),
        )
        st.plotly_chart(fig2, use_container_width=True)

st.markdown("---")

# ── Live Log Tail & Active Alerts ─────────────────────────────────────────────
col_logs, col_alerts = st.columns([2, 1])

with col_logs:
    st.markdown("### 📟 Live Log Tail (Last 20 Events)")
    if not df.empty:
        recent = df.head(20)
        level_colors = {"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"}
        level_icons  = {"ERROR": "🔴", "WARN": "🟡", "INFO": "🔵", "DEBUG": "⚫"}
        log_html = '<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:12px;max-height:340px;overflow-y:auto;font-family:monospace;">'
        for _, row in recent.iterrows():
            c = level_colors.get(row["level"], "#8b949e")
            icon = level_icons.get(row["level"], "")
            ts = pd.to_datetime(row["timestamp"]).strftime("%H:%M:%S")
            msg = str(row["message"])[:120]
            log_html += f'<div style="border-bottom:1px solid #21262d;padding:5px 0;">'
            log_html += f'<span style="color:#8b949e;">{ts}</span> '
            log_html += f'<span style="color:{c};font-weight:bold;">{icon} [{row["level"]}]</span> '
            log_html += f'<span style="color:#c9d1d9;">{msg}</span>'
            log_html += '</div>'
        log_html += '</div>'
        st.markdown(log_html, unsafe_allow_html=True)

with col_alerts:
    st.markdown("### 🔔 Active Alerts")
    if alerts:
        for alert in alerts[:5]:
            sev = alert.get("severity", "info")
            color = {"critical": "#f85149", "warning": "#d29922", "info": "#58a6ff"}.get(sev, "#8b949e")
            icon  = {"critical": "🔴", "warning": "🟡", "info": "🔵"}.get(sev, "⚪")
            fired = alert.get("fired_at", "")[:16]
            st.markdown(f"""
            <div style='background:#161b22;border-left:3px solid {color};border-radius:6px;padding:10px;margin:6px 0;'>
            <span style='color:{color};font-weight:bold;'>{icon} {sev.upper()}</span>
            <br/><span style='color:#c9d1d9;font-size:13px;'>{alert.get('rule_name','')}</span>
            <br/><span style='color:#8b949e;font-size:11px;'>{alert.get('message','')[:80]}</span>
            <br/><span style='color:#484f58;font-size:11px;'>⏱ {fired}</span>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style='background:#161b22;border:1px solid #238636;border-radius:8px;padding:20px;text-align:center;'>
        <span style='color:#3fb950;font-size:2rem;'>✅</span>
        <br/><span style='color:#3fb950;font-weight:bold;'>All Clear!</span>
        <br/><span style='color:#8b949e;font-size:12px;'>No active alerts</span>
        </div>
        """, unsafe_allow_html=True)

# ── Service Health Table ──────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 🏥 Service Health Overview")

health_data = {
    "Log Group": ["myapp-production", "myapp-staging", "lambda-functions", "api-gateway"],
    "Status": ["⚠️ Warning", "✅ Healthy", "✅ Healthy", "🔴 Critical"],
    "Errors (1hr)": [error_count, 0, 1, 14],
    "Log Volume": [total_logs, 45, 230, 890],
    "Last Event": [
        datetime.utcnow().strftime("%H:%M:%S"),
        (datetime.utcnow() - timedelta(minutes=3)).strftime("%H:%M:%S"),
        (datetime.utcnow() - timedelta(minutes=1)).strftime("%H:%M:%S"),
        datetime.utcnow().strftime("%H:%M:%S"),
    ]
}
health_df = pd.DataFrame(health_data)
st.dataframe(health_df, use_container_width=True, hide_index=True)
