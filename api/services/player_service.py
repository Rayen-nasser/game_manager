from bson import ObjectId
from bson.errors import InvalidId
from datetime import datetime, timezone
from pymongo.collection import Collection
from pymongo import DESCENDING

from api.db.mongo import get_db
from api.models.player import PlayerCreate, PlayerUpdate, PlayerResponse


def _col() -> Collection:
    return get_db()["players"]


def _to_response(doc: dict) -> PlayerResponse:
    """Convert a MongoDB document to a PlayerResponse."""
    now = datetime.now(timezone.utc)
    return PlayerResponse(
        id=str(doc["_id"]),
        username=doc["username"],
        email=doc["email"],
        avatar_url=doc.get("avatar_url"),
        level=doc.get("level", 1),
        stats=doc.get("stats", {}),
        created_at=doc.get("created_at") or now,
        updated_at=doc.get("updated_at") or now,
    )


def _valid_id(player_id: str) -> ObjectId:
    try:
        return ObjectId(player_id)
    except (InvalidId, Exception):
        raise ValueError(f"Invalid player id: {player_id}")


# ── CREATE ────────────────────────────────────────────────────────────────────

def create_player(data: PlayerCreate) -> PlayerResponse:
    col = _col()

    if col.find_one({"username": data.username}):
        raise ValueError(f"Username '{data.username}' is already taken")
    if col.find_one({"email": data.email}):
        raise ValueError(f"Email '{data.email}' is already registered")

    now = datetime.now(timezone.utc)
    doc = {
        "username": data.username,
        "email": data.email,
        "avatar_url": data.avatar_url,
        "level": data.level,
        "stats": {"wins": 0, "losses": 0, "draws": 0, "total_score": 0},
        "created_at": now,
        "updated_at": now,
    }
    result = col.insert_one(doc)
    doc["_id"] = result.inserted_id
    return _to_response(doc)


# ── READ ──────────────────────────────────────────────────────────────────────

def get_player(player_id: str) -> PlayerResponse:
    doc = _col().find_one({"_id": _valid_id(player_id)})
    if not doc:
        raise LookupError(f"Player '{player_id}' not found")
    return _to_response(doc)


def get_player_by_username(username: str) -> PlayerResponse:
    doc = _col().find_one({"username": username.lower()})
    if not doc:
        raise LookupError(f"Player '{username}' not found")
    return _to_response(doc)


def list_players(skip: int = 0, limit: int = 20) -> list[PlayerResponse]:
    cursor = _col().find().sort("created_at", DESCENDING).skip(skip).limit(limit)
    return [_to_response(doc) for doc in cursor]


def search_players(query: str) -> list[PlayerResponse]:
    cursor = _col().find({"username": {"$regex": query, "$options": "i"}}).limit(20)
    return [_to_response(doc) for doc in cursor]


# ── UPDATE ────────────────────────────────────────────────────────────────────

def update_player(player_id: str, data: PlayerUpdate) -> PlayerResponse:
    updates = data.model_dump(exclude_none=True)
    if not updates:
        return get_player(player_id)

    if "stats" in updates:
        updates["stats"] = updates["stats"]  # already a dict from model_dump

    updates["updated_at"] = datetime.now(timezone.utc)
    result = _col().find_one_and_update(
        {"_id": _valid_id(player_id)},
        {"$set": updates},
        return_document=True,
    )
    if not result:
        raise LookupError(f"Player '{player_id}' not found")
    return _to_response(result)


def increment_stats(player_id: str, outcome: str, score: int = 0) -> PlayerResponse:
    """Increment win/loss/draw counter and add to total_score."""
    if outcome not in ("win", "loss", "draw"):
        raise ValueError("outcome must be 'win', 'loss', or 'draw'")

    field = f"stats.{outcome}s"
    result = _col().find_one_and_update(
        {"_id": _valid_id(player_id)},
        {
            "$inc": {field: 1, "stats.total_score": score},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
        return_document=True,
    )
    if not result:
        raise LookupError(f"Player '{player_id}' not found")
    return _to_response(result)


# ── DELETE ────────────────────────────────────────────────────────────────────

def delete_player(player_id: str) -> bool:
    result = _col().delete_one({"_id": _valid_id(player_id)})
    if result.deleted_count == 0:
        raise LookupError(f"Player '{player_id}' not found")
    return True
