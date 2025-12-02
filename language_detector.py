import os
import json
from typing import Generator
import fasttext  # For language detection using fastText model
import logging
import urllib.request
import openai
from typing import Any
from dotenv import load_dotenv

# Print a message to indicate the script has started
print("✅ Script started")

# Define the path for the fastText language identification model and its URL
MODEL_PATH = "lid.176.bin"
MODEL_URL = "https://dl.fbaipublicfiles.com/fasttext/supervised-models/lid.176.bin"

# Set the OpenAI API key from environment variables
# openai.api_key = os.getenv("OPENAI_API_KEY") 
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")# Define a list of hints or keywords that are commonly found in Gujarati language input
GUJARATI_HINTS = [
    # Gujarati-specific hints (list of Gujarati words and phrases commonly used in context)
    "kem", "chu", "tame", "sharu", "avashyak", "mate", "maru", "tamaro", "mane", "pan", "su", "chho", "kai", "kharekhar",
    "bhai", "ben", "vadhu", "chhelle", "soche", "vidyalay", "school", "college", "tamey", "athi", "che", "bijo", "ekdam",
    "sachu", "karyakram", "prakriya", "vivaran", "darek", "mahiti", "abhyas", "patra", "margdarshan", "sambhavit", "saathe",
    "padatar", "karvu", "suchi", "karan", "karavvu", "grahan", "tamne", "kaj", "vakhte", "kyare", "kyathi", "kariye",
    "pravesh", "chelli", "tarikh", "shu", "abhyaskramni", "fee", "ketli", "pariksha", "samaaypatrak", "kya", "jovi","avashyakta",
    "adhikrut", "website", "avashyaktao", "snatakma", "ochama", "ochamaochha", "manya", "score", "shishyavrutti", "arji",
    "kevi", "rite", "vidhyarthi", "portal", "sampark", "number", "hostel", "suvidha", "university", "chhokra", "chhokriyo","parinam","hai",
    "abhyaskram", "upalabdh", "karyakramo", "offer", "parinam", "jaher", "dastavejo", "submit", "online", "joie", "shaku","nathi","dastavej","jhilli","sukhe",
    "kari", "saku", "chhutchhat", "maryada", "antim", "tapashi", "parikshana", "form", "portalma", "lagu", "pramanpatra","samay patrak","suvidha","kya","hu","KV","Ritesh","vah","Puche"
    ,"upload", "mulyankan", "prakriyani", "arjdar", "registration", "fee structure", "pravesh prakriya", "jama", "shreni","parinaam","suvidha","uplabdh","Nahin","check","kacheri","sampark","mate","kevi","rite","pariksha",
    "sthan", "kendra", "pardarshita", "soche", "thase","hostel","vah","shishyavartti","arji","karishu","kya",
    "પરિણામો","હોસ્ટેલ","પ્રવેશ", "માટે", "ની", "છેલ્લી", "તારીખ", "શું", "અભ્યાસક્રમ", "ફી", "કેટલી", "છે","છે", "હું", "પરીક્ષા","પરિણામ","સુવિધા","ઉપલબ્ધ","નહીં","છે","હું","શિષ્યવૃત્તિ","માટે","અરજી","કરીશું","કેવી","રીતે","હું","દસ્તાવેજ","કેવી","રીતે","હું","આવશ્યકતા","શુંછે","છેલ્લી","શુંછે","છે",
    "સમયપત્રક", "ક્યાં", "જોઈ", "શકું", "આવશ્યકતાઓ", "અરજી", "કેવી", "રીતે", "સંપર્ક", "નમ્બર", "હોસ્ટેલ", "સુવિધા","કચેરીનો","સંપર્ક","પરીક્ષા","સમયપત્રક","ક્યાં","સુવિધા","નહીં","કઈ",
    "ઉપલબ્ધ", "નહીં", "પરિણામો", "જાહેર", "દસ્તાવેજો", "સબમિટ", "કેમ", "છું", "તમે", "શરૂ", "આવશ્યક", "મારું",
    "તમારું", "મને", "પણ", "છો", "કઈ", "ખરેખર", "ભાઈ", "બહેન", "વધુ", "વિચારે", "વિદ્યાલય", "સ્કૂલ", "કૉલેજ",
    "અથવા", "બીજો", "એકદમ", "સાચું", "વિગત", "દરેક", "માહિતી", "પત્ર", "માર્ગદર્શન", "સંભવિત", "સાથે", "પદતર",
    "કરવું", "યાદી", "કારણ", "કરાવવું", "ગ્રહણ", "તમને", "કામ", "વખતે", "ક્યારેય", "ક્યાંથી", "કરીએ", "અધિકૃત",
    "વેબસાઇટ", "સ્નાતકમાં", "ઓછામાં", "ઓછામાંઓછા", "માન્ય", "સ્કોર", "વિદ્યાર્થી", "પોર્ટલ", "યુનિવર્સિટી",
    "છોકરા", "છોકરીઓ", "કાર્યક્રમો", "ઓફર", "ઑનલાઈન", "જોઈ", "સકું", "છૂટછાટ", "મર્યાદા", "અંતિમ", "તપાશી",
    "પરીક્ષાના", "ફોર્મ", "પોર્ટલમાં", "લાગુ", "પ્રમાણપત્ર", "અપલોડ", "મૂલ્યાંકન", "પ્રક્રિયાની", "અરજદાર",
    "રજીસ્ટ્રેશન", "ફી સ્ટ્રક્ચર", "પ્રવેશ પ્રક્રિયા", "જમા", "શ્રેણી", "સ્થાન", "કેન્દ્ર", "પારદર્શિતા", "શું"," છે","થશે"
]

