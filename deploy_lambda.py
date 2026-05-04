import boto3
import json
import zipfile
import io
import time
import os
from dotenv import load_dotenv

# Ensure credentials map properly if running outside streamlit
load_dotenv()

# We will use the region ap-south-1 based on user's known region
REGION = 'ap-south-1'
ROLE_NAME = 'CloudWatchMonitorLambdaRole'
LAMBDA_FUNCTION_NAME = 'cloudwatch-resolver-restart-ecs'

def create_lambda_zip():
    """Creates an in-memory zip file of our dummy lambda script."""
    lambda_code = """import json

def lambda_handler(event, context):
    print("Received event:", event)
    # Simulate an AWS boto3 command like restarting ECS tasks
    alert_id = event.get('alert_id', 'unknown')
    print(f"Executing restart runbook for alert #{alert_id}...")
    
    # Return formatted success to the Streamlit Dashboard
    return {
        'statusCode': 200,
        'body': 'Successfully restarted ECS Task!',
        'alert_id': alert_id,
        'action_taken': 'restart_ecs_task',
        'status': 'success'
    }
"""
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr('lambda_function.py', lambda_code)
    return zip_buffer.getvalue()

def deploy():
    print("Initiating Auto-Resolution Lambda Deployment to AWS...")
    
    # Initialize boto3 clients
    iam = boto3.client('iam', region_name=REGION)
    lambda_client = boto3.client('lambda', region_name=REGION)
    
    # 1. Create IAM Role
    role_arn = None
    trust_policy = {
      "Version": "2012-10-17",
      "Statement": [
        {
          "Effect": "Allow",
          "Principal": {"Service": "lambda.amazonaws.com"},
          "Action": "sts:AssumeRole"
        }
      ]
    }
    
    try:
        print("Checking for IAM Role...")
        role = iam.get_role(RoleName=ROLE_NAME)
        role_arn = role['Role']['Arn']
        print(f"Role already exists: {role_arn}")
    except iam.exceptions.NoSuchEntityException:
        print("Creating IAM Role...")
        role = iam.create_role(
            RoleName=ROLE_NAME,
            AssumeRolePolicyDocument=json.dumps(trust_policy)
        )
        role_arn = role['Role']['Arn']
        
        # Attach Basic Execution policy so Lambda can log to CloudWatch
        iam.attach_role_policy(
            RoleName=ROLE_NAME,
            PolicyArn='arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole'
        )
        print("Role created. Waiting 10 seconds for AWS propagation...")
        time.sleep(10) # Give AWS time to propagate the IAM role across endpoints
        
    # 2. Package Code
    zip_bytes = create_lambda_zip()
    
    # 3. Create or Update Lambda Function
    try:
        print(f"Deploying Lambda Function '{LAMBDA_FUNCTION_NAME}'...")
        # Check if exists
        lambda_client.get_function(FunctionName=LAMBDA_FUNCTION_NAME)
        
        # If exists, just update code
        print("Function exists. Updating code payload...")
        lambda_client.update_function_code(
            FunctionName=LAMBDA_FUNCTION_NAME,
            ZipFile=zip_bytes
        )
        print("✅ UPDATE SUCCESSFUL!")
        
    except lambda_client.exceptions.ResourceNotFoundException:
        # Create new
        print("Function does not exist. Creating new function...")
        lambda_client.create_function(
            FunctionName=LAMBDA_FUNCTION_NAME,
            Runtime='python3.9',
            Role=role_arn,
            Handler='lambda_function.lambda_handler',
            Code={'ZipFile': zip_bytes},
            Description='Streamlit CloudWatch Monitor Auto-Resolver Runbook',
            Timeout=15
        )
        print("✅ CREATION SUCCESSFUL!")
    except Exception as e:
        print(f"❌ Failed to deploy Lambda: {e}")

if __name__ == "__main__":
    deploy()
