from typing import Dict, List
from utils.data_loader import _load


# ═════════════════════════════════════════════════════════════
# DATA ACCESS
# ═════════════════════════════════════════════════════════════

def get_all_cards() -> list:
    return _load("cards.json")["cards"]


# ═════════════════════════════════════════════════════════════
# CASHBACK CALCULATION
# For each card, compute estimated monthly cashback given
# the user's spend per category.
# ═════════════════════════════════════════════════════════════

def calculate_cashback(
    card: dict,
    spend_by_category: Dict[str, float]
) -> dict:
    """
    Returns:
        {
            "card_id": ...,
            "card_name": ...,
            "total_cashback": float,
            "breakdown": {category: cashback_amount, ...},
            "annual_fee": int,
            "net_first_year_value": float,  # cashback*12 - annual_fee
        }
    """
    rates = card["cashback_rates"]
    breakdown = {}
    total = 0.0

    for category, amount in spend_by_category.items():
        rate = rates.get(category, 0.0)
        cashback = amount * rate
        breakdown[category] = round(cashback, 2)
        total += cashback

    annual_fee = card.get("annual_fee", 0)
    net_first_year_value = round((total * 12) - annual_fee, 2)

    return {
        "card_id": card["card_id"],
        "card_name": card["card_name"],
        "issuer": card["issuer"],
        "total_monthly_cashback": round(total, 2),
        "breakdown": breakdown,
        "annual_fee": annual_fee,
        "net_first_year_value": net_first_year_value,
        "notes": card.get("notes", ""),
    }


# ═════════════════════════════════════════════════════════════
# MASTER RECOMMENDER
# Ranks all cards by estimated monthly cashback for this user's
# specific spend pattern.
# ═════════════════════════════════════════════════════════════

def recommend_cards(
    spend_by_category: Dict[str, float],
    top_n: int = 3,
) -> List[dict]:

    all_cards = get_all_cards()

    results = [
        calculate_cashback(card, spend_by_category)
        for card in all_cards
    ]

    # Rank by monthly cashback first (what the user actually asked about),
    # not net_first_year_value — that's shown as extra context, not the sort key
    results.sort(key=lambda r: r["total_monthly_cashback"], reverse=True)

    return results[:top_n]