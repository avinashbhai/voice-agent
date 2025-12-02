import base64
import json
import logging
import asyncio
import audioop
import os
import time
from zoneinfo import ZoneInfo
from pydantic import BaseModel
from datetime import datetime
from fastapi import FastAPI, WebSocket, Request, Response, BackgroundTasks
from fastapi.responses import JSONResponse
from threading import Thread
from stt_streaming_sarvam import SarvamSTTStreamHandler
from starlette.websockets import WebSocketDisconnect
from ai_agent import process_transcription,is_repeat_request
from sarvam_tts import synthesize_text
from make_call import make_outbound_call, retry_worker
from DataBase_con import insert_call_sessions, update_call_sessions,call_absent_students,get_message_from_db
from db_connection import get_all_students
from language_detect import normalize_and_detect_language, should_interrupt,split_questions, should_split_questions,has_multiple_gujarati_grammar_words
import schedule
import threading

app = FastAPI()
logging.basicConfig(level=logging.INFO)
cached_greeting = None
def start_scheduler():
    def run_scheduler():
        # 10:00 IST = 04:30 UTC
        time.sleep(5)  # ⏳ Give FastAPI server time to fully initialize

        schedule.every().day.at("14:07").do(call_absent_students)
        print("📅 Scheduler started...")

        while True:
            schedule.run_pending()
            time.sleep(60)

    threading.Thread(target=run_scheduler, daemon=True).start()

async def load_greeting():
    global cached_greeting
    cached_greeting = await synthesize_text(f"Hello", "en-IN")

@app.on_event("startup")
async def startup_event():
    # start_scheduler()
    await load_greeting()

async def new_stt_stream() -> SarvamSTTStreamHandler:
    stt = SarvamSTTStreamHandler()
    await stt.start_stream()
    return stt

async def safe_send(call_session_id, websocket, data: str):
    if websocket.client_state.name != "CONNECTED":
        logging.warning("⚠️ Tried to send data after WebSocket closed. Skipping.")
        await websocket.close()
        call_end_time = datetime.utcnow()
        logging.info(f"------------ call_session_id : {call_session_id}")
        logging.info(f"------------ call_end_time : {call_end_time}")
        update_call_sessions(call_session_id=call_session_id, end_time=call_end_time, status='complated')
        return
    try:
        await websocket.send_text(data)
    except (RuntimeError, WebSocketDisconnect) as e:
        # Connection is closed or closing, so just log and skip sending
        logging.info(f"🛑 WebSocket closed while sending data: {e}")
        call_end_time = datetime.utcnow()
        logging.info(f"------------ call_session_id : {call_session_id}")
        logging.info(f"------------ call_end_time : {call_end_time}")
        update_call_sessions(call_session_id=call_session_id, end_time=call_end_time, status='complated')
        raise
    except Exception as e:
        logging.error(f"❌ Failed to send on WebSocket: {e}")

@app.get("/")
async def root():
    return {"message": "Voicebot AI Agent + WebSocket is running "}

@app.api_route("/exotel/voicebot-webhook", methods=["POST", "GET"])
async def exotel_voicebot_webhook(request: Request):
    logging.info("📥📞📥📞📥📞📥📞📥📞📥📞📥📞 exotel_voicebot_webhook called..........")
    try:
        logging.info('Command on exotel_voicebot_webhook received...')
        
        if request.method == "GET":
            return JSONResponse(content={"message": "Voicebot webhook alive"}, status_code=200)
        if request.method == "POST":
            data = await request.form()
            call_status = data.get("CallStatus") or data.get("Status")
            call_sid = data.get("CallSid")
            phone_number = data.get("From") or data.get("Caller")

        logging.info(f"CallSid: {call_sid}, From: {phone_number}, Status: {call_status}")
        data = await request.form()
        direction = data.get("Direction", "")
        logging.info(f"📞 Call Direction: {direction}")
        logging.info(f"📥 Incoming POST data: {data}")

        xml_response = f"""
            <Response>
                <Say>This is a reminder call from VNSGU. Your exam is at 10 AM tomorrow.</Say>
                <Hangup/>
            </Response>
        """
        return Response(content=xml_response.strip(), media_type="application/xml")

    except Exception as e:
        logging.error(f"Error in exotel_voicebot_webhook: {e}", exc_info=True)
        return JSONResponse(
            content={"error": "Internal server error"},
            status_code=500
        )
def normalize_phone(phone: str):
    return phone.strip()[-10:]

