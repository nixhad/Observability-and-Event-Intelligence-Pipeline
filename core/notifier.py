"""
Notifier — Send alerts via AWS SNS and Slack webhook
"""

import json
import requests
from datetime import datetime


class Notifier:
    def __init__(self, aws_client=None, slack_webhook: str = None):
        self.aws_client = aws_client
        self.slack_webhook = slack_webhook

    def create_sns_topic(self, topic_name: str = "cloudwatch-alerts-topic") -> dict:
        """Create an SNS topic and return its ARN."""
        if not self.aws_client:
            return {"success": False, "error": "AWS client not connected"}
        try:
            resp = self.aws_client.sns.create_topic(Name=topic_name)
            return {"success": True, "topic_arn": resp.get("TopicArn")}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def subscribe_email(self, topic_arn: str, email: str) -> dict:
        """Subscribe an email address to an SNS topic."""
        if not self.aws_client:
            return {"success": False, "error": "AWS client not connected"}
        try:
            resp = self.aws_client.sns.subscribe(
                TopicArn=topic_arn,
                Protocol="email",
                Endpoint=email,
                ReturnSubscriptionArn=True
            )
            return {"success": True, "subscription_arn": resp.get("SubscriptionArn")}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_sns(self, topic_arn: str, subject: str, message: str) -> dict:
        """Send email notification via AWS SNS."""
        if not self.aws_client:
            return {"success": False, "error": "AWS client not connected"}
        try:
            resp = self.aws_client.sns.publish(
                TopicArn=topic_arn,
                Subject=subject[:100],
                Message=message,
            )
            return {"success": True, "message_id": resp.get("MessageId")}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def send_slack(self, message: str, severity: str = "warning") -> dict:
        """Send notification to Slack via webhook."""
        if not self.slack_webhook:
            return {"success": False, "error": "Slack webhook not configured"}

        color_map = {"critical": "#da3633", "warning": "#d29922", "info": "#1f6feb"}
        color = color_map.get(severity, "#8b949e")

        payload = {
            "attachments": [{
                "color": color,
                "blocks": [
                    {"type": "header", "text": {"type": "plain_text", "text": f"☁️ CloudWatch Alert — {severity.upper()}"}},
                    {"type": "section", "text": {"type": "mrkdwn", "text": message}},
                    {"type": "context", "elements": [{"type": "plain_text", "text": f"Fired at {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"}]},
                ]
            }]
        }
        try:
            resp = requests.post(self.slack_webhook, json=payload, timeout=5)
            return {"success": resp.status_code == 200}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def notify_alert(self, alert: dict, topic_arn: str = None) -> dict:
        """Send alert to all configured channels."""
        severity = alert.get("severity", "warning")
        rule_name = alert.get("rule_name", "Unknown Rule")
        message = alert.get("message", "")
        log_group = alert.get("log_group", "")

        full_message = (
            f"🚨 CloudWatch Alert\n"
            f"Rule: {rule_name}\n"
            f"Log Group: {log_group}\n"
            f"Severity: {severity.upper()}\n"
            f"Details: {message}\n"
            f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}"
        )

        results = {}
        if topic_arn:
            results["sns"] = self.send_sns(topic_arn, f"[{severity.upper()}] {rule_name}", full_message)
        if self.slack_webhook:
            results["slack"] = self.send_slack(full_message, severity)

        return results
