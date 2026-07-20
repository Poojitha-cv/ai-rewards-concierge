# from typing import Dict, Optional
# from models.user import SessionContext


# # ═════════════════════════════════════════════════════════════
# # IN-MEMORY SESSION STORE
# # Key: user_id  →  Value: SessionContext
# # In production this would be Redis. For hackathon: dict is fine.
# # ═════════════════════════════════════════════════════════════

# _sessions: Dict[str, SessionContext] = {}


# # ─────────────────────────────────────────────────────────────
# # GET or CREATE a session for a user
# # ─────────────────────────────────────────────────────────────

# def get_or_create_session(user_id: str) -> SessionContext:
#     if user_id not in _sessions:
#         _sessions[user_id] = SessionContext(user_id=user_id)
#     return _sessions[user_id]


# # ─────────────────────────────────────────────────────────────
# # GET session (returns None if doesn't exist)
# # ─────────────────────────────────────────────────────────────

# def get_session(user_id: str) -> Optional[SessionContext]:
#     return _sessions.get(user_id)


# # ─────────────────────────────────────────────────────────────
# # SAVE / OVERWRITE session
# # ─────────────────────────────────────────────────────────────

# def save_session(context: SessionContext) -> SessionContext:
#     _sessions[context.user_id] = context
#     return context


# # ─────────────────────────────────────────────────────────────
# # RESET session (on logout or explicit reset)
# # ─────────────────────────────────────────────────────────────

# def reset_session(user_id: str) -> SessionContext:
#     fresh = SessionContext(user_id=user_id)
#     _sessions[user_id] = fresh
#     return fresh


# # ─────────────────────────────────────────────────────────────
# # MARK a reward as rejected this session
# # Called when user says "not interested", "show me something else"
# # ─────────────────────────────────────────────────────────────

# def reject_reward(user_id: str, reward_id: str) -> SessionContext:
#     ctx = get_or_create_session(user_id)

#     if reward_id not in ctx.rejected_reward_ids:
#         ctx.rejected_reward_ids.append(reward_id)

#     return save_session(ctx)


# # ─────────────────────────────────────────────────────────────
# # UPDATE last recommended reward IDs
# # Called after every recommendation response
# # ─────────────────────────────────────────────────────────────

# def update_last_recommended(
#     user_id: str,
#     reward_ids: list[str]
# ) -> SessionContext:

#     ctx = get_or_create_session(user_id)
#     ctx.last_recommended_ids = reward_ids
#     return save_session(ctx)


# # ─────────────────────────────────────────────────────────────
# # UPDATE active category
# # Called when user expresses a category preference in chat
# # e.g. "show me travel rewards"
# # ─────────────────────────────────────────────────────────────

# def set_active_category(
#     user_id: str,
#     category: Optional[str]
# ) -> SessionContext:

#     ctx = get_or_create_session(user_id)
#     ctx.active_category = category
#     return save_session(ctx)


# # ─────────────────────────────────────────────────────────────
# # UPDATE price preference
# # Called when user signals budget intent
# # e.g. "something cheap", "I want to splurge"
# # ─────────────────────────────────────────────────────────────

# def set_price_preference(
#     user_id: str,
#     preference: Optional[str]   # "low", "mid", "high"
# ) -> SessionContext:

#     ctx = get_or_create_session(user_id)
#     ctx.price_preference = preference
#     return save_session(ctx)


# # ─────────────────────────────────────────────────────────────
# # UPDATE session intent
# # Called after intent detection on each user message
# # ─────────────────────────────────────────────────────────────

# def set_session_intent(
#     user_id: str,
#     intent: Optional[str]   # "browse", "redeem", "check_balance", "reject", "clarify"
# ) -> SessionContext:

#     ctx = get_or_create_session(user_id)
#     ctx.session_intent = intent
#     return save_session(ctx)


# # ─────────────────────────────────────────────────────────────
# # APPLY a context patch (partial update from API request body)
# # Frontend can send back the context it received and we merge it
# # ─────────────────────────────────────────────────────────────

# def apply_context_patch(
#     user_id: str,
#     patch: SessionContext
# ) -> SessionContext:
#     """
#     Merges incoming context from the request into the server session.
#     Server state wins for rejected_reward_ids (append-only).
#     Frontend state wins for active_category, price_preference, session_intent.
#     """
#     server_ctx = get_or_create_session(user_id)

#     # Frontend-driven fields — trust the frontend
#     if patch.active_category is not None:
#         server_ctx.active_category = patch.active_category

#     if patch.price_preference is not None:
#         server_ctx.price_preference = patch.price_preference

#     if patch.session_intent is not None:
#         server_ctx.session_intent = patch.session_intent

#     # Server-driven field — merge, never overwrite
#     for rid in patch.rejected_reward_ids:
#         if rid not in server_ctx.rejected_reward_ids:
#             server_ctx.rejected_reward_ids.append(rid)

#     # last_recommended comes from server, ignore frontend value
#     return save_session(server_ctx)


# # ─────────────────────────────────────────────────────────────
# # DEBUG — dump all active sessions (remove before production)
# # ─────────────────────────────────────────────────────────────

# def dump_all_sessions() -> dict:
#     return {uid: ctx.model_dump() for uid, ctx in _sessions.items()}


