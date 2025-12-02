import openai
import os
import json
import logging
import re
from typing import Any

openai.api_key = os.getenv("OPENAI_API_KEY")  # Make sure this is set


gujarati_grammar_words = {
    # Question words
    "કોણ", "શું", "ક્યાં", "કેવી રીતે", "કેવી", "રીતે", "કેમ", "ક્યારે", "કેવું", "કયું", "કેમથી", "ક્યાંથી", "કયા", "કઈ", "કઈ રીતે",

    # Pronouns
    "હું", "તમે", "તારું", "મારું", "મને", "તારું", "તને", "આ", "એ", "તે", "એમણે", "આમ", "તેમ", "તેમને", "ખુદ",

    # Helping verbs
    "છે", "છું", "હતા", "હતી", "હય", "હશે", "થઈ", "થશે", "થતું", "થતું હતું", "થવાનું", "રહેવું", "રહ્યા", "જતાં", "ગયા",

    # Particles and auxiliaries
    "ના", "ની", "નાથી", "પર", "માટે", "વિશે", "નીચે", "થી", "જ", "પણ", "અને", "કે", "જો", "નહીં", "નહિં", "જેમ", "જેથી", "જેમ કે",

    # Others commonly used in school questions
    "ફી", "અરજી", "ફોર્મ", "પ્રવેશ", "પરીક્ષા", "પરિણામ", "અભ્યાસક્રમ", "વિદ્યાર્થી", "શાળા", "વિદ્યાલય", "યુનિવર્સિટી", "શિષ્યવૃત્તિ", "અધિકૃત", "માહિતી"
}


def has_multiple_gujarati_grammar_words(text: str) -> bool:
    # Normalize and split input text into words
    normalized = text.replace("\n", " ").strip()

    # Match substrings from set
    matched = [phrase for phrase in gujarati_grammar_words if phrase in normalized]

    logging.info(f"🧾 Matched Gujarati grammar phrases: {matched}")

    return len(matched) > 1


async def normalize_and_detect_language(transcript: str) -> tuple[str, str]:
    prompt = f"""

You are a strict language detector for Indian conversational AI.    

RULES:(strict rules)
1. Do not translate Gujarati questions that even include few English words — **only convert in english if the entire sentence sounds like English** not otherwise.
1. If the sentence is in **English** and grammatically correct, return it unchanged with lang_code 'en-IN'.
2. If the sentence is in **Gujarati script** and forms valid Gujarati (even if it contains English names like "Podar International School"), return it unchanged with lang_code 'gu-IN'.
3. If the sentence is in **Hindi script** and forms valid Hindi, return it unchanged with lang_code 'hi-IN'.
4. If the sentence is in Gujarati script but **phonetically spells English** (like "વ્હટ ઇઝ યોર નેમ"), translate it into English and return 'en-IN'.

6. If the script is unknown, or not Gujarati/Hindi/English, translate it to English and return 'en-IN'.

Respond in strict JSON only. Do not explain.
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
        
        result = json.loads(content)
        return result["transcript"], result["lang_code"]

    except Exception as e:
        logging.error(f"❌ GPT language detection/translation failed: {e}")
        return transcript, "en-IN"  # Fallback
 

meaningful_words = {
    # Yes/No + basic short answers
    "yes", "no", "yeah", "nah", "હા", "ના", "हाँ", "नहीं",
    # Question words
    "what", "why", "how", "when", "where", "who",
    "શું", "કેવી રીતે", "ક્યારે", "કોણ",
    "क्या", "कैसे", "कब", "कौन",
}

repeat_request_phrases = {
    "repeat", "say again", "please repeat", "once more", "phir se bolo", "pachhi thi",
    "ફરીથી કહો", "ફરીથી બોલો", "ફરીથી સાંભળાવો",
    "ફરી", "પછીથી", "ફરીથી",
    "फिर से कहो", "फिर से बोलो", "दोहराएं", "एक बार फिर",
}

non_interrupt_phrases = {
    "thank you", "thanks", "super good", "very good", "great", "awesome",
    "સુપર્બ", "ખુબ સારું", "બહુ સારુ",
    "बहुत अच्छा", "शुभकामनाएं", "धन्यवाद",
    
    # Short fillers that often mean user wants to talk or interrupt
    "hmm", "ah", "oh", "okay", "ok", "achha", "accha",
    "ઓકે", "અચ્છા", "ઓહ",
}

def should_interrupt(transcript: str) -> bool:
    normalized = transcript.strip().lower()
    normalized = re.sub(r"[^\w\s]", "", normalized)

    words = normalized.split()
    if len(words) > 2:
        # Longer utterance = interrupt always
        return True

    # If any word is in meaningful_words, interrupt
    for w in words:
        if w in meaningful_words:
            return True
    
    # If full phrase matches non-interrupt phrases (e.g. thank you), no interrupt
    if normalized in non_interrupt_phrases:
        return False

    # If full phrase matches repeat request, interrupt (user wants repeat)
    if any(phrase in normalized for phrase in repeat_request_phrases):
        return True

    # Else no interrupt
    return False


async def should_split_questions(transcript: str) -> bool:
    return transcript.count("?") >= 2 or any(
        token in transcript.lower() for token in [" and ", "અને", "और", "aur", "ane"]
    )


async def split_questions(transcript: str) -> list[str]:
    # Case 1: Split by question marks
    if transcript.count("?") >= 2:
        parts = re.split(r'\?\s*', transcript)
        return [part.strip() + '?' for part in parts if part.strip()]

    # Case 2: Use GPT if suspicious join words are present
    if any(token in transcript.lower() for token in [" and ", "અને", "और", "aur", "ane"]):
        prompt = f"""
You are a question separator. A user might ask two questions joined in one sentence.

Task: Check if the following sentence contains two different questions. 
If yes, split them clearly and return in a JSON array.

Return JSON format like:
["<question1>", "<question2>"]

If it is only one question, return:
["<full question>"]

Sentence:
\"{transcript}\"
"""

        try:
            response = await openai.ChatCompletion.acreate(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0,
            )
            content = response.choices[0].message["content"].strip()
            logging.info(f"🧠 GPT Question Split Output: {content}")
            questions = json.loads(content)
            return [q.strip() for q in questions if q.strip()]
        except Exception as e:
            logging.error(f"❌ Error in split_questions GPT logic: {e}")
            return [transcript]

    # Default fallback
    return [transcript]