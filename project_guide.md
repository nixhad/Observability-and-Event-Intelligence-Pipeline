# 📖 Complete Project Guide — AWS CloudWatch Monitor

> **Written simply. No jargon. Read top to bottom.**

---

## 🤔 What Is This Project?

Imagine you have a web app running on a server (AWS EC2).  
That app sometimes crashes, slows down, or throws errors.  
**Normally you'd have to manually check logs to find out what went wrong.**

This project does that automatically:

```
Your App breaks
     ↓
Our system sees it in the logs
     ↓
Sends you an email alert
     ↓
Tries to fix it automatically (via Lambda)
     ↓
Shows everything on a nice dashboard
```

**In one line:** It's a CCTV + alarm system for your cloud application.

---

## 🗺️ The Big Picture — 4 Parts

```
┌──────────────┐     logs      ┌──────────────────┐
│   EC2 Server  │ ──────────►  │  AWS CloudWatch   │
│  (your app)   │              │  (stores logs)    │
└──────────────┘              └────────┬─────────┘
                                       │ reads
                               ┌───────▼──────────┐
                               │  Streamlit App    │
                               │  (your dashboard) │
                               │  runs on your PC  │
                               └───────┬──────────┘
                                       │ triggers
                               ┌───────▼──────────┐
                               │  AWS Lambda       │
                               │  (auto-fix code)  │
                               └──────────────────┘
```

### Part 1 — EC2 (Your App Server)
- A cheap AWS virtual machine (free tier = free)
- Runs a simple Flask web app (`ec2_app/sample_app.py`)
- That app writes log messages to a file as it runs

### Part 2 — AWS CloudWatch (Log Storage)
- AWS's built-in logging service
- CloudWatch Agent installed on EC2 reads the log file
- Automatically uploads every log line to the cloud
- You can then query logs from anywhere

