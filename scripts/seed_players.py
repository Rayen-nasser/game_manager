"""
Seed script — populates MongoDB with fake player profiles.
Usage: python scripts/seed_players.py
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from faker import Faker
from api.db.mongo import get_db
from datetime import datetime, timezone
import random

fake = Faker()


def seed_players(count: int = 20):
    db = get_db()
    col = db["players"]

    # Clear existing
    col.delete_many({})
    print(f"Cleared players collection.")

    players = []
    for _ in range(count):
        wins   = random.randint(0, 100)
        losses = random.randint(0, 100)
        draws  = random.randint(0, 20)
        now = datetime.now(timezone.utc)
        players.append({
            "username":   fake.user_name()[:20].lower().replace(".", "_"),
            "email":      fake.email(),
            "avatar_url": f"https://api.dicebear.com/7.x/pixel-art/svg?seed={fake.uuid4()}",
            "level":      random.randint(1, 50),
            "stats": {
                "wins":        wins,
                "losses":      losses,
                "draws":       draws,
                "total_score": wins * random.randint(50, 200),
            },
            "created_at": now,
            "updated_at": now,
        })

    result = col.insert_many(players)
    print(f"Inserted {len(result.inserted_ids)} players.")

    # Ensure indexes
    col.create_index("username", unique=True)
    col.create_index("email",    unique=True)
    col.create_index([("stats.total_score", -1)])
    print("Indexes ensured.")


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    seed_players(count)
