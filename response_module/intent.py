"""Keyword-based intent detection for appointment, stock purchase, and issue reporting."""
import re

INTENTS = {
    "appointment": [
        "appointment", "book", "booking", "schedule", "reschedule",
        "slot", "visit", "come in", "meeting", "consult", "consultation",
    ],
    "stock_purchase": [
        "stock", "stocks", "share", "shares", "buy", "purchase",
        "invest", "investing", "equity", "trade",
    ],
    "issue": [
        "issue", "issues", "problem", "problems", "trouble",
        "complaint", "complain", "broken", "damaged", "error",
        "bug", "fault", "not working", "report", "support",
    ],
    "goodbye": [
        "bye", "goodbye", "no thanks", "nothing else",
        "thank you", "thanks", "exit", "hang up",
    ],
}


def detect_intent(text):
    """Return the highest-scoring intent name, or None if no keyword matches."""
    padded = " " + " ".join(re.findall(r"[a-z0-9']+", (text or "").lower())) + " "
    scores = {
        name: sum(len(kw.split()) for kw in words if f" {kw} " in padded)
        for name, words in INTENTS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None
