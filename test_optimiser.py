from services.optimizer_service import get_optimal_redemption_plan

plan = get_optimal_redemption_plan(
    user_region="US",
    user_tier="Gold",
    points_budget=8500,
)

print("Selected rewards:")
for r in plan["selected"]:
    print(" -", r["name"], f"({r['points_required']} pts, value={r['value_score']})")

print("\nTotal points used:", plan["total_points_used"])
print("Points remaining:", plan["points_remaining"])
print("Total value score:", plan["total_value_score"])