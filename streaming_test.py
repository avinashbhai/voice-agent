import asyncio
import websockets
import base64
import json
import pyaudio
import audioop
from datetime import datetime,timezone

CHUNK = 3200
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 8000

async def play_pcm_audio(pcm_bytes):
    audio = pyaudio.PyAudio()
    stream = audio.open(format=FORMAT, channels=CHANNELS, rate=RATE, output=True)
    stream.write(pcm_bytes)
    stream.stop_stream()
    stream.close()
    audio.terminate()

async def send_and_receive_audio():
    uri = "ws://localhost:10000/stream"
    async with websockets.connect(uri) as ws:
        print("✅ Connected to local WebSocket")

        # Send "connected" and "start"
        await ws.send(json.dumps({"event": "connected", "version": "1.0"}))
        await ws.send(json.dumps({
            "event": "start",
            "stream_sid": "test_stream",
            # "start": {"from": "+919726640019"}
            "start": {"from": "09327816890", "call_sid": "81dec6664a0eb915b3ccd509d9cc1968", "to":"07948516477"}
        }))

        await asyncio.sleep(0.1)

        audio = pyaudio.PyAudio()
        mic_stream = audio.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)

        print("🎙️ Start speaking... (Press Ctrl+C to stop)")

        async def mic_sender():
            while True:
                chunk = mic_stream.read(CHUNK, exception_on_overflow=False)
                rms = audioop.rms(chunk, 2)
                print(f"{datetime.now(timezone.utc)} Chunk energy: {rms}")
                b64_audio = base64.b64encode(chunk).decode("utf-8")
                await ws.send(json.dumps({
                    "event": "media",
                    "stream_sid": "test_stream",
                    "media": {"payload": b64_audio}
                }))
                await asyncio.sleep(0.1)

        async def bot_audio_receiver():
            while True:
                message = await ws.recv()
                try:
                    msg = json.loads(message)
                except Exception:
                    continue
                if msg.get("event") == "media" and "media" in msg:
                    b64_chunk = msg["media"]["payload"]
                    pcm_bytes = base64.b64decode(b64_chunk)
                    # Play the PCM chunk immediately
                    await play_pcm_audio(pcm_bytes)
                elif msg.get("event") == "stop":
                    break

        # Run both tasks concurrently
        await asyncio.gather(mic_sender(), bot_audio_receiver())

        mic_stream.stop_stream()
        mic_stream.close()
        audio.terminate()

asyncio.run(send_and_receive_audio())