# AI Voice Agent for Gujarati + English (Exotel + Google + OpenAI)

## Setup

- Enable Google Speech-to-Text and Text-to-Speech APIs
- Set up Pinecone, OpenAI, Exotel accounts
- Configure `.env` file
- Install dependencies:

pip install -r requirements.txt

uvicorn exotel_webhook:app --reload --host 0.0.0.0 --port 8000


/ai_voice_agent_project
│
├── app.py                     → Main FastAPI app
├── exotel_webhook.py          → Webhook to handle Exotel calls
├── pinecone_setup.py          → Script to load knowledge base into Pinecone
├── google_speech.py           → Google STT functions
├── google_tts.py              → Google TTS functions
├── openai_rag.py              → OpenAI + LangChain RAG pipeline
├── .env                       → API keys and configs (DO NOT COMMIT)
├── .gitignore                 → Ignore sensitive files
├── requirements.txt           → Python dependencies
├── README.md                  → Project instructions
├── /data
│   └── knowledge_base.csv     → University Q&A data
├── /audio
│   ├── input.wav
│   └── output.mp3
