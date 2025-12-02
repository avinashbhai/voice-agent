from ai_agent import process_transcription

last_ai_response = ""

fallback_phrases = [
    "say again", "repeat", "what did you say", "sorry", "i don’t understand",
    "please say again", "pardon", "bolo kya bol rahe ho", "samajh nahi aaya",
    "dubara bol", "what", "kya"
]

print("🤖 Chatbot ready. Type your question below.")
print("Type 'exit' to quit.\n")

while True:
    user_input = input("👤 You: ").strip().lower()

    if user_input == "exit":
        print("👋 Goodbye!")
        break

    if any(p in user_input for p in fallback_phrases) and last_ai_response:
        print("🤖 Okay, I will repeat my answer:")
        print(f"🔁 {last_ai_response}")
        continue

    response = process_transcription(user_input, lang_code="en-IN")
    last_ai_response = response.strip()
    print(f"🤖 {response}")
