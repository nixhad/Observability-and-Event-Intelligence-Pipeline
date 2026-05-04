"""
AWS CloudWatch Log Monitor & Alert System
Main Streamlit Application Entry Point
"""

import streamlit as st
from dotenv import load_dotenv
import os
from core.aws_client import AWSClient

load_dotenv()

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CloudWatch Monitor",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Authentication ────────────────────────────────────────────────────────────
@st.dialog("🔒 Secure Login Required")
def login_modal():
    st.markdown("Please enter your credentials to access the CloudWatch Monitor.")
    
    # Using environment variables for security, with fallbacks for testing
    expected_email = os.getenv("APP_USER_EMAIL", "admin@admin.com")
    expected_password = os.getenv("APP_USER_PASSWORD", "password123")
    
    email = st.text_input("Email ID")
    password = st.text_input("Password", type="password")
    
    if st.button("Log In", type="primary", use_container_width=True):
        if email == expected_email and password == expected_password:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("Invalid email or password.")

if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False

if not st.session_state["authenticated"]:
    login_modal()
    st.stop()

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Dark theme overrides */
    .stApp { background-color: #0d1117; }
    .main .block-container { padding-top: 1.5rem; }

    /* Metric cards */
    [data-testid="metric-container"] {
        background: linear-gradient(135deg, #161b22, #1c2128);
        border: 1px solid #30363d;
        border-radius: 12px;
        padding: 1rem;
    }

    /* Sidebar */
    [data-testid="stSidebar"] {
        background: #161b22;
        border-right: 1px solid #30363d;
    }

    /* Buttons */
    .stButton > button {
        background: linear-gradient(135deg, #238636, #2ea043);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #2ea043, #3fb950);
        transform: translateY(-1px);
    }

    /* Status badges */
    .badge-critical {
        background: #da3633; color: white; padding: 3px 10px;
        border-radius: 20px; font-size: 12px; font-weight: bold;
    }
    .badge-warning {
        background: #d29922; color: white; padding: 3px 10px;
        border-radius: 20px; font-size: 12px; font-weight: bold;
    }
    .badge-info {
        background: #1f6feb; color: white; padding: 3px 10px;
        border-radius: 20px; font-size: 12px; font-weight: bold;
    }
    .badge-ok {
        background: #238636; color: white; padding: 3px 10px;
        border-radius: 20px; font-size: 12px; font-weight: bold;
    }

    /* Log lines */
    .log-error { color: #f85149; font-family: monospace; font-size: 13px; }
    .log-warn  { color: #d29922; font-family: monospace; font-size: 13px; }
    .log-info  { color: #58a6ff; font-family: monospace; font-size: 13px; }
    .log-debug { color: #8b949e; font-family: monospace; font-size: 13px; }

    /* Alert cards */
    .alert-card {
        background: #161b22;
        border-left: 4px solid #da3633;
        border-radius: 8px;
        padding: 12px 16px;
        margin: 8px 0;
    }

    h1, h2, h3 { color: #e6edf3 !important; }
    p, label, .stMarkdown { color: #8b949e; }
    .stSelectbox label, .stTextInput label { color: #c9d1d9 !important; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar: AWS Connection ───────────────────────────────────────────────────

with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/9/93/Amazon_Web_Services_Logo.svg", width=80)
    st.markdown("## ☁️ CloudWatch Monitor")
    st.markdown("---")

    st.markdown("### 🔗 AWS Connection")

    use_env = st.checkbox("Use .env credentials", value=True)

    if use_env:
        access_key = os.getenv("AWS_ACCESS_KEY_ID", "")
        secret_key = os.getenv("AWS_SECRET_ACCESS_KEY", "")
        region = os.getenv("AWS_REGION", "us-east-1")
    else:
        access_key = st.text_input("Access Key ID", type="password")
        secret_key = st.text_input("Secret Access Key", type="password")
        region = st.selectbox("Region", [
            "us-east-1", "us-west-2", "eu-west-1",
            "ap-south-1", "ap-southeast-1", "us-east-2"
        ])

    # Auto-connect silently if keys are present in .env
    if use_env and access_key and secret_key and not st.session_state.get("aws_connected"):
        client = AWSClient(access_key, secret_key, region)
        result = client.test_connection()
        if result["success"]:
            st.session_state["aws_connected"] = True
            st.session_state["aws_client"] = client
            st.session_state["aws_account"] = result["account"]

    if st.button("🔌 Connect to AWS"):
        client = AWSClient(access_key, secret_key, region)
        result = client.test_connection()
        if result["success"]:
            st.session_state["aws_connected"] = True
            st.session_state["aws_client"] = client
            st.session_state["aws_account"] = result["account"]
            st.success(f"✅ Connected!")
        else:
            st.session_state["aws_connected"] = False
            st.error(f"❌ {result['error']}")

    # Connection status
    if st.session_state.get("aws_connected"):
        st.markdown(f"""
        <div style='background:#1c2128;border:1px solid #238636;border-radius:8px;padding:10px;'>
        <span style='color:#3fb950;font-weight:bold;'>● CONNECTED</span><br/>
        <span style='color:#8b949e;font-size:12px;'>Account: {st.session_state.get('aws_account','')}</span>
        </div>
        """, unsafe_allow_html=True)
        
        st.markdown("<br/>", unsafe_allow_html=True)
        if st.button("🚫 Disconnect (Demo Mode)", use_container_width=True):
            st.session_state["aws_connected"] = False
            st.session_state["aws_client"] = None
            st.rerun()
    else:
        st.markdown("""
        <div style='background:#1c2128;border:1px solid #da3633;border-radius:8px;padding:10px;'>
        <span style='color:#f85149;font-weight:bold;'>● DISCONNECTED</span><br/>
        <span style='color:#8b949e;font-size:12px;'>Click Connect to start</span>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 📌 Navigation")
    st.markdown("""
    - 📊 Dashboard
    - 📋 Log Explorer
    - 🔔 Alerts
    - ⚙️ Alert Rules
    - 🛠️ Resolutions
    - 📈 Analytics
    - 🤖 Anomaly Detection
    """)

# ── Home Page ─────────────────────────────────────────────────────────────────
st.markdown("""
<h1 style='text-align:center; background: linear-gradient(135deg,#58a6ff,#3fb950);
-webkit-background-clip:text;-webkit-text-fill-color:transparent;font-size:2.5rem;'>
☁️ AWS CloudWatch Monitor
</h1>
<p style='text-align:center;color:#8b949e;font-size:1.1rem;'>
Real-time log monitoring · ML anomaly detection · Intelligent auto-resolution
</p>
""", unsafe_allow_html=True)

st.markdown("---")

col1, col2, col3 = st.columns(3)
with col1:
    st.markdown("""
    <div style='background:#161b22;border:1px solid #30363d;border-radius:12px;padding:20px;text-align:center;'>
    <div style='font-size:2.5rem;'>📋</div>
    <h3 style='color:#58a6ff;'>Log Explorer</h3>
    <p style='color:#8b949e;'>Search, filter, and tail live logs from all your CloudWatch log groups in real time.</p>
    </div>
    """, unsafe_allow_html=True)
with col2:
    st.markdown("""
    <div style='background:#161b22;border:1px solid #30363d;border-radius:12px;padding:20px;text-align:center;'>
    <div style='font-size:2.5rem;'>🤖</div>
    <h3 style='color:#3fb950;'>ML Anomaly Detection</h3>
    <p style='color:#8b949e;'>Isolation Forest model learns normal behavior and detects statistical anomalies automatically.</p>
    </div>
    """, unsafe_allow_html=True)
with col3:
    st.markdown("""
    <div style='background:#161b22;border:1px solid #30363d;border-radius:12px;padding:20px;text-align:center;'>
    <div style='font-size:2.5rem;'>⚡</div>
    <h3 style='color:#d29922;'>Auto-Resolution</h3>
    <p style='color:#8b949e;'>Alert detected → Lambda invoked → issue resolved automatically. No manual intervention needed.</p>
    </div>
    """, unsafe_allow_html=True)

if not st.session_state.get("aws_connected"):
    st.info("👈 Connect to AWS using the sidebar to get started. You can also use **Demo Mode** on any page to explore without credentials.")


