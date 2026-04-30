"""
Seed script — populates PostgreSQL with fake games and scores.
Usage: python scripts/seed_scores.py
Requires MongoDB to be seeded first (to pull real player IDs).
"""
import sys, os, random, uuid
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.db.postgres import get_cursor
from api.db.mongo import get_db

MODES = ["classic", "ranked", "blitz", "survival"]


def seed_scores(num_games: int = 30):
    # Pull player IDs from MongoDB
    players = list(get_db()["players"].find({}, {"_id": 1}))
    if not players:
        print("No players found in MongoDB. Run seed_players.py first.")
        sys.exit(1)

    player_ids = [str(p["_id"]) for p in players]
    print(f"Found {len(player_ids)} players in MongoDB.")

    with get_cursor() as cur:
        # Clear existing data
        cur.execute("DELETE FROM scores")
        cur.execute("DELETE FROM games")
        print("Cleared scores and games tables.")

        for i in range(num_games):
            game_id = str(uuid.uuid4())
            mode = random.choice(MODES)
            duration = random.randint(60, 600)

            cur.execute(
                "INSERT INTO games (id, mode, duration_s) VALUES (%s, %s, %s)",
                (game_id, mode, duration),
            )

            # 2–8 players per game
            participants = random.sample(player_ids, k=min(random.randint(2, 8), len(player_ids)))
            for pid in participants:
                score = random.randint(0, 1000)
                cur.execute(
                    "INSERT INTO scores (player_id, game_id, value) VALUES (%s, %s, %s)",
                    (pid, game_id, score),
                )

        print(f"Inserted {num_games} games with scores.")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    seed_scores(n)
