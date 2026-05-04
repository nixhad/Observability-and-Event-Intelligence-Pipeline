import logging
import os
from flask import Flask

app = Flask(__name__)

# Configure logging at the root level to print to terminal
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# NEW: Send logs directly to AWS CloudWatch
# ---------------------------------------------------------
try:
    import watchtower
    import boto3
    from dotenv import load_dotenv
    
    load_dotenv() # Load AWS credentials from your .env file
    
    # Create AWS session specifically looking for your .env credentials
    session = boto3.Session(
        aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
        aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY'),
        region_name=os.getenv('AWS_REGION', 'us-east-1')
    )
    
    if session.get_credentials() is not None:
        # This creates a log group named "flask-dummy-app-logs" in your AWS CloudWatch
        cw_handler = watchtower.CloudWatchLogHandler(
            log_group_name='flask-dummy-app-logs',
            boto3_client=session.client('logs')
        )
        
        # Ensure the logs sent to CloudWatch have the [INFO] or [ERROR] prefix
        formatter = logging.Formatter('%(levelname)s - %(message)s')
        cw_handler.setFormatter(formatter)
        
        logger.addHandler(cw_handler)
        logger.info("✅ CloudWatch connected! Subsequent logs are being sent to AWS.")
    else:
        logger.warning("AWS Credentials missing from .env, cannot connect to CloudWatch.")
        
except ImportError:
    logger.warning("⚠️ Missing packages! Please stop the app and run: pip install watchtower boto3 python-dotenv")

@app.route('/')
def home():
    logger.info("Home page accessed successfully.")
    return "Welcome to the dummy Flask App! Check your terminal for the INFO log."

@app.route('/warn')
def warn():
    logger.warning("High CPU usage detected, but still running fine.")
    return "Warning registered", 200

@app.route('/error')
def error():
    logger.error("A database connection error occurred! This could trigger an alarm.")
    return "Error generating page", 500

if __name__ == '__main__':
    # Run the application on port 5000
    app.run(host='0.0.0.0', port=5000, debug=True)
