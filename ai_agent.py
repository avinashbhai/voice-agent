import os
import openai
import logging
import json
from pinecone import Pinecone
from typing import Any, cast, TypedDict
from difflib import SequenceMatcher
from dotenv import load_dotenv
from typing import Any
import faiss
import pickle
import numpy as np
from datetime import datetime
from DataBase_con import insert_faq_interaction

load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")
pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
index_name = os.getenv("PINECONE_INDEX_NAME")
namespace = os.getenv("PINECONE_NAMESPACE")
if not index_name:
    raise ValueError("PINECONE_INDEX_NAME environment variable is missing or empty")
index = pc.Index(index_name)
try:
   
    try:
        cpu_index = faiss.read_index("faiss_index.bin")
    except Exception as e:
        logging.error(f":x: Failed to load FAISS index: {e}")
    with open("faiss_metadata.pkl", "rb") as f:
        faiss_metadata = pickle.load(f)
except Exception as e:
    faiss_index = None
    faiss_metadata = {}

def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a.strip().lower(), b.strip().lower()).ratio()

def get_best_match(matches, transcript: str, lang_code: str = "en-IN"):
    best = None
    best_score = 0
    min_combo_threshold = 0.8  
    normalized_lang = lang_code.split("-")[0].lower()
    for match in matches:
        meta = match.get("metadata", {})
        meta_lang = meta.get("language", "").lower()
        if normalized_lang not in meta_lang:
            continue
        q = meta.get("question", "")
        vector_score = match["score"]
        text_similarity = similarity(transcript, q)
        combined = vector_score * text_similarity
        
        
        if combined > best_score and combined > 0.8:  
            best_score = combined
            best = match
    
    if best_score < min_combo_threshold:
        return None, None
    return best, best_score

def process_transcription(call_session_id, transcript: str, lang_code: str = "en-IN", memory: list[dict] = []) -> str:
    logging.info(f"🕒 In process_transcription language: {lang_code}")
    try:
        logging.info(f"🕒 Current process_transcription Time: {datetime.utcnow()}")
        
        embedding_response = openai.Embedding.create(input=transcript, model="text-embedding-3-large")
        embed = np.array(embedding_response["data"][0]["embedding"]).astype("float32").reshape(1, -1) # type: ignore

        
        if cpu_index:
            D, I = cpu_index.search(embed, 10)
            filtered_results = []
            normalized_lang = lang_code.split("-")[0].lower()
            for dist, idx in zip(D[0], I[0]):
                if idx == -1:
                    continue
                meta = faiss_metadata.get(idx, {})
                score = 1 / (1 + dist)
                meta_lang = meta.get("lang", "").lower()
                meta_intent = meta.get("intent", "")
                logging.info(f"🕒 In Meta language: {lang_code}")
                q_text = meta.get("question", "")
                
                if normalized_lang in meta_lang:
                    filtered_results.append((score, meta))
            
            if filtered_results:
                best = max(filtered_results, key=lambda x: x[0])
                print("best=",best)
                if best[0] >= 0.45:  # Apply stricter FAISS filter
                    logging.info(f":white_tick: FAISS filtered best score: {best[0]:.4f} | Q: {best[1]['question']}")
                    logging.info(f":white_tick: FAISS filtered best score: {best[0]:.4f} | Q: {best[1]['answer']}")
                    logging.info(f"🕒 In Condition: {lang_code}")
                    logging.info(f"🕒 AI Return Time : {datetime.utcnow()}")
                    best_score = best[0]
                    answer = best[1]["answer"]
                    print("Your answer=",answer)
                    print(f"call_session_id : {call_session_id}, transcript: {transcript}, best_match: {answer}, best_score{best_score}")
                    # insert_faq_interaction(call_session_id, transcript, answer, best_score)
                    return answer
                else:
                    logging.warning(f":warning: FAISS score too low ({best[0]:.4f}) → skipping.")
        pinecone_result = index.query(
            vector=embed.flatten().tolist(),
            top_k=1,
            include_metadata=True,
            namespace=namespace
        )
        if hasattr(pinecone_result, "matches"):
            matches = getattr(pinecone_result, "matches", [])
        else:
            matches = []
        best_match, best_score = get_best_match(matches, transcript, lang_code)
        
        if best_match and best_match.get("metadata", {}).get("answer"):
            answer = best_match["metadata"]["answer"]
            print(f"call_session_id : {call_session_id}, transcript: {transcript}, best_match: {answer}, best_score{best_score}")
            # insert_faq_interaction(call_session_id, transcript, best_match["metadata"]["answer"], best_score)
            return best_match["metadata"]["answer"]
        answer = {
            "gu-IN": "માફ કરો, મને ચોક્કસ જવાબ મળ્યો નથી.",
            "en-IN": "I'm sorry, I couldn't find an exact answer.",
        }.get(lang_code, "Sorry, I couldn't find an answer.")
        best_score = 0
        print(f"call_session_id : {call_session_id}, transcript: {transcript}, best_match: {answer}, best_score : {best_score}")
        return answer
    except Exception as e:
        return "Please try again later."

