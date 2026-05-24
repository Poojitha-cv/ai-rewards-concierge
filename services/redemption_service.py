import uuid
from datetime import date
from typing import Optional
from utils.data_loader import get_reward_by_id, get_user_by_id


# ═════════════════════════════════════════════════════════════
# IN-MEMORY STATE
# Tracks balance overrides and stock decrements for the session.
# In production: this is your database layer.
# ═════════════════════════════════════════════════════════════

_balance_overrides: dict[str, int] = {}   # user_id  → current balance
_stock_overrides:   dict[str, int] = {}   # reward_id → current stock
_order_log:         list[dict]     = []   # append-only order history


# ─────────────────────────────────────────────────────────────
# BALANCE HELPERS
# ─────────────────────────────────────────────────────────────

def get_live_balance(user_id: str) -> Optional[int]:
    """
    Returns current balance — override takes priority over JSON.
    """
    if user_id in _balance_overrides:
        return _balance_overrides[user_id]

    user = get_user_by_id(user_id)
    return user["points_balance"] if user else None


def _deduct_balance(user_id: str, points: int) -> int:
    current = get_live_balance(user_id)
    new_balance = current - points
    _balance_overrides[user_id] = new_balance
    return new_balance


# ─────────────────────────────────────────────────────────────
# STOCK HELPERS
# ─────────────────────────────────────────────────────────────

def get_live_stock(reward_id: str) -> Optional[int]:
    """
    Returns current stock — override takes priority over JSON.
    stock == -1 means unlimited (never modified).
    """
    reward = get_reward_by_id(reward_id)
    if not reward:
        return None

    if reward["stock"] == -1:
        return -1  # unlimited — never touch this

    if reward_id in _stock_overrides:
        return _stock_overrides[reward_id]

    return reward["stock"]


def _deduct_stock(reward_id: str) -> None:
    reward = get_reward_by_id(reward_id)
    if not reward or reward["stock"] == -1:
        return  # unlimited — nothing to deduct

    current = get_live_stock(reward_id)
    _stock_overrides[reward_id] = current - 1


# ═════════════════════════════════════════════════════════════
# REDEMPTION VALIDATION
# All 5 constraints re-checked independently of filtering.
# The AI must NEVER bypass this.
# ═════════════════════════════════════════════════════════════

def validate_redemption(
    user_id: str,
    reward_id: str,
) -> dict:
    """
    Re-validates all constraints before redemption.
    Returns:
        { "valid": True }
        { "valid": False, "reason": "...", "code": "..." }
    """

    # ── Load user ────────────────────────────────────────────
    user = get_user_by_id(user_id)
    if not user:
        return {
            "valid": False,
            "reason": "User not found.",
            "code":   "USER_NOT_FOUND"
        }

    # ── Load reward ──────────────────────────────────────────
    reward = get_reward_by_id(reward_id)
    if not reward:
        return {
            "valid": False,
            "reason": "Reward not found.",
            "code":   "REWARD_NOT_FOUND"
        }

    # ── CHECK 1: Balance ─────────────────────────────────────
    live_balance = get_live_balance(user_id)
    if live_balance < reward["points_required"]:
        return {
            "valid":  False,
            "reason": f"Insufficient balance. Need {reward['points_required']} pts, you have {live_balance} pts.",
            "code":   "INSUFFICIENT_BALANCE"
        }

    # ── CHECK 2: Region ──────────────────────────────────────
    availability = reward["region_availability"]
    if "*" not in availability and user["region"] not in availability:
        return {
            "valid":  False,
            "reason": f"This reward is not available in your region ({user['region']}).",
            "code":   "REGION_RESTRICTED"
        }

    # ── CHECK 3: Tier ────────────────────────────────────────
    if user["membership_tier"] not in reward["eligible_tiers"]:
        required = min(
            reward["eligible_tiers"],
            key=lambda t: {"Silver": 1, "Gold": 2, "Platinum": 3}.get(t, 99)
        )
        return {
            "valid":  False,
            "reason": f"This reward requires {required} membership or above.",
            "code":   "TIER_INELIGIBLE"
        }

    # ── CHECK 4: Stock ───────────────────────────────────────
    live_stock = get_live_stock(reward_id)
    if live_stock == 0:
        return {
            "valid":  False,
            "reason": "This reward is currently out of stock.",
            "code":   "OUT_OF_STOCK"
        }

    # ── CHECK 5: Expiry ──────────────────────────────────────
    expiry = reward.get("expiry_date")
    if expiry and date.fromisoformat(expiry) < date.today():
        return {
            "valid":  False,
            "reason": f"This reward expired on {expiry}.",
            "code":   "EXPIRED"
        }

    return {"valid": True}


# ═════════════════════════════════════════════════════════════
# EXECUTE REDEMPTION
# Only called after validate_redemption returns valid=True.
# ═════════════════════════════════════════════════════════════

def execute_redemption(
    user_id: str,
    reward_id: str,
) -> dict:
    """
    Atomically:
      1. Re-validates (safety net)
      2. Deducts balance
      3. Deducts stock
      4. Generates order ID
      5. Logs the order

    Returns RedeemResponse-compatible dict.
    """

    # ── Final safety re-check before mutation ────────────────
    validation = validate_redemption(user_id, reward_id)
    if not validation["valid"]:
        return {
            "success": False,
            "order_id": None,
            "updated_balance": None,
            "error": validation["reason"],
            "code":  validation["code"],
        }

    reward = get_reward_by_id(reward_id)
    points_cost = reward["points_required"]

    # ── Mutate state ─────────────────────────────────────────
    new_balance = _deduct_balance(user_id, points_cost)
    _deduct_stock(reward_id)

    # ── Generate order ───────────────────────────────────────
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"

    order_record = {
        "order_id":    order_id,
        "user_id":     user_id,
        "reward_id":   reward_id,
        "reward_name": reward["name"],
        "points_spent": points_cost,
        "balance_after": new_balance,
        "redeemed_at": date.today().isoformat(),
    }

    _order_log.append(order_record)

    return {
        "success":         True,
        "order_id":        order_id,
        "updated_balance": new_balance,
        "reward_name":     reward["name"],
        "points_spent":    points_cost,
        "error":           None,
    }


# ─────────────────────────────────────────────────────────────
# ORDER HISTORY (for profile / debug use)
# ─────────────────────────────────────────────────────────────

def get_order_history(user_id: Optional[str] = None) -> list:
    if user_id:
        return [o for o in _order_log if o["user_id"] == user_id]
    return _order_log