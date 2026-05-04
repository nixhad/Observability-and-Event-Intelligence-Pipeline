import time
import random

levels = ["INFO", "INFO", "WARN", "ERROR"]
messages = {
    "INFO": ["System running smoothly", "User login successful", "Background task completed", "Network latency 45ms"],
    "WARN": ["High memory usage detected (86%)", "Database query slow (2100ms)", "Rate limit threshold approaching"],
    "ERROR": ["Database connection lost!", "Timeout exception occurred in API handler", "Payment gateway refused connection"]
}

print("Starting Automated Log Generator...")
print("This will run continuously until stopped.")

while True:
    level = random.choice(levels)
    msg = random.choice(messages[level])
    
    # Notice we don't need watchtower, boto3, or anything complex!
    # Because Docker catches standard print statements natively.
    # flush=True is important so Docker sees it immediately
    print(f"{level} - {msg}", flush=True)
    
    # Wait a random amount of seconds before sending the next log (between 2 and 10 seconds)
    time.sleep(random.randint(2, 10))
