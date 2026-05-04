"""
Sample Flask App — Deploy this on EC2 to generate CloudWatch logs
Simulates a real application with random errors, warnings, and normal traffic
"""

import logging
import random
import time
import os
from flask import Flask, jsonify, request

app = Flask(__name__)

# ── Logging Setup ─────────────────────────────────────────────────────────────
os.makedirs("/var/log/myapp", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
    handlers=[
        logging.FileHandler("/var/log/myapp/app.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger("myapp")

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def health():
    logger.info("Health check — GET / 200")
    return jsonify({"status": "ok", "service": "myapp-production"}), 200


@app.route("/api/orders", methods=["GET"])
def get_orders():
    latency = random.randint(50, 4500)
    time.sleep(latency / 1000)

    if latency > 3000:
        logger.error(f"API timeout — GET /api/orders took {latency}ms (threshold: 3000ms)")
        return jsonify({"error": "Gateway Timeout"}), 504

    if random.random() < 0.08:
        logger.error("Database connection timeout after 30s — PostgreSQL host unreachable")
        return jsonify({"error": "Database error"}), 500

    if latency > 1500:
        logger.warning(f"Slow query detected — GET /api/orders responded in {latency}ms")

    count = random.randint(1, 250)
    logger.info(f"GET /api/orders — returned {count} orders in {latency}ms")
    return jsonify({"orders": count, "latency_ms": latency}), 200


@app.route("/api/checkout", methods=["POST"])
def checkout():
    roll = random.random()

    if roll < 0.05:
        logger.error("Unhandled exception in /api/checkout — NullPointerException: cart is None")
        return jsonify({"error": "Internal Server Error"}), 500

    if roll < 0.10:
        logger.error("Payment gateway failed — Stripe API returned 402 Payment Required")
        return jsonify({"error": "Payment failed"}), 402

    if roll < 0.18:
        logger.warning("High memory usage detected: 87% — consider scaling up")

    logger.info(f"POST /api/checkout — order processed successfully in {random.randint(200, 800)}ms")
    return jsonify({"status": "success", "order_id": random.randint(10000, 99999)}), 200


@app.route("/api/users/<int:user_id>")
def get_user(user_id):
    if random.random() < 0.03:
        logger.error(f"S3 PutObject failed: Access Denied — bucket=user-avatars key={user_id}")
        return jsonify({"error": "Storage error"}), 500

    logger.info(f"GET /api/users/{user_id} — 200 OK")
    return jsonify({"id": user_id, "name": f"User_{user_id}"}), 200


@app.route("/api/simulate/burst")
def simulate_burst():
    """Simulate an error burst to trigger anomaly detection."""
    logger.warning("⚠️ Simulated error burst starting — anomaly detection test")
    for i in range(15):
        logger.error(f"Simulated error #{i+1} — connection pool exhausted")
    logger.error("FATAL: Unable to acquire database connection after 10 retries")
    return jsonify({"status": "burst_simulated", "errors": 16}), 200


if __name__ == "__main__":
    logger.info("Server starting on port 5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
