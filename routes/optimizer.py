from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict
from services.optimizer_service import get_optimal_redemption_plan
from utils.data_loader import get_user_by_id
from services.redemption_service import get_live_balance

router = APIRouter()


class OptimizeRequest(BaseModel):
    user_id: str
    points_budget: int | None = None  # if omitted, uses live balance


class SelectedReward(BaseModel):
    reward_id: str
    name: str
    points_required: int
    category: str
    value_score: float


class OptimizeResponse(BaseModel):
    selected: List[SelectedReward]
    total_points_used: int
    points_remaining: int
    total_value_score: float


@router.post("", response_model=OptimizeResponse)
def optimize(req: OptimizeRequest):
    user = get_user_by_id(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{req.user_id}' not found.")

    budget = req.points_budget
    if budget is None:
        budget = get_live_balance(req.user_id)

    plan = get_optimal_redemption_plan(
        user_region=user["region"],
        user_tier=user["membership_tier"],
        points_budget=budget,
    )

    return OptimizeResponse(**plan)