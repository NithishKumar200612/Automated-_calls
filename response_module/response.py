"""Turn the caller's text into a list of pre-generated prompts to play."""
import csv
import json
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from intent import detect_intent

HERE = Path(__file__).parent
CUSTOMERS = HERE / "customers.json"
COMPLAINTS = HERE / "complaints.csv"
MAX_RETRIES = 2

# Prompt id = WAV file name (<id>.wav)
PROMPTS = {
    "order_processing": "Your order is being processed.",
    "order_shipped": "Your order has been shipped.",
    "order_delivered": "Your order has been delivered.",
    "order_none": "You have no active orders.",
    "account_active": "Your account is active.",
    "account_inactive": "Your account is inactive.",
    "ask_complaint": "Please describe your problem after the beep.",
    "complaint_saved": "Your complaint has been recorded.",
    "unknown_caller": "Sorry, this number is not registered with us.",
    "anything_else": "Can I help you with anything else?",
    "not_understood": "Sorry, I did not catch that. Please say it again.",
    "goodbye": "Thank you for calling. Goodbye.",
}


@dataclass
class Response:
    prompts: list               # play these in order
    action: str                 # "listen", "retry" or "end"
    expecting: str = None       # pass back on the next turn


def find_customer(caller_id):
    with open(CUSTOMERS, encoding="utf-8") as f:
        return json.load(f).get(str(caller_id))


def save_complaint(caller_id, text):
    new = not COMPLAINTS.exists()
    with open(COMPLAINTS, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new:
            writer.writerow(["time", "caller_id", "complaint"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), caller_id, text])


def get_response(text, caller_id, attempt=0, expecting=None):
    text = (text or "").strip()
    intent = detect_intent(text)

    if text and expecting == "complaint":
        save_complaint(caller_id, text)
        return Response(["complaint_saved", "anything_else"], "listen")

    if intent is None:
        if attempt < MAX_RETRIES:
            return Response(["not_understood"], "retry", expecting)
        return Response(["goodbye"], "end")

    if intent == "goodbye":
        return Response(["goodbye"], "end")
    if intent == "complaint":
        return Response(["ask_complaint"], "listen", "complaint")

    customer = find_customer(caller_id)
    if customer is None:
        return Response(["unknown_caller", "goodbye"], "end")
    if intent == "order_status":
        prompt = "order_" + customer.get("order_status", "none")
    else:
        prompt = "account_" + customer.get("account", "inactive")
    return Response([prompt, "anything_else"], "listen")


if __name__ == "__main__":
    # Interactive test: python3 response.py 1001
    caller = sys.argv[1] if len(sys.argv) > 1 else "1001"
    attempt, expecting = 0, None
    while True:
        r = get_response(input("caller> "), caller, attempt, expecting)
        print(f"play={r.prompts} action={r.action}")
        print("says:", " ".join(PROMPTS[p] for p in r.prompts))
        if r.action == "end":
            break
        attempt = attempt + 1 if r.action == "retry" else 0
        expecting = r.expecting
