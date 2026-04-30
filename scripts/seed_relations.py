"""
Seed script — populates PostgreSQL friendships table.
Usage: python scripts/seed_relations.py
Requires players to exist in MongoDB first.
"""
import sys, os, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.db.postgres import get_cursor
from api.db.mongo import get_db


def seed_relations(num_friendships: int = 40):
    players = list(get_db()["players"].find({}, {"_id": 1}))
    if len(players) < 2:
        print("Need at least 2 players. Run seed_players.py first.")
        sys.exit(1)

    player_ids = [str(p["_id"]) for p in players]
    print(f"Found {len(player_ids)} players.")

    with get_cursor() as cur:
        cur.execute("DELETE FROM friendships")
        print("Cleared friendships table.")

        inserted = 0
        attempts = 0
        seen = set()

        while inserted < num_friendships and attempts < num_friendships * 5:
            attempts += 1
            a, b = random.sample(player_ids, 2)
            key = (a, b) if a < b else (b, a)
            if key in seen:
                continue
            seen.add(key)

            pa, pb = key
            cur.execute(
                """
                INSERT INTO friendships (player_a, player_b)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (pa, pb),
            )
            if cur.rowcount:
                inserted += 1

    print(f"Inserted {inserted} friendships.")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    seed_relations(n)