### Part 3 — Streamlit Dashboard (Your UI)
- Runs on **your own PC** (not on AWS)
- Opens in your browser at `http://localhost:8501`
- Fetches logs from CloudWatch using `boto3` (AWS's Python library)
- Shows charts, alerts, live log tail, ML anomaly scores

### Part 4 — AWS Lambda (Auto-Fixer)
- Small functions that run in the cloud when called
- Example: If a service crashes → Lambda restarts it
- Called from the dashboard when an alert fires
- **Free tier: 1 million calls/month** (more than enough)

---

## 📂 Every File — What It Does

```
cloudwatch-monitor/
│
├── app.py                      🏠 Home page + AWS login sidebar
│
├── pages/                      📄 Each file = one page in the dashboard
│   ├── 1_Dashboard.py          📊 Overview: metrics, live logs, health
│   ├── 2_Log_Explorer.py       📋 Search and read your logs
│   ├── 3_Alerts.py             🔔 See and manage alerts
│   ├── 4_Alert_Rules.py        ⚙️  Create custom alert conditions
│   ├── 5_Resolutions.py        🛠️  Auto-fix runbooks via Lambda
│   ├── 6_Analytics.py          📈 Charts: error trends, heatmaps
│   └── 7_Anomaly_Detection.py  🤖 ML model to detect weird behavior
│
├── core/                       🔧 Backend logic (no UI here)
│   ├── aws_client.py           Logs you into AWS using your keys
│   ├── log_fetcher.py          Fetches logs from CloudWatch
│   ├── anomaly_detector.py     The Isolation Forest ML model
│   ├── alert_engine.py         Checks rules, fires alerts, saves to DB
│   ├── notifier.py             Sends email (SNS) or Slack message
│   └── resolver.py             Calls Lambda functions to fix stuff
│
├── ec2_app/
│   ├── sample_app.py           Flask web app to run on EC2
│   └── setup_ec2.sh            One-time setup script for EC2
│
├── lambda_functions/
│   ├── restart_ecs_task.py     Lambda: restarts a crashed ECS service
│   └── send_ops_alert.py       Lambda: sends an SNS alert notification
│
├── data/
│   └── cloudwatch_monitor.db   SQLite database (auto-created)
│                               Stores: alert rules, alert history,
│                               resolution logs
│
├── models/                     Folder where trained ML model is saved
│   ├── isolation_forest.pkl
│   └── scaler.pkl
│
├── requirements.txt            List of Python packages needed
└── .env.example                Template for your AWS credentials
```

---

## 🚀 How to Run It — Step By Step

### ✅ STEP 1 — Open Terminal in the Project Folder

```
Open VS Code terminal and run:
cd C:\Users\hp\.gemini\antigravity\scratch\cloudwatch-monitor
```

### ✅ STEP 2 — Install Python Packages (First Time Only)

```bash
pip install -r requirements.txt
```

This installs:
- `streamlit` — the UI framework
- `boto3` — talks to AWS
- `scikit-learn` — for the Isolation Forest ML model
- `plotly` — for charts
- `pandas` — for handling data tables

### ✅ STEP 3 — Run the Dashboard

```bash
streamlit run app.py
```

Your browser opens automatically at `http://localhost:8501`

### ✅ STEP 4 — Explore in Demo Mode (No AWS Needed!)

The app works **without any AWS credentials** using fake/demo data.  
Every page has a blue banner: `🎮 Demo Mode — Connect AWS for live data`

You can:
- See the Dashboard with sample logs
- Explore the Log Explorer
- Train the ML model on demo data
- See alert history

---

## ☁️ How to Connect to Real AWS

### Step 1 — Create a `.env` file

Copy the example file:
```bash
copy .env.example .env
```

Open `.env` and fill in your AWS details:
```
AWS_ACCESS_KEY_ID=AKIA...your key here...
AWS_SECRET_ACCESS_KEY=your secret key here
AWS_REGION=us-east-1
SNS_TOPIC_ARN=arn:aws:sns:us-east-1:123456789:alerts
```

### Step 2 — Connect in the Sidebar

1. Open `http://localhost:8501`
2. Look at the left sidebar
3. Check ✅ "Use .env credentials"
4. Click **"Connect to AWS"**
5. If it shows ● CONNECTED in green — you're live!

---

## 🖥️ How to Set Up EC2 (Generate Real Logs)

### Step 1 — Launch EC2 on AWS Console

- Go to AWS Console → EC2 → Launch Instance
- Choose: **Ubuntu 22.04 LTS** (free tier eligible)
- Instance type: **t2.micro** (free tier)
- Enable port 5000 in Security Group
- Download your `.pem` key file

### Step 2 — Copy Files to EC2

```bash
# Run from your PC:
scp -i your-key.pem ec2_app/sample_app.py ubuntu@<EC2-IP>:/opt/myapp/
scp -i your-key.pem ec2_app/setup_ec2.sh ubuntu@<EC2-IP>:~/
```

### Step 3 — Run Setup Script on EC2

```bash
# SSH into EC2:
ssh -i your-key.pem ubuntu@<EC2-IP>

# Run the setup script (installs Python, Flask, CloudWatch Agent):
chmod +x setup_ec2.sh
./setup_ec2.sh
```

This script:
1. Installs Python and Flask
2. Installs the CloudWatch Agent
3. Configures it to watch `/var/log/myapp/app.log`
4. Starts the agent → logs now flow to CloudWatch automatically

### Step 4 — Start the Flask App on EC2

```bash
cd /opt/myapp
python3 sample_app.py
```

### Step 5 — Generate Test Traffic

```bash
# Normal requests (generates INFO and WARN logs)
curl http://<EC2-IP>:5000/api/orders
curl http://<EC2-IP>:5000/api/checkout

# Trigger a burst of errors (tests anomaly detection!)
curl http://<EC2-IP>:5000/api/simulate/burst
```

Now go to your Streamlit dashboard → Log Explorer → you'll see real logs!

---

## 🤖 How the ML Anomaly Detection Works

This is the most unique part of the project.

### The Problem With Normal Alerts

```
Normal threshold rule: "Alert if errors > 10"

Problem: What if your app normally gets 8 errors/hour?
Then 8 errors is fine... but what if you suddenly get
8 errors in 30 SECONDS? That's a crisis!
A fixed threshold rule won't catch this pattern.
```

### What Isolation Forest Does

**Step 1 — Training (Learning Normal)**
```
You give it 24 hours of log data
The model learns YOUR app's normal patterns:
  - Usually ~5 errors/hour
  - Log volume spikes at 9am and 6pm
  - Error ratio stays below 5%
```

**Step 2 — Scoring (Watching Live)**
```
Every few minutes, it looks at recent logs and asks:
"Does this look like what I learned as normal?"

Gives an Anomaly Score: 0.0 → 1.0
  0.0 = perfectly normal
  1.0 = very suspicious, something is wrong
```

**Step 3 — Alerting**
```
If score > 0.70 (your threshold) → fire an alert
The alert shows: WHY it's anomalous
  "Error ratio 45% | Log burst 4.2x normal | 38 errors in 5min"
```

### How to Use It

1. Go to **🤖 Anomaly Detection** page
2. Click **"Train Isolation Forest"** → trains on demo (or real) logs
3. Click **"Score Recent Logs"** → get live anomaly score
4. Click **"Generate Anomaly Timeline"** → see 48hr chart with red spikes

---

## 🔔 How Alerts Work

### Creating a Rule

Go to **⚙️ Alert Rules** → Create New Rule:

```
Name: "Database Timeout Alert"
Log Group: myapp-production
Condition: keyword
Value: timeout
Severity: critical
Channel: sns (email)
Cooldown: 15 minutes
```

This means: **"If any log line contains the word 'timeout' → fire a critical alert and email me"**

### Condition Types

| Type | What it checks | Example value |
|------|---------------|---------------|
| `keyword` | Word appears in logs | `timeout` |
| `error_rate` | % of logs are errors | `0.10` (= 10%) |
| `regex` | Pattern in logs | `(Exception\|NullPointer)` |
| `anomaly` | ML score too high | `0.70` |

### What Happens When Alert Fires

```
Rule matches → Alert saved to SQLite database
                      ↓
           SNS email sent to you
                      ↓
           Appears on 🔔 Alerts page
                      ↓
You can: Acknowledge it / Resolve it / Run a Runbook
```

---

## ⚡ How Auto-Resolution Works

### What's a Runbook?

A runbook = "a list of steps to fix a specific problem"

Our runbooks call **Lambda functions** to fix things automatically:

| Runbook | What It Does |
|---------|-------------|
| Restart ECS Task | Force-restarts a crashed container |
| Notify Ops Team | Sends SNS alert to your team |
| Clear Dead Letter Queue | Removes stuck messages from SQS queue |
| Scale Up ASG | Adds 1 more EC2 instance automatically |

### Running a Runbook

1. Go to **🔔 Alerts** page
2. Find an active alert
3. Select a runbook from the dropdown
4. Click **▶ Execute**
5. It calls Lambda → Lambda fixes it → logged in history

---

## 💾 The Database (SQLite)

The file `data/cloudwatch_monitor.db` is created automatically.

It stores 3 tables:

```
alert_rules         ← Your configured rule conditions
alerts              ← Every alert that was fired
resolution_history  ← Every time a runbook was executed
```

You don't need to touch this file. It just works silently.

---

## 💰 AWS Free Tier Cost Breakdown

| Service | Free Limit | How Much We Use | Cost |
|---------|------------|----------------|------|
| EC2 t2.micro | 750 hrs/month | ~720 hrs | **$0** |
| CloudWatch Logs | 5 GB storage | Less than 1 GB | **$0** |
| CloudWatch Alarms | 10 alarms | 3–5 alarms | **$0** |
| SNS Emails | 1,000/month | Less than 50 | **$0** |
| Lambda calls | 1M calls/month | Less than 1,000 | **$0** |
| **TOTAL** | | | **$0 🎉** |

---

## 🛠️ Troubleshooting Common Issues

### "ModuleNotFoundError"
```bash
# Solution: reinstall packages
pip install -r requirements.txt
```

### "AWS Connection Failed"
```
Check:
1. Is your .env file filled in correctly?
2. Do your IAM user have these permissions:
   - CloudWatchLogsReadOnlyAccess
   - AmazonSNSFullAccess
   - AWSLambda_FullAccess
```

### "No log groups found"
```
Check:
1. Is the CloudWatch Agent running on EC2?
   sudo systemctl status amazon-cloudwatch-agent

2. Did you run the Flask app on EC2?
   cd /opt/myapp && python3 sample_app.py

3. Is your AWS region matching in .env?
```

### "ML model training failed"
```
Need at least 10 time windows of data.
In demo mode: just increase "Number of log events" to 500+
```

---

## 📝 Summary — The Flow in 10 Lines

```
1. Flask app runs on EC2, writes logs to a file
2. CloudWatch Agent picks up logs → sends to AWS CloudWatch
3. You open Streamlit on your PC → connects to AWS
4. Dashboard fetches logs → shows them live
5. Alert Rules engine checks logs every refresh
6. Isolation Forest ML model checks for unusual patterns
7. If something is wrong → alert is fired → email sent
8. You see the alert on the Alerts page
9. Click "Run Runbook" → Streamlit calls Lambda
10. Lambda fixes the issue → resolution saved to DB
```

---

> 💡 **Tip for your guide/professor:** The unique thing in this project is combining AWS CloudWatch observability data with an unsupervised Isolation Forest ML model for context-aware anomaly detection — instead of static threshold-based rules that require manual tuning.
