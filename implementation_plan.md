# AWS CloudWatch Log Monitor & Alert System — Streamlit Dashboard

A Python + Streamlit dashboard that connects to AWS CloudWatch, streams logs in real-time, fires intelligent alerts, and provides auto-resolution capabilities.

---

## Proposed Changes

### Project Structure

```
C:\Users\hp\.gemini\antigravity\scratch\cloudwatch-monitor\
│
├── app.py                        # Main Streamlit entry point
├── requirements.txt              # Python dependencies
├── .env.example                  # AWS credential template
│
├── pages/
│   ├── 1_📊_Dashboard.py         # Overview + live KPI cards
│   ├── 2_📋_Log_Explorer.py      # Search, filter, tail logs
│   ├── 3_🔔_Alerts.py            # Active alerts + history
│   ├── 4_⚙️_Alert_Rules.py       # Create/manage alert rules
│   ├── 5_🛠️_Resolutions.py       # Runbooks + execution history
│   └── 6_📈_Analytics.py         # Error trends + heatmaps
│
├── core/
│   ├── aws_client.py             # boto3 session + CloudWatch client
│   ├── log_fetcher.py            # Fetch logs, tail, filter
│   ├── alert_engine.py           # Rule evaluation + alert firing
│   ├── resolver.py               # Auto-resolution runbooks
│   ├── notifier.py               # SNS + Slack/webhook notifications
│   └── db.py                     # SQLite for alert rules + history
│
├── components/
│   ├── sidebar.py                # AWS connection sidebar
│   ├── log_viewer.py             # Reusable log display component
│   ├── metric_card.py            # KPI card component
│   └── alert_badge.py            # Alert severity badges
│
└── data/
    └── cloudwatch_monitor.db     # SQLite database (auto-created)
```

---

## Pages & Features

### `app.py` — AWS Connect & Home
- First-run AWS credential setup wizard
- Enter: Access Key, Secret Key, Region (or use IAM Role)
- Validates connection with `sts.get_caller_identity()`
- Shows connected account info + region
- Navigation to all pages

---

### Page 1: 📊 Dashboard
- **KPI Cards**: Total log groups, active alerts, error rate (last 1hr), resolved issues
- **Live Log Tail**: Auto-refreshing log stream (st.empty() + time.sleep loop)
- **Error Rate Chart**: Recharts-style line chart using `st.line_chart`
- **Service Health**: Status table for each log group (Healthy / Warning / Critical)
- **Recent Alerts**: Last 5 fired alerts with severity badges

---

### Page 2: 📋 Log Explorer
- **Log Group Selector**: Dropdown of all available CloudWatch log groups
- **Log Stream Selector**: Dropdown of streams within selected group
- **Time Range Picker**: Start/end datetime pickers
- **Filter Pattern**: CloudWatch filter pattern input (e.g., `ERROR`, `{ $.level = "ERROR" }`)
- **Log Table**: Paginated table with timestamp, message, stream
- **Export**: Download filtered logs as CSV
- **Live Tail Toggle**: Toggle real-time streaming mode

---

### Page 3: 🔔 Alerts
- **Active Alerts Tab**: Cards showing unresolved alerts (severity, time, log group, message)
- **Alert History Tab**: Full history with filters (date range, severity, status)
- **Acknowledge Button**: Mark alert as acknowledged with optional note
- **Resolve Button**: Mark alert as resolved + trigger runbook suggestion

---

### Page 4: ⚙️ Alert Rules
- **Rule Builder Form**:
  - Name, Description
  - Log Group(s) to monitor
  - Condition type: Keyword match / Error rate threshold / Custom regex
  - Severity: Critical / Warning / Info
  - Notification channel: Email (SNS) / Slack Webhook / Both
  - Cooldown period (minutes)
- **Rules Table**: View/edit/delete existing rules
- **Test Rule**: Dry-run a rule against recent logs

---

### Page 5: 🛠️ Resolutions
- **Runbook Library**: Pre-built runbooks (restart task, clear queue, notify team)
- **Auto-Resolution Mappings**: Link alert rules → runbooks
- **Resolution History**: Log of all auto-resolutions with status + output
- **Manual Execute**: Run a runbook manually against a target resource

---

### Page 6: 📈 Analytics
- **Error Heatmap**: Hour-of-day × day-of-week error frequency (using st.pyplot/plotly)
- **Top Errors**: Bar chart of most frequent error messages
- **Log Volume Trend**: Line chart of log events per hour (7-day window)
- **Service Comparison**: Multi-line chart comparing error rates across log groups

---

## Tech Stack

| Component | Technology |
|---|---|
| **UI Framework** | Streamlit (multi-page app) |
| **AWS SDK** | `boto3` (CloudWatch Logs, SNS, SSM, STS) |
| **Data/Charts** | `pandas`, `plotly`, `streamlit-extras` |
| **Local Storage** | `sqlite3` (built-in Python) |
| **Scheduling** | `streamlit` auto-refresh via `st.rerun()` |
| **Notifications** | `boto3` SNS + `requests` for Slack webhook |
| **Auth** | `.env` file or AWS IAM Role (via `boto3` session) |

---

## Dependencies (`requirements.txt`)
```
streamlit>=1.32.0
boto3>=1.34.0
pandas>=2.0.0
plotly>=5.18.0
python-dotenv>=1.0.0
requests>=2.31.0
streamlit-autorefresh>=1.0.1
```

---

## Open Questions

> [!IMPORTANT]
> **AWS Credentials**: Do you have AWS credentials (Access Key + Secret Key) ready, or should I build with **mock/demo data** first so you can test the UI without AWS?

> [!IMPORTANT]
> **Notifications**: Do you want **SNS email alerts**, **Slack webhook**, or both?

> [!NOTE]
> **Auto-Resolution**: For the resolver, do you want SSM Run Command (runs scripts on EC2), Lambda invocation, or ECS task restart — or all three as options?

---

## Verification Plan

1. Run `streamlit run app.py` and verify all pages load
2. Connect to AWS and validate log group listing works
3. Test live log tail on a real/mock log stream
4. Create a test alert rule and trigger it manually
5. Verify alert history is saved to SQLite
6. Run analytics page with sample data
