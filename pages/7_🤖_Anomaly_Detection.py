"""
Page 7 — 🤖 Anomaly Detection
Isolation Forest model training, real-time scoring, and anomaly timeline
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta

from core.anomaly_detector import AnomalyDetector, generate_demo_anomaly_scores
from core.log_fetcher import generate_demo_logs
from core.alert_engine import fire_alert, seed_demo_rules
from core.aws_client import get_aws_client, is_connected
from core.log_fetcher import LogFetcher

st.set_page_config(page_title="Anomaly Detection — CloudWatch Monitor", page_icon="🤖", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #161b22, #1c2128);
    border: 1px solid #30363d; border-radius: 12px; padding: 1rem;
}
</style>
""", unsafe_allow_html=True)

seed_demo_rules()

st.markdown("""
<h2>🤖 Isolation Forest — Anomaly Detection</h2>
<p style='color:#8b949e;'>
Unsupervised ML model that learns normal log behavior and flags statistical deviations in real-time.
No labeled data required.
</p>
""", unsafe_allow_html=True)

# ── Init detector ─────────────────────────────────────────────────────────────
if "detector" not in st.session_state:
    st.session_state["detector"] = AnomalyDetector(contamination=0.05)

detector: AnomalyDetector = st.session_state["detector"]
loaded = detector.load()

demo_mode = not is_connected()
if demo_mode:
    st.info("🎮 **Demo Mode** — Using generated log data. Connect AWS for real CloudWatch data.")

# ── Model Status Panel ────────────────────────────────────────────────────────
st.markdown("---")
col_status, col_settings = st.columns([1, 1])

with col_status:
    st.markdown("### 🔬 Model Status")
    if detector.is_trained:
        trained_str = detector.trained_at.strftime("%Y-%m-%d %H:%M UTC") if detector.trained_at else "Unknown"
        st.markdown(f"""
        <div style='background:#161b22;border:1px solid #238636;border-radius:10px;padding:18px;'>
          <div style='color:#3fb950;font-size:1.1rem;font-weight:bold;'>✅ Model Trained</div>
          <div style='color:#8b949e;font-size:13px;margin-top:8px;'>Algorithm: <b style='color:#c9d1d9;'>Isolation Forest</b></div>
          <div style='color:#8b949e;font-size:13px;'>Estimators: <b style='color:#c9d1d9;'>100 trees</b></div>
          <div style='color:#8b949e;font-size:13px;'>Contamination: <b style='color:#c9d1d9;'>5% (expected anomaly rate)</b></div>
          <div style='color:#8b949e;font-size:13px;'>Last Trained: <b style='color:#c9d1d9;'>{trained_str}</b></div>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style='background:#161b22;border:1px solid #d29922;border-radius:10px;padding:18px;'>
          <div style='color:#d29922;font-size:1.1rem;font-weight:bold;'>⚠️ Model Not Trained</div>
          <div style='color:#8b949e;font-size:13px;margin-top:8px;'>Train the model below to enable anomaly detection.</div>
        </div>
        """, unsafe_allow_html=True)

with col_settings:
    st.markdown("### ⚙️ Configuration")
    contamination = st.slider(
        "Contamination (expected anomaly %)",
        min_value=1, max_value=20, value=5, step=1,
        help="Higher = model expects more anomalies, flags fewer points. Lower = more sensitive."
    )
    window_min = st.selectbox("Time Window (minutes)", [1, 5, 10, 15, 30], index=1)
    alert_on_anomaly = st.toggle("🔔 Auto-fire alert when anomaly detected", value=True)
    threshold = st.slider("Anomaly Score Threshold", 0.5, 1.0, 0.70, 0.05,
                          help="Normalized score above which an anomaly alert is fired.")

# ── Train Button ──────────────────────────────────────────────────────────────
st.markdown("---")
col_train, col_score = st.columns([1, 1])

with col_train:
    st.markdown("### 🎓 Train Model")
    train_hours = st.number_input("Train on last N hours of logs", min_value=1, max_value=168, value=24)
    n_logs = st.number_input("Number of log events to fetch (demo)", min_value=100, max_value=5000, value=500)

    if st.button("🚀 Train Isolation Forest", use_container_width=True):
        with st.spinner("Fetching logs and training model..."):
            if demo_mode:
                train_df = generate_demo_logs(int(n_logs))
            else:
                fetcher = LogFetcher(get_aws_client())
                groups = fetcher.list_log_groups()
                log_group = st.session_state.get("selected_log_group", groups[0] if groups else "")
                start = datetime.utcnow() - timedelta(hours=int(train_hours))
                train_df = fetcher.fetch_logs(log_group, start_time=start, limit=int(n_logs))

            detector.contamination = contamination / 100.0
            result = detector.train(train_df, window_minutes=int(window_min))
            st.session_state["detector"] = detector

        if result["success"]:
            st.success(f"✅ Model trained on {result['trained_on']} time windows!")
        else:
            st.error(f"❌ Training failed: {result['error']}")
            st.info("💡 Try increasing log count or reducing window size.")

