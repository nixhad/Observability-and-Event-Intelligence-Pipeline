"""
Lambda Function: Auto-Restart ECS Task
Deploy this to AWS Lambda → triggered by CloudWatch Alarm or Streamlit dashboard
"""

import boto3
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    """
    Restarts an ECS service by forcing a new deployment.

    Event payload:
    {
        "cluster": "my-cluster",
        "service": "my-service",
        "alert_id": 123
    }
    """
    cluster = event.get("cluster", "default")
    service = event.get("service")
    alert_id = event.get("alert_id", 0)

    if not service:
        return {"statusCode": 400, "body": "Missing 'service' parameter"}

    logger.info(f"Auto-resolving alert #{alert_id} — restarting ECS service: {service} in cluster: {cluster}")

    ecs = boto3.client("ecs")
    try:
        response = ecs.update_service(
            cluster=cluster,
            service=service,
            forceNewDeployment=True,
        )
        deployment_id = response["service"]["deployments"][0]["id"]
        logger.info(f"Deployment {deployment_id} started for {service}")
        return {
            "statusCode": 200,
            "body": json.dumps({
                "status": "success",
                "service": service,
                "deployment_id": deployment_id,
                "message": f"ECS service {service} restarted successfully",
            }),
        }
    except Exception as e:
        logger.error(f"Failed to restart service: {str(e)}")
        return {
            "statusCode": 500,
            "body": json.dumps({"status": "error", "message": str(e)}),
        }
