"""Multi-turn conversation state machine for appointment & stock purchase IVR."""
import re
from dataclasses import dataclass, field

from intent import detect_intent
from parsers import extract_stock_name, parse_number
from storage import save_stock_order

MAX_RETRIES = 2

YES_WORDS = {
    "yes", "yeah", "yep", "yup", "sure", "confirm", "confirmed",
    "correct", "right", "okay", "ok", "proceed",
}
YES_PHRASES = ("go ahead", "do it", "place it", "place the order")

NO_WORDS = {"no", "nope", "cancel", "stop", "wrong", "abort", "nothing"}
NO_PHRASES = (
    "never mind", "do not", "don't", "no thanks", "no thank you",
    "that's all", "thats all", "nothing else", "i'm good", "im good",
)

PROMPT_TEXT = {
    "welcome": "You've reached customer care service, how can I help you?",
    "appointment_intro": "Sure, I can book an appointment. What day would you like to come in?",
    "stock_intro": "Sure, I can help you buy stock. Which stock would you like to buy?",
    "stock_ask_qty": "Got it. How many shares would you like to buy?",
    "stock_bad_qty": "Sorry, I didn't catch the number of shares. Please say a number like ten.",
    "confirm_yes_no": "Please say yes to confirm, or no to cancel.",
    "confirm_order": "Please confirm your stock order. Say yes to confirm, or no to cancel.",
    "stock_confirmed": "Your stock order has been placed.",
    "order_cancelled": "Okay, your order has been cancelled.",
    "anything_else": "Can I help you with anything else?",
    "not_understood": "Sorry, I did not catch that. Please say it again.",
    "goodbye_fallback": "I'm sorry, I still couldn't catch that. Please try reaching us some other time.",
    "goodbye": "Thank you for calling customer care service. Have a great day!",
}


@dataclass
class TurnResult:
    prompts: list
    action: str                      # "listen", "retry", or "end"
    state: dict = field(default_factory=dict)
    tts_text: str = None             # dynamic sentence to speak before `prompts`
    fallback_prompts: list = None    # used if live TTS fails


def _matches_any(text, words, phrases=()):
    tokens = set(re.findall(r"[a-z']+", (text or "").lower()))
    if tokens & words:
        return True
    padded = " " + " ".join(re.findall(r"[a-z']+", (text or "").lower())) + " "
    return any(f" {p} " in padded for p in phrases)


def _retry_or_fallback(state, retry_prompts, end_prompt="goodbye_fallback", next_step=None):
    attempt = state.get("attempt", 0)
    if attempt < MAX_RETRIES:
        updated = dict(state)
        updated["attempt"] = attempt + 1
        if next_step:
            updated["step"] = next_step
        return TurnResult(prompts=list(retry_prompts), action="retry", state=updated)
    return TurnResult(prompts=[end_prompt], action="end", state={"step": "end", "attempt": 0})


def handle_turn(text, caller_id="unknown", caller_name="Unknown", state=None, storage_paths=None):
    """Process one caller utterance and return the next prompts, TTS text, action, and state."""
    state = dict(state or {"step": "main_menu", "attempt": 0})
    step = state.get("step", "main_menu")
    cleaned = (text or "").strip()
    intent = detect_intent(cleaned)

    if step == "main_menu":
        if intent == "appointment":
            return TurnResult(["appointment_intro"], "end", {"step": "end", "attempt": 0})
        if intent == "stock_purchase":
            return TurnResult(["stock_intro"], "listen", {"step": "stock_name", "attempt": 0})
        if intent == "goodbye":
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        return _retry_or_fallback(state, ["not_understood"])

    if step == "stock_name":
        if intent == "goodbye":
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        if _matches_any(cleaned, {"cancel", "stop"}, ("never mind",)):
            return TurnResult(["order_cancelled", "anything_else"], "listen", {"step": "anything_else", "attempt": 0})

        stock = extract_stock_name(cleaned)
        if stock:
            return TurnResult(
                ["stock_ask_qty"],
                "listen",
                {"step": "stock_qty", "attempt": 0, "stock": stock},
            )
        return _retry_or_fallback(state, ["not_understood"])

    if step == "stock_qty":
        if intent == "goodbye":
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        if _matches_any(cleaned, {"cancel", "stop"}, ("never mind",)):
            return TurnResult(["order_cancelled", "anything_else"], "listen", {"step": "anything_else", "attempt": 0})

        qty = parse_number(cleaned)
        if qty is not None and qty > 0:
            stock = state["stock"]
            unit = "share" if qty == 1 else "shares"
            return TurnResult(
                prompts=["confirm_yes_no"],
                action="listen",
                state={"step": "stock_confirm", "attempt": 0, "stock": stock, "qty": qty},
                tts_text=f"You asked to buy {qty} {unit} of {stock}.",
                fallback_prompts=["confirm_order"],
            )
        return _retry_or_fallback(state, ["stock_bad_qty"])

    if step == "stock_confirm":
        if _matches_any(cleaned, YES_WORDS, YES_PHRASES):
            kwargs = storage_paths or {}
            save_stock_order(caller_id, caller_name, state["stock"], state["qty"], **kwargs)
            return TurnResult(
                ["stock_confirmed", "anything_else"],
                "listen",
                {"step": "anything_else", "attempt": 0},
            )
        if _matches_any(cleaned, NO_WORDS, NO_PHRASES):
            return TurnResult(
                ["order_cancelled", "anything_else"],
                "listen",
                {"step": "anything_else", "attempt": 0},
            )
        return _retry_or_fallback(state, ["not_understood", "confirm_yes_no"])

    if step == "anything_else":
        if intent == "stock_purchase":
            return TurnResult(["stock_intro"], "listen", {"step": "stock_name", "attempt": 0})
        if intent == "appointment":
            return TurnResult(["appointment_intro"], "end", {"step": "end", "attempt": 0})
        if intent == "goodbye" or _matches_any(cleaned, NO_WORDS, NO_PHRASES):
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        return _retry_or_fallback(state, ["not_understood", "anything_else"], end_prompt="goodbye")

    return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})


if __name__ == "__main__":
    state = {"step": "main_menu", "attempt": 0}
    print("bot>", PROMPT_TEXT["welcome"])
    while True:
        caller_text = input("caller> ")
        res = handle_turn(caller_text, caller_id="9876543210", caller_name="Priya", state=state)
        state = res.state
        if res.tts_text:
            print("bot (TTS)>", res.tts_text)
        for p in res.prompts:
            print("bot>", PROMPT_TEXT[p])
        print(f"   [action={res.action} state={state}]")
        if res.action == "end":
            break
