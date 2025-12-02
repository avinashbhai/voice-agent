import os
import requests
import queue
from call_retry import add_to_queue, mark_attempt_failed, mark_attempt_success, call_queue, retry_tracker  # Retry logic
from DataBase_con import was_called_today,insert_call_sessions,update_call_sessions # DB helper functionsfrom call_retry import add_to_queue, mark_attempt_failed, mark_attempt_success, call_queue, retry_tracker  # Retry logic
import threading
import time
from dotenv import load_dotenv
import sys
import xml.etree.ElementTree as ET
import logging
from requests.auth import HTTPBasicAuth
import datetime



# Load environment variables from `.env` file
load_dotenv()

# Load credentials and config from environment
EXOTEL_SID = os.getenv("EXOTEL_SID")
EXOTEL_API_KEY = os.getenv("EXOTEL_API_KEY", "")
EXOTEL_API_TOKEN = os.getenv("EXOTEL_API_TOKEN", "")
EXOTEL_CALLER_ID = os.getenv("EXOPHONE")
EXOTEL_SUBDOMAIN = os.getenv("EXOTEL_SUBDOMAIN")
APP_ID = os.getenv("EXOTEL_APP_ID")
if EXOTEL_API_KEY is None or EXOTEL_API_TOKEN is None:
    raise ValueError("EXOTEL_API_KEY or EXOTEL_API_TOKEN environment variables are missing")

# URL to make outbound API call
# BASE_URL = f"https://{EXOTEL_API_KEY}:{EXOTEL_API_TOKEN}@api.exotel.com/v1/Accounts/{EXOTEL_SID}/Calls/connect"
BASE_URL = f"https://api.exotel.com/v1/Accounts/{EXOTEL_SID}/Calls/connect.json"
EXOTEL_URL = f"http://my.exotel.com/{EXOTEL_SID}/exoml/start_voice/{APP_ID}"

# Retry configuration
retry_lock = threading.Lock()
MAX_RETRIES = 2
RETRY_DELAY_BASE = 10  # Base delay (in seconds) between retries
RETRY_DELAY_MAX = 600  # Max delay between retries

def make_outbound_call(to_number: str,database, is_retry=False):
    """
    Makes an outbound call using Exotel API.
    - If not a retry, checks if the number has already been called today.
    - Logs status and response.
    - Parses call SID to check final call status.
    - Stores the status in DB.
    - Queues failed calls for retry.
    """
    # if not is_retry and was_called_today(to_number):
    #     print(f"🚫 Number {to_number} already called today. Skipping.")
    #     return 409, "Already called today"
    # else:
    #     print(f"📞 Proceeding with call to {to_number} (Retry: {is_retry})")
    payload = {
        "From": f"0{to_number[-10:]}",
        "To" : EXOTEL_CALLER_ID,
        "CallerId": EXOTEL_CALLER_ID,
        "Url": EXOTEL_URL,
        "CustomField": f"outbound|{database}"
    }

    # Send call request
    response = requests.post(BASE_URL, data=payload, auth=HTTPBasicAuth(EXOTEL_API_KEY, EXOTEL_API_TOKEN))
    print("📡 Status Code:", response.status_code)
    print(f"Database from make call :{database}")
    # print("📄 Raw Response Text:", response.text)

    number = to_number
    status = "failed"  # default to failed
    start_time = datetime.now()
    call_session_id = None
    # If call API returned success
    if response.status_code == 200:
        print("in if")
        try:
            print("in try")
            # Parse the call SID from XML
            root = ET.fromstring(response.text)
            sid_element = root.find(".//Sid")
            call_sid = sid_element.text if sid_element is not None else ""
            print("call_sid")
            # Wait for the call to complete before fetching status
            call_session_id = insert_call_sessions(
                user_phone=to_number,
                bot_phone=EXOTEL_CALLER_ID,
                start_time=start_time,
                call_sid=call_sid,
                direction="outbound"
            )
            time.sleep(65)

            # Get final call status using the call SID
            call_detail_url = f"https://{EXOTEL_API_KEY}:{EXOTEL_API_TOKEN}@api.exotel.com/v1/Accounts/{EXOTEL_SID}/Calls/{call_sid}"
            detail_response = requests.get(call_detail_url)
            detail_root = ET.fromstring(detail_response.text)
            status_element = detail_root.find(".//Status")
            status = status_element.text if status_element is not None else "failed"
            print("📞 Call Status from XML:", status)
        except Exception as e:
            print("❌ Failed to parse XML:", e)
            status = "failed"
    else:
        print("❌ Exotel API call failed. Possibly bad credentials or wrong URL.")

    # Save call status to database
    # insert_call_log(number, status)
    print("status:", status)
    end_time = datetime.now()
    if call_session_id:
        update_call_sessions(call_session_id, end_time, status)
    # Retry if call failed or was not answered
    if status in ["failed", "no-answer"]:
        print(f"⏳ Call failed/no-answer. Queueing retry for {to_number}")
        if to_number in retry_tracker:
            print(f"⚠️ {to_number} is already being retried. Skipping re-add.")
        else:
            add_to_queue(to_number)

    print("final status:", status)
    return status, response.text

def retry_worker(database):
    """
    Worker thread that continuously checks for calls in retry queue.
    - Only retries calls up to MAX_RETRIES.
    - Uses exponential backoff delay.
    - Marks attempts as success or failure.
    """
    print("🟢 Retry worker is running...")

    while True:
        try:
            # Stop retry loop when queue is empty and all retry attempts are done
            if call_queue.empty() and all(a.retries >= MAX_RETRIES for a in retry_tracker.values()):
                print("✅ All retries completed. Exiting retry loop.")
                break

            # If retry queue has items
            if not call_queue.empty():
                attempt = call_queue.get()
                print(f"🔄 Handling retry for {attempt.number}, attempt #{attempt.retries + 1}")
                now = time.time()

                # Skip if max retries reached
                if attempt.retries >= MAX_RETRIES:
                    print(f"⚠️ Max retries reached for {attempt.number}. Skipping.")
                    continue

                # Check if enough time has passed to retry again
                if attempt.last_attempt_time is None or (now - attempt.last_attempt_time.timestamp()) > RETRY_DELAY_BASE:
                    print(f"⏳ Checking retry time for {attempt.number} (retries={attempt.retries})")
                    print(f"🔁 Retrying {attempt.number}, attempt #{attempt.retries + 1}")
                    try:
                        status, _ = make_outbound_call(attempt.number, database,is_retry=True)

                        if status in ["failed", "no-answer"]:
                            mark_attempt_failed(attempt)  # Increment retry counter
                            delay = min(RETRY_DELAY_BASE * 2 ** attempt.retries, RETRY_DELAY_MAX)
                            print(f"🕒 Retry failed. Waiting {delay}s before next attempt.")
                            time.sleep(delay)
                            call_queue.put(attempt)  # Requeue for retry
                        else:
                            mark_attempt_success(attempt)  # Retry succeeded
                    except Exception as e:
                        print(f"🔴 Error during retry: {e}")
                        mark_attempt_failed(attempt)
                else:
                    # Not enough time passed yet — wait more
                    wait_remaining = RETRY_DELAY_BASE - (now - attempt.last_attempt_time.timestamp())
                    print(f"⏸ Waiting {int(wait_remaining)}s more before retrying {attempt.number} (retry #{attempt.retries})")
                    call_queue.put(attempt)
                    time.sleep(10)
            else:
                print("⏳ Queue is empty. Waiting...")
                time.sleep(5)
        except Exception as e:
            print(f"❌ Error in retry loop: {e}")