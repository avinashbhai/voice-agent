import os
import time
from datetime import datetime, timedelta

IDLE_TIMEOUT_MINUTES = 10
file_path = "/tmp/last_access.txt"

def get_last_access():
    try:
        with open(file_path, "r") as f:
            return datetime.fromisoformat(f.read())
    except:
        return datetime.utcnow()

while True:
    last_time = get_last_access()
    if datetime.utcnow() - last_time > timedelta(minutes=IDLE_TIMEOUT_MINUTES):
        print("🛑 Shutting down due to idle...")
        os.system("shutdown now")
    time.sleep(60)
