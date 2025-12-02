import psycopg2
import os
from datetime import datetime,date,timedelta
from dotenv import load_dotenv
import logging
import threading

# Load environment variables from .env file
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
def get_connection():
    return psycopg2.connect(
        dbname="postgres",
        user="postgres",
        password="4321",
        host="localhost",
        port="5432"
    )

# ✅ Use function calls to retrieve environment variables securely
DB_HOST = os.getenv("DB_HOST")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_PORT = os.getenv("DB_PORT")

# Function to insert call logs into the database
def insert_call_log(phone_number, status):
    """
    Insert a record into the `call_logs` table with phone number, status, and timestamp.
    """
    # Establish connection to the PostgreSQL database
    conn = get_connection()
    cursor = conn.cursor()

    # SQL query to insert data into call_logs table
    cursor.execute("""
        INSERT INTO public.call_logs (phone_number, status, created_at)
        VALUES (%s, %s, %s)
    """, (phone_number, status, datetime.utcnow()))  # Insert phone number, status, and current timestamp

    # Commit the transaction and close the connection
    conn.commit()
    cursor.close()
    conn.close()

# Function to fetch all students from the `student_data` table
def get_all_students(database: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(f"SELECT * FROM {database}")
    rows = cursor.fetchall()

    cursor.close()
    conn.close()

    students = []

    if database == "student_data":
        # Columns: id, name, phone_number, lang, message
        for row in rows:
            students.append({
                "name": row[1],
                "phone_number": row[2]
            })

    elif database == "student_details":
        # Columns: id, roll_no, std, name, student_number, parent_name, parent_number, address, call_duration, created_at, pending_fee_month
        for row in rows:
            students.append({
                "name": row[3],
                "phone_number": row[6]
            })

    else:
        raise ValueError(f"❌ Unknown database table: {database}")

    return students


# Function to fetch a specific student's data based on the phone number
def get_message_from_db(phone: str,database:str):
    print("database:",database)
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # 1️⃣ Try student_data first
        if database == "student_data":
            cursor.execute("SELECT name, language, message FROM student_data WHERE phone = %s", (phone,))
            row = cursor.fetchone()
            if row:
                name, lang, message = row
                cursor.close()
                conn.close()
                return name, lang, message
        elif database == "student_details":
            cursor.execute("""
                SELECT student_name,parent_name, pending_fee_month 
                FROM student_details 
                WHERE parent_number = %s
            """, (phone,))
            row = cursor.fetchone()
            cursor.close()
            conn.close()
            if row:
                student_name, parent_name,pending_fee_month = row
                message = f"નમસ્તે {parent_name}, આ એક રીમાઇન્ડર કોલ છે. {parent_name} ની {pending_fee_month} માસનું ફી બાકી છે."
                return student_name, "gu-IN", message
        elif database=="attendance":
            cursor.execute("""SELECT student_name FROM attendance WHERE parent_phone = %s """,(phone,))
            row=cursor.fetchone()
            print("data",row)
            cursor.close()
            conn.close()
            if row:
                print("data row..")
                student_name=row[0]
                # message=f"નમસ્તે, આજે તમારું બાળક {student_name} શાળામાં હાજર નહોતું. કૃપા કરીને ગેરહાજરીનું કારણ જણાવો."
                message=f"Hello, your child {student_name} was absent from school today. Please let us know the reason."
                return student_name,"en-IN",message
        return None, None, None  # ❌ No match in either table

    except Exception as e:
        print(f"❌ DB error in get_message_from_db: {e}")
        return None, None, None



def was_called_today(number: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    today = date.today()
    cursor.execute("""
        SELECT 1 FROM call_logs
        WHERE phone_number = %s AND DATE(created_at) = %s
        LIMIT 1
    """, (number, today))
    exists = cursor.fetchone() is not None
    cursor.close()
    conn.close()
    return exists

def update_call_log_with_duration_and_type(phone_number: str, duration: timedelta, call_type: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            UPDATE call_logs
            SET call_duration = %s,
                call_type = %s
            WHERE phone_number = %s
            AND created_at::date = CURRENT_DATE
        """, (duration, call_type, phone_number))
        conn.commit()
        cur.close()
        conn.close()
        print(f":telephone_receiver: Call log updated for {phone_number} - Duration: {duration}, Type: {call_type}")
    except Exception as e:
        print(f":x: Failed to update call log for {phone_number}: {e}")

def save_communication_simple(table: str, phone_number: str, call_duration: timedelta, transcript: str):
    try:
        conn = get_connection()
        cur = conn.cursor()
        query = f"""
            INSERT INTO {table} (phone_number, call_duration, transcript)
            VALUES (%s, %s, %s)
        """
        cur.execute(query, (phone_number, call_duration, transcript))
        conn.commit()
        cur.close()
        conn.close()
        print(f":white_tick: Communication stored in {table} for {phone_number}")
    except Exception as e:
        print(f":x: Failed to save communication: {e}")

def call_absent_students():
    import make_call
    print("absent student call time :",datetime.now())
    phone="9327816890"
    status, _=make_call.make_outbound_call(phone,"attendance")
    logging.info(f"Scheduler: Call initiation for {phone} (attendance) status: {status}")
    # try:
    #     conn = get_connection()
    #     cursor = conn.cursor()
    #     logging.info("call_absent_students calling..")
    #     print("call_absent_students calling..",flush=True)
    #     # 1. Get students marked absent today and not called yet
    #     cursor.execute("""
    #         SELECT id, student_name, parent_phone 
    #         FROM attendance 
    #         WHERE attendance_date = %s AND status = 'absent' AND called = false
    #     """, (date.today(),))
    #     absent_students = cursor.fetchall()
    #     logging.info(f"student: {absent_students}")
    #     print("student:",absent_students)
    #     if not absent_students:
    #         logging.info("✅ No absent students to call today.")
    #         print(" No absent students to call today.",flush=True)
    #     else:
    #         logging.info("absent_student else part")
    #         print("absent_student else part",flush=True)
    #         for student_id, student_name, phone in absent_students:
    #             logging.info(f"📞 Calling {student_name} at {phone}...")
    #             status, _=make_call.make_outbound_call(phone,"attendance")
    #             logging.info(f"Scheduler: Call initiation for {phone} (attendance) status: {status}")
    #             # cursor.execute("UPDATE attendance SET called = true WHERE id = %s", (student_id,))

    #     conn.commit()
    #     cursor.close()
    #     conn.close()
    #     start_thread=threading.Thread(target=make_call.retry_worker, args=("attendance",), daemon=True)
    #     start_thread.start()
    # except Exception as e:
    #     import traceback
    #     traceback.print_exc()
    #     print(f"❌ ERROR in call_absent_students(): {e}", flush=True)