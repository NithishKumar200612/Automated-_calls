"""Multi-turn conversation state machine for registration, stock purchase, appointment, and issue reporting."""
import re
from dataclasses import dataclass, field

from intent import detect_intent
from parsers import (
    extract_day,
    extract_name,
    extract_stock_name,
    extract_time,
    parse_number,
)
from storage import (
    register_customer,
    save_appointment,
    save_issue,
    save_stock_order,
)

MAX_RETRIES = 2

YES_WORDS = {
    "yes", "yeah", "yep", "yup", "sure", "confirm", "confirmed",
    "correct", "right", "okay", "ok", "proceed",
}
YES_PHRASES = ("go ahead", "do it", "place it", "place the order", "book it", "sounds good")

NO_WORDS = {"no", "nope", "cancel", "stop", "wrong", "abort", "nothing", "skip"}
NO_PHRASES = (
    "never mind", "do not", "don't", "no thanks", "no thank you",
    "that's all", "thats all", "nothing else", "i'm good", "im good",
)

PROMPT_TEXT = {
    "welcome": "You've reached customer care service, how can I help you?",
    "how_can_i_help": "How can I help you today?",
    "ask_register": "It looks like you're a new caller. Would you like to register your name with us? Please say yes or no.",
    "ask_name": "Great! Please tell me your full name after the beep.",
    "registered_ok": "Thank you, your name has been registered.",
    "appointment_intro": "Sure, I can book an appointment. What day would you like to come in?",
    "appt_ask_time": "Got it. What time works best for you?",
    "confirm_appt": "Please confirm your appointment. Say yes to confirm, or no to cancel.",
    "appt_confirmed": "Your appointment has been booked.",
    "appt_cancelled": "Okay, your appointment has been cancelled.",
    "stock_intro": "Sure, I can help you buy stock. Which stock would you like to buy?",
    "stock_ask_qty": "Got it. How many shares would you like to buy?",
    "stock_bad_qty": "Sorry, I didn't catch the number of shares. Please say a number like ten.",
    "confirm_yes_no": "Please say yes to confirm, or no to cancel.",
    "confirm_order": "Please confirm your stock order. Say yes to confirm, or no to cancel.",
    "stock_confirmed": "Your stock order has been placed.",
    "order_cancelled": "Okay, your order has been cancelled.",
    "issue_intro": "I'm sorry you're having trouble. Please describe the problem.",
    "complaint_saved": "Your complaint has been recorded.",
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
    registered_name: str = None      # set when an unknown caller registers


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


def _route_service_intent(intent):
    if intent == "stock_purchase":
        return TurnResult(["stock_intro"], "listen", {"step": "stock_name", "attempt": 0})
    if intent == "appointment":
        return TurnResult(["appointment_intro"], "listen", {"step": "appt_day", "attempt": 0})
    if intent == "issue":
        return TurnResult(["issue_intro"], "listen", {"step": "issue_desc", "attempt": 0})
    if intent == "goodbye":
        return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
    return None


def _cancel_or_goodbye(cleaned, intent, cancel_prompt):
    if intent == "goodbye":
        return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
    if _matches_any(cleaned, {"cancel", "stop"}, ("never mind",)):
        return TurnResult([cancel_prompt, "anything_else"], "listen", {"step": "anything_else", "attempt": 0})
    return None


def handle_turn(text, caller_id="unknown", caller_name="Unknown", state=None, storage_paths=None):
    """Process one caller utterance and return the next prompts, TTS text, action, and state."""
    state = dict(state or {"step": "main_menu", "attempt": 0})
    step = state.get("step", "main_menu")
    cleaned = (text or "").strip()
    intent = detect_intent(cleaned)
    paths = storage_paths or {}

    # ── New Customer Registration ──────────────────────────────────────────
    if step == "register_ask":
        if _matches_any(cleaned, YES_WORDS, YES_PHRASES):
            return TurnResult(["ask_name"], "listen", {"step": "register_name", "attempt": 0})
        if _matches_any(cleaned, NO_WORDS, NO_PHRASES):
            return TurnResult(["welcome"], "listen", {"step": "main_menu", "attempt": 0})
        if intent == "goodbye":
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        return _retry_or_fallback(state, ["not_understood", "ask_register"])

    if step == "register_name":
        if intent == "goodbye":
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        if _matches_any(cleaned, {"cancel", "skip", "no"}, ("never mind",)):
            return TurnResult(["welcome"], "listen", {"step": "main_menu", "attempt": 0})

        name = extract_name(cleaned)
        if name:
            reg_kwargs = {
                k: v for k, v in paths.items()
                if k in ("users_csv_path", "greetings_dir", "generate_wav")
            }
            register_customer(caller_id, name, **reg_kwargs)
            return TurnResult(
                prompts=["how_can_i_help"],
                action="listen",
                state={"step": "main_menu", "attempt": 0},
                tts_text=f"Welcome, {name}! You are now registered.",
                fallback_prompts=["registered_ok", "how_can_i_help"],
                registered_name=name,
            )
        return _retry_or_fallback(state, ["not_understood"])

    # ── Main Menu ──────────────────────────────────────────────────────────
    if step == "main_menu":
        routed = _route_service_intent(intent)
        if routed:
            return routed
        return _retry_or_fallback(state, ["not_understood"])

    # ── Stock Purchase Flow ────────────────────────────────────────────────
    if step == "stock_name":
        early = _cancel_or_goodbye(cleaned, intent, "order_cancelled")
        if early:
            return early
        stock = extract_stock_name(cleaned)
        if stock:
            return TurnResult(
                ["stock_ask_qty"],
                "listen",
                {"step": "stock_qty", "attempt": 0, "stock": stock},
            )
        return _retry_or_fallback(state, ["not_understood"])

    if step == "stock_qty":
        early = _cancel_or_goodbye(cleaned, intent, "order_cancelled")
        if early:
            return early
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
            db_csv = {k: v for k, v in paths.items() if k in ("db_path", "csv_path")}
            save_stock_order(caller_id, caller_name, state["stock"], state["qty"], **db_csv)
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

    # ── Appointment Booking Flow ───────────────────────────────────────────
    if step == "appt_day":
        early = _cancel_or_goodbye(cleaned, intent, "appt_cancelled")
        if early:
            return early
        day = extract_day(cleaned)
        if day:
            return TurnResult(
                ["appt_ask_time"],
                "listen",
                {"step": "appt_time", "attempt": 0, "day": day},
            )
        return _retry_or_fallback(state, ["not_understood"])

    if step == "appt_time":
        early = _cancel_or_goodbye(cleaned, intent, "appt_cancelled")
        if early:
            return early
        time_slot = extract_time(cleaned)
        if time_slot:
            day = state["day"]
            return TurnResult(
                prompts=["confirm_yes_no"],
                action="listen",
                state={"step": "appt_confirm", "attempt": 0, "day": day, "time_slot": time_slot},
                tts_text=f"You asked to book an appointment on {day} at {time_slot}.",
                fallback_prompts=["confirm_appt"],
            )
        return _retry_or_fallback(state, ["not_understood"])

    if step == "appt_confirm":
        if _matches_any(cleaned, YES_WORDS, YES_PHRASES):
            db_csv = {k: v for k, v in paths.items() if k in ("db_path", "csv_path")}
            save_appointment(caller_id, caller_name, state["day"], state["time_slot"], **db_csv)
            return TurnResult(
                ["appt_confirmed", "anything_else"],
                "listen",
                {"step": "anything_else", "attempt": 0},
            )
        if _matches_any(cleaned, NO_WORDS, NO_PHRASES):
            return TurnResult(
                ["appt_cancelled", "anything_else"],
                "listen",
                {"step": "anything_else", "attempt": 0},
            )
        return _retry_or_fallback(state, ["not_understood", "confirm_yes_no"])

    # ── Issue / Complaint Reporting Flow ───────────────────────────────────
    if step == "issue_desc":
        early = _cancel_or_goodbye(cleaned, intent, "order_cancelled")
        if early:
            return early
        if len(re.findall(r"[a-z0-9]+", cleaned.lower())) >= 1:
            db_csv = {k: v for k, v in paths.items() if k in ("db_path", "csv_path")}
            save_issue(caller_id, caller_name, cleaned, **db_csv)
            return TurnResult(
                ["complaint_saved", "anything_else"],
                "listen",
                {"step": "anything_else", "attempt": 0},
            )
        return _retry_or_fallback(state, ["not_understood"])

    # ── Anything Else Loop ─────────────────────────────────────────────────
    if step == "anything_else":
        routed = _route_service_intent(intent)
        if routed:
            return routed
        if _matches_any(cleaned, NO_WORDS, NO_PHRASES):
            return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})
        return _retry_or_fallback(state, ["not_understood", "anything_else"], end_prompt="goodbye")

    return TurnResult(["goodbye"], "end", {"step": "end", "attempt": 0})


if __name__ == "__main__":
    is_known = input("Simulate known caller? (y/n) [y]: ").strip().lower() != "n"
    if is_known:
        cid, cname = "9876543210", "Priya"
        state = {"step": "main_menu", "attempt": 0}
        print(f"bot> Hello {cname}.")
        print("bot>", PROMPT_TEXT["welcome"])
    else:
        cid, cname = "9111111111", "Unknown"
        state = {"step": "register_ask", "attempt": 0}
        print("bot> Hello and welcome to customer care.")
        print("bot>", PROMPT_TEXT["ask_register"])

    while True:
        caller_text = input("caller> ")
        res = handle_turn(caller_text, caller_id=cid, caller_name=cname, state=state)
        state = res.state
        if res.registered_name:
            cname = res.registered_name
        if res.tts_text:
            print("bot (TTS)>", res.tts_text)
        for p in res.prompts:
            print("bot>", PROMPT_TEXT[p])
        print(f"   [action={res.action} state={state}]")
        if res.action == "end":
            break