@app.websocket("/stream")
async def stream_handler(websocket: WebSocket):
    await websocket.accept()
    logging.info("🟢 WebSocket connection accepted.")
    call_session_id: str | None = None
    stt = await new_stt_stream()
    stream_sid = None
    bot_is_speaking = False
    last_audio_time = time.time()
    SILENCE_THRESHOLD = 1000
    MIN_CHUNKS_ABOVE_THRESHOLD = 3
    RMS_HISTORY_SIZE = 5
    MIN_SPEAKING_DURATION = 1.0  # seconds
    SPEAKING_GRACE_PERIOD = 0.3 
    user_speaking_start_time = None
    last_above_threshold_time = None
    tts_task = None
    last_ai_text_response = ""
    rms_history = []
    last_user_input_time = time.time()
    awaiting_closure_confirmation = False
    warning_time: float | None = None
    lang_code = 'en-IN'

    async def speak_pcm(pcm_audio: bytes):
        nonlocal bot_is_speaking
        nonlocal last_user_input_time
        nonlocal call_session_id
        bot_is_speaking = True
        logging.info(f"🕒 Current TTS-speak-chunks time: {datetime.utcnow()}")
        try:
            chunk_size = 3200
            for i in range(0, len(pcm_audio), chunk_size):
                chunk = pcm_audio[i:i + chunk_size]
                if len(chunk) < chunk_size:
                    chunk += b'\0' * (chunk_size - len(chunk))
                b64_chunk = base64.b64encode(chunk).decode("ascii")
                await safe_send(call_session_id, websocket, json.dumps({
                    'event': 'media',
                    'stream_sid': stream_sid,
                    'media': {'payload': b64_chunk}
                }))
                chunk_num = (i // chunk_size) + 1
                total_chunks = (len(pcm_audio) + chunk_size - 1) // chunk_size
                logging.info(f"📤 Sent chunk {chunk_num}/{total_chunks}")
                await asyncio.sleep(0.2)
        except asyncio.CancelledError:
            logging.info("🛑 speak_pcm task cancelled.")
        except WebSocketDisconnect:
            logging.info("🛑 WebSocket disconnected during speak_pcm.")
        except Exception as e:
            logging.error(f"❌ Error in speak_pcm: {e}")
        finally:
            bot_is_speaking = False
            last_user_input_time = time.time()

    async def answer(final_transcript,lang_code):
        nonlocal tts_task
        nonlocal bot_is_speaking 
        nonlocal last_ai_text_response
        nonlocal call_session_id
        #call here function to detect language
        logging.info(f"--------------- time before detect gujarati transcript : {datetime.utcnow()} {lang_code}-------------")
        if lang_code == "gu-IN" and has_multiple_gujarati_grammar_words(final_transcript):
            logging.info("Language detected as Gujarati (gu-IN)")
            logging.info(f"--------------- time after detect gujarati transcript : {datetime.utcnow()} -------------")
        else:
            logging.info(f"--------------- time before detect proper transcript : {datetime.utcnow()} -------------")
            final_transcript, lang_code = await normalize_and_detect_language(final_transcript)
            logging.info(f"final_transcript : {final_transcript}")
            logging.info(f"--------------- time after detect proper transcript : {datetime.utcnow()} -------------")

        logging.info(f"final_transcript : {final_transcript}")
        should_interrupt_result = should_interrupt(final_transcript)
        # Decide whether to process user input based on your rule:
        if not (should_interrupt_result is False and bot_is_speaking is True):
            # Cancel previous TTS task if any, before starting new TTS
            if should_interrupt_result and bot_is_speaking and tts_task and not tts_task.done():
                logging.info("🛑 Interrupting current TTS playback due to new user input.")
                tts_task.cancel()
                bot_is_speaking = False
                try:
                    await tts_task
                except asyncio.CancelledError:
                    logging.info("🛑 Previous TTS task cancelled.")

            logging.info(f"🕒 Before Calling process_transcription time : {datetime.utcnow()}")
            if is_repeat_request(final_transcript) and last_ai_text_response:
                if lang_code == 'gu-IN':
                    repeat_msg = "ઠીક છે, હું મારો જવાબ ફરીથી કહીશ."
                elif lang_code == 'hi-IN':
                    repeat_msg = "ठीक है, मैं अपना उत्तर दोहराती हूँ "
                else:
                    repeat_msg = "Okay, I will repeat my answer." 
                final_transcript = repeat_msg + last_ai_text_response
                tts_audio = await synthesize_text(final_transcript, lang_code)
                if tts_audio:
                    if bot_is_speaking and tts_task:
                        tts_task.cancel()
                        bot_is_speaking = False
                    tts_task = asyncio.create_task(speak_pcm(tts_audio))
                    await tts_task
            else:
                logging.info(f"----------------------- Before split question time : {datetime.utcnow()}")
                if await should_split_questions(final_transcript):
                    questions = await split_questions(final_transcript)
                    logging.info(f"-------------------------time after split questions : {datetime.utcnow()}")   
                    for q in questions:
                        response = process_transcription(call_session_id,q, lang_code)
                        logging.info(f"Processing question: {q}")
                        logging.info(f"Response for question: {response}")
                        if response.strip():
                            tts_audio = await synthesize_text(response.strip(), lang_code)
                            if tts_audio:
                                if bot_is_speaking and tts_task:
                                    tts_task.cancel()
                                    bot_is_speaking = False
                                tts_task = asyncio.create_task(speak_pcm(tts_audio))
                                await tts_task
                else:
                    response = process_transcription(call_session_id,final_transcript, lang_code)
                    logging.info(f"Processing transcript: {final_transcript}")
                    logging.info(f"Response for transcript: {response}")
                    if response.strip():
                        tts_audio = await synthesize_text(response.strip(), lang_code)
                        if tts_audio:
                            if bot_is_speaking and tts_task:
                                tts_task.cancel()
                                bot_is_speaking = False
                            tts_task = asyncio.create_task(speak_pcm(tts_audio))
                            await tts_task
                    else:
                        logging.info("🔇 Skipped TTS — empty response.")
                last_ai_text_response = response.strip()

            logging.info(f"🕒 After Getting Response time : {datetime.utcnow()}")

        else:
            logging.info("User spoke short or non-meaningful words; ignoring interruption.")

    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            event_type = message.get("event")

            if event_type == "connected":
                call_start_time = datetime.utcnow()
                if cached_greeting:
                    asyncio.create_task(speak_pcm(cached_greeting))
                    await asyncio.sleep(0.2)
                now = datetime.now(ZoneInfo("Asia/Kolkata"))
                logging.info(f'Now time - {now}')
                hour = now.hour

                if 5 <= hour < 12:
                    greeting = "Good Morning"
                elif 12 <= hour < 17:
                    greeting = "Good Afternoon"
                elif 17 <= hour < 21:
                    greeting = "Good Evening"
                else:
                    greeting = ""
                tts_audio = await synthesize_text(greeting, "en-IN")
                asyncio.create_task(speak_pcm(tts_audio))
                await asyncio.sleep(1)
                continue

            if event_type == "start":
                print("In start event",flush=True)
                stream_sid = message["stream_sid"]
                print("stream_sid:",stream_sid)
                start_payload = message.get("start", {})
                logging.info(f"start_payload : {start_payload}")
                call_sid = start_payload.get('call_sid','')
                phone_number = start_payload.get("from", "unknown")
                bot_number = start_payload.get("to", "unknown")
                logging.info(f"call_start_time : {call_start_time}")
                logging.info(f"call_sid : {call_sid}")
                logging.info(f"------------------- phone number : {phone_number} ------------")
                custom_params = start_payload.get("custom_parameters", {})
                is_outbound = False
                if custom_params:
                    key = list(custom_params.keys())[0]
                    parts = key.split("|")
                    if parts:
                        call_type = parts[0]  # e.g., 'outbound'
                    if len(parts) > 1:
                        database = parts[1] 

                    logging.info(f"📞 Call from: {phone_number}, Outbound: {is_outbound}, DB: {database}")
                call_type = 'outbound' if is_outbound else 'inbound'
                logging.info(f"call_type : {call_type}")
                if is_outbound:
                    print("in is_outbound",flush=True)
                    # Fetch the message from DB
                    result = get_message_from_db(phone_number, database)
                    logging.info(f"🧾 DB fetch result: {result}")
                    # print("result:",result,flush=True)
                    if result:
                        name, lang, message_txt = result
                        logging.info(f"🎙️ Speaking message for {name}: {message_txt}")
                        lang_code = "gu-IN" if lang == "gu" else "en-IN"
                        logging.info("✅ Speaking fallback message")
                        tts_audio = await synthesize_text(message_txt,lang_code)
                        if bot_is_speaking and tts_task is not None:
                            tts_task.cancel()
                            bot_is_speaking = False
                        tts_task = asyncio.create_task(speak_pcm(tts_audio))
                    else:
                        print('lets test....',flush=True)
                        fallback_msg = "Sorry, we could not find your information."
                        if bot_is_speaking and tts_task is not None:
                            tts_task.cancel()
                            bot_is_speaking = False
                        tts_audio = await synthesize_text(fallback_msg, "en-IN")
                        tts_task = asyncio.create_task(speak_pcm(tts_audio))
                else:
                    # Inbound greeting
                    print("else part")
                    fallback_msg = "How can I help you Today?"
                    tts_audio = await synthesize_text(fallback_msg, "en-IN")
                    asyncio.create_task(speak_pcm(tts_audio))

                call_session_id = insert_call_sessions(user_phone=phone_number,bot_phone=bot_number,start_time=call_start_time,call_sid=call_sid,direction=call_type)
                continue


            if event_type == "media":
                pcm = base64.b64decode(message["media"]["payload"])
                # energy = audioop.rms(pcm, 2)
                # logging.info(f"chunk pass size : {energy}")

                def update_rms(pcm_chunk):
                    rms = audioop.rms(pcm_chunk, 2)
                    rms_history.append(rms)
                    if len(rms_history) > RMS_HISTORY_SIZE:
                        rms_history.pop(0)
                    return rms_history

                # On each audio chunk in your event loop:
                rms_history = update_rms(pcm)

                now = time.time()
                num_above_threshold = sum(r > SILENCE_THRESHOLD for r in rms_history)

                if len(rms_history) == RMS_HISTORY_SIZE and num_above_threshold >= MIN_CHUNKS_ABOVE_THRESHOLD:
                    last_above_threshold_time = now
                    if user_speaking_start_time is None:
                        user_speaking_start_time = now
                else:
                    # If energy below threshold but within grace period, keep speaking session
                    if last_above_threshold_time and (now - last_above_threshold_time) < SPEAKING_GRACE_PERIOD:
                        pass
                    else:
                        user_speaking_start_time = None
                        last_above_threshold_time = None

                if user_speaking_start_time:
                    speaking_duration = now - user_speaking_start_time
                    if speaking_duration >= MIN_SPEAKING_DURATION:
                        # User speaking long enough — consider interrupting TTS
                        if bot_is_speaking and tts_task and not tts_task.done():
                            logging.info("🛑 Interrupting TTS due to sustained user speech.")
                            tts_task.cancel()
                            bot_is_speaking = False
                            try:
                                await tts_task
                            except asyncio.CancelledError:
                                logging.info("🛑 TTS playback cancelled successfully.")

                await stt.send_audio_chunk(pcm)

                fallback_text = ""
                try:
                    while True:
                        txt, is_final, lang_code = await asyncio.wait_for(stt.get_transcript(), timeout=0.01)
                        if not txt and not is_final:
                            continue
                        logging.info("🗣 Live transcript: %s (is_final=%s)", txt, is_final)
                        if is_final and txt:
                            asyncio.create_task(answer(txt,lang_code))
                            await stt.reset()
                        else:
                            fallback_text = txt
                except asyncio.TimeoutError:
                    pass

                if fallback_text and (time.time() - last_audio_time > SILENCE_THRESHOLD):
                    logging.warning("⏱️ Silence timeout reached. Using fallback partial transcript.")
                    asyncio.create_task(answer(fallback_text,lang_code))
                    await stt.reset()

                if not bot_is_speaking and not awaiting_closure_confirmation and (time.time() - last_user_input_time > 10):
                    if lang_code == 'gu-IN':
                        warning_text = "જો તમારી પાસે વધુ કોઈ પ્રશ્નો ન હોય, તો કૉલ ટૂંક સમયમાં સમાપ્ત થશે."
                    elif lang_code == 'hi-IN':
                        warning_text = "यदि आपके पास कोई और प्रश्न नहीं है, तो कॉल जल्द ही समाप्त हो जाएगी।"
                    else:
                        warning_text = "If you don't have any more questions, the call will end soon."
                        lang_code = 'en-IN'

                    awaiting_closure_confirmation = True
                    warning_time = time.time()
                    if bot_is_speaking and tts_task is not None:
                        tts_task.cancel()
                        bot_is_speaking = False
                    tts_audio = await synthesize_text(warning_text, lang_code)
                    tts_task = asyncio.create_task(speak_pcm(tts_audio))

                if awaiting_closure_confirmation and warning_time:
                    time_since_warning = time.time() - warning_time
                    time_since_last_input = time.time() - last_user_input_time

                    if time_since_warning > 10 and time_since_last_input > 20:
                        if lang_code == 'gu-IN':
                            cutcall_text = "ઠીક છે, હું હવે કૉલ સમાપ્ત કરું છું. તમારા સમય માટે આભાર!"
                        elif lang_code == 'hi-IN':
                            cutcall_text = "ठीक है, अब मैं कॉल समाप्त कर रही हूँ। आपके समय के लिए धन्यवाद!"
                        else:
                            cutcall_text = "Okay, I'm ending the call now. Thank you for your time!"
                            lang_code = 'en-IN'
                        if bot_is_speaking and tts_task is not None:
                            tts_task.cancel()
                            bot_is_speaking = False
                        warning_time = None
                        last_user_input_time = time.time()
                        tts_audio = await synthesize_text(cutcall_text, lang_code)
                        tts_task = asyncio.create_task(speak_pcm(tts_audio))
                        await asyncio.sleep(4)
                        if websocket.client_state.name == "CONNECTED":
                            call_end_time = datetime.utcnow()
                            logging.info(f"web------------ call_session_id : {call_session_id}")
                            logging.info(f"------------ call_end_time : {call_end_time}")
                            if call_session_id is not None:
                                update_call_sessions(call_session_id=call_session_id, end_time=call_end_time, status='complated')
                            else:
                                logging.warning("No call session id provided for update.")
                            await websocket.close()
                            return


            if event_type == "stop":
                logging.info("🛑 Call ended.")
                break

    except WebSocketDisconnect:
        logging.info("🛑 WebSocket disconnected.")
        call_end_time = datetime.utcnow()
        logging.info(f"------------ call_session_id : {call_session_id}")
        logging.info(f"------------ call_end_time : {call_end_time}")
        assert call_session_id is not None, "call_session_id is None"
        update_call_sessions(call_session_id=call_session_id, end_time=call_end_time, status='complated')
        raise
    except Exception as e:
        logging.error(f"WebSocket failure: {e}")
    finally:
        # Cleanup code here
        await stt.close_stream()
        logging.info("Connection closed.")
        # Check if websocket is still open before closing
        try:
            if websocket.client_state.name == "CONNECTED":
                await websocket.close()
                call_end_time = datetime.utcnow()
                logging.info(f"------------ call_session_id : {call_session_id}")
                logging.info(f"------------ call_end_time : {call_end_time}")
                if call_session_id is not None:
                    update_call_sessions(call_session_id=call_session_id, end_time=call_end_time, status='complated')
                else:
                    logging.warning("No call session id provided for update.")
        except RuntimeError as e:
            logging.warning(f"WebSocket close skipped: {e}")
        except Exception as e:
            logging.error(f"Unexpected error closing websocket: {e}")

class CallRequest(BaseModel):
    phone_number: str
    database: str

@app.post("/make-outbound-call")
def call_user(req: CallRequest):
    status_code, response = make_outbound_call(req.phone_number, req.database)
    Thread(target=retry_worker, args=(req.database,)).start()
    return {"status": status_code, "response": response}

def call_and_log(phone_number: str, database: str):
    status_code, response = make_outbound_call(phone_number, database)
    logging.info(f"📞 Call response for {phone_number}: {status_code}, {response}")
    return status_code, response

async def call_with_delay(students, database):
    for student in students:
        phone_number = student["phone_number"]
        if phone_number:
            logging.info(f" Calling {student['name']} at {phone_number}")
            call_and_log(phone_number, database)
            await asyncio.sleep(10)

def start_bulk_call_task(students, database_name):
    asyncio.run(call_with_delay(students, database_name))

@app.post("/bulk-call-from-db")
def bulk_call_from_db(background_tasks: BackgroundTasks, database_name: str = "No-DB"):
    try:
        students = get_all_students(database_name)
        background_tasks.add_task(start_bulk_call_task, students, database_name)
        logging.info(f"📞 Started bulk calling {len(students)} students with 10-second gap.")
        return {"message": f"📞 Started bulk calling {len(students)} students with 10-second gap."}
    except Exception as e:
        logging.error(f"❌ Error in bulk_call_from_db: {e}")
        return JSONResponse(content={"error": str(e)}, status_code=500)
    
@app.post("/call-absent-students")
def call_absent_students_endpoint():
    logging.info("call absent...")
    try:
        # make_outbound_call("6355026749","attendance")
        call_absent_students()
        return {"message": "📞 Calling absent students now..."}
    except Exception as e:
        return JSONResponse(content={"error": str(e)}, status_code=500)