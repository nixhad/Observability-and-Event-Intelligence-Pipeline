"""
Page 2 — 📋 Log Explorer
Search, filter, tail live logs from CloudWatch log groups
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timedelta


from core.aws_client import get_aws_client, is_connected
from core.log_fetcher import LogFetcher, generate_demo_logs

st.set_page_config(page_title="Log Explorer — CloudWatch Monitor", page_icon="📋", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
.log-error { color: #f85149 !important; }
.log-warn  { color: #d29922 !important; }
.log-info  { color: #58a6ff !important; }
.log-debug { color: #8b949e !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("## 📋 Log Explorer")

# ── Controls ──────────────────────────────────────────────────────────────────
demo_mode = not is_connected()
if demo_mode:
    st.info("🎮 **Demo Mode** — showing sample logs. Connect AWS for real data.")

col1, col2, col3 = st.columns([2, 1, 1])

with col1:
    if demo_mode:
        log_group = st.selectbox("Log Group", ["myapp-production", "myapp-staging", "lambda-functions"])
    else:
        client = get_aws_client()
        fetcher = LogFetcher(client)
        groups = fetcher.list_log_groups()
        log_group = st.selectbox("Log Group", groups if groups else ["No log groups found"])

with col2:
    time_range = st.selectbox("Time Range", ["Last 30 min", "Last 1 hour", "Last 6 hours", "Last 24 hours", "Custom"])

with col3:
    level_filter = st.multiselect("Log Level", ["ERROR", "WARN", "INFO", "DEBUG"], default=["ERROR", "WARN", "INFO"])

col4, col5, col6 = st.columns([2, 1, 1])
with col4:
    search_term = st.text_input("🔍 Search / Filter Pattern", placeholder="e.g. timeout OR ERROR OR { $.level = 'ERROR' }")
with col5:
    live_tail = st.toggle("🔴 Live Tail Mode", value=False)
with col6:
    limit = st.slider("Max Results", 50, 1000, 200, 50)

# Custom time range
if time_range == "Custom":
    cc1, cc2 = st.columns(2)
    with cc1:
        start_date = st.date_input("Start Date", datetime.utcnow().date() - timedelta(days=1))
        start_time_inp = st.time_input("Start Time", datetime.utcnow().replace(hour=0, minute=0).time())
    with cc2:
        end_date = st.date_input("End Date", datetime.utcnow().date())
        end_time_inp = st.time_input("End Time", datetime.utcnow().time())
    start_dt = datetime.combine(start_date, start_time_inp)
    end_dt   = datetime.combine(end_date, end_time_inp)
else:
    hours_map = {"Last 30 min": 0.5, "Last 1 hour": 1, "Last 6 hours": 6, "Last 24 hours": 24}
    hrs = hours_map[time_range]
    end_dt   = datetime.utcnow()
    start_dt = end_dt - timedelta(hours=hrs)

st.markdown("---")

# ── Fetch Logs ────────────────────────────────────────────────────────────────
def load_logs():
    if demo_mode:
        df = generate_demo_logs(limit)
        if search_term:
            df = df[df["message"].str.contains(search_term, case=False, na=False)]
    else:
        fetcher = LogFetcher(get_aws_client())
        df = fetcher.fetch_logs(
            log_group,
            start_time=start_dt,
            end_time=end_dt,
            filter_pattern=search_term,
            limit=limit,
        )
    if level_filter:
        df = df[df["level"].isin(level_filter)]
    return df

# ── Live Tail ─────────────────────────────────────────────────────────────────
if live_tail:
    st.markdown("### 🔴 Live Tail — Last 30 Events")
    if st.button("🔄 Refresh Now"):
        st.rerun()

    df = load_logs()
    render_html = '<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:12px;max-height:500px;overflow-y:auto;font-family:monospace;">'
    for _, row in df.head(30).iterrows():
        level = row["level"]
        c = {"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"}.get(level, "#c9d1d9")
        icon = {"ERROR": "🔴", "WARN": "🟡", "INFO": "🔵", "DEBUG": "⚫"}.get(level, "⚪")
        ts = pd.to_datetime(row["timestamp"]).strftime("%H:%M:%S")
        render_html += f'<div style="padding:4px 0;border-bottom:1px solid #21262d;">'
        render_html += f'<span style="color:#8b949e;">{ts}</span> '
        render_html += f'<span style="color:{c};font-weight:bold;">{icon}[{level}]</span> '
        render_html += f'<span style="color:#c9d1d9;">{str(row["message"])[:150]}</span>'
        render_html += '</div>'
    render_html += f'<div style="color:#484f58;font-size:11px;padding-top:6px;">Showing {len(df)} events · Click Refresh Now to update</div></div>'
    st.markdown(render_html, unsafe_allow_html=True)
else:
    # ── Static View ───────────────────────────────────────────────────────────
    df = load_logs()

    st.markdown(f"### 📋 Results — {len(df):,} log events")

    # Summary bar
    if not df.empty:
        e = int((df["level"] == "ERROR").sum())
        w = int((df["level"] == "WARN").sum())
        i = int((df["level"] == "INFO").sum())
        d = int((df["level"] == "DEBUG").sum())
        st.markdown(f"""
        <div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:10px 16px;display:flex;gap:20px;margin-bottom:12px;">
          <span>🔴 <b style="color:#f85149;">{e}</b> Errors</span>
          <span>🟡 <b style="color:#d29922;">{w}</b> Warnings</span>
          <span>🔵 <b style="color:#58a6ff;">{i}</b> Info</span>
          <span>⚫ <b style="color:#8b949e;">{d}</b> Debug</span>
        </div>
        """, unsafe_allow_html=True)

    # Log viewer
    if not df.empty:
        log_html = '<div style="background:#161b22;border:1px solid #30363d;border-radius:8px;padding:12px;max-height:550px;overflow-y:auto;font-family:monospace;font-size:13px;">'
        for _, row in df.iterrows():
            level = row["level"]
            c = {"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"}.get(level, "#c9d1d9")
            icon = {"ERROR": "🔴", "WARN": "🟡", "INFO": "🔵", "DEBUG": "⚫"}.get(level, "⚪")
            ts = pd.to_datetime(row["timestamp"]).strftime("%Y-%m-%d %H:%M:%S")
            stream = row.get("stream", "")
            log_html += f'<div style="padding:5px 0;border-bottom:1px solid #21262d;">'
            log_html += f'<span style="color:#6e7681;">{ts}</span> '
            log_html += f'<span style="color:{c};font-weight:bold;">{icon}[{level}]</span> '
            log_html += f'<span style="color:#484f58;font-size:11px;">[{stream}]</span> '
            log_html += f'<span style="color:#c9d1d9;">{str(row["message"])}</span>'
            log_html += '</div>'
        log_html += '</div>'
        st.markdown(log_html, unsafe_allow_html=True)

        # Export
        st.markdown("---")
        col_exp1, col_exp2 = st.columns([1, 4])
        with col_exp1:
            csv = df.to_csv(index=False).encode("utf-8")
            st.download_button("⬇️ Export CSV", csv, "logs_export.csv", "text/csv")
    else:
        st.warning("No logs found for the selected filters.")