# Set up basic logging
logging.basicConfig(level=logging.INFO)

# Function to download the fastText language model if not already downloaded
def download_model_if_needed():
    if not os.path.exists(MODEL_PATH):
        logging.info("📦 Downloading fastText model...")
        try:
            # Download the model from the URL
            urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
            logging.info("✅ fastText model downloaded.")
        except Exception as e:
            logging.error(f"❌ Model download failed: {e}")
            raise RuntimeError("Cannot continue without fastText model.")

# Download the model if needed
download_model_if_needed()

# Load the fastText language detection model
fasttext_model = fasttext.load_model(MODEL_PATH)

# Function to normalize text using GPT-based rules
def normalize_text_with_gpt(text):
    """
    Normalizes text to ensure it follows the correct script for the language.
    Uses GPT-4 for strict script normalization, not translation.
    
    Args:
        text (str): The text that needs normalization.

    Returns:
        str: The normalized text in the correct script (either Gujarati or English).
    """
    # System message for GPT-4 instructing it to normalize text based on rules
    system_message = {
        "role": "system",
        "content": (
            "You are a strict language normalizer.\n"
            "Your ONLY job is to fix broken scripts.\n"
            "- If the input is already clean English, return it unchanged.\n"
            "- If the input is already clean hindi, return it unchanged.\n"
            "- If the input is already clean Gujarati or one or more Gujarati words, return it unchanged.\n"
            "STRICT RULES:\n"
            "🔴 if the input is not in gujarati, hindi, or english language then only translate that input from any language to the english language and return.\n"
            "🔴 DO NOT translate from English to Gujarati or Gujarati to English.\n"
            "🔴 DO NOT translate from English to Gujarati or Gujarati to English.\n"
            "🔴 DO NOT translate from hindi to Gujarati or Gujarati to hindi .\n"
            "🔴 DO NOT mix Gujarati and English in the output.\n"
            "🔴 NEVER convert Gujarati script to Roman Gujarati.\n"
            "Only return the normalized sentence. No quotes. No explanation."
        )
    } 

    user_message = {"role": "user", "content": text}

    # Use GPT-4 to normalize the input text
    response: Any = openai.ChatCompletion.create(
        model="gpt-4-turbo",
        messages=[system_message, user_message],
        temperature=0,
        max_tokens=100
    )

    if isinstance(response, Generator):
        response = list(response)

    try:
        content = response['choices'][0]['message']['content'].strip()
        return content
    except (KeyError, IndexError, TypeError) as e:
        logging.error(f"❌ Unexpected response format: {e}")
        return "I'm sorry, I couldn't understand that."

# Function to detect the language of the input text and normalize it
def detect_language(text: str, fallback: str = "en-IN") -> tuple[str,str]:
    """
    Detects the language of the input text and normalizes it using GPT-4. 
    It checks for Gujarati hints, uses fastText for initial language prediction, 
    and forces Gujarati when certain conditions are met.

    Args:
        text (str): The input text to be detected and normalized.
        fallback (str): The fallback language code (default: 'en-IN').

    Returns:
        tuple: The detected language code and the normalized text.
    """
    logging.info(f"📝 Input: {text}")
    print(f"📝 Input: {text}")
    # Normalize the text before processing further
    text = normalize_text_with_gpt(text)
    print(f" normalize_text_with_gpt = {text}")

    # Clean up the text and split into words
    cleaned = text.strip().replace("\n", " ").lower()
    cleaned_words = cleaned.split()

    # Match words with known Gujarati hints
    matched_keywords = [word for word in cleaned_words if word in GUJARATI_HINTS]
    keyword_hits = len(matched_keywords)

    # Use fastText for language detection
    prediction: Any = fasttext_model.predict(cleaned, k=1)
    label = prediction[0][0].replace("__label__", "")  # Remove the 'label' prefix
    confidence = prediction[1][0]

    logging.info(f"🌍 fastText Prediction: {label} ({confidence:.2f})")
    logging.info(f"🔍 Matched Gujarati Keywords: {matched_keywords}")

    # If the detected language is not English or Gujarati, use the fallback language
    if label not in ["en", "gu", "hi"]:
        logging.warning("⚠️ Unsupported label. Falling back.")
        return fallback, text

    # If the detected language is English with low confidence but Gujarati hints are present, force 'gu'
    if label == "en" and confidence < 0.6 and keyword_hits >= 2:
        logging.info("🌐 Low English confidence + Gujarati match → overriding to 'gu'")
        return "gu", text

    # If confidence is too low, fall back to the default language
    if confidence <= 0.4:
        logging.warning("🪫 Low confidence. Falling back.")
        return fallback, text

    # Return the detected language and the normalized text
    logging.info(f"🧾 Final normalized transcript: {text}")
    label = label + "-IN" if "-IN" not in label else label  # Ensure label ends with '-IN'
    return label, text