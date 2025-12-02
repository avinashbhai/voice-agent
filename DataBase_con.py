import psycopg2
from dotenv import load_dotenv
import os
from datetime import datetime,date
import threading

# Load environment variables from a .env file (if you have one)
load_dotenv()

DB_HOST = os.getenv("DB_HOST","")
DB_NAME = os.getenv("DB_NAME", "")
DB_USER = os.getenv("DB_USER", "")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_PORT = os.getenv("DB_PORT", "")

def get_connection():
    return psycopg2.connect(
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT
    )

def get_parent_student_from_phone(user_phone: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, student_id FROM parents WHERE phone_number = %s LIMIT 1
            """, (user_phone,))
            row = cur.fetchone()
            if row:
                return row[0], row[1]  # UUID of parent
            else:
                return None, None  # No match found
    finally:
        conn.close()

def get_teacher_from_phone(user_phone: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id FROM teachers WHERE phone_number = %s LIMIT 1
            """, (user_phone,))
            row = cur.fetchone()
            if row:
                return row[0]  # UUID of parent
            else:
                return None  # No match found
    finally:
        conn.close()

def get_institution_from_bot_phone(bot_phone: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id FROM institutions WHERE bot_phone_number = %s LIMIT 1
            """, (bot_phone,))
            row = cur.fetchone()
            if row:
                return row[0]
            else:
                return None
    finally:
        conn.close()

def insert_call_sessions(user_phone, bot_phone, start_time, call_sid,direction):
    print(f"user_phone : {user_phone} / bot_phone : {bot_phone} / start_time : {start_time} / call_sid : {call_sid}")
    parent_id, student_id = get_parent_student_from_phone(user_phone)
    print(f"######################## parent_id : {parent_id} : student_id: {student_id} ####################")
    teacher_id = get_teacher_from_phone(user_phone)
    print(f"######################## teacher_id : {teacher_id} ####################")
    institution_id = get_institution_from_bot_phone(bot_phone)
    print(f"institution_id : {institution_id}, parent_id: {parent_id}, student_id: {student_id}")
    
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            if parent_id is not None:
                cur.execute("""
                    INSERT INTO call_sessions (
                        institution_id, parent_id, student_id, direction, call_sid, phone_number, start_time, end_time, status, duration, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, NULL, NULL, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id
                """, (
                    institution_id, parent_id, student_id, direction, call_sid, user_phone, start_time
                ))
            elif teacher_id is not None:
                cur.execute("""
                    INSERT INTO call_sessions (
                        institution_id, teacher_id, direction, call_sid, phone_number, start_time, end_time, status, duration, created_at, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, NULL, NULL, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id
                """, (
                    institution_id, teacher_id, direction, call_sid, user_phone, start_time
                ))
            else:
                cur.execute("""
                    INSERT INTO call_sessions (
                        institution_id, direction, call_sid, phone_number, start_time, end_time, status, duration, created_at, updated_at
                    ) VALUES (%s,  %s, %s, %s, %s, NULL, NULL, NULL, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    RETURNING id
                """, (
                    institution_id, direction, call_sid, user_phone, start_time
                ))
            inserted_id = cur.fetchone()[0]
            conn.commit()
            print(f"Inserted call_session with id: {inserted_id}")
            return inserted_id
    except Exception as e:
        conn.rollback()
        print(f"Error inserting call session: {e}")
        return None
    finally:
        conn.close()

def update_call_sessions(call_session_id: str, end_time, status: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 1. Get the start_time from DB
            cur.execute("SELECT start_time FROM call_sessions WHERE id = %s", (call_session_id,))
            row = cur.fetchone()
            if not row:
                print(f"No call_sessions found with id {call_session_id}")
                return
            
            start_time = row[0]  # datetime object
            
            # 2. Parse end_time string to datetime if needed
            if isinstance(end_time, str):
                end_time_dt = datetime.fromisoformat(end_time)
            else:
                end_time_dt = end_time
            
            # 3. Calculate duration in seconds
            duration = int((end_time_dt - start_time).total_seconds())
            if duration < 0:
                print("Warning: end_time is before start_time; setting duration to 0")
                duration = 0
            
            # 4. Update the row
            cur.execute("""
                UPDATE call_sessions
                SET end_time = %s, status = %s, duration = %s, updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (end_time_dt, status, duration, call_session_id))
            
            conn.commit()
            print(f"Updated call_sessions id: {call_session_id} with duration: {duration}s")
    except Exception as e:
        conn.rollback()
        print(f"Error updating call_sessions: {e}")
    finally:
        conn.close()


def insert_faq_interaction(call_id: str, question: str, answer: str, matched_score: float):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            sql = """
            INSERT INTO faq_interactions (call_id, question, answer, matched_score)
            VALUES (%s, %s, %s, %s, %s, %s)
            """
            now = datetime.utcnow()
            cur.execute(sql, (call_id, question, answer, matched_score))
            conn.commit()
    finally:
        conn.close()

def was_called_today(number: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    today = date.today()
    cursor.execute("""
        SELECT 1 FROM call_sessions
        WHERE phone_number = %s AND DATE(created_at) = %s
        LIMIT 1
    """, (number, today))
    exists = cursor.fetchone() is not None
    cursor.close()
    conn.close()
    return exists

def call_absent_students():
    import make_call
    print("absent student call time :",datetime.now())
    # phone="9327816890"
    # status, _=make_call.make_outbound_call(phone,"attendance")
    # logging.info(f"Scheduler: Call initiation for {phone} (attendance) status: {status}")
    try:
        conn = get_connection()
        cursor = conn.cursor()
        print("call_absent_students calling..",flush=True)
        # 1. Get students marked absent today and not called yet
        cursor.execute("""
            SELECT sa.id, s.name, p.phone_number
            FROM student_attendance sa
            JOIN students s ON sa.student_id = s.id
            JOIN parents p ON p.student_id = s.id
            WHERE sa.date = %s
            AND sa.attendance = 'absent'
        """, (date.today(),))
        absent_students = cursor.fetchall()
        print("student:",absent_students)
        if not absent_students:
            print(" No absent students to call today.",flush=True)
        else:
            print("absent_student else part",flush=True)
            for attendance_id, student_name, phone in absent_students:
                print(f"📞 Calling {student_name} at {phone}...")
                status, _=make_call.make_outbound_call(phone,"student_attendance")
                print(f"Scheduler: Call initiation for {phone} (attendance) status: {status}")
                # cursor.execute("UPDATE attendance SET called = true WHERE id = %s", (student_id,))

        conn.commit()
        cursor.close()
        conn.close()
        start_thread=threading.Thread(target=make_call.retry_worker, args=("attendance",), daemon=True)
        start_thread.start()
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"❌ ERROR in call_absent_students(): {e}", flush=True)

def get_message_from_db(database:str):
    """
    Fetch the appropriate message template from the DB.
    Falls back to default script if no school-specific template is found.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor() 
        if database=="student_attendance":
            cursor.execute("""
                        SELECT template
                        FROM call_script_templates
                        WHERE name = "attendance"
                        LIMIT 1
                    """)
            
    finally:
        row = cursor.fetchone()
        if row:
            template = row
            return template
        cursor.close()
        conn.close()


    

# if __name__ == '__main__':
#     id = insert_call_sessions(
#     '06355026749',
#     '07948516477',
#     '2025-06-08 10:13:11.143816',
#     '81dec6664a0eb915b3ccd509d9cc1968',
#     'inbound'
# )
#     print(f"inserted : {id}")
    # update_call_sessions(
    #     call_session_id='03d9eebf-04be-44f6-b4ef-d940c57243ee',
    #     end_time='2025-06-08T10:25:00',
    #     status='completed'
    # )
