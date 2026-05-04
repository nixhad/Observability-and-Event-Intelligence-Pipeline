"""
Page 4 — ⚙️ Alert Rules
Create, view, edit, and test alert rules
"""

import streamlit as st
import json
import pandas as pd
from datetime import datetime

from core.alert_engine import (
    create_rule, get_rules, delete_rule, toggle_rule,
    seed_demo_rules, evaluate_rules
)
from core.log_fetcher import generate_demo_logs
from core.aws_client import get_aws_client, is_connected
from core.log_fetcher import LogFetcher

st.set_page_config(page_title="Alert Rules — CloudWatch Monitor", page_icon="⚙️", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
</style>
""", unsafe_allow_html=True)

seed_demo_rules()

st.markdown("## ⚙️ Alert Rules")

tab1, tab2 = st.tabs(["📋 Existing Rules", "➕ Create New Rule"])

# ── Tab 1: Existing Rules ─────────────────────────────────────────────────────
with tab1:
    rules = get_rules(enabled_only=False)
    if not rules:
        st.info("No rules yet. Create one in the 'Create New Rule' tab.")
    else:
        for rule in rules:
            sev = rule["severity"]
            color = {"critical": "#f85149", "warning": "#d29922", "info": "#58a6ff"}.get(sev, "#8b949e")
            enabled = bool(rule["enabled"])
            channels = json.loads(rule.get("channels", "[]"))

            with st.container():
                col_info, col_actions = st.columns([3, 1])
                with col_info:
                    st.markdown(f"""
                    <div style='background:#161b22;border:1px solid {color};border-radius:8px;padding:14px;margin:6px 0;'>
                    <div style='display:flex;justify-content:space-between;'>
                      <span style='color:#e6edf3;font-weight:bold;font-size:1rem;'>
                        {"✅" if enabled else "⏸️"} {rule["name"]}
                      </span>
                      <span style='background:{color};color:#fff;padding:2px 10px;border-radius:20px;font-size:11px;font-weight:bold;'>
                        {sev.upper()}
                      </span>
                    </div>
                    <div style='color:#8b949e;font-size:13px;margin-top:6px;'>{rule.get("description","")}</div>
                    <div style='margin-top:8px;display:flex;gap:16px;flex-wrap:wrap;'>
                      <span style='color:#58a6ff;font-size:12px;'>📋 {rule["log_group"]}</span>
                      <span style='color:#8b949e;font-size:12px;'>🔍 {rule["condition"]} → <code style='color:#c9d1d9;'>{rule["value"]}</code></span>
                      <span style='color:#8b949e;font-size:12px;'>⏱ Cooldown: {rule["cooldown"]}min</span>
                      <span style='color:#8b949e;font-size:12px;'>📢 {", ".join(channels)}</span>
                      <span style='color:#d29922;font-size:12px;font-weight:bold;'>⚡ Auto-Resolve: {rule.get("auto_resolve", "None") or "None"}</span>
                    </div>
                    </div>
                    """, unsafe_allow_html=True)

                with col_actions:
                    st.markdown("<br/>", unsafe_allow_html=True)
                    if st.button("🗑 Delete", key=f"del_{rule['id']}"):
                        delete_rule(rule["id"])
                        st.success("Rule deleted")
                        st.rerun()
                    toggle_label = "⏸ Disable" if enabled else "▶ Enable"
                    if st.button(toggle_label, key=f"tog_{rule['id']}"):
                        toggle_rule(rule["id"], not enabled)
                        st.rerun()

        # Test rules against recent logs
        st.markdown("---")
        st.markdown("### 🧪 Test All Rules Against Recent Logs")
        if st.button("▶ Run Test"):
            df = generate_demo_logs(200)
            triggered = evaluate_rules(df, anomaly_score=0.1)
            if triggered:
                st.warning(f"⚠️ {len(triggered)} rule(s) would fire:")
                for t in triggered:
                    st.markdown(f"- **{t['rule']['name']}**: {t['message']}")
            else:
                st.success("✅ No rules triggered on sample data")

# ── Tab 2: Create New Rule ────────────────────────────────────────────────────
with tab2:
    st.markdown("### ➕ New Alert Rule")

    with st.form("create_rule_form", clear_on_submit=True):
        r_name = st.text_input("Rule Name *", placeholder="e.g. High Error Rate Alert")
        r_desc = st.text_area("Description", placeholder="What does this rule detect?", height=80)

        col1, col2 = st.columns(2)
        with col1:
            if is_connected():
                fetcher = LogFetcher(get_aws_client())
                groups = fetcher.list_log_groups()
                r_group = st.selectbox("Log Group *", groups)
            else:
                r_group = st.text_input("Log Group *", value="myapp-production")

            r_condition = st.selectbox("Condition Type *", [
                "keyword",
                "error_rate",
                "regex",
                "anomaly",
            ], help=(
                "keyword — match a word in log messages\n"
                "error_rate — trigger if error% exceeds threshold (0.0–1.0)\n"
                "regex — custom regex pattern\n"
                "anomaly — trigger if Isolation Forest score exceeds threshold"
            ))

        with col2:
            r_severity = st.selectbox("Severity *", ["critical", "warning", "info"])
            r_cooldown = st.number_input("Cooldown (minutes)", min_value=1, max_value=1440, value=15)

        # Condition value input with contextual help
        condition_help = {
            "keyword":    "e.g.  timeout  or  database error",
            "error_rate": "Float 0.0–1.0, e.g. 0.10 means 10% error rate",
            "regex":      r"e.g.  (Exception|NullPointer|500)",
            "anomaly":    "Score threshold 0.0–1.0, e.g. 0.70",
        }
        r_value = st.text_input(
            f"Condition Value * ({condition_help.get(r_condition, '')})",
            placeholder=condition_help.get(r_condition, "")
        )

        r_channels = st.multiselect("Notification Channels *", ["sns", "slack"], default=["sns"])
        
        from core.resolver import RUNBOOKS
        rb_opts = {"— None —": ""}
        rb_opts.update({rb["name"]: k for k, rb in RUNBOOKS.items()})
        r_auto_resolve_name = st.selectbox("⚡ Auto-Resolve Action (Lambda Runbook)", list(rb_opts.keys()))
        r_auto_resolve = rb_opts[r_auto_resolve_name]

        submitted = st.form_submit_button("🚀 Create Rule", use_container_width=True)
        if submitted:
            if not r_name or not r_value or not r_group:
                st.error("Please fill in all required fields (*)")
            else:
                rule_id = create_rule(
                    r_name, r_desc, r_group,
                    r_condition, r_value, r_severity,
                    r_channels, r_cooldown, r_auto_resolve
                )
                st.success(f"✅ Rule '{r_name}' created! (ID: #{rule_id})")
                st.rerun()
