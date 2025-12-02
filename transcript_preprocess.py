import openai
import os
import json
import logging
from typing import Any

openai.api_key = os.getenv("OPENAI_API_KEY")  # Make sure this is set

async def split_into_questions(transcript: str) -> list[str]:
    prompt = f"""
your goal is to Break the transcript into individual questions only if transcript is containing more than one question. Don't ever translate the transcript.If it is a single question then return it as-is without any modification.
strict Rule : Return them in a plain JSON array. No explanation.
Input: "{transcript}"
"""
    try:
        response: Any = await openai.ChatCompletion.acreate(
            model="gpt-4-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        content = response.choices[0].message["content"]
        questions = json.loads(content)
        return questions
    except Exception as e:
        logging.error(f"❌ Failed to split questions: {e}")
        return [transcript]  # fallback to original
    

async def normalize_and_detect_language(transcript: str) -> tuple[str, str]:
    prompt = f"""
You are a language detector and translator(only if respective instruction matches).

Instructions:
1. If the sentence is in English, return it as-is with language code "en-IN".
2. If the sentence is written in Gujarati script, but if whole sentence is phonetically represents English words, please convert it back to proper English and return it with language code "en-IN".
3. If the sentence is not written in Gujarati Hindi or English script, translate it back to proper English and return it with language code "en-IN".
4. If the sentence is written in Gujarati script, and it is phonetically represents Gujarati words then return it as-is with language code "gu-IN".
5. If the sentence is written in Hindi script, and it is phonetically represents Hindi words then return it as-is with language code "hi-IN".
6. If it is in any other language, translate it to English and return "en-IN".

strictly Return the result in this exact JSON format:
{{
  "transcript": "<final_transcript>",
  "lang_code": "<lang_code>"
}}

Sentence: "{transcript}"
"""

    try:
        response: Any = await openai.ChatCompletion.acreate(
            model="gpt-4-turbo",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0
        )
        content = response.choices[0].message["content"]
        logging.info(f"🧠 GPT language detection output: {content}")
        
        result = json.loads(content)
        return result["transcript"], result["lang_code"]

    except Exception as e:
        logging.error(f"❌ GPT language detection/translation failed: {e}")
        return transcript, "en-IN"  # Fallback
