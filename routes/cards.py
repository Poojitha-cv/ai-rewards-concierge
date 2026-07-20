from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, List, Optional
from services.card_service import recommend_cards

router = APIRouter()


# ── Request / Response models (kept local to this route file) ──

class CardRecommendRequest(BaseModel):
    spend_by_category: Dict[str, float]
    top_n: Optional[int] = 3


class CardResult(BaseModel):
    card_id: str
    card_name: str
    issuer: str
    total_monthly_cashback: float
    breakdown: Dict[str, float]
    annual_fee: int
    net_first_year_value: float
    notes: str


class CardRecommendResponse(BaseModel):
    results: List[CardResult]


@router.post("/recommend", response_model=CardRecommendResponse)
def recommend(req: CardRecommendRequest):
    results = recommend_cards(
        spend_by_category=req.spend_by_category,
        top_n=req.top_n,
    )
    return CardRecommendResponse(results=results)