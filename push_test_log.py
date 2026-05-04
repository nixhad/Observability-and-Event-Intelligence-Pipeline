import boto3
import time
import json
from dotenv import load_dotenv

load_dotenv()

def push_test_log():
    print("Initiating free CloudWatch test log push...")
    
    # Use standard AWS credentials (make sure your .env or AWS CLI is configured)
    client = boto3.client('logs', region_name='ap-south-1')
    log_group = 'flask-dummy-app-logs'
    log_stream = 'flask-app-stream'
    
    # Skip creation, because your AWS user only has permissions to *write* logs, 
    # not create new architecture (and the group already exists anyway!)

    # Push the simulated dangerous error
    log_event = {
        'timestamp': int(time.time() * 1000),
        'message': 'CRITICAL [DummyApp] - database connection lost during payment processing!'
    }
    
    # We don't bother tracking sequence tokens for a simple test append
    try:
        response = client.put_log_events(
            logGroupName=log_group,
            logStreamName=log_stream,
            logEvents=[log_event]
        )
        print("✅ SUCCESS! Injected 1 fake database error into CloudWatch.")
        print("Go watch your Streamlit Dashboard catch it and fire the Auto-Resolution!")
    except Exception as e:
        print(f"❌ Failed to push log: {e}")

if __name__ == "__main__":
    push_test_log()
