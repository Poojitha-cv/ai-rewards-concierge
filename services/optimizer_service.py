from typing import List
from models.reward import FilteredReward
from services.filtering import run_eligibility_pipeline
from utils.data_loader import get_all_rewards


# ═════════════════════════════════════════════════════════════
# VALUE METRIC
# We use popularity_score as a proxy for "value" per reward.
# Value-per-point = popularity_score / points_required
# This favors rewards that are both well-liked AND efficient
# use of points, rather than just cheap or just popular.
# ═════════════════════════════════════════════════════════════

def _value_per_point(reward: FilteredReward) -> float:
    if reward.points_required <= 0:
        return 0.0
    return reward.popularity_score / reward.points_required


# ═════════════════════════════════════════════════════════════
# KNAPSACK OPTIMIZER (greedy approximation)
# True 0/1 knapsack is O(n * budget) with dynamic programming —
# overkill here since we only have a handful of eligible rewards.
# A greedy value-per-point approach is simpler, fast, and
# explainable — which matters more for a demo than optimality.
# ═════════════════════════════════════════════════════════════

def optimize_redemption(
    eligible_rewards: List[FilteredReward],
    points_budget: int,
) -> dict:
    """
    Given a points budget, greedily selects the combination of
    eligible rewards that maximizes total value-per-point while
    staying within budget.

    Returns:
        {
            "selected": [ {reward_id, name, points_required, value_score}, ... ],
            "total_points_used": int,
            "points_remaining": int,
            "total_value_score": float,
        }
    """

    # Sort candidates by value-per-point, descending — best "deals" first
    candidates = sorted(
        eligible_rewards,
        key=_value_per_point,
        reverse=True,
    )

    selected = []
    remaining_budget = points_budget
    total_value = 0.0

    for reward in candidates:
        if reward.points_required <= remaining_budget:
            selected.append({
                "reward_id": reward.reward_id,
                "name": reward.name,
                "points_required": reward.points_required,
                "category": reward.category,
                "value_score": round(_value_per_point(reward), 6),
            })
            remaining_budget -= reward.points_required
            total_value += reward.popularity_score

    total_points_used = points_budget - remaining_budget

    return {
        "selected": selected,
        "total_points_used": total_points_used,
        "points_remaining": remaining_budget,
        "total_value_score": round(total_value, 3),
    }


# ═════════════════════════════════════════════════════════════
# PUBLIC ENTRY POINT
# Runs eligibility filtering first (region/tier/stock/expiry —
# NOT balance, since we're optimizing what to do WITH the balance),
# then optimizes.
# ═════════════════════════════════════════════════════════════

def get_optimal_redemption_plan(
    user_region: str,
    user_tier: str,
    points_budget: int,
) -> dict:

    all_rewards = get_all_rewards()

    # Run eligibility on region/tier/stock/expiry using a very high
    # balance ceiling so the balance gate doesn't filter anything out —
    # we WANT all rewards under the points_budget to be considered,
    # the optimizer itself handles the budget constraint.
    filter_result = run_eligibility_pipeline(
        all_rewards=all_rewards,
        user_balance=10_000_000,
        user_region=user_region,
        user_tier=user_tier,
    )

    eligible = filter_result["eligible"]

    return optimize_redemption(eligible, points_budget)