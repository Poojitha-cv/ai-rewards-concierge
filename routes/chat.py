from fastapi import APIRouter, HTTPException
from models.api_models import ChatRequest, RecommendationRequest
from services.intent_service import parse_message
from services.context_manager import apply_context_patch, get_or_create_session
from services.redemption_service import execute_redemption, get_live_balance
from services.claude_service import (
    get_greeting_message,
    get_browse_message,
    get_reject_message,
    get_balance_message,
    get_redeem_success_message,
    get_redeem_failure_message,
)
from routes.recommendations import get_recommendations, _build_fallback_message
from utils.data_loader import get_user_by_id, get_reward_by_id

router = APIRouter()


@router.post("")
async def chat(req: ChatRequest):

    # ── 1. Load user ──────────────────────────────────────────
    user = get_user_by_id(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{req.user_id}' not found.")

    # ── 2. Sync context ───────────────────────────────────────
    ctx = apply_context_patch(req.user_id, req.context)

    # ── 3. Parse intent ───────────────────────────────────────
    parsed    = parse_message(req.message, ctx)
    intent    = parsed["intent"]
    reward_id = parsed["reward_id"]

    live_balance = get_live_balance(req.user_id)

    # ═════════════════════════════════════════════════════════
    # ROUTE: REDEEM
    # ═════════════════════════════════════════════════════════
    if intent == "redeem" and reward_id:

        result = execute_redemption(req.user_id, reward_id)
        reward = get_reward_by_id(reward_id)
        reward_name = reward["name"] if reward else reward_id

        if result["success"]:
            fallback = (
                f"You've successfully redeemed {reward_name}! "
                f"Order ID: {result['order_id']}. "
                f"New balance: {result['updated_balance']:,} pts."
            )
            message = await get_redeem_success_message(
                user_name=user["name"],
                reward_name=reward_name,
                order_id=result["order_id"],
                updated_balance=result["updated_balance"],
                fallback=fallback,
            )
            return {
                "type":            "redemption",
                "message":         message,
                "order_id":        result["order_id"],
                "updated_balance": result["updated_balance"],
                "action":          "redemption_complete",
                "updated_context": ctx.model_dump(),
            }

        else:
            fallback = f"Sorry, I couldn't complete that redemption. {result['error']}"
            message = await get_redeem_failure_message(
                user_name=user["name"],
                reward_name=reward_name,
                error_reason=result["error"],
                fallback=fallback,
            )
            return {
                "type":            "error",
                "message":         message,
                "action":          "show_error",
                "updated_context": ctx.model_dump(),
            }

    # ═════════════════════════════════════════════════════════
    # ROUTE: CHECK BALANCE
    # ═════════════════════════════════════════════════════════
    if intent == "check_balance":
        fallback = f"You currently have {live_balance:,} points, {user['name']}."
        message = await get_balance_message(
            user_name=user["name"],
            balance=live_balance,
            tier=user["membership_tier"],
            fallback=fallback,
        )
        return {
            "type":            "balance",
            "message":         message,
            "action":          "show_balance",
            "updated_balance": live_balance,
            "updated_context": ctx.model_dump(),
        }

    # ═════════════════════════════════════════════════════════
    # ROUTE: BROWSE / GREET / REJECT → recommendations first
    # ═════════════════════════════════════════════════════════
    rec_req = RecommendationRequest(
        user_id=req.user_id,
        message=req.message,
        context=ctx,
    )
    rec_response = get_recommendations(rec_req)
    scored       = rec_response.rewards
    updated_ctx  = rec_response.updated_context

    # ── Build deterministic fallback ──────────────────────────
    fallback = _build_fallback_message(
        intent=intent,
        user_name=user["name"],
        live_balance=live_balance,
        scored=scored,
        category=updated_ctx.active_category,
    )

    # ── Call Claude for the right intent ──────────────────────
    if intent == "greet":
        message = await get_greeting_message(
            user_name=user["name"],
            tier=user["membership_tier"],
            balance=live_balance,
            top_reward=scored[0] if scored else None,
            fallback=fallback,
        )

    elif intent == "reject":
        message = await get_reject_message(
            user_name=user["name"],
            balance=live_balance,
            scored_rewards=scored,
            fallback=fallback,
        )

    else:  # browse, clarify
        message = await get_browse_message(
            user_name=user["name"],
            balance=live_balance,
            intent=intent,
            category=updated_ctx.active_category,
            price_preference=updated_ctx.price_preference,
            scored_rewards=scored,
            fallback=fallback,
        )

    return {
        "type":            "recommendations",
        "message":         message,
        "rewards":         [r.model_dump() for r in scored],
        "action":          rec_response.action,
        "updated_context": updated_ctx.model_dump(),
    }