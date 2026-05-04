"""
Resolver — Auto-resolution engine via AWS Lambda invocation
"""

import json
from datetime import datetime
from core.alert_engine import get_db


RUNBOOKS = {
    "restart_ecs_task": {
        "name": "Restart ECS Task",
        "description": "Force-restarts an ECS service task to recover from crash loops",
        "lambda_fn": "cloudwatch-resolver-restart-ecs",
        "params": ["cluster", "service"],
    },
    "send_ops_alert": {
        "name": "Notify Ops Team",
        "description": "Sends a detailed alert to the operations team Slack channel",
        "lambda_fn": "cloudwatch-resolver-ops-notify",
        "params": ["message"],
    },
    "clear_dlq": {
        "name": "Clear Dead Letter Queue",
        "description": "Purges messages from the SQS dead letter queue and requeues",
        "lambda_fn": "cloudwatch-resolver-clear-dlq",
        "params": ["queue_url"],
    },
    "scale_up_asg": {
        "name": "Scale Up Auto Scaling Group",
        "description": "Increases desired capacity of the ASG by +1 instance",
        "lambda_fn": "cloudwatch-resolver-scale-asg",
        "params": ["asg_name"],
    },
    "rotate_logs": {
        "name": "Rotate & Archive Logs",
        "description": "Archives old CloudWatch log streams to S3 and clears space",
        "lambda_fn": "cloudwatch-resolver-rotate-logs",
        "params": ["log_group"],
    },
}


class Resolver:
    def __init__(self, aws_client=None):
        self.aws_client = aws_client

    def invoke_lambda(self, function_name: str, payload: dict) -> dict:
        """Invoke an AWS Lambda function as a resolution action."""
        if not self.aws_client:
            return {"success": False, "error": "AWS not connected", "output": "Demo mode — Lambda not invoked"}

        try:
            response = self.aws_client.lambda_client.invoke(
                FunctionName=function_name,
                InvocationType="RequestResponse",
                Payload=json.dumps(payload),
            )
            resp_payload = json.loads(response["Payload"].read())
            return {
                "success": response["StatusCode"] == 200,
                "output": json.dumps(resp_payload, indent=2),
                "status_code": response["StatusCode"],
            }
        except Exception as e:
            return {"success": False, "error": str(e), "output": str(e)}

    def run_runbook(self, runbook_key: str, alert_id: int, params: dict) -> dict:
        """Execute a named runbook and log it to history."""
        runbook = RUNBOOKS.get(runbook_key)
        if not runbook:
            return {"success": False, "error": f"Unknown runbook: {runbook_key}"}

        payload = {"alert_id": alert_id, **params}
        result = self.invoke_lambda(runbook["lambda_fn"], payload)

        # Log to DB
        status = "success" if result.get("success") else "failed"
        output = result.get("output", result.get("error", ""))
        target = json.dumps(params)

        with get_db() as conn:
            conn.execute(
                """INSERT INTO resolution_history (alert_id, runbook, target, status, output)
                   VALUES (?, ?, ?, ?, ?)""",
                (alert_id, runbook["name"], target, status, output),
            )

        return result

    def get_history(self, limit: int = 50):
        """Return resolution execution history."""
        with get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM resolution_history ORDER BY executed_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
