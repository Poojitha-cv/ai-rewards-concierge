from fastapi import APIRouter, HTTPException
from models.api_models import RecommendationRequest, RecommendationResponse
from models.user import SessionContext
from services.filtering import run_eligibility_pipeline
from services.scoring import score_and_rank
from services.intent_service import parse_message
from services.context_manager import (
    apply_context_patch,
    set_active_category,
    set_price_preference,
    set_session_intent,
    update_last_recommended,
    reject_reward,
    get_or_create_session,
)
from services.redemption_service import get_live_balance
from utils.data_loader import get_all_rewards, get_user_by_id

router = APIRouter()


@router.post("", response_model=RecommendationResponse)
def get_recommendations(req: RecommendationRequest):

    # ── 1. Load user ─────────────────────────────────────────
    user = get_user_by_id(req.user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"User '{req.user_id}' not found.")

    # ── 2. Sync session context from request ─────────────────
    ctx = apply_context_patch(req.user_id, req.context)

    # ── 3. Parse user message → intent + signals ─────────────
    parsed = parse_message(req.message, ctx)
    intent           = parsed["intent"]
    category_signal  = parsed["category"]
    price_signal     = parsed["price_preference"]

    # ── 4. Update context with signals from this message ─────
    if category_signal:
        ctx = set_active_category(req.user_id, category_signal)
    if price_signal:
        ctx = set_price_preference(req.user_id, price_signal)

    ctx = set_session_intent(req.user_id, intent)

    # ── 5. Handle reject intent — mark last recommended as rejected
    if intent == "reject":
        for rid in ctx.last_recommended_ids:
            reject_reward(req.user_id, rid)
        ctx = get_or_create_session(req.user_id)

    # ── 6. Get live balance ───────────────────────────────────
    live_balance = get_live_balance(req.user_id)

    # ── 7. Run eligibility filter pipeline ───────────────────
    all_rewards = get_all_rewards()
    filter_result = run_eligibility_pipeline(
        all_rewards=all_rewards,
        user_balance=live_balance,
        user_region=user["region"],
        user_tier=user["membership_tier"],
    )
    eligible = filter_result["eligible"]

    # ── 8. Apply category filter if user specified one ────────
    if ctx.active_category:
        eligible = [r for r in eligible if r.category == ctx.active_category]

    # ── 9. Apply price preference filter ─────────────────────
    if ctx.price_preference == "low":
        eligible = [r for r in eligible if r.points_required <= 2000]
    elif ctx.price_preference == "mid":
        eligible = [r for r in eligible if 2000 < r.points_required <= 6000]
    elif ctx.price_preference == "high":
        eligible = [r for r in eligible if r.points_required > 6000]

    # ── 10. Score and rank ────────────────────────────────────
    scored = score_and_rank(
        eligible_rewards=eligible,
        user_balance=live_balance,
        user_preferences=user["category_preferences"],
        redemption_history=user["redemption_history"],
        joined_months_ago=user["joined_months_ago"],
        rejected_reward_ids=ctx.rejected_reward_ids,
    )

    # ── 11. Update session with what we just recommended ──────
    recommended_ids = [r.reward_id for r in scored]
    ctx = update_last_recommended(req.user_id, recommended_ids)

    # ── 12. Build concierge message (deterministic fallback) ──
    #        Claude will override this — but it works standalone too
    concierge_message = _build_fallback_message(
        intent=intent,
        user_name=user["name"],
        live_balance=live_balance,
        scored=scored,
        category=ctx.active_category,
    )

    # ── 13. Determine action hint for frontend ────────────────
    action = "show_rewards" if scored else "ask_clarification"
    if intent == "check_balance":
        action = "show_balance"

    return RecommendationResponse(
        concierge_message=concierge_message,
        rewards=scored,
        action=action,
        updated_context=ctx,
    )


def _build_fallback_message(
    intent: str,
    user_name: str,
    live_balance: int,
    scored: list,
    category: str | None,
) -> str:
    """
    Deterministic message builder.
    Used when Claude is unavailable or not yet integrated.
    """
    if intent == "check_balance":
        return f"You currently have {live_balance:,} points, {user_name}."

    if intent == "greet":
        return (
            f"Welcome back, {user_name}! You have {live_balance:,} points. "
            f"Here are some rewards you can redeem today."
        )

    if intent == "reject":
        if scored:
            return f"No problem! Here are some different options for you, {user_name}."
        return (
            f"I've gone through all available rewards for your profile, {user_name}. "
            f"It looks like I've shown you everything eligible right now."
        )

    if not scored:
        cat_note = f" in {category}" if category else ""
        return (
            f"I couldn't find any eligible rewards{cat_note} "
            f"matching your current balance of {live_balance:,} points."
        )

    top = scored[0]
    return (
        f"Based on your profile, here are my top picks for you, {user_name}. "
        f"My top recommendation is the {top.name}. {top.reason.split('—')[-1].strip().capitalize()}"
    )