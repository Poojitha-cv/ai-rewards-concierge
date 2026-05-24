import json
import os
from typing import Dict, Any

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")


def _load(filename: str) -> Dict[str, Any]:
    path = os.path.join(DATA_DIR, filename)
    with open(path, "r") as f:
        return json.load(f)


def get_all_users() -> list:
    return _load("users.json")["users"]


def get_all_rewards() -> list:
    return _load("rewards.json")["rewards"]


def get_user_by_id(user_id: str) -> dict | None:
    users = get_all_users()
    return next((u for u in users if u["user_id"] == user_id), None)


def get_reward_by_id(reward_id: str) -> dict | None:
    rewards = get_all_rewards()
    return next((r for r in rewards if r["reward_id"] == reward_id), None)


def update_user_balance(user_id: str, new_balance: int) -> bool:
    """
    In-memory mock: In a real system this hits a DB.
    For hackathon: we just return True and let redemption_service track state.
    """
    return True