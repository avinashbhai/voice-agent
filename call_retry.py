import queue
from datetime import datetime

retry_tracker = {}

class Attempt:
    def __init__(self, number):
        self.number = number
        print("number:",self.number)
        self.retries = 0
        self.last_attempt_time = None
  # Keeps attempt objects by number
call_queue = queue.Queue()
 
def add_to_queue(number: str):
    if number in retry_tracker:
        # Already being retried — don't re-add
        print(f"⚠️ {number} is already being retried. Skipping re-queue.")
        return

    retry_tracker[number] = Attempt(number)
    call_queue.put(retry_tracker[number])
    print(f"📥 Queued {number} for retry (attempts: {retry_tracker[number].retries})")
    print(f"📊 Current queue size: {call_queue.qsize()}")



def mark_attempt_failed(attempt):
    attempt.retries += 1
    attempt.last_attempt_time = datetime.now()
    print(f"❌ Marked retry: {attempt.number}, retry #{attempt.retries}, time: {attempt.last_attempt_time}")


def mark_attempt_success(attempt):
    print(f"✅ Call successful for {attempt.number}")
    retry_tracker.pop(attempt.number, None)