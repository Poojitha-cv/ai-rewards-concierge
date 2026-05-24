from pydantic import BaseModel
from typing import List, Optional, Any
from models.reward import ScoredReward
from models.user import SessionContext


# ── Request bodies ──────────────────────────────────────────

class RecommendationRequest(BaseModel):
    user_id: str
    message: str                        # what the user typed
    context: SessionContext


class RedeemRequest(BaseModel):
    user_id: str
    reward_id: str
    context: SessionContext


class ChatRequest(BaseModel):
    user_id: str
    message: str
    context: SessionContext


# ── Response bodies ─────────────────────────────────────────

class RecommendationResponse(BaseModel):
    concierge_message: str
    rewards: List[ScoredReward]
    action: Optional[str] = None        # "show_rewards", "confirm_redeem", "ask_clarification"
    updated_context: SessionContext


class RedeemResponse(BaseModel):
    success: bool
    order_id: Optional[str] = None
    updated_balance: Optional[int] = None
    error: Optional[str] = None


class ProfileResponse(BaseModel):
    user_id: str
    name: str
    points_balance: int
    membership_tier: str
    region: str
    category_preferences: List[str]