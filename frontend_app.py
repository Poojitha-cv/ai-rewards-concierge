import streamlit as st
import requests

# ═════════════════════════════════════════════════════════════
# CONFIG
# ═════════════════════════════════════════════════════════════

API_BASE = "http://127.0.0.1:8000"

DEMO_USERS = {
    "Alex (Gold, US)": "user_alex",
    "Maria (Platinum, EU)": "user_maria",
    "Jordan (Silver, US)": "user_jordan",
}

CATEGORIES = ["groceries", "fuel", "dining", "shopping", "travel", "entertainment", "utilities"]

st.set_page_config(page_title="AI Rewards Concierge", page_icon="🎁", layout="centered")


# ═════════════════════════════════════════════════════════════
# SESSION STATE INIT
# ═════════════════════════════════════════════════════════════

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user_id" not in st.session_state:
    st.session_state.user_id = None

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

if "context" not in st.session_state:
    st.session_state.context = None

if "last_rewards" not in st.session_state:
    st.session_state.last_rewards = []


# ═════════════════════════════════════════════════════════════
# API HELPERS
# ═════════════════════════════════════════════════════════════

def fetch_profile(user_id: str):
    resp = requests.get(f"{API_BASE}/profile/{user_id}")
    if resp.status_code == 200:
        return resp.json()
    return None


def send_chat_message(user_id: str, message: str, context: dict):
    payload = {"user_id": user_id, "message": message, "context": context}
    resp = requests.post(f"{API_BASE}/chat", json=payload)
    resp.raise_for_status()
    return resp.json()


def fetch_card_recommendations(spend_by_category: dict):
    payload = {"spend_by_category": spend_by_category, "top_n": 3}
    resp = requests.post(f"{API_BASE}/cards/recommend", json=payload)
    resp.raise_for_status()
    return resp.json()


def fetch_optimized_plan(user_id: str):
    payload = {"user_id": user_id}
    resp = requests.post(f"{API_BASE}/optimize", json=payload)
    resp.raise_for_status()
    return resp.json()


# ═════════════════════════════════════════════════════════════
# LOGIN SCREEN
# ═════════════════════════════════════════════════════════════

def show_login_screen():
    st.title("🎁 AI Rewards Concierge")
    st.subheader("Sign in to continue")

    choice = st.selectbox("Select your account", list(DEMO_USERS.keys()))

    if st.button("Log in", type="primary"):
        user_id = DEMO_USERS[choice]
        profile = fetch_profile(user_id)

        if profile is None:
            st.error("Could not load this user. Is the backend running?")
            return

        st.session_state.logged_in = True
        st.session_state.user_id = user_id
        st.session_state.context = {"user_id": user_id}
        st.session_state.chat_history = []
        st.session_state.last_rewards = []
        st.rerun()


# ═════════════════════════════════════════════════════════════
# MAIN APP (after "login")
# ═════════════════════════════════════════════════════════════

def show_main_app():
    user_id = st.session_state.user_id
    profile = fetch_profile(user_id)

    col1, col2 = st.columns([4, 1])
    with col1:
        st.title(f"🎁 Welcome, {profile['name']}")
        st.caption(
            f"{profile['membership_tier']} member · {profile['region']} · "
            f"**{profile['points_balance']:,} points**"
        )
    with col2:
        if st.button("Log out"):
            st.session_state.logged_in = False
            st.session_state.user_id = None
            st.rerun()

    st.divider()

    tab_chat, tab_cards, tab_optimizer = st.tabs(
        ["💬 Chat", "💳 Card Recommender", "🎯 Point Optimizer"]
    )

    with tab_chat:
        show_chat_tab()

    with tab_cards:
        show_card_recommender_tab()

    with tab_optimizer:
        show_optimizer_tab(profile)


# ─────────────────────────────────────────────────────────────
# TAB 1: CHAT (unchanged logic from before)
# ─────────────────────────────────────────────────────────────

def show_chat_tab():
    for sender, msg in st.session_state.chat_history:
        with st.chat_message(sender):
            st.write(msg)

    if st.session_state.last_rewards:
        st.subheader("Recommended for you")
        for reward in st.session_state.last_rewards:
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**{reward['name']}**  ·  {reward['points_required']:,} pts")
                    st.caption(reward["reason"])
                with c2:
                    if st.button("Redeem", key=f"redeem_{reward['reward_id']}"):
                        _handle_message(f"redeem {reward['reward_id']}")
                        st.rerun()

    user_input = st.chat_input("Ask about rewards, your balance, or say hi...")
    if user_input:
        _handle_message(user_input)
        st.rerun()


def _handle_message(message: str):
    user_id = st.session_state.user_id
    st.session_state.chat_history.append(("user", message))

    try:
        response = send_chat_message(user_id, message, st.session_state.context)
    except requests.exceptions.RequestException as e:
        st.session_state.chat_history.append(("assistant", f"Error reaching backend: {e}"))
        return

    st.session_state.chat_history.append(("assistant", response["message"]))
    st.session_state.context = response["updated_context"]
    st.session_state.last_rewards = response.get("rewards", [])


# ─────────────────────────────────────────────────────────────
# TAB 2: CARD RECOMMENDER (new)
# ─────────────────────────────────────────────────────────────

def show_card_recommender_tab():
    st.subheader("Find your best cashback card")
    st.caption("Enter your typical monthly spend per category.")

    spend = {}
    cols = st.columns(2)
    for i, category in enumerate(CATEGORIES):
        with cols[i % 2]:
            amount = st.number_input(
                category.capitalize(),
                min_value=0,
                value=0,
                step=500,
                key=f"spend_{category}",
            )
            if amount > 0:
                spend[category] = amount

    if st.button("Find best cards", type="primary"):
        if not spend:
            st.warning("Enter at least one spend amount.")
            return

        try:
            result = fetch_card_recommendations(spend)
        except requests.exceptions.RequestException as e:
            st.error(f"Error reaching backend: {e}")
            return

        st.subheader("Top matches")
        for card in result["results"]:
            with st.container(border=True):
                st.markdown(f"**{card['card_name']}** ({card['issuer']})")
                st.write(f"Estimated cashback: **₹{card['total_monthly_cashback']:,.0f}/month**")
                st.caption(
                    f"Annual fee: ₹{card['annual_fee']:,} · "
                    f"Net first-year value: ₹{card['net_first_year_value']:,.0f}"
                )
                st.caption(card["notes"])


# ─────────────────────────────────────────────────────────────
# TAB 3: POINT OPTIMIZER (new)
# ─────────────────────────────────────────────────────────────

def show_optimizer_tab(profile: dict):
    st.subheader("Get the most value from your points")
    st.caption(f"Using your current balance: {profile['points_balance']:,} points")

    custom_budget = st.number_input(
        "Or enter a custom points budget (optional)",
        min_value=0,
        value=0,
        step=500,
    )

    if st.button("Optimize my redemption", type="primary"):
        try:
            resp = requests.post(
                f"{API_BASE}/optimize",
                json={
                    "user_id": st.session_state.user_id,
                    "points_budget": custom_budget if custom_budget > 0 else None,
                },
            )
            resp.raise_for_status()
            plan = resp.json()
        except requests.exceptions.RequestException as e:
            st.error(f"Error reaching backend: {e}")
            return

        st.subheader("Recommended combination")
        for reward in plan["selected"]:
            with st.container(border=True):
                st.markdown(f"**{reward['name']}** · {reward['category']}")
                st.caption(f"{reward['points_required']:,} points")

        st.divider()
        c1, c2 = st.columns(2)
        c1.metric("Points used", f"{plan['total_points_used']:,}")
        c2.metric("Points remaining", f"{plan['points_remaining']:,}")


# ═════════════════════════════════════════════════════════════
# ENTRY POINT
# ═════════════════════════════════════════════════════════════

if st.session_state.logged_in:
    show_main_app()
else:
    show_login_screen()