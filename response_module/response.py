"""Map transcribed caller speech to pre-generated WAV prompt IDs and next action."""
from intent import detect_intent

MAX_RETRIES = 2

INTENT_PROMPTS = {
    "appointment": "appointment_intro",
    "stock_purchase": "stock_intro",
    "goodbye": "goodbye",
}

PROMPT_TEXT = {
    "welcome": "You've reached customer care service, how can I help you?",
    "appointment_intro": "Sure, I can book an appointment. What day would you like to come in?",
    "stock_intro": "Sure, I can help you buy stock. Which stock would you like to buy?",
    "not_understood": "Sorry, I did not catch that. Please say it again.",
    "goodbye_fallback": "I'm sorry, I still couldn't understand. Please call again later. Goodbye.",
    "goodbye": "Thank you for calling. Goodbye.",
}


def get_response(text, attempt=0):
    """Return (prompt_id, action) where action is 'retry' or 'end'."""
    intent = detect_intent((text or "").strip())
    if intent in INTENT_PROMPTS:
        return INTENT_PROMPTS[intent], "end"
    if attempt < MAX_RETRIES:
        return "not_understood", "retry"
    return "goodbye_fallback", "end"


if __name__ == "__main__":
    attempt = 0
    print("bot>", PROMPT_TEXT["welcome"])
    while True:
        caller_text = input("caller> ")
        prompt_id, action = get_response(caller_text, attempt)
        print(f"play={prompt_id}.wav action={action}")
        print("bot>", PROMPT_TEXT[prompt_id])
        if action == "end":
            break
        attempt += 1
