"""Parsers for spoken numbers, stock names, customer names, days, and times."""
import re

ONES = {
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
}
TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
SCALES = {"hundred": 100, "thousand": 1000, "lakh": 100000, "million": 1000000}

_STOCK_PREFIXES = (
    "i would like to buy", "i'd like to buy", "i want to buy",
    "i would like to purchase", "i'd like to purchase", "i want to purchase",
    "please buy", "can i buy", "buy me", "buy", "purchase",
    "shares of", "share of", "stock of", "stocks of", "stock in",
    "um", "uh", "like", "the",
)
_STOCK_SUFFIXES = ("shares", "share", "stocks", "stock", "please")

_NAME_PREFIXES = (
    "my name is", "my full name is", "i am", "i'm", "im",
    "this is", "it is", "it's", "its", "call me", "um", "uh",
)
_NAME_SUFFIXES = ("please", "thank you", "thanks")

_DAY_PREFIXES = (
    "i would like to come in on", "i would like to come on",
    "i'd like to come on", "i want to come on", "book it for",
    "schedule it for", "come in on", "on", "this", "next", "for", "maybe", "um", "uh",
)
_DAY_SUFFIXES = ("please", "works", "works best")

_TIME_PREFIXES = (
    "around", "about", "at", "by", "on", "for", "maybe", "um", "uh",
)
_TIME_SUFFIXES = ("please", "works", "works best")


def _strip_affixes(text, prefixes, suffixes):
    cleaned = " ".join(re.findall(r"[a-z0-9':]+", (text or "").lower())).strip()
    if not cleaned:
        return ""
    changed = True
    while changed and cleaned:
        changed = False
        for prefix in prefixes:
            if cleaned == prefix:
                return ""
            if cleaned.startswith(prefix + " "):
                cleaned = cleaned[len(prefix):].strip()
                changed = True
                break
        for suffix in suffixes:
            if cleaned == suffix:
                return ""
            if cleaned.endswith(" " + suffix):
                cleaned = cleaned[:-len(suffix)].strip()
                changed = True
                break
    return cleaned


def parse_number(text):
    """Convert spoken English number words or digits in text to an integer, or None."""
    cleaned = (text or "").lower().strip()
    if not cleaned:
        return None

    digit_match = re.search(r"\b(\d+)\b", cleaned)
    if digit_match:
        return int(digit_match.group(1))

    tokens = re.findall(r"[a-z]+", cleaned)
    total = 0
    current = 0
    found = False

    for tok in tokens:
        if tok in ONES:
            current += ONES[tok]
            found = True
        elif tok in TENS:
            current += TENS[tok]
            found = True
        elif tok in ("a", "an"):
            continue
        elif tok == "hundred":
            current = (current or 1) * 100
            found = True
        elif tok in ("thousand", "lakh", "million"):
            total += (current or 1) * SCALES[tok]
            current = 0
            found = True
        elif tok == "and" and found:
            continue
        elif found:
            break

    return (total + current) if found else None


def extract_stock_name(text):
    """Strip filler phrases and return cleaned stock name."""
    return _strip_affixes(text, _STOCK_PREFIXES, _STOCK_SUFFIXES).title()


def extract_name(text):
    """Strip intro phrases and return cleaned caller name."""
    return _strip_affixes(text, _NAME_PREFIXES, _NAME_SUFFIXES).title()


def extract_day(text):
    """Strip filler words and return cleaned appointment day/date."""
    return _strip_affixes(text, _DAY_PREFIXES, _DAY_SUFFIXES).title()


def extract_time(text):
    """Strip filler words and return cleaned appointment time."""
    cleaned = _strip_affixes(text, _TIME_PREFIXES, _TIME_SUFFIXES)
    return re.sub(r"\b(am|pm)\b", lambda m: m.group(1).upper(), cleaned)