with col_score:
    st.markdown("### 📡 Live Anomaly Score")
    if st.button("🔍 Score Recent Logs", use_container_width=True):
        with st.spinner("Scoring..."):
            if demo_mode:
                recent_df = generate_demo_logs(100)
            else:
                fetcher = LogFetcher(get_aws_client())
                groups = fetcher.list_log_groups()
                log_group = st.session_state.get("selected_log_group", groups[0] if groups else "")
                recent_df = fetcher.tail_logs(log_group, since_seconds=300)

            if not detector.is_trained:
                detector.train(generate_demo_logs(300))
                st.session_state["detector"] = detector

            score_result = detector.score_current(recent_df)

        score_val = score_result["score"]
        is_anom   = score_result["is_anomaly"]

        score_color = "#f85149" if is_anom else "#3fb950"
        score_label = "🔴 ANOMALY DETECTED" if is_anom else "✅ Normal Behavior"

        st.markdown(f"""
        <div style='background:#161b22;border:2px solid {score_color};border-radius:12px;padding:20px;text-align:center;'>
          <div style='font-size:3rem;font-weight:bold;color:{score_color};'>{score_val:.3f}</div>
          <div style='color:{score_color};font-size:1.1rem;font-weight:bold;margin-top:6px;'>{score_label}</div>
          <div style='color:#8b949e;font-size:13px;margin-top:10px;'>
            Errors: {score_result.get("error_count",0)} &nbsp;|&nbsp;
            Error Ratio: {score_result.get("error_ratio",0)*100:.1f}% &nbsp;|&nbsp;
            Burst: {score_result.get("burst_score",1):.1f}x
          </div>
          <div style='color:#8b949e;font-size:12px;margin-top:6px;'>
            Reason: {score_result.get("reason","—")}
          </div>
        </div>
        """, unsafe_allow_html=True)

        if is_anom and alert_on_anomaly and score_val >= threshold:
            alert_id = fire_alert(
                rule_id=0,
                rule_name="ML Anomaly Detection — Isolation Forest",
                log_group="myapp-production",
                severity="critical",
                message=f"Anomaly score {score_val:.3f} — {score_result.get('reason','')}",
                details=score_result,
            )
            st.warning(f"🔔 Alert fired! (ID: #{alert_id}) — Check the Alerts page.")

# ── Anomaly Timeline ──────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 📈 Anomaly Score Timeline (48h)")

if st.button("📊 Generate Anomaly Timeline"):
    with st.spinner("Analyzing logs..."):
        if demo_mode or not detector.is_trained:
            timeline_df = generate_demo_anomaly_scores(48)
        else:
            fetcher = LogFetcher(get_aws_client())
            groups = fetcher.list_log_groups()
            log_group = st.session_state.get("selected_log_group", groups[0] if groups else "")
            hist_df = fetcher.fetch_logs(
                log_group,
                start_time=datetime.utcnow() - timedelta(hours=48),
                limit=3000,
            )
            timeline_df = detector.predict(hist_df, window_minutes=int(window_min))

    if not timeline_df.empty and "anomaly_score_norm" in timeline_df.columns:
        anomalies = timeline_df[timeline_df["is_anomaly"] == True]
        normals   = timeline_df[timeline_df["is_anomaly"] == False]

        fig = go.Figure()

        # Background fill
        fig.add_trace(go.Scatter(
            x=timeline_df["window"], y=timeline_df["anomaly_score_norm"],
            mode="lines", name="Anomaly Score",
            line=dict(color="#58a6ff", width=2),
            fill="tozeroy", fillcolor="rgba(88,166,255,0.08)",
        ))

        # Threshold line
        fig.add_hline(
            y=threshold, line_dash="dot", line_color="#d29922",
            annotation_text=f"Threshold ({threshold})",
            annotation_font_color="#d29922",
        )

        # Anomaly markers
        if not anomalies.empty:
            fig.add_trace(go.Scatter(
                x=anomalies["window"], y=anomalies["anomaly_score_norm"],
                mode="markers", name="Anomaly",
                marker=dict(color="#f85149", size=12, symbol="x",
                            line=dict(color="#f85149", width=2)),
            ))

        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="#161b22", plot_bgcolor="#161b22",
            height=320, margin=dict(l=0, r=0, t=10, b=0),
            xaxis_title="Time Window", yaxis_title="Anomaly Score (0=normal, 1=anomalous)",
            yaxis=dict(range=[0, 1.05]),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Anomaly table
        if not anomalies.empty:
            st.markdown(f"#### 🔴 {len(anomalies)} Anomalies Detected")
            display_cols = ["window", "anomaly_score_norm", "error_count", "error_ratio", "burst_score"]
            disp = anomalies[[c for c in display_cols if c in anomalies.columns]].copy()
            disp.columns = ["Time Window", "Anomaly Score", "Error Count", "Error Ratio", "Burst Score"]
            st.dataframe(disp, use_container_width=True, hide_index=True)
        else:
            st.success("✅ No anomalies detected in the time range!")

# ── How It Works ──────────────────────────────────────────────────────────────
st.markdown("---")
with st.expander("📖 How Isolation Forest Works"):
    st.markdown("""
**Isolation Forest** is an unsupervised machine learning algorithm for anomaly detection.

### Core Idea
> *"Anomalies are easier to isolate than normal points"*

Normal data points require many splits to isolate. Anomalies (unusual patterns) are isolated in very few splits.

### Features Used
| Feature | Description |
|---|---|
| `error_count` | Number of ERROR-level logs in the window |
| `warn_count` | Number of WARN-level logs |
| `total_logs` | Total log volume in the window |
| `error_ratio` | Fraction of logs that are errors |
| `warn_ratio` | Fraction of logs that are warnings |
| `unique_messages` | Number of distinct log messages |
| `burst_score` | Volume relative to rolling average (spike detector) |

### Anomaly Score
- Score **close to 1.0** → very anomalous
- Score **close to 0.0** → normal behavior
- The **contamination** parameter controls sensitivity (default: 5%)

### Advantage Over Threshold Alerts
- ✅ No manual threshold tuning required
- ✅ Adapts to your application's unique traffic patterns
- ✅ Catches subtle, slow-burn anomalies that fixed rules miss
- ✅ Combines multiple signals (error count + volume + ratio) holistically
    """)
