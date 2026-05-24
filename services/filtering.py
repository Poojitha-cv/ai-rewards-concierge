from datetime import date
from typing import List, Tuple
from models.reward import Reward, FilteredReward


# ── Type alias for rejected rewards with reason ───────────────
RejectionLog = List[Tuple[str, str]]   # [(reward_id, reason), ...]


# ═════════════════════════════════════════════════════════════
# GATE 1 — Balance Check
# User must have enough points to redeem the reward.
# ═════════════════════════════════════════════════════════════

def filter_by_balance(
    rewards: List[dict],
    user_balance: int
) -> Tuple[List[dict], RejectionLog]:

    passed, rejected = [], []

    for r in rewards:
        if user_balance >= r["points_required"]:
            passed.append(r)
        else:
            rejected.append((
                r["reward_id"],
                f"Insufficient balance: need {r['points_required']}, have {user_balance}"
            ))

    return passed, rejected


# ═════════════════════════════════════════════════════════════
# GATE 2 — Region Check
# Reward must be available in the user's region.
# "*" in region_availability means globally available.
# ═════════════════════════════════════════════════════════════

def filter_by_region(
    rewards: List[dict],
    user_region: str
) -> Tuple[List[dict], RejectionLog]:

    passed, rejected = [], []

    for r in rewards:
        availability = r["region_availability"]
        if "*" in availability or user_region in availability:
            passed.append(r)
        else:
            rejected.append((
                r["reward_id"],
                f"Not available in region: {user_region}"
            ))

    return passed, rejected


# ═════════════════════════════════════════════════════════════
# GATE 3 — Membership Tier Check
# Reward must be unlocked for the user's tier.
# Tier hierarchy: Silver < Gold < Platinum
# ═════════════════════════════════════════════════════════════

TIER_RANK = {"Silver": 1, "Gold": 2, "Platinum": 3}

def filter_by_tier(
    rewards: List[dict],
    user_tier: str
) -> Tuple[List[dict], RejectionLog]:

    passed, rejected = [], []
    user_rank = TIER_RANK.get(user_tier, 0)

    for r in rewards:
        # Reward is accessible if user's tier appears in eligible_tiers
        eligible = r["eligible_tiers"]
        if user_tier in eligible:
            passed.append(r)
        else:
            # Tell the user which tier they'd need
            min_required = min(eligible, key=lambda t: TIER_RANK.get(t, 99))
            rejected.append((
                r["reward_id"],
                f"Requires {min_required} tier or above (you are {user_tier})"
            ))

    return passed, rejected


# ═════════════════════════════════════════════════════════════
# GATE 4 — Stock Check
# stock == -1 means unlimited.
# stock == 0 means out of stock — reject.
# ═════════════════════════════════════════════════════════════

def filter_by_stock(
    rewards: List[dict]
) -> Tuple[List[dict], RejectionLog]:

    passed, rejected = [], []

    for r in rewards:
        stock = r["stock"]
        if stock == -1 or stock > 0:
            passed.append(r)
        else:
            rejected.append((
                r["reward_id"],
                "Out of stock"
            ))

    return passed, rejected


# ═════════════════════════════════════════════════════════════
# GATE 5 — Expiry Check
# Rewards with expiry_date in the past are rejected.
# Rewards with expiry_date = null never expire.
# ═════════════════════════════════════════════════════════════

def filter_by_expiry(
    rewards: List[dict]
) -> Tuple[List[dict], RejectionLog]:

    passed, rejected = [], []
    today = date.today()

    for r in rewards:
        expiry = r.get("expiry_date")

        if expiry is None:
            passed.append(r)
        else:
            expiry_date = date.fromisoformat(expiry)
            if expiry_date >= today:
                passed.append(r)
            else:
                rejected.append((
                    r["reward_id"],
                    f"Expired on {expiry}"
                ))

    return passed, rejected


# ═════════════════════════════════════════════════════════════
# MASTER PIPELINE
# Runs all 5 gates in order.
# Returns eligible rewards + a structured rejection log.
# ═════════════════════════════════════════════════════════════

def run_eligibility_pipeline(
    all_rewards: List[dict],
    user_balance: int,
    user_region: str,
    user_tier: str,
) -> dict:
    """
    Runs all 5 constraint filters in sequence.

    Returns:
        {
            "eligible": [FilteredReward, ...],
            "rejection_log": {
                "balance":  [(reward_id, reason), ...],
                "region":   [...],
                "tier":     [...],
                "stock":    [...],
                "expiry":   [...],
            },
            "total_checked": int,
            "total_eligible": int,
        }
    """

    rejection_log = {}

    # Gate 1 — Balance
    rewards, rejection_log["balance"] = filter_by_balance(
        all_rewards, user_balance
    )

    # Gate 2 — Region
    rewards, rejection_log["region"] = filter_by_region(
        rewards, user_region
    )

    # Gate 3 — Tier
    rewards, rejection_log["tier"] = filter_by_tier(
        rewards, user_tier
    )

    # Gate 4 — Stock
    rewards, rejection_log["stock"] = filter_by_stock(rewards)

    # Gate 5 — Expiry
    rewards, rejection_log["expiry"] = filter_by_expiry(rewards)

    # Cast to FilteredReward so downstream services know these are clean
    eligible = [FilteredReward(**r) for r in rewards]

    return {
        "eligible": eligible,
        "rejection_log": rejection_log,
        "total_checked": len(all_rewards),
        "total_eligible": len(eligible),
    }