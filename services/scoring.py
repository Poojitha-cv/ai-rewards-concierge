from typing import List
from models.reward import FilteredReward, ScoredReward


# ═════════════════════════════════════════════════════════════
# WEIGHTS  (must sum to 1.0)
# ═════════════════════════════════════════════════════════════

WEIGHT_CATEGORY_AFFINITY = 0.35
WEIGHT_AFFORDABILITY     = 0.30
WEIGHT_RECENCY           = 0.20
WEIGHT_POPULARITY        = 0.15

TOP_N                    = 3
DIVERSITY_PENALTY        = 0.15   # applied per extra reward in same category


# ═════════════════════════════════════════════════════════════
# FACTOR 1 — Category Affinity  (0.0 → 1.0)
# How well does this reward's category match user preferences?
# First preference = 1.0, second = 0.7, others = 0.2
# ═════════════════════════════════════════════════════════════

def score_category_affinity(
    reward_category: str,
    user_preferences: List[str]
) -> float:

    if not user_preferences:
        return 0.2

    pref_map = {}
    for i, pref in enumerate(user_preferences):
        if i == 0:
            pref_map[pref] = 1.0
        elif i == 1:
            pref_map[pref] = 0.7
        else:
            pref_map[pref] = 0.4

    return pref_map.get(reward_category, 0.2)


# ═════════════════════════════════════════════════════════════
# FACTOR 2 — Affordability  (0.0 → 1.0)
# How affordable is the reward relative to user's balance?
# Cheaper relative to balance = higher score.
# Formula: 1 - (points_required / balance), clamped to [0, 1]
# ═════════════════════════════════════════════════════════════

def score_affordability(
    points_required: int,
    user_balance: int
) -> float:

    if user_balance <= 0:
        return 0.0

    ratio = points_required / user_balance
    score = 1.0 - ratio

    return max(0.0, min(1.0, score))


# ═════════════════════════════════════════════════════════════
# FACTOR 3 — Recency  (0.0 → 1.0)
# Has the user redeemed this reward before?
# Never redeemed = 1.0 (fresh, show it)
# Redeemed recently = lower score (avoid repetition)
# joined_months_ago used as proxy for how "stale" history is
# ═════════════════════════════════════════════════════════════

def score_recency(
    reward_id: str,
    redemption_history: List[str],
    joined_months_ago: int
) -> float:

    if reward_id not in redemption_history:
        return 1.0

    # How many times has user redeemed this?
    redemption_count = redemption_history.count(reward_id)

    # Penalty decays over time — longer members get less penalty
    time_decay = min(1.0, joined_months_ago / 24)   # caps at 24 months
    penalty = 0.4 * redemption_count * (1.0 - time_decay)

    return max(0.0, 1.0 - penalty)


# ═════════════════════════════════════════════════════════════
# FACTOR 4 — Popularity  (0.0 → 1.0)
# Pre-computed in rewards.json — used directly.
# ═════════════════════════════════════════════════════════════

def score_popularity(popularity_score: float) -> float:
    return max(0.0, min(1.0, popularity_score))


# ═════════════════════════════════════════════════════════════
# DIVERSITY PENALTY
# If multiple rewards in the same category are already
# in the scored list, penalize the later ones.
# Prevents returning 3 travel rewards when user wants variety.
# ═════════════════════════════════════════════════════════════

def apply_diversity_penalty(
    scored_rewards: List[dict],
) -> List[dict]:

    category_count = {}

    for item in scored_rewards:
        cat = item["reward"].category
        count = category_count.get(cat, 0)

        if count > 0:
            penalty = DIVERSITY_PENALTY * count
            item["score"] = max(0.0, item["score"] - penalty)

        category_count[cat] = count + 1

    return scored_rewards


# ═════════════════════════════════════════════════════════════
# REASON BUILDER
# Builds a human-readable explanation string for each reward.
# The AI uses this directly in its response — no hallucination.
# ═════════════════════════════════════════════════════════════

def build_reason(
    reward: FilteredReward,
    breakdown: dict,
    user_preferences: List[str]
) -> str:

    reasons = []

    if breakdown["category_affinity"] >= 0.7:
        reasons.append(f"matches your interest in {reward.category}")

    if breakdown["affordability"] >= 0.6:
        reasons.append(f"well within your points budget")
    elif breakdown["affordability"] >= 0.3:
        reasons.append(f"fits your current balance")

    if breakdown["recency"] == 1.0:
        reasons.append(f"something you haven't tried yet")

    if breakdown["popularity"] >= 0.8:
        reasons.append(f"highly popular with members like you")

    if not reasons:
        reasons.append(f"a solid match for your profile")

    return ", ".join(reasons).capitalize() + "."


# ═════════════════════════════════════════════════════════════
# MASTER SCORER
# Scores all eligible rewards and returns top N.
# ═════════════════════════════════════════════════════════════

def score_and_rank(
    eligible_rewards: List[FilteredReward],
    user_balance: int,
    user_preferences: List[str],
    redemption_history: List[str],
    joined_months_ago: int,
    rejected_reward_ids: List[str] = [],   # from session context
    top_n: int = TOP_N,
) -> List[ScoredReward]:
    """
    Scores each eligible reward across 4 factors,
    applies diversity penalty, returns top N as ScoredReward objects.
    """

    # Exclude rewards the user has already rejected this session
    candidates = [
        r for r in eligible_rewards
        if r.reward_id not in rejected_reward_ids
    ]

    scored = []

    for reward in candidates:

        # ── Compute each factor ──────────────────────────────
        cat_score  = score_category_affinity(reward.category, user_preferences)
        aff_score  = score_affordability(reward.points_required, user_balance)
        rec_score  = score_recency(reward.reward_id, redemption_history, joined_months_ago)
        pop_score  = score_popularity(reward.popularity_score)

        # ── Weighted sum ─────────────────────────────────────
        total = (
            WEIGHT_CATEGORY_AFFINITY * cat_score +
            WEIGHT_AFFORDABILITY     * aff_score +
            WEIGHT_RECENCY           * rec_score +
            WEIGHT_POPULARITY        * pop_score
        )

        breakdown = {
            "category_affinity": round(cat_score, 3),
            "affordability":     round(aff_score, 3),
            "recency":           round(rec_score, 3),
            "popularity":        round(pop_score, 3),
        }

        scored.append({
            "reward":     reward,
            "score":      total,
            "breakdown":  breakdown,
        })

    # ── Sort by score descending ─────────────────────────────
    scored.sort(key=lambda x: x["score"], reverse=True)

    # ── Apply diversity penalty AFTER initial sort ───────────
    scored = apply_diversity_penalty(scored)

    # ── Re-sort after penalty ────────────────────────────────
    scored.sort(key=lambda x: x["score"], reverse=True)

    # ── Take top N and build ScoredReward objects ────────────
    top = scored[:top_n]

    result = []
    for item in top:
        reward   = item["reward"]
        score    = item["score"]
        breakdown = item["breakdown"]
        reason   = build_reason(reward, breakdown, user_preferences)

        result.append(ScoredReward(
            **reward.model_dump(),
            score=round(score, 4),
            score_breakdown=breakdown,
            reason=reason,
        ))

    return result