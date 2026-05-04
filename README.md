# AWS CloudWatch Log Monitor & Alert System

> Real-time log monitoring · Isolation Forest anomaly detection · Lambda auto-resolution

---

## 🚀 Quick Start (Demo Mode — No AWS needed)

```bash
# 1. Go to project folder
cd cloudwatch-monitor

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the dashboard
streamlit run app.py --server.headless true
```

Open http://localhost:8501 — it works in **Demo Mode** with sample data out of the box!

---

## ☁️ Connect to Real AWS

### Step 1 — Copy .env file
```bash
cp .env.example .env
```

Edit `.env` with your credentials:
```
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
SNS_TOPIC_ARN=arn:aws:sns:us-east-1:123456789:cloudwatch-alerts
```

### Step 2 — Connect in the UI
Click **"Connect to AWS"** in the sidebar → the dashboard connects live.

---

## 🖥️ EC2 Setup (Generate Real Logs)

### 1. Launch EC2 (t2.micro — Free Tier)
- AMI: Ubuntu 22.04 LTS
- Security Group: Allow port 5000

### 2. Copy and run setup script
```bash
# From your PC:
scp ec2_app/sample_app.py ec2-user@<EC2_IP>:/opt/myapp/
scp ec2_app/setup_ec2.sh ec2-user@<EC2_IP>:~/

# On EC2:
chmod +x setup_ec2.sh
./setup_ec2.sh
```

### 3. Start the sample Flask app
```bash
cd /opt/myapp
python3 sample_app.py
```

### 4. Generate test traffic
```bash
# Normal traffic
curl http://localhost:5000/api/orders
curl http://localhost:5000/api/checkout

# Trigger anomaly burst (for testing ML detection!)
curl http://localhost:5000/api/simulate/burst
```

Logs automatically flow to **CloudWatch → Log Group: myapp-production**

---

## 🤖 Isolation Forest Anomaly Detection

1. Go to **🤖 Anomaly Detection** page
2. Click **"Train Isolation Forest"** (uses 24h of logs)
3. Click **"Score Recent Logs"** to get live anomaly score
4. Click **"Generate Anomaly Timeline"** for 48h history

The model learns what "normal" looks like and flags deviations automatically.

---

## ⚡ Lambda Functions

Deploy these to AWS Lambda for auto-resolution:

| Function | File | Purpose |
|---|---|---|
| `cloudwatch-resolver-restart-ecs` | `lambda_functions/restart_ecs_task.py` | Restart ECS tasks |
| `cloudwatch-resolver-ops-notify` | `lambda_functions/send_ops_alert.py` | Send SNS notifications |

---

## 📁 Project Structure

```
cloudwatch-monitor/
├── app.py                          # Main Streamlit entry + AWS connect sidebar
├── requirements.txt
├── .env.example
│
├── pages/
│   ├── 1_📊_Dashboard.py           # KPI cards, live tail, service health
│   ├── 2_📋_Log_Explorer.py        # Search, filter, export logs
│   ├── 3_🔔_Alerts.py              # Active alerts + acknowledge/resolve
│   ├── 4_⚙️_Alert_Rules.py         # Create/manage alert rules
│   ├── 5_🛠️_Resolutions.py         # Runbooks + execution history
│   ├── 6_📈_Analytics.py           # Heatmaps, trends, statistics
│   └── 7_🤖_Anomaly_Detection.py   # Isolation Forest ML ⭐
│
├── core/
│   ├── aws_client.py               # boto3 session manager
│   ├── log_fetcher.py              # CloudWatch log fetching
│   ├── anomaly_detector.py         # Isolation Forest model ⭐
│   ├── alert_engine.py             # Rule evaluation + SQLite
│   ├── notifier.py                 # SNS + Slack notifications
│   └── resolver.py                 # Lambda auto-resolution
│
├── ec2_app/
│   ├── sample_app.py               # Flask app to deploy on EC2
│   └── setup_ec2.sh                # EC2 setup + CloudWatch Agent
│
├── lambda_functions/
│   ├── restart_ecs_task.py
│   └── send_ops_alert.py
│
└── data/
    └── cloudwatch_monitor.db       # Auto-created SQLite database
```

---

## 💰 AWS Free Tier Cost

| Service | Free Tier | Usage | Cost |
|---|---|---|---|
| EC2 t2.micro | 750 hrs/month | ~720 hrs | **$0** |
| CloudWatch Logs | 5 GB ingestion | < 1 GB | **$0** |
| CloudWatch Alarms | 10 alarms | 3–5 | **$0** |
| SNS Email | 1,000/month | < 100 | **$0** |
| Lambda | 1M requests | < 1,000 | **$0** |
| **Total** | | | **$0 🎉** |
