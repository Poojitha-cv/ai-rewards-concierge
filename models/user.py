from pydantic import BaseModel
from typing import List, Optional


class UserProfile(BaseModel):
    user_id: str
    name: str
    email: str
    region: str                        # e.g. "US", "EU", "IN"
    membership_tier: str               # "Silver", "Gold", "Platinum"
    points_balance: int
    category_preferences: List[str]    # e.g. ["travel", "dining"]
    redemption_history: List[str]      # list of reward_ids redeemed
    joined_months_ago: int             # used for recency scoring


class SessionContext(BaseModel):
    user_id: str
    active_category: Optional[str] = None
    price_preference: Optional[str] = None   # "low", "mid", "high"
    rejected_reward_ids: List[str] = []
    last_recommended_ids: List[str] = []
    session_intent: Optional[str] = None     # "browse", "redeem", "check_balance"