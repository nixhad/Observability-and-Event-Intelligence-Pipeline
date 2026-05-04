"""
Page 3 — 🔔 Alerts
Active alerts, history, acknowledge and resolve
"""

import streamlit as st
import pandas as pd
from datetime import datetime

from core.alert_engine import (
    get_alerts, acknowledge_alert, resolve_alert,
    seed_demo_alerts, seed_demo_rules
)
from core.resolver import Resolver, RUNBOOKS
from core.aws_client import get_aws_client, is_connected

st.set_page_config(page_title="Alerts — CloudWatch Monitor", page_icon="🔔", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
</style>
""", unsafe_allow_html=True)

seed_demo_alerts()
seed_demo_rules()

st.markdown("## 🔔 Alerts Center")

# ── Notifications Settings ───────────────────────────────────────────────────
with st.expander("✉️ Notification Settings (AWS SNS)", expanded=False):
    if is_connected():
        import os
        from core.notifier import Notifier
        
        env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
        current_topic = os.getenv("SNS_TOPIC_ARN", "Not configured")
        
        st.markdown(f"**Current SNS Topic:** `{current_topic}`")
        st.markdown("Subscribe your email to receive live alerts from AWS SNS.")
        email_input = st.text_input("Email Address", placeholder="you@example.com")
        
        col_btn1, col_btn2 = st.columns([1, 4])
        with col_btn1:
            if st.button("Subscribe to Alerts"):
                if email_input:
                    with st.spinner("Connecting to AWS SNS..."):
                        notifier = Notifier(get_aws_client())
                        topic_res = notifier.create_sns_topic("cloudwatch-alerts-topic")
                        if topic_res.get("success"):
                            topic_arn = topic_res["topic_arn"]
                            sub_res = notifier.subscribe_email(topic_arn, email_input)
                            if sub_res.get("success"):
                                # Ensure we save it safely
                                lines = []
                                if os.path.exists(env_path):
                                    with open(env_path, "r") as f:
                                        lines = f.readlines()
                                with open(env_path, "w") as f:
                                    replaced = False
                                    for line in lines:
                                        if line.startswith("SNS_TOPIC_ARN="):
                                            f.write(f"SNS_TOPIC_ARN={topic_arn}\n")
                                            replaced = True
                                        else:
                                            f.write(line)
                                    if not replaced:
                                        f.write(f"SNS_TOPIC_ARN={topic_arn}\n")
                                
                                os.environ["SNS_TOPIC_ARN"] = topic_arn
                                st.success(f"✅ Subscribed!")
                                st.info(f"AWS has sent a confirmation email to **{email_input}**. You MUST click 'Confirm subscription' in that email before alerts will arrive.")
                            else:
                                st.error(f"Failed to subscribe: {sub_res.get('error')}")
                        else:
                            st.error(f"Failed to create SNS topic: {topic_res.get('error')}")
                else:
                    st.warning("Please enter an email address.")
    else:
        st.warning("Connect to AWS in the sidebar to configure email notifications.")

st.markdown("---")

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab1, tab2 = st.tabs(["🔴 Active Alerts", "📜 Alert History"])

SEVERITY_COLOR = {"critical": "#f85149", "warning": "#d29922", "info": "#58a6ff"}
SEVERITY_ICON  = {"critical": "🔴", "warning": "🟡", "info": "🔵"}

# ── Tab 1: Active Alerts ──────────────────────────────────────────────────────
with tab1:
    active = get_alerts(status="active") + get_alerts(status="acknowledged")

    if not active:
        st.markdown("""
        <div style='background:#161b22;border:1px solid #238636;border-radius:12px;padding:40px;text-align:center;'>
        <div style='font-size:3rem;'>✅</div>
        <h3 style='color:#3fb950;'>All Clear!</h3>
        <p style='color:#8b949e;'>No active alerts at this time.</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown(f"**{len(active)} alert(s) need attention**")
        for alert in active:
            sev = alert.get("severity", "info")
            color = SEVERITY_COLOR.get(sev, "#8b949e")
            icon  = SEVERITY_ICON.get(sev, "⚪")
            status_badge = "🟠 Acknowledged" if alert["status"] == "acknowledged" else "🔴 Active"

            with st.container():
                st.markdown(f"""
                <div style='background:#161b22;border:1px solid {color};border-left:4px solid {color};
                border-radius:10px;padding:16px;margin:10px 0;'>
                <div style='display:flex;justify-content:space-between;align-items:center;'>
                  <span style='color:{color};font-size:1.1rem;font-weight:bold;'>{icon} {alert.get("rule_name","Unknown")}</span>
                  <span style='color:#8b949e;font-size:12px;'>{status_badge} · {alert.get("fired_at","")[:16]} UTC</span>
                </div>
                <div style='color:#c9d1d9;margin-top:6px;'>{alert.get("message","")}</div>
                <div style='color:#8b949e;font-size:12px;margin-top:4px;'>
                  📁 {alert.get("log_group","")} &nbsp;|&nbsp; ID: #{alert.get("id","")}
                </div>
                </div>
                """, unsafe_allow_html=True)

                col_ack, col_res, col_run = st.columns([1, 1, 2])
                with col_ack:
                    if alert["status"] == "active":
                        if st.button(f"✋ Acknowledge", key=f"ack_{alert['id']}"):
                            acknowledge_alert(alert["id"])
                            st.success("Acknowledged!")
                            st.rerun()
                with col_res:
                    if st.button(f"✅ Resolve", key=f"res_{alert['id']}"):
                        resolve_alert(alert["id"], "Manually resolved by user")
                        st.success("Resolved!")
                        st.rerun()
                with col_run:
                    runbook_choice = st.selectbox(
                        "⚡ Run Runbook",
                        ["— Select —"] + [v["name"] for v in RUNBOOKS.values()],
                        key=f"rb_{alert['id']}"
                    )
                    if runbook_choice != "— Select —":
                        rb_key = next(k for k, v in RUNBOOKS.items() if v["name"] == runbook_choice)
                        if st.button("▶ Execute", key=f"exe_{alert['id']}"):
                            resolver = Resolver(get_aws_client() if is_connected() else None)
                            result = resolver.run_runbook(rb_key, alert["id"], {"alert_id": alert["id"]})
                            if result.get("success"):
                                st.success(f"✅ Runbook executed!")
                            else:
                                st.info(f"ℹ️ Demo mode — Lambda not actually invoked.\nOutput: {result.get('output','')}")
                            resolve_alert(alert["id"], f"Auto-resolved via {runbook_choice}")
                            st.rerun()

# ── Tab 2: Alert History ──────────────────────────────────────────────────────
with tab2:
    st.markdown("### 📜 All Alerts")

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        status_filter = st.selectbox("Filter by Status", ["All", "active", "acknowledged", "resolved"])
    with col_f2:
        sev_filter = st.selectbox("Filter by Severity", ["All", "critical", "warning", "info"])

    all_alerts = get_alerts(limit=200)
    if status_filter != "All":
        all_alerts = [a for a in all_alerts if a["status"] == status_filter]
    if sev_filter != "All":
        all_alerts = [a for a in all_alerts if a["severity"] == sev_filter]

    if all_alerts:
        rows = []
        for a in all_alerts:
            sev = a.get("severity", "")
            icon = SEVERITY_ICON.get(sev, "⚪")
            status_map = {"active": "🔴 Active", "acknowledged": "🟠 Acknowledged", "resolved": "✅ Resolved"}
            rows.append({
                "ID": f"#{a['id']}",
                "Severity": f"{icon} {sev.upper()}",
                "Rule": a.get("rule_name", ""),
                "Log Group": a.get("log_group", ""),
                "Message": a.get("message", "")[:80],
                "Status": status_map.get(a["status"], a["status"]),
                "Fired At": a.get("fired_at", "")[:16],
            })
        hist_df = pd.DataFrame(rows)
        st.dataframe(hist_df, use_container_width=True, hide_index=True)
        csv = hist_df.to_csv(index=False).encode()
        st.download_button("⬇️ Export History CSV", csv, "alert_history.csv", "text/csv")
    else:
        st.info("No alerts match the filters.")
