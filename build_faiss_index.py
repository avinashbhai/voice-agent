import openai
import faiss
import numpy as np
import pickle
import os
from typing import Any
from dotenv import load_dotenv

# Load your OpenAI key
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")

# Your data
data=[
  {
    "id": "podar_1",
    "answer": "ઓનલાઇન અરજી માટે https://www.podareducation.org/admissions પર જાઓ.",
    "context": "school",
    "intent": "admission_process",
    "language": "gu",
    "question": "હું પોદાર ઇન્ટરનેશનલ સ્કૂલમાં પ્રવેશ માટે કેવી રીતે અરજી કરી શકું?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_6",
    "answer": "વિગતો માટે https://www.podareducation.org/admissions/fee-structure પર જાઓ.",
    "context": "school",
    "intent": "fee_info",
    "language": "gu",
    "question": "પોદાર ઇન્ટરનેશનલ સ્કૂલની ફી રૂપરેખા શું છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_2",
    "answer": "ऑनलाइन आवेदन करने के लिए https://www.podareducation.org/admissions पर जाएँ।",
    "context": "school",
    "intent": "admission_process",
    "language": "hi",
    "question": "मैं पोदार इंटरनेशनल स्कूल में प्रवेश के लिए कैसे आवेदन करूँ?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_21",
    "answer": "યુનિફોર્મ નીતિ માટે જુઓ: https://www.podareducation.org/policies/uniform.",
    "context": "school",
    "intent": "uniform_policy",
    "language": "gu",
    "question": "પોદાર ઇન્ટરનેશનલ સ્કૂલમાં યુનિફોર્મ નીતિ શું છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_3",
    "answer": "Apply online at https://www.podareducation.org/admissions જેથી તમે admission મેળવી શકો.",
    "context": "school",
    "intent": "admission_process",
    "language": "mixed_gu_en",
    "question": "Admission માટે apply કેવી રીતે કરું in Podar International School?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_16",
    "answer": "CBSE, ICSE અને વધુ ઉપલબ્ધ છે. https://www.podareducation.org/curriculum",
    "context": "school",
    "intent": "curriculum_info",
    "language": "gu",
    "question": "પોદાર સ્કૂલ કયો અભ્યાસક્રમ અનુસરે છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_11",
    "answer": "હા, ટ્રાન્સપોર્ટ ઉપલબ્ધ છે. વિગતો: https://www.podareducation.org/transport",
    "context": "school",
    "intent": "transport_info",
    "language": "gu",
    "question": "પોદાર સ્કૂલ ટ્રાન્સપોર્ટ સુવિધા આપે છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_4",
    "answer": "Apply online at https://www.podareducation.org/admissions ताकि आप admission ले सकें।",
    "context": "school",
    "intent": "admission_process",
    "language": "mixed_hi_en",
    "question": "Admission के लिए apply कैसे करें in Podar International School?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_0",
    "answer": "Visit https://www.podareducation.org/admissions to apply online.",
    "context": "school",
    "intent": "admission_process",
    "language": "en",
    "question": "How can I apply for admission to Podar International School?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_17",
    "answer": "CBSE, ICSE और अधिक उपलब्ध है। https://www.podareducation.org/curriculum",
    "context": "school",
    "intent": "curriculum_info",
    "language": "hi",
    "question": "पोडार स्कूल कौन सा पाठ्यक्रम अपनाता है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_12",
    "answer": "हाँ, ट्रांसपोर्ट उपलब्ध है। देखें: https://www.podareducation.org/transport",
    "context": "school",
    "intent": "transport_info",
    "language": "hi",
    "question": "क्या पोदार स्कूल ट्रांसपोर्ट सुविधा देता है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_18",
    "answer": "Podar CBSE, ICSE વગેરે offer કરે છે. See: https://www.podareducation.org/curriculum",
    "context": "school",
    "intent": "curriculum_info",
    "language": "mixed_gu_en",
    "question": "Podar કયો curriculum follow કરે છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_8",
    "answer": "Check fee info at https://www.podareducation.org/admissions/fee-structure માટે માહિતી.",
    "context": "school",
    "intent": "fee_info",
    "language": "mixed_gu_en",
    "question": "Podar School ની fee structure શું છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_7",
    "answer": "विवरण के लिए https://www.podareducation.org/admissions/fee-structure देखें।",
    "context": "school",
    "intent": "fee_info",
    "language": "hi",
    "question": "पोडार इंटरनेशनल स्कूल की फीस स्ट्रक्चर क्या है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_19",
    "answer": "Podar CBSE, ICSE आदि offer करता है। See: https://www.podareducation.org/curriculum",
    "context": "school",
    "intent": "curriculum_info",
    "language": "mixed_hi_en",
    "question": "Podar कौन सा curriculum follow करता है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_22",
    "answer": "यूनिफॉर्म नीति देखने के लिए देखें: https://www.podareducation.org/policies/uniform.",
    "context": "school",
    "intent": "uniform_policy",
    "language": "hi",
    "question": "पोडार इंटरनेशनल स्कूल में यूनिफॉर्म नीति क्या है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_5",
    "answer": "Visit https://www.podareducation.org/admissions/fee-structure for details.",
    "context": "school",
    "intent": "fee_info",
    "language": "en",
    "question": "What is the fee structure at Podar International School?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_10",
    "answer": "Yes, Podar provides transport. Info: https://www.podareducation.org/transport",
    "context": "school",
    "intent": "transport_info",
    "language": "en",
    "question": "Does Podar School provide transport?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_9",
    "answer": "Check fee info at https://www.podareducation.org/admissions/fee-structure जानकारी के लिए।",
    "context": "school",
    "intent": "fee_info",
    "language": "mixed_hi_en",
    "question": "Podar School की fee structure क्या है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_20",
    "answer": "The uniform policy is detailed at https://www.podareducation.org/policies/uniform.",
    "context": "school",
    "intent": "uniform_policy",
    "language": "en",
    "question": "What is the uniform policy at Podar International School?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_23",
    "answer": "Uniform policy info છે: https://www.podareducation.org/policies/uniform.",
    "context": "school",
    "intent": "uniform_policy",
    "language": "mixed_gu_en",
    "question": "Podar uniform policy શું છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_15",
    "answer": "Podar offers CBSE, ICSE and more. https://www.podareducation.org/curriculum",
    "context": "school",
    "intent": "curriculum_info",
    "language": "en",
    "question": "Which curriculum does Podar School follow?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_13",
    "answer": "Yes, transport છે. Visit: https://www.podareducation.org/transport",
    "context": "school",
    "intent": "transport_info",
    "language": "mixed_gu_en",
    "question": "Podar transport આપે છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_24",
    "answer": "Uniform policy देखें: https://www.podareducation.org/policies/uniform.",
    "context": "school",
    "intent": "uniform_policy",
    "language": "mixed_hi_en",
    "question": "Podar uniform policy क्या है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_14",
    "answer": "Yes, transport है. Visit: https://www.podareducation.org/transport",
    "context": "school",
    "intent": "transport_info",
    "language": "mixed_hi_en",
    "question": "Podar transport देता है?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_27",
    "answer": "छुट्टियों की सूची यहां है: https://www.podareducation.org/calendar.",
    "context": "school",
    "intent": "holiday_list",
    "language": "hi",
    "question": "छुट्टियों की सूची कहाँ मिलेगी?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_31",
    "answer": "પોદાર ક્રિકેટ, ફૂટબોલ અને ઇન્ડોર રમતો આપે છે. જુઓ: https://www.podareducation.org/facilities",
    "context": "school",
    "intent": "sports_facility",
    "language": "gu",
    "question": "કઈ સ્પોર્ટ્સ ફેસિલિટીઝ ઉપલબ્ધ છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_26",
    "answer": "હોલિડે લિસ્ટ અહીં છે: https://www.podareducation.org/calendar.",
    "context": "school",
    "intent": "holiday_list",
    "language": "gu",
    "question": "હોલિડે લિસ્ટ ક્યાં મળી શકે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_32",
    "answer": "पोडार क्रिकेट, फुटबॉल और इनडोर गेम्स देता है। देखें: https://www.podareducation.org/facilities",
    "context": "school",
    "intent": "sports_facility",
    "language": "hi",
    "question": "कौन-कौन सी स्पोर्ट्स सुविधाएं हैं?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_28",
    "answer": "Holiday list છે: https://www.podareducation.org/calendar.",
    "context": "school",
    "intent": "holiday_list",
    "language": "mixed_gu_en",
    "question": "Holiday list કયાંથી male?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_30",
    "answer": "Podar offers cricket, football, and indoor games. Info: https://www.podareducation.org/facilities",
    "context": "school",
    "intent": "sports_facility",
    "language": "en",
    "question": "What sports facilities are available?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_34",
    "answer": "Podar cricket, football, indoor games देता है. See: https://www.podareducation.org/facilities",
    "context": "school",
    "intent": "sports_facility",
    "language": "mixed_hi_en",
    "question": "Sports सुविधाएं क्या-क्या हैं?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_33",
    "answer": "Podar cricket, football, indoor games આપે છે. See: https://www.podareducation.org/facilities",
    "context": "school",
    "intent": "sports_facility",
    "language": "mixed_gu_en",
    "question": "Sports ફેસિલિટીઝ શું છે?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_29",
    "answer": "Holiday list यहाँ है: https://www.podareducation.org/calendar.",
    "context": "school",
    "intent": "holiday_list",
    "language": "mixed_hi_en",
    "question": "Holiday list कहाँ से मिलेगी?",
    "school": "Podar International School",
    "source": "official_website"
  },
  {
    "id": "podar_25",
    "answer": "The holiday list is available at https://www.podareducation.org/calendar.",
    "context": "school",
    "intent": "holiday_list",
    "language": "en",
    "question": "Where can I find the holiday list?",
    "school": "Podar International School",
    "source": "official_website"
  }
]

# Generate embeddings and metadata
embeddings = []
metadata = {}

for i, item in enumerate(data):
    question = item["question"]
    response: Any = openai.Embedding.create(
        input=question,
        model="text-embedding-3-large"
    )
    embedding = np.array(response["data"][0]["embedding"]).astype("float32")
    embeddings.append(embedding)
    
    metadata[i] = {
        "question": item["question"],
        "answer": item["answer"],
        "intent": item["intent"],
        "lang": item["language"]
    }

# Stack all embeddings
embedding_matrix = np.vstack(embeddings)

# Create FAISS index
dim = embedding_matrix.shape[1]
cpu_index = faiss.IndexFlatL2(dim)
cpu_index = faiss.IndexFlatL2(dim)
cpu_index.add(embedding_matrix)
faiss.write_index(cpu_index, "faiss_index.bin")

with open("faiss_metadata.pkl", "wb") as f:
    pickle.dump(metadata, f)

print("✅ FAISS index and metadata saved.")
