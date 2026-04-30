import sys
import os
import random
from datetime import datetime, timezone
from faker import Faker

# Add project root to sys.path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.db.mongo import get_db
from api.db.postgres import get_cursor
from bson import ObjectId

fake = Faker()

def repair_data():
    print("--- 🛠️ Starting Data Repair ---")
    
    # 1. Get all unique player IDs from PostgreSQL
    pg_ids = set()
    with get_cursor() as cur:
        cur.execute("SELECT player_a, player_b FROM friendships")
        for r in cur.fetchall():
            pg_ids.add(str(r["player_a"]))
            pg_ids.add(str(r["player_b"]))
        
        cur.execute("SELECT player_id FROM scores")
        for r in cur.fetchall():
            pg_ids.add(str(r["player_id"]))
            
    print(f"Found {len(pg_ids)} unique player IDs in PostgreSQL.")
    
    # 2. Check which ones are missing in MongoDB
    db = get_db()
    missing_count = 0
    
    for pid in pg_ids:
        try:
            oid = ObjectId(pid)
        except:
            oid = pid # Fallback to string
            
        exists = db.players.find_one({"_id": oid})
        
        if not exists:
            # Create a profile for the missing player
            username = fake.user_name()
            now = datetime.now(timezone.utc)
            db.players.insert_one({
                "_id": oid,
                "username": username.lower(),
                "email": f"{username}@example.com",
                "level": random.randint(1, 50),
                "created_at": now,
                "updated_at": now
            })
            missing_count += 1
            print(f"  + Restored profile for ID {pid} as '{username}'")
            
    print(f"\n✅ Repair complete! Restored {missing_count} missing player profiles.")

if __name__ == "__main__":
    repair_data()
