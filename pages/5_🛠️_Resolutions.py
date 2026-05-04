"""
Page 5 — 🛠️ Resolutions
Runbook library, execution, and resolution history
"""

import streamlit as st
import pandas as pd
import json

from core.resolver import Resolver, RUNBOOKS
from core.aws_client import get_aws_client, is_connected
from core.aws_client import get_aws_client

st.set_page_config(page_title="Resolutions — CloudWatch Monitor", page_icon="🛠️", layout="wide")

st.markdown("""
<style>
.stApp { background-color: #0d1117; }
h1, h2, h3 { color: #e6edf3 !important; }
</style>
""", unsafe_allow_html=True)

st.markdown("## 🛠️ Auto-Resolution Engine")

tab1, tab2 = st.tabs(["📚 Runbook Library", "📜 Execution History"])

resolver = Resolver(get_aws_client() if is_connected() else None)

# ── Tab 1: Runbook Library ────────────────────────────────────────────────────
with tab1:
    st.markdown("### Available Runbooks")
    if not is_connected():
        st.info("🎮 **Demo Mode** — Runbooks will simulate execution without invoking real Lambda functions.")

    for key, rb in RUNBOOKS.items():
        with st.expander(f"⚡ {rb['name']}", expanded=False):
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown(f"**Description:** {rb['description']}")
                st.markdown(f"**Lambda Function:** `{rb['lambda_fn']}`")
                st.markdown(f"**Required Params:** `{', '.join(rb['params'])}`")
            with col2:
                st.markdown("**Execute Manually:**")
                params = {}
                for param in rb["params"]:
                    val = st.text_input(param, key=f"param_{key}_{param}", placeholder=f"Enter {param}")
                    if val:
                        params[param] = val

                if st.button(f"▶ Run {rb['name']}", key=f"run_{key}"):
                    missing = [p for p in rb["params"] if p not in params or not params[p]]
                    if missing:
                        st.error(f"Missing required params: {', '.join(missing)}")
                    else:
                        with st.spinner("Invoking Lambda..."):
                            result = resolver.run_runbook(key, alert_id=0, params=params)
                        if result.get("success"):
                            st.success("✅ Runbook completed successfully!")
                            st.code(result.get("output", ""), language="json")
                        else:
                            if is_connected():
                                st.error(f"❌ Error: {result.get('error')}")
                            else:
                                st.info(f"ℹ️ Demo: Lambda `{rb['lambda_fn']}` would be invoked with:\n```json\n{json.dumps(params, indent=2)}\n```")

    # ── Lambda Functions Info ──────────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 🚀 Deploy Lambda Functions to AWS")
    st.markdown("Each runbook maps to a Lambda function. Deploy these to your AWS account:")
    
    if st.button("🚀 Push Lambda to AWS Now", type="primary"):
        import deploy_lambda
        with st.spinner("Connecting to AWS & Generating Serverless Engine... (this may take up to 15 seconds if creating roles)"):
            try:
                deploy_lambda.deploy()
                st.success("✅ AWS Lambda Auto-Resolution logic successfully deployed to your cloud account! You can now use the runbooks above!")
            except Exception as e:
                st.error(f"❌ Deployment failed: {e}")


    lambda_code = {
        "restart_ecs_task": '''import boto3

def handler(event, context):
    client = boto3.client("ecs")
    cluster = event.get("cluster")
    service = event.get("service")
    
    # Force new deployment (restarts tasks)
    response = client.update_service(
        cluster=cluster,
        service=service,
        forceNewDeployment=True,
    )
    return {
        "status": "success",
        "service": service,
        "deployment": response["service"]["deployments"][0]["id"],
    }''',
        "send_ops_alert": '''import boto3, os

SNS_ARN = os.environ["SNS_TOPIC_ARN"]

def handler(event, context):
    sns = boto3.client("sns")
    sns.publish(
        TopicArn=SNS_ARN,
        Subject="[OPS ALERT] CloudWatch Auto-Resolution Triggered",
        Message=event.get("message", "Auto-resolution triggered"),
    )
    return {"status": "notification_sent"}''',
    }

    selected_fn = st.selectbox("View Lambda Code", list(lambda_code.keys()))
    if selected_fn in lambda_code:
        st.code(lambda_code[selected_fn], language="python")

# ── Tab 2: Execution History ──────────────────────────────────────────────────
with tab2:
    st.markdown("### 📜 Resolution Execution History")
    history = resolver.get_history()

    if not history:
        st.info("No resolutions have been executed yet.")
    else:
        for entry in history:
            status = entry.get("status", "unknown")
            s_color = {"success": "#3fb950", "failed": "#f85149", "running": "#d29922"}.get(status, "#8b949e")
            s_icon  = {"success": "✅", "failed": "❌", "running": "⏳"}.get(status, "○")
            st.markdown(f"""
            <div style='background:#161b22;border:1px solid #30363d;border-radius:8px;padding:14px;margin:8px 0;'>
            <div style='display:flex;justify-content:space-between;'>
              <span style='color:#e6edf3;font-weight:bold;'>{s_icon} {entry.get("runbook","")}</span>
              <span style='color:{s_color};font-weight:bold;'>{status.upper()}</span>
            </div>
            <div style='color:#8b949e;font-size:12px;margin-top:6px;'>
              Alert ID: #{entry.get("alert_id","")} &nbsp;|&nbsp; 
              Target: {entry.get("target","")} &nbsp;|&nbsp;
              ⏱ {entry.get("executed_at","")[:16]}
            </div>
            <div style='color:#8b949e;font-size:12px;margin-top:4px;'>
              Output: {str(entry.get("output",""))[:200]}
            </div>
            </div>
            """, unsafe_allow_html=True)

        # Summary stats
        st.markdown("---")
        total = len(history)
        success = sum(1 for h in history if h["status"] == "success")
        failed  = sum(1 for h in history if h["status"] == "failed")
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Executions", total)
        col2.metric("✅ Successful", success)
        col3.metric("❌ Failed", failed)
