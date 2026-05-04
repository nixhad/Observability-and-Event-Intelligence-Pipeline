"""
Page 6 — 📈 Analytics
Error trends, heatmaps, service comparisons
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

from core.log_fetcher import generate_demo_logs
from core.aws_client import get_aws_client, is_connected
from core.log_fetcher import LogFetcher

st.set_page_config(page_title="Analytics — CloudWatch Monitor", page_icon="📈", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("## 📈 Log Analytics")

demo_mode = not is_connected()
if demo_mode:
    st.info("🎮 **Demo Mode** — showing sample analytics.")
    df = generate_demo_logs(1000)
else:
    client = get_aws_client()
    fetcher = LogFetcher(client)
    log_group = st.selectbox("Log Group", fetcher.list_log_groups())
    df = fetcher.fetch_logs(log_group, start_time=datetime.utcnow() - timedelta(hours=48), limit=2000)

df["timestamp"] = pd.to_datetime(df["timestamp"])

# ── Error Rate Trend ──────────────────────────────────────────────────────────
col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("### 📉 Error Rate Trend (48h)")
    df["hour"] = df["timestamp"].dt.floor("H")
    hourly = df.groupby(["hour", "level"]).size().reset_index(name="count")
    total_h = hourly.groupby("hour")["count"].sum().reset_index()
    errors_h = hourly[hourly["level"] == "ERROR"][["hour", "count"]].rename(columns={"count": "errors"})
    merged = total_h.merge(errors_h, on="hour", how="left").fillna(0)
    merged["error_rate"] = (merged["errors"] / merged["count"].replace(0, 1) * 100).round(2)

    fig1 = go.Figure()
    fig1.add_trace(go.Scatter(
        x=merged["hour"], y=merged["error_rate"], mode="lines+markers",
        name="Error Rate %", line=dict(color="#f85149", width=2),
        fill="tozeroy", fillcolor="rgba(248,81,73,0.1)",
    ))
    fig1.update_layout(
        template="plotly_dark", paper_bgcolor="#161b22", plot_bgcolor="#161b22",
        height=280, margin=dict(l=0, r=0, t=10, b=0),
        yaxis_title="Error Rate %", xaxis_title="",
    )
    st.plotly_chart(fig1, use_container_width=True)

with col2:
    st.markdown("### 🏆 Top Errors")
    error_df = df[df["level"] == "ERROR"]
    if not error_df.empty:
        top_errors = error_df["message"].value_counts().head(6).reset_index()
        top_errors.columns = ["message", "count"]
        top_errors["message"] = top_errors["message"].str[:45]
        fig2 = px.bar(
            top_errors, x="count", y="message", orientation="h",
            template="plotly_dark", color="count", color_continuous_scale="Reds",
        )
        fig2.update_layout(
            paper_bgcolor="#161b22", plot_bgcolor="#161b22",
            height=280, margin=dict(l=0, r=0, t=10, b=0),
            showlegend=False, coloraxis_showscale=False,
            yaxis_title="", xaxis_title="Occurrences",
        )
        st.plotly_chart(fig2, use_container_width=True)
    else:
        st.success("No errors in dataset!")

# ── Heatmap ───────────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 🔥 Error Heatmap — Hour of Day × Day of Week")
df["day_of_week"] = df["timestamp"].dt.day_name()
df["hour_of_day"]  = df["timestamp"].dt.hour
error_only = df[df["level"] == "ERROR"]

if not error_only.empty:
    heatmap_data = error_only.groupby(["day_of_week", "hour_of_day"]).size().reset_index(name="count")
    pivot = heatmap_data.pivot_table(index="day_of_week", columns="hour_of_day", values="count", fill_value=0)
    days_order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    pivot = pivot.reindex([d for d in days_order if d in pivot.index])
    fig3 = px.imshow(
        pivot, labels=dict(x="Hour of Day", y="", color="Errors"),
        color_continuous_scale="Reds", template="plotly_dark", aspect="auto",
    )
    fig3.update_layout(
        paper_bgcolor="#161b22", height=260, margin=dict(l=0, r=0, t=10, b=0),
    )
    st.plotly_chart(fig3, use_container_width=True)
    st.caption("💡 Warmer = more errors. Schedule maintenance in the cool (low-error) windows.")

# ── Volume + Stats ────────────────────────────────────────────────────────────
st.markdown("---")
col3, col4 = st.columns(2)

with col3:
    st.markdown("### 📊 Log Volume by Level (24h)")
    df_24 = df[df["timestamp"] >= (datetime.utcnow() - timedelta(hours=24))].copy()
    df_24["hour"] = df_24["timestamp"].dt.floor("H")
    vol = df_24.groupby(["hour", "level"]).size().reset_index(name="count")
    fig4 = px.area(
        vol, x="hour", y="count", color="level",
        color_discrete_map={"ERROR": "#f85149", "WARN": "#d29922", "INFO": "#58a6ff", "DEBUG": "#8b949e"},
        template="plotly_dark",
    )
    fig4.update_layout(
        paper_bgcolor="#161b22", plot_bgcolor="#161b22",
        height=260, margin=dict(l=0, r=0, t=10, b=0),
        xaxis_title="", yaxis_title="Count",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
    )
    st.plotly_chart(fig4, use_container_width=True)

with col4:
    st.markdown("### 🧮 Summary Statistics")
    total = len(df)
    err  = int((df["level"] == "ERROR").sum())
    warn = int((df["level"] == "WARN").sum())
    info = int((df["level"] == "INFO").sum())
    dbg  = int((df["level"] == "DEBUG").sum())
    stats = pd.DataFrame({
        "Level": ["🔴 ERROR", "🟡 WARN", "🔵 INFO", "⚫ DEBUG", "📋 TOTAL"],
        "Count": [err, warn, info, dbg, total],
        "% of Total": [f"{x/max(total,1)*100:.1f}%" for x in [err, warn, info, dbg, total]],
    })
    st.dataframe(stats, use_container_width=True, hide_index=True)
    unique_err = error_only["message"].nunique() if not error_only.empty else 0
    st.markdown(f"""
    <div style='background:#161b22;border:1px solid #30363d;border-radius:8px;padding:14px;margin-top:10px;'>
    <span style='color:#8b949e;'>Unique Error Types</span><br/>
    <span style='color:#f85149;font-size:2rem;font-weight:bold;'>{unique_err}</span>
    </div>
    """, unsafe_allow_html=True)
