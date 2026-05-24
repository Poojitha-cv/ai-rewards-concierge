from typing import Dict, Optional
from models.user import SessionContext


# ═════════════════════════════════════════════════════════════
# IN-MEMORY SESSION STORE
# Key: user_id  →  Value: SessionContext
# In production this would be Redis. For hackathon: dict is fine.
# ═════════════════════════════════════════════════════════════

_sessions: Dict[str, SessionContext] = {}


# ─────────────────────────────────────────────────────────────
# GET or CREATE a session for a user
# ─────────────────────────────────────────────────────────────

def get_or_create_session(user_id: str) -> SessionContext:
    if user_id not in _sessions:
        _sessions[user_id] = SessionContext(user_id=user_id)
    return _sessions[user_id]


# ─────────────────────────────────────────────────────────────
# GET session (returns None if doesn't exist)
# ─────────────────────────────────────────────────────────────

def get_session(user_id: str) -> Optional[SessionContext]:
    return _sessions.get(user_id)


# ─────────────────────────────────────────────────────────────
# SAVE / OVERWRITE session
# ─────────────────────────────────────────────────────────────

def save_session(context: SessionContext) -> SessionContext:
    _sessions[context.user_id] = context
    return context


# ─────────────────────────────────────────────────────────────
# RESET session (on logout or explicit reset)
# ─────────────────────────────────────────────────────────────

def reset_session(user_id: str) -> SessionContext:
    fresh = SessionContext(user_id=user_id)
    _sessions[user_id] = fresh
    return fresh


# ─────────────────────────────────────────────────────────────
# MARK a reward as rejected this session
# Called when user says "not interested", "show me something else"
# ─────────────────────────────────────────────────────────────

def reject_reward(user_id: str, reward_id: str) -> SessionContext:
    ctx = get_or_create_session(user_id)

    if reward_id not in ctx.rejected_reward_ids:
        ctx.rejected_reward_ids.append(reward_id)

    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE last recommended reward IDs
# Called after every recommendation response
# ─────────────────────────────────────────────────────────────

def update_last_recommended(
    user_id: str,
    reward_ids: list[str]
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.last_recommended_ids = reward_ids
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE active category
# Called when user expresses a category preference in chat
# e.g. "show me travel rewards"
# ─────────────────────────────────────────────────────────────

def set_active_category(
    user_id: str,
    category: Optional[str]
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.active_category = category
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE price preference
# Called when user signals budget intent
# e.g. "something cheap", "I want to splurge"
# ─────────────────────────────────────────────────────────────

def set_price_preference(
    user_id: str,
    preference: Optional[str]   # "low", "mid", "high"
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.price_preference = preference
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE session intent
# Called after intent detection on each user message
# ─────────────────────────────────────────────────────────────

def set_session_intent(
    user_id: str,
    intent: Optional[str]   # "browse", "redeem", "check_balance", "reject", "clarify"
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.session_intent = intent
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# APPLY a context patch (partial update from API request body)
# Frontend can send back the context it received and we merge it
# ─────────────────────────────────────────────────────────────

def apply_context_patch(
    user_id: str,
    patch: SessionContext
) -> SessionContext:
    """
    Merges incoming context from the request into the server session.
    Server state wins for rejected_reward_ids (append-only).
    Frontend state wins for active_category, price_preference, session_intent.
    """
    server_ctx = get_or_create_session(user_id)

    # Frontend-driven fields — trust the frontend
    if patch.active_category is not None:
        server_ctx.active_category = patch.active_category

    if patch.price_preference is not None:
        server_ctx.price_preference = patch.price_preference

    if patch.session_intent is not None:
        server_ctx.session_intent = patch.session_intent

    # Server-driven field — merge, never overwrite
    for rid in patch.rejected_reward_ids:
        if rid not in server_ctx.rejected_reward_ids:
            server_ctx.rejected_reward_ids.append(rid)

    # last_recommended comes from server, ignore frontend value
    return save_session(server_ctx)


# ─────────────────────────────────────────────────────────────
# DEBUG — dump all active sessions (remove before production)
# ─────────────────────────────────────────────────────────────

def dump_all_sessions() -> dict:
    return {uid: ctx.model_dump() for uid, ctx in _sessions.items()}