def is_repeat_request(user_input: str) -> bool:
    prompt = f"""
    You are an intelligent voice assistant. Your task is to detect whether the user is asking you to repeat the previous answer, regardless of the language (English, Hindi, Gujarati etc.).

    Respond only with true or false.
    Now analyze:
    "{user_input}"
    """

    try:
        
        response: Any = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        reply = response["choices"][0]["message"]["content"].strip().lower()
        return "true" in reply
    except Exception as e:
        print(f"⚠️ GPT fallback check failed: {e}")
        return False
    
class ChatChoice(TypedDict):
    message: dict
class ChatResponse(TypedDict):
    choices: list[ChatChoice]
def detect_difficulty(transcript: str, lang_code: str = "en-IN") -> dict:
    if lang_code == "gu":
       prompt = f"""
            તમે એક શાળાની એઆઈ સહાયક છો. તમારું કાર્ય એ છે કે માતા-પિતા તેમના બાળકના વિષય સંબંધી પ્રશ્નો વિશે કંઈક જણાવે છે કે નહીં તે શોધવું.
            આ વાક્ય પરથી નીચેની માહિતી આપો:
            1. શું માતા-પિતા કોઈ મુશ્કેલી જણાવી રહ્યા છે?
            2. કયો વિષય ઉલ્લેખમાં આવ્યો છે?
            તમારું ઉત્તર આ ચોક્કસ JSON ફોર્મેટમાં આપો:
            {{
            "issue_detected": true/false,
            "subject": "વિષયનું_નામ_અથવા_null"
            }}
            હિંચો: જો issue_detected false હોય, તો subject હંમેશા null હોવો જોઈએ.
            Examples:
            - "મારું બાળક અંગ્રેજીમાં મુશ્કેલી અનુભવી રહ્યું છે." → {{"issue_detected": true, "subject": "અંગ્રેજી"}}
            - "બધું સારું ચાલી રહ્યું છે." → {{"issue_detected": false, "subject": null}}
            - "તે ગણિત અને વિજ્ઞાનમાં કમજોર છે." → {{"issue_detected": true, "subject": "ગણિત, વિજ્ઞાન"}}
            હવે આ વાક્યનું વિશ્લેષણ કરો:
            "{transcript}"
        """
    else:
        prompt = f"""
            You are an AI assistant in a school voicebot system. Your job is to detect whether a parent is expressing concern or difficulty related to a school subject for their child.
            From the given sentence, extract:
            1. Whether the parent is reporting a problem.
            2. The name of the subject (if mentioned).
            Return your response in this exact JSON format:
            {{
            "issue_detected": true/false,
            "subject": "subject_name_or_null"
            }}
            Note: If issue_detected is false, subject must always be null.
            Examples:
            - "My child is facing difficulty in English." → {{"issue_detected": true, "subject": "English"}}
            - "Everything is going well." → {{"issue_detected": false, "subject": null}}
            - "He is not doing well in math and science." → {{"issue_detected": true, "subject": "Math, Science"}}
            Now analyze this sentence:
            "{transcript}"
            """
    try:
        response_raw = openai.ChatCompletion.create(
            model="gpt-4-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )
        response: ChatResponse = cast(ChatResponse, response_raw)
        content = response['choices'][0]['message']['content'].strip()
        result = json.loads(content)
        if not result.get("issue_detected"):
            result["subject"] = None
        return result
    except Exception as e:
        print(":x: Error in GPT-4:", e)
        return {"issue_detected": False, "subject": None}
    
if __name__=='__main__':
    process_transcription('asdjbsuifiuf',"does podar give medicine?",'en-IN')
    
