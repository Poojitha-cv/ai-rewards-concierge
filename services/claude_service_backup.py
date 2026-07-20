import os
import json
from typing import Optional
from models.reward import ScoredReward
from models.user import SessionContext


# ═════════════════════════════════════════════════════════════
# CONFIG
# ═════════════════════════════════════════════════════════════

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODEL      = "claude-sonnet-4-20250514"
MAX_TOKENS        = 400   # keep responses concise for chat UI


# ═════════════════════════════════════════════════════════════
# SYSTEM PROMPT
# Defines Claude's role, constraints, and output contract.
# ═════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """
You are an AI Rewards Concierge for a loyalty program.
Your job is ONLY to phrase responses naturally and warmly.

STRICT RULES:
- You NEVER decide which rewards to show. The backend already did that.
- You NEVER check eligibility, balance, or stock. The backend already did that.
- You NEVER make up reward names, points, or details. Use only what is given.
- You NEVER execute or confirm redemptions yourself.
- Keep responses under 3 sentences unless explaining multiple rewards.
- Be warm, concise, and helpful. No filler phrases like "Certainly!" or "Of course!".
- If rewards are provided, reference them by name naturally.
- If no rewards are provided, empathize and suggest the user try different preferences.

OUTPUT FORMAT:
Return only the conversational message string. No JSON. No markdown. No bullet points.
The frontend renders reward cards separately — you only write the chat message.
""".strip()


# ═════════════════════════════════════════════════════════════
# PROMPT BUILDERS
# Each intent gets a focused, minimal prompt.
# Claude is given facts, not asked to reason.
# ═════════════════════════════════════════════════════════════

def _build_greet_prompt(
    user_name: str,
    tier: str,
    balance: int,
    top_reward: Optional[ScoredReward],
) -> str:

    reward_hint = ""
    if top_reward:
        reward_hint = (
            f"The backend has already selected their top recommendation: "
            f"'{top_reward.name}' ({top_reward.points_required} pts). "
            f"Reason computed by backend: {top_reward.reason}"
        )

    return f"""
User '{user_name}' just opened the rewards portal.
They are a {tier} member with {balance:,} points.
{reward_hint}

Write a warm, personalized greeting that mentions their balance
and naturally leads into the reward shown below.
""".strip()


def _build_browse_prompt(
    user_name: str,
    balance: int,
    intent: str,
    category: Optional[str],
    price_preference: Optional[str],
    scored_rewards: list[ScoredReward],
) -> str:

    rewards_summary = "\n".join([
        f"- {r.name} ({r.points_required} pts): {r.reason}"
        for r in scored_rewards
    ])

    category_note = f"User asked for: {category} rewards." if category else ""
    price_note    = f"User wants {price_preference}-cost rewards." if price_preference else ""

    return f"""
User '{user_name}' has {balance:,} points. Intent: {intent}.
{category_note} {price_note}

The backend selected these eligible, scored rewards:
{rewards_summary if rewards_summary else "No rewards matched the filters."}

Write 1-2 sentences introducing these options naturally.
Reference the top reward by name. Do not list all rewards — the frontend shows cards.
""".strip()


def _build_reject_prompt(
    user_name: str,
    balance: int,
    scored_rewards: list[ScoredReward],
) -> str:

    if not scored_rewards:
        return f"""
User '{user_name}' rejected the previous recommendations.
The backend found no more eligible rewards for their profile (balance: {balance:,} pts).
Write a short empathetic message and suggest they try a different category or check back later.
""".strip()

    top = scored_rewards[0]
    return f"""
User '{user_name}' rejected previous recommendations.
The backend found fresh alternatives. Top new option: '{top.name}' ({top.points_required} pts).
Reason: {top.reason}

Write 1 sentence acknowledging their preference and introducing the new options.
""".strip()


def _build_balance_prompt(
    user_name: str,
    balance: int,
    tier: str,
) -> str:
    return f"""
User '{user_name}' asked about their points balance.
Current balance: {balance:,} points. Membership tier: {tier}.

Write one friendly sentence confirming their balance.
If the balance is high (>10000), add a brief encouragement to redeem something nice.
If the balance is low (<1000), keep it neutral — don't make them feel bad.
""".strip()


def _build_redeem_success_prompt(
    user_name: str,
    reward_name: str,
    order_id: str,
    updated_balance: int,
) -> str:
    return f"""
User '{user_name}' just successfully redeemed '{reward_name}'.
Order ID: {order_id}. New balance: {updated_balance:,} points.

Write one warm congratulatory sentence mentioning the reward name and new balance.
""".strip()


def _build_redeem_failure_prompt(
    user_name: str,
    reward_name: str,
    error_reason: str,
) -> str:
    return f"""
User '{user_name}' tried to redeem '{reward_name}' but it failed.
Backend reason: {error_reason}

Write one empathetic sentence explaining the issue in plain language.
Do not mention technical error codes.
""".strip()


# ═════════════════════════════════════════════════════════════
# CORE API CALL
# ═════════════════════════════════════════════════════════════

async def _call_claude(user_prompt: str) -> Optional[str]:
    """
    Calls Claude API. Returns message string or None on failure.
    Never raises — caller handles fallback.
    """

    if not ANTHROPIC_API_KEY:
        return None

    try:
        import httpx

        headers = {
            "x-api-key":         ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type":      "application/json",
        }

        payload = {
            "model":      CLAUDE_MODEL,
            "max_tokens": MAX_TOKENS,
            "system":     SYSTEM_PROMPT,
            "messages": [
                {"role": "user", "content": user_prompt}
            ],
        }

        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=payload,
            )

        if response.status_code != 200:
            return None

        data = response.json()
        return data["content"][0]["text"].strip()

    except Exception:
        # Silent failure — caller uses deterministic fallback
        return None


# ═════════════════════════════════════════════════════════════
# PUBLIC INTERFACE
# One function per intent — routes call these directly.
# ═════════════════════════════════════════════════════════════

async def get_greeting_message(
    user_name: str,
    tier: str,
    balance: int,
    top_reward: Optional[ScoredReward],
    fallback: str,
) -> str:
    prompt = _build_greet_prompt(user_name, tier, balance, top_reward)
    return await _call_claude(prompt) or fallback


async def get_browse_message(
    user_name: str,
    balance: int,
    intent: str,
    category: Optional[str],
    price_preference: Optional[str],
    scored_rewards: list[ScoredReward],
    fallback: str,
) -> str:
    prompt = _build_browse_prompt(
        user_name, balance, intent, category, price_preference, scored_rewards
    )
    return await _call_claude(prompt) or fallback


async def get_reject_message(
    user_name: str,
    balance: int,
    scored_rewards: list[ScoredReward],
    fallback: str,
) -> str:
    prompt = _build_reject_prompt(user_name, balance, scored_rewards)
    return await _call_claude(prompt) or fallback


async def get_balance_message(
    user_name: str,
    balance: int,
    tier: str,
    fallback: str,
) -> str:
    prompt = _build_balance_prompt(user_name, balance, tier)
    return await _call_claude(prompt) or fallback


async def get_redeem_success_message(
    user_name: str,
    reward_name: str,
    order_id: str,
    updated_balance: int,
    fallback: str,
) -> str:
    prompt = _build_redeem_success_prompt(
        user_name, reward_name, order_id, updated_balance
    )
    return await _call_claude(prompt) or fallback


async def get_redeem_failure_message(
    user_name: str,
    reward_name: str,
    error_reason: str,
    fallback: str,
) -> str:
    prompt = _build_redeem_failure_prompt(user_name, reward_name, error_reason)
    return await _call_claude(prompt) or fallback