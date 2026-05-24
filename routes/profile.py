from fastapi import APIRouter, HTTPException
from models.api_models import ProfileResponse
from services.redemption_service import get_live_balance, get_order_history
from services.context_manager import get_or_create_session
from utils.data_loader import get_user_by_id

router = APIRouter()


@router.get("/{user_id}", response_model=ProfileResponse)
def get_profile(user_id: str):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found.")

    # Always return live balance, not stale JSON value
    live_balance = get_live_balance(user_id)

    return ProfileResponse(
        user_id=user["user_id"],
        name=user["name"],
        points_balance=live_balance,
        membership_tier=user["membership_tier"],
        region=user["region"],
        category_preferences=user["category_preferences"],
    )


@router.get("/{user_id}/orders")
def get_orders(user_id: str):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found.")

    return {
        "user_id": user_id,
        "orders": get_order_history(user_id)
    }


@router.get("/{user_id}/session")
def get_session(user_id: str):
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found.")

    ctx = get_or_create_session(user_id)
    return ctx.model_dump()