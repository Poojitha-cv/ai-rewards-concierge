from fastapi import APIRouter, HTTPException
from models.api_models import RedeemRequest, RedeemResponse
from services.redemption_service import execute_redemption
from services.context_manager import apply_context_patch
from utils.data_loader import get_user_by_id

router = APIRouter()


@router.post("", response_model=RedeemResponse)
def redeem_reward(req: RedeemRequest):

    # ── 1. Validate user exists ───────────────────────────────
    user = get_user_by_id(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{req.user_id}' not found.")

    # ── 2. Sync session context ───────────────────────────────
    apply_context_patch(req.user_id, req.context)

    # ── 3. Execute redemption (validates + mutates) ───────────
    result = execute_redemption(
        user_id=req.user_id,
        reward_id=req.reward_id,
    )

    # ── 4. Return structured response ─────────────────────────
    if not result["success"]:
        return RedeemResponse(
            success=False,
            error=result["error"],
        )

    return RedeemResponse(
        success=True,
        order_id=result["order_id"],
        updated_balance=result["updated_balance"],
    )