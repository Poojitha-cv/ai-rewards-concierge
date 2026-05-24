from typing import Optional
from models.user import SessionContext


# ═════════════════════════════════════════════════════════════
# INTENT TAXONOMY
#
# browse        — user wants to see rewards
# redeem        — user wants to redeem a specific reward
# reject        — user doesn't like current suggestions
# check_balance — user wants to know their points
# clarify       — user asked something we can't parse
# greet         — opening message / session start
# ═════════════════════════════════════════════════════════════

INTENT_KEYWORDS = {
    "redeem": [
        "redeem", "claim", "use my points", "i'll take",
        "get this", "i want this", "book this", "confirm"
    ],
    "reject": [
        "no thanks", "not interested", "something else",
        "show me more", "other options", "don't want",
        "not for me", "skip", "next"
    ],
    "check_balance": [
        "how many points", "my balance", "points left",
        "how much do i have", "what's my balance", "check balance"
    ],
    "browse": [
        "show me", "what can i", "what rewards", "browse",
        "recommend", "suggest", "options", "what's available",
        "looking for", "interested in", "travel", "dining",
        "shopping", "entertainment", "something"
    ],
    "greet": [
        "hi", "hello", "hey", "good morning",
        "good evening", "start", "help"
    ],
}

# ── Category keywords extracted from message ──────────────────
CATEGORY_KEYWORDS = {
    "travel":        ["travel", "flight", "hotel", "trip", "vacation", "airline"],
    "dining":        ["dining", "food", "restaurant", "eat", "coffee", "drink"],
    "shopping":      ["shopping", "shop", "buy", "gift card", "voucher", "fashion"],
    "entertainment": ["entertainment", "movie", "cinema", "streaming", "spa", "fun"],
}

# ── Price preference keywords ─────────────────────────────────
PRICE_KEYWORDS = {
    "low":  ["cheap", "budget", "affordable", "low cost", "inexpensive", "small"],
    "mid":  ["mid", "moderate", "reasonable", "average"],
    "high": ["splurge", "luxury", "premium", "high end", "expensive", "best"],
}


# ─────────────────────────────────────────────────────────────
# DETECT INTENT from raw message
# Returns the primary intent string
# ─────────────────────────────────────────────────────────────

def detect_intent(message: str) -> str:
    msg = message.lower().strip()

    for intent, keywords in INTENT_KEYWORDS.items():
        if any(kw in msg for kw in keywords):
            return intent

    return "clarify"


# ─────────────────────────────────────────────────────────────
# EXTRACT CATEGORY from message (optional signal)
# Returns None if no category detected
# ─────────────────────────────────────────────────────────────

def extract_category(message: str) -> Optional[str]:
    msg = message.lower()

    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in msg for kw in keywords):
            return category

    return None


# ─────────────────────────────────────────────────────────────
# EXTRACT PRICE PREFERENCE from message
# Returns "low", "mid", "high", or None
# ─────────────────────────────────────────────────────────────

def extract_price_preference(message: str) -> Optional[str]:
    msg = message.lower()

    for level, keywords in PRICE_KEYWORDS.items():
        if any(kw in msg for kw in keywords):
            return level

    return None


# ─────────────────────────────────────────────────────────────
# EXTRACT REWARD ID from message
# Used when user says "redeem rwd_flight_upgrade" or
# "I want the Business Class Upgrade"
# Matches known reward_ids directly in the message
# ─────────────────────────────────────────────────────────────

def extract_reward_id_from_message(
    message: str,
    last_recommended_ids: list[str]
) -> Optional[str]:
    """
    Checks if any of the last recommended reward IDs appear in the message.
    Also handles positional references: "first one", "second one", "last one".
    """
    msg = message.lower()

    # Direct reward_id match
    for rid in last_recommended_ids:
        if rid in msg:
            return rid

    # Positional reference
    if any(w in msg for w in ["first", "1st", "#1", "top one"]):
        return last_recommended_ids[0] if last_recommended_ids else None

    if any(w in msg for w in ["second", "2nd", "#2"]):
        return last_recommended_ids[1] if len(last_recommended_ids) > 1 else None

    if any(w in msg for w in ["third", "3rd", "#3", "last one"]):
        return last_recommended_ids[2] if len(last_recommended_ids) > 2 else None

    return None


# ─────────────────────────────────────────────────────────────
# FULL PARSE — returns everything extracted from one message
# ─────────────────────────────────────────────────────────────

def parse_message(
    message: str,
    context: SessionContext
) -> dict:
    """
    Single entry point. Returns a structured parse result.

    {
        "intent":           "browse" | "redeem" | "reject" | ... ,
        "category":         "travel" | None,
        "price_preference": "low" | "mid" | "high" | None,
        "reward_id":        "rwd_xxx" | None,
    }
    """
    intent           = detect_intent(message)
    category         = extract_category(message)
    price_preference = extract_price_preference(message)
    reward_id        = extract_reward_id_from_message(
                           message,
                           context.last_recommended_ids
                       )

    return {
        "intent":           intent,
        "category":         category,
        "price_preference": price_preference,
        "reward_id":        reward_id,
    }