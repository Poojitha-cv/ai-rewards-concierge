from pydantic import BaseModel
from typing import List, Optional


class Reward(BaseModel):
    reward_id: str
    name: str
    description: str
    category: str                      # "travel", "dining", "shopping", "entertainment"
    points_required: int
    region_availability: List[str]     # ["US", "EU"] or ["*"] for global
    eligible_tiers: List[str]          # ["Silver", "Gold", "Platinum"]
    stock: int                         # -1 = unlimited
    expiry_date: Optional[str] = None  # "YYYY-MM-DD" or null
    popularity_score: float            # 0.0 to 1.0, pre-computed
    partner: str                       # e.g. "Delta Airlines", "Starbucks"


class FilteredReward(Reward):
    """Reward that has passed all eligibility checks — safe to score and show."""
    pass


class ScoredReward(FilteredReward):
    """Reward with computed recommendation score and explanation."""
    score: float
    score_breakdown: dict              # {"category_affinity": 0.8, "affordability": 0.6, ...}
    reason: str                        # Human-readable explanation for the AI to use