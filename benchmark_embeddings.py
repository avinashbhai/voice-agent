import os
import openai
import time
from typing import Any
from dotenv import load_dotenv
from pinecone import Pinecone

# Load environment variables
load_dotenv()
openai.api_key = os.getenv("OPENAI_API_KEY")
pinecone_api = os.getenv("PINECONE_API_KEY")
namespace = os.getenv("PINECONE_NAMESPACE")

pc = Pinecone(api_key=pinecone_api)

# Static index references
index_small = pc.Index("university-faq")  # 1536 dim
index_large = pc.Index("voice-ai-knowledge-base")  # 3072 dim

question = "What is mba course fee?"

def run_test(model_name: str, index):
    print(f"\n🔍 Testing: {model_name}")
    start = time.perf_counter()

    # Get embedding
    embedding_response: Any = openai.Embedding.create(
        input=question,
        model=model_name
    )
    embedding = embedding_response["data"][0]["embedding"]
    embed_time = time.perf_counter()

    # Pinecone search
    search_response = index.query(
        vector=embedding,
        top_k=3,
        include_metadata=True,
        namespace=namespace
    )
    matches = search_response.get("matches", [])
    search_time = time.perf_counter()

    # Show results
    print(f"⏱️ Embedding Time: {embed_time - start:.2f}s")
    print(f"🔎 Pinecone Time: {search_time - embed_time:.2f}s")
    if matches:
        top = matches[0]
        print(f"✅ Top Match: {top['metadata'].get('question')}")
        print(f"📖 Answer: {top['metadata'].get('answer')}")
        print(f"📊 Score: {top['score']:.4f}")
    else:
        print("❌ No match found.")

# Run tests
run_test("text-embedding-3-small", index_small)
run_test("text-embedding-3-large", index_large)
