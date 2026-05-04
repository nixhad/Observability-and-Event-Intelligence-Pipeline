"""
Lambda Function: Send Ops Alert via SNS
Sends detailed alert notification when auto-resolution is triggered
"""

import boto3
import json
import os
from datetime import datetime

SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")


def handler(event, context):
    """
    Sends an SNS notification for an alert.

    Event payload:
    {
        "message": "Alert description",
        "severity": "critical",
        "alert_id": 123
    }
    """
    message = event.get("message", "CloudWatch alert triggered")
    severity = event.get("severity", "warning").upper()
    alert_id = event.get("alert_id", 0)

    body = (
        f"🚨 CloudWatch Auto-Resolution Alert\n"
        f"{'='*45}\n"
        f"Severity: {severity}\n"
        f"Alert ID: #{alert_id}\n"
        f"Details: {message}\n"
        f"Timestamp: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC\n"
        f"{'='*45}\n"
        f"Auto-resolution has been triggered.\n"
        f"Check your CloudWatch Monitor dashboard for details."
    )

    sns = boto3.client("sns")
    if not SNS_TOPIC_ARN:
        return {"statusCode": 400, "body": "SNS_TOPIC_ARN environment variable not set"}

    try:
        resp = sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f"[{severity}] CloudWatch Alert #{alert_id}",
            Message=body,
        )
        return {
            "statusCode": 200,
            "body": json.dumps({
                "status": "notification_sent",
                "message_id": resp["MessageId"],
            }),
        }
    except Exception as e:
        return {"statusCode": 500, "body": json.dumps({"error": str(e)})}
