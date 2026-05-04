#!/bin/bash
# ============================================================
# EC2 Setup Script
# Run this on a fresh Amazon Linux 2 / Ubuntu 22.04 EC2 instance
# ============================================================

set -e

echo "=== CloudWatch Monitor — EC2 Setup Script ==="
echo ""

# ── 1. Update system ──────────────────────────────────────────────────────────
echo "[1/6] Updating system packages..."
sudo apt-get update -y || sudo yum update -y

# ── 2. Install Python & Flask ─────────────────────────────────────────────────
echo "[2/6] Installing Python and Flask..."
sudo apt-get install -y python3 python3-pip || sudo yum install -y python3 python3-pip
pip3 install flask

# ── 3. Create app directory ───────────────────────────────────────────────────
echo "[3/6] Creating app directory..."
sudo mkdir -p /var/log/myapp
sudo mkdir -p /opt/myapp
sudo chmod 777 /var/log/myapp

# ── 4. Upload sample app (assumed to be copied already) ──────────────────────
echo "[4/6] Setting up sample app..."
# scp sample_app.py ec2-user@<EC2_IP>:/opt/myapp/  (run this from your PC first)
ls /opt/myapp/sample_app.py && echo "App file found!" || echo "WARNING: Copy sample_app.py to /opt/myapp/"

# ── 5. Install & Configure CloudWatch Agent ───────────────────────────────────
echo "[5/6] Installing CloudWatch Agent..."
# For Amazon Linux:
# sudo yum install -y amazon-cloudwatch-agent
# For Ubuntu:
wget https://s3.amazonaws.com/amazoncloudwatch-agent/ubuntu/amd64/latest/amazon-cloudwatch-agent.deb
sudo dpkg -i amazon-cloudwatch-agent.deb

# ── 6. CloudWatch Agent Config ────────────────────────────────────────────────
echo "[6/6] Writing CloudWatch Agent config..."
sudo tee /opt/aws/amazon-cloudwatch-agent/bin/config.json > /dev/null <<'CWCONFIG'
{
  "logs": {
    "logs_collected": {
      "files": {
        "collect_list": [
          {
            "file_path": "/var/log/myapp/app.log",
            "log_group_name": "myapp-production",
            "log_stream_name": "{instance_id}",
            "retention_in_days": 7,
            "timestamp_format": "%Y-%m-%d %H:%M:%S"
          }
        ]
      }
    }
  },
  "metrics": {
    "metrics_collected": {
      "mem": { "measurement": ["mem_used_percent"] },
      "cpu": { "measurement": ["cpu_usage_active"] }
    },
    "append_dimensions": {
      "InstanceId": "${aws:InstanceId}"
    }
  }
}
CWCONFIG

# Start CloudWatch Agent
sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
  -a fetch-config -m ec2 \
  -c file:/opt/aws/amazon-cloudwatch-agent/bin/config.json -s

echo ""
echo "=== Setup Complete! ==="
echo ""
echo "Next steps:"
echo "  1. Copy sample_app.py to /opt/myapp/ on this EC2 instance"
echo "  2. Run:  cd /opt/myapp && python3 sample_app.py"
echo "  3. Send test traffic:  curl http://localhost:5000/api/orders"
echo "  4. Check CloudWatch: Logs > Log Groups > myapp-production"
echo ""
echo "Generate error burst: curl http://localhost:5000/api/simulate/burst"
