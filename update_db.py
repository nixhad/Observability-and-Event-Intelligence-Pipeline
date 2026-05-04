import sqlite3
import os

paths = [
    r"C:\Users\hp\Documents\MCA II\cloudwatch-monitor\data\cloudwatch_monitor.db",
    r"C:\Users\hp\.gemini\antigravity\scratch\cloudwatch-monitor\data\cloudwatch_monitor.db"
]

for path in paths:
    if os.path.exists(path):
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE alert_rules SET log_group='flask-dummy-app-logs' WHERE log_group='myapp-production'")
            conn.commit()
        print(f"Updated {path}")
    else:
        print(f"Not found: {path}")
