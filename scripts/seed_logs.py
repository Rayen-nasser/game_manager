"""
Seed script — generates realistic game event logs (JSONL).
Usage: python scripts/seed_logs.py [num_events]
Default: 500 events across random games and players.
"""
import sys, os, random, uuid
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from api.db.mongo import get_db
from api.db.postgres import get_cursor
from api.models.event import EventCreate, EventType
from api.services.log_service import append_events_bulk


# Weighted distribution — game_start/end less frequent than action events
EVENT_WEIGHTS = {
    EventType.GAME_START:   2,
    EventType.GAME_END:     2,
    EventType.PLAYER_KILL:  20,
    EventType.PLAYER_DEATH: 18,
    EventType.ITEM_PICKUP:  25,
    EventType.LEVEL_UP:     5,
    EventType.CHAT:         15,
    EventType.DISCONNECT:   7,
    EventType.RECONNECT:    6,
}

EVENT_TYPES = list(EVENT_WEIGHTS.keys())
WEIGHTS     = list(EVENT_WEIGHTS.values())


def _extra_data(event_type: EventType, player_ids: list[str]) -> dict:
    """Generate realistic payload data per event type."""
    if event_type == EventType.PLAYER_KILL:
        victim = random.choice(player_ids)
        return {"victim_id": victim, "weapon": random.choice(["sword", "bow", "magic", "axe"])}
    if event_type == EventType.PLAYER_DEATH:
        killer = random.choice(player_ids)
        return {"killer_id": killer, "cause": random.choice(["pvp", "fall", "poison", "npc"])}
    if event_type == EventType.ITEM_PICKUP:
        return {"item": random.choice(["health_potion", "mana_gem", "shield", "key", "coin"]),
                "quantity": random.randint(1, 5)}
    if event_type == EventType.LEVEL_UP:
        return {"new_level": random.randint(2, 50)}
    if event_type == EventType.CHAT:
        return {"message": random.choice(["gg", "nice", "good game", "well played", "noob"])}
    if event_type == EventType.GAME_START:
        return {"mode": random.choice(["classic", "ranked", "blitz", "survival"])}
    if event_type == EventType.GAME_END:
        return {"winner_id": random.choice(player_ids), "duration_s": random.randint(60, 600)}
    return {}


def seed_logs(num_events: int = 500):
    # Pull player IDs from MongoDB
    players = list(get_db()["players"].find({}, {"_id": 1}))
    if not players:
        print("No players found. Run seed_players.py first.")
        sys.exit(1)
    player_ids = [str(p["_id"]) for p in players]

    # Pull game IDs from PostgreSQL
    with get_cursor() as cur:
        cur.execute("SELECT id FROM games LIMIT 50")
        game_rows = cur.fetchall()
    if not game_rows:
        print("No games found. Run seed_scores.py first.")
        sys.exit(1)
    game_ids = [r["id"] for r in game_rows]

    print(f"Generating {num_events} events for "
          f"{len(player_ids)} players across {len(game_ids)} games...")

    events = []
    for _ in range(num_events):
        etype = random.choices(EVENT_TYPES, weights=WEIGHTS, k=1)[0]
        events.append(EventCreate(
            event_type=etype,
            player_id=random.choice(player_ids),
            game_id=random.choice(game_ids),
            data=_extra_data(etype, player_ids),
        ))

    written = append_events_bulk(events)
    print(f"Written {written} events to logs/events.jsonl")


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    seed_logs(n)
