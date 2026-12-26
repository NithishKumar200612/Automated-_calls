"""Keyword-based intent detection (no LLM)."""
import re

# Order matters: on a tie the first intent wins.
INTENTS = {
    "complaint": ["complaint", "complain", "problem", "issue", "damaged", "broken",
                  "wrong", "not working"],
    "order_status": ["order", "delivery", "delivered", "parcel", "package",
                     "shipment", "track"],
    "account": ["account", "plan", "balance", "subscription", "profile"],
    "goodbye": ["bye", "goodbye", "no thanks", "nothing else"],
}


def detect_intent(text):
    """Return the best matching intent name, or None."""
    padded = " " + " ".join(re.findall(r"[a-z0-9']+", (text or "").lower())) + " "
    scores = {
        name: sum(len(k.split()) for k in words if f" {k} " in padded)
        for name, words in INTENTS.items()
    }
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None
