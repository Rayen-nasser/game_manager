"""
Unified Seed Script — Populates all data layers with realistic dummy data.
Layers:
1. MongoDB (Players)
2. PostgreSQL (Games, Scores, Friendships)
3. JSONL Logs (Events)

Usage: python scripts/seed.py --players 20 --games 10 --events 100
"""
import sys
import os
import random
import uuid
import argparse
from datetime import datetime, timedelta, timezone
from faker import Faker

# Add project root to sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.db.mongo import get_db
from api.db.postgres import get_cursor
from api.services import log_service
from api.models.event import EventCreate

fake = Faker()

def seed_mongodb(n: int):
    print(f"--- Seeding MongoDB ({n} players) ---")
    db = get_db()
    col = db["players"]
    col.delete_many({})
    
    players = []
    for _ in range(n):
        username = fake.user_name()
        doc = {
            "username": username.lower(),
            "email": f"{username}@{fake.free_email_domain()}",
            "avatar_url": fake.image_url() if random.random() > 0.5 else None,
            "level": random.randint(1, 100),
            "stats": {
                "wins": random.randint(0, 50),
                "losses": random.randint(0, 50),
                "draws": random.randint(0, 10),
                "total_score": random.randint(1000, 50000)
            },
            "created_at": datetime.now(timezone.utc),
            "updated_at": datetime.now(timezone.utc)
        }
        players.append(doc)
    
    result = col.insert_many(players)
    print(f"Inserted {len(result.inserted_ids)} players.")
    return [str(pid) for pid in result.inserted_ids]

def seed_postgresql(player_ids: list, n_games: int):
    print(f"--- Seeding PostgreSQL ({n_games} games + relations) ---")
    with get_cursor() as cur:
        # Clear existing
        cur.execute("DELETE FROM scores")
        cur.execute("DELETE FROM friendships")
        cur.execute("DELETE FROM games")
        
        # 1. Games
        modes = ["classic", "ranked", "blitz", "survival"]
        game_ids = []
        for _ in range(n_games):
            gid = str(uuid.uuid4())
            mode = random.choice(modes)
            dur = random.randint(60, 900)
            cur.execute(
                "INSERT INTO games (id, mode, duration_s) VALUES (%s, %s, %s)",
                (gid, mode, dur)
            )
            game_ids.append(gid)
            
            # Scores for this game
            participants = random.sample(player_ids, k=min(random.randint(2, 6), len(player_ids)))
            for pid in participants:
                val = random.randint(0, 2000)
                cur.execute(
                    "INSERT INTO scores (player_id, game_id, value) VALUES (%s, %s, %s)",
                    (pid, gid, val)
                )
        
        # 2. Friendships
        num_friends = len(player_ids) * 2
        friendships = set()
        while len(friendships) < num_friends:
            a, b = random.sample(player_ids, 2)
            pair = tuple(sorted([a, b]))
            if pair not in friendships:
                cur.execute(
                    "INSERT INTO friendships (player_a, player_b) VALUES (%s, %s)",
                    pair
                )
                friendships.add(pair)
                
    print(f"Inserted {n_games} games and {len(friendships)} friendships.")
    return game_ids

def seed_logs(player_ids: list, game_ids: list, n_events: int):
    print(f"--- Seeding Logs ({n_events} events) ---")
    event_types = ["player_kill", "player_death", "item_pickup", "level_up", "chat"]
    
    # Reset log file
    log_path = log_service._log_path()
    if log_path.exists():
        log_path.unlink()
        
    batch = []
    for _ in range(n_events):
        etype = random.choice(event_types)
        pid = random.choice(player_ids)
        gid = random.choice(game_ids)
        
        data = {}
        if etype == "player_kill":
            data = {"weapon": random.choice(["ak47", "m4", "knife"]), "headshot": random.random() > 0.8}
        elif etype == "chat":
            data = {"message": fake.sentence()}
            
        evt = EventCreate(
            event_type=etype,
            player_id=pid,
            game_id=gid,
            data=data
        )
        batch.append(evt)
    
    log_service.append_events_bulk(batch)
    print(f"Appended {n_events} events to {log_path.name}.")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--players", type=int, default=20)
    parser.add_argument("--games", type=int, default=10)
    parser.add_argument("--events", type=int, default=200)
    args = parser.parse_args()

    try:
        p_ids = seed_mongodb(args.players)
        g_ids = seed_postgresql(p_ids, args.games)
        seed_logs(p_ids, g_ids, args.events)
        print("\n✅ Seeding complete!")
    except Exception as e:
        print(f"\n❌ Seeding failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