import sqlite3
import json
import os
from typing import Dict, Optional
from models.user import SessionContext


# ═════════════════════════════════════════════════════════════
# SQLITE SETUP
# One file-based database, created automatically on first run.
# ═════════════════════════════════════════════════════════════

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "concierge.db")


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # lets us access columns by name
    return conn


def _init_db() -> None:
    conn = _get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            user_id               TEXT PRIMARY KEY,
            active_category       TEXT,
            price_preference      TEXT,
            rejected_reward_ids   TEXT NOT NULL DEFAULT '[]',
            last_recommended_ids  TEXT NOT NULL DEFAULT '[]',
            session_intent        TEXT
        )
    """)
    conn.commit()
    conn.close()


# Runs once when this module is first imported (i.e. on server start)
_init_db()


# ═════════════════════════════════════════════════════════════
# ROW  <->  SessionContext CONVERSION
# SQLite stores lists as JSON strings — these helpers convert
# between the DB row shape and the Pydantic model.
# ═════════════════════════════════════════════════════════════

def _row_to_context(row: sqlite3.Row) -> SessionContext:
    return SessionContext(
        user_id=row["user_id"],
        active_category=row["active_category"],
        price_preference=row["price_preference"],
        rejected_reward_ids=json.loads(row["rejected_reward_ids"]),
        last_recommended_ids=json.loads(row["last_recommended_ids"]),
        session_intent=row["session_intent"],
    )


# ─────────────────────────────────────────────────────────────
# GET or CREATE a session for a user
# ─────────────────────────────────────────────────────────────

def get_or_create_session(user_id: str) -> SessionContext:
    conn = _get_connection()
    row = conn.execute(
        "SELECT * FROM sessions WHERE user_id = ?", (user_id,)
    ).fetchone()

    if row is None:
        fresh = SessionContext(user_id=user_id)
        save_session(fresh)
        conn.close()
        return fresh

    conn.close()
    return _row_to_context(row)


# ─────────────────────────────────────────────────────────────
# GET session (returns None if doesn't exist)
# ─────────────────────────────────────────────────────────────

def get_session(user_id: str) -> Optional[SessionContext]:
    conn = _get_connection()
    row = conn.execute(
        "SELECT * FROM sessions WHERE user_id = ?", (user_id,)
    ).fetchone()
    conn.close()

    if row is None:
        return None
    return _row_to_context(row)


# ─────────────────────────────────────────────────────────────
# SAVE / OVERWRITE session
# ─────────────────────────────────────────────────────────────

def save_session(context: SessionContext) -> SessionContext:
    conn = _get_connection()
    conn.execute("""
        INSERT INTO sessions (
            user_id, active_category, price_preference,
            rejected_reward_ids, last_recommended_ids, session_intent
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(user_id) DO UPDATE SET
            active_category      = excluded.active_category,
            price_preference     = excluded.price_preference,
            rejected_reward_ids  = excluded.rejected_reward_ids,
            last_recommended_ids = excluded.last_recommended_ids,
            session_intent       = excluded.session_intent
    """, (
        context.user_id,
        context.active_category,
        context.price_preference,
        json.dumps(context.rejected_reward_ids),
        json.dumps(context.last_recommended_ids),
        context.session_intent,
    ))
    conn.commit()
    conn.close()
    return context


# ─────────────────────────────────────────────────────────────
# RESET session (on logout or explicit reset)
# ─────────────────────────────────────────────────────────────

def reset_session(user_id: str) -> SessionContext:
    fresh = SessionContext(user_id=user_id)
    save_session(fresh)
    return fresh


# ─────────────────────────────────────────────────────────────
# MARK a reward as rejected this session
# ─────────────────────────────────────────────────────────────

def reject_reward(user_id: str, reward_id: str) -> SessionContext:
    ctx = get_or_create_session(user_id)

    if reward_id not in ctx.rejected_reward_ids:
        ctx.rejected_reward_ids.append(reward_id)

    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE last recommended reward IDs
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
# ─────────────────────────────────────────────────────────────

def set_price_preference(
    user_id: str,
    preference: Optional[str]
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.price_preference = preference
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# UPDATE session intent
# ─────────────────────────────────────────────────────────────

def set_session_intent(
    user_id: str,
    intent: Optional[str]
) -> SessionContext:

    ctx = get_or_create_session(user_id)
    ctx.session_intent = intent
    return save_session(ctx)


# ─────────────────────────────────────────────────────────────
# APPLY a context patch (partial update from API request body)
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

    if patch.active_category is not None:
        server_ctx.active_category = patch.active_category

    if patch.price_preference is not None:
        server_ctx.price_preference = patch.price_preference

    if patch.session_intent is not None:
        server_ctx.session_intent = patch.session_intent

    for rid in patch.rejected_reward_ids:
        if rid not in server_ctx.rejected_reward_ids:
            server_ctx.rejected_reward_ids.append(rid)

    return save_session(server_ctx)


# ─────────────────────────────────────────────────────────────
# DEBUG — dump all active sessions
# ─────────────────────────────────────────────────────────────

def dump_all_sessions() -> dict:
    conn = _get_connection()
    rows = conn.execute("SELECT * FROM sessions").fetchall()
    conn.close()

    return {
        row["user_id"]: _row_to_context(row).model_dump()
        for row in rows
    }