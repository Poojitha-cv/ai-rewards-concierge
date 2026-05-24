from utils.data_loader import get_all_rewards
from services.filtering import run_eligibility_pipeline

rewards = get_all_rewards()

# Test Alex — Gold, US, 8500 pts
result = run_eligibility_pipeline(
    all_rewards=rewards,
    user_balance=8500,
    user_region="US",
    user_tier="Gold"
)

print(f"Alex sees {result['total_eligible']} / {result['total_checked']} rewards")
for r in result["eligible"]:
    print(f"  ✅ {r.reward_id} — {r.name}")

print("\nRejection log:")
for gate, rejections in result["rejection_log"].items():
    for reward_id, reason in rejections:
        print(f"  ❌ [{gate.upper()}] {reward_id}: {reason}")


# paste this at the bottom of your existing test_filtering.py

from services.scoring import score_and_rank

print("\n" + "=" * 50)
print("SCORING — Alex (Gold | US | 8500 pts)")
print("=" * 50)

# Re-run pipeline to get eligible rewards
alex_result = run_eligibility_pipeline(
    all_rewards=rewards,
    user_balance=8500,
    user_region="US",
    user_tier="Gold"
)

scored = score_and_rank(
    eligible_rewards=alex_result["eligible"],
    user_balance=8500,
    user_preferences=["travel", "dining"],
    redemption_history=["rwd_flight_upgrade", "rwd_hotel_night"],
    joined_months_ago=18,
)

for i, r in enumerate(scored, 1):
    print(f"\n  #{i} {r.name} (score: {r.score})")
    print(f"      {r.reason}")
    print(f"      breakdown: {r.score_breakdown}")


from services.intent_service import parse_message
from services.context_manager import get_or_create_session, update_last_recommended

print("\n" + "=" * 50)
print("INTENT PARSING TESTS")
print("=" * 50)

ctx = get_or_create_session("user_alex")
update_last_recommended("user_alex", ["rwd_flight_upgrade", "rwd_hotel_night", "rwd_coffee_voucher"])
ctx = get_or_create_session("user_alex")  # refresh

test_messages = [
    "Show me travel rewards",
    "I want something cheap for dining",
    "Redeem the first one",
    "No thanks, show me something else",
    "How many points do I have?",
    "Hello!",
    "I'll take the second one",
]

for msg in test_messages:
    result = parse_message(msg, ctx)
    print(f"\n  msg: \"{msg}\"")
    print(f"       intent={result['intent']}  category={result['category']}  "
          f"price={result['price_preference']}  reward_id={result['reward_id']}") 

from services.redemption_service import (
    validate_redemption, execute_redemption,
    get_live_balance, get_order_history
)

print("\n" + "=" * 50)
print("REDEMPTION TESTS")
print("=" * 50)

# ── Test 1: Valid redemption ──────────────────────────────────
print("\n[1] Alex redeems Coffee Voucher Pack (800 pts)")
result = execute_redemption("user_alex", "rwd_coffee_voucher")
print(f"    success={result['success']}  order={result['order_id']}")
print(f"    balance after={result['updated_balance']}  (was 8500)")

# ── Test 2: Insufficient balance ─────────────────────────────
print("\n[2] Jordan tries Michelin Dining (needs 12000, has 1200)")
result2 = execute_redemption("user_jordan", "rwd_platinum_dining")
print(f"    success={result2['success']}  error={result2['error']}")

# ── Test 3: Region restricted ─────────────────────────────────
print("\n[3] Alex tries EU Fashion Voucher (EU only, Alex is US)")
result3 = execute_redemption("user_alex", "rwd_eu_shopping")
print(f"    success={result3['success']}  error={result3['error']}")

# ── Test 4: Tier restricted ───────────────────────────────────
print("\n[4] Jordan tries Michelin Dining (Platinum only, Jordan is Silver)")
result4 = execute_redemption("user_jordan", "rwd_platinum_dining")
print(f"    success={result4['success']}  error={result4['error']}")

# ── Test 5: Double redeem — balance should reflect first deduction
print("\n[5] Alex redeems Hotel Night (6000 pts) after Coffee Voucher")
result5 = execute_redemption("user_alex", "rwd_hotel_night")
print(f"    success={result5['success']}  order={result5['order_id']}")
print(f"    balance after={result5['updated_balance']}  (should be 8500-800-6000=1700)")

# ── Show order log ────────────────────────────────────────────
print("\n── Alex's Order History ──")
for o in get_order_history("user_alex"):
    print(f"   {o['order_id']} | {o['reward_name']} | -{o['points_spent']} pts | balance→{o['balance_after']}")       