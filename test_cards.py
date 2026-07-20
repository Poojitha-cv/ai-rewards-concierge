from services.card_service import recommend_cards

spend = {"groceries": 15000, "fuel": 8000}
results = recommend_cards(spend)

for r in results:
    print(r["card_name"], "->", r["total_monthly_cashback"])