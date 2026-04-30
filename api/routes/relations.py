from fastapi import APIRouter, HTTPException, Query

from api.models.relation import (
    FriendshipCreate, FriendshipResponse,
    FriendEntry, CommonFriendsResponse, FriendPathResponse,
)
from api.services import relation_service as svc

router = APIRouter()


# ── ADD / REMOVE friendship ───────────────────────────────────────────────────

@router.post("/", response_model=FriendshipResponse, status_code=201)
def add_friendship(body: FriendshipCreate):
    """Create a friendship between two players."""
    try:
        return svc.add_friendship(body)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/", status_code=204)
def remove_friendship(
    player_a: str = Query(...),
    player_b: str = Query(...),
):
    """Remove an existing friendship."""
    try:
        svc.remove_friendship(player_a, player_b)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── QUERY friendships ─────────────────────────────────────────────────────────

@router.get("/", response_model=list[FriendshipResponse])
def list_friendships(limit: int = Query(default=100, ge=1, le=500)):
    """List all friendships in the system."""
    return svc.get_all_friendships(limit=limit)


@router.get("/check", response_model=dict)
def check_friendship(
    player_a: str = Query(...),
    player_b: str = Query(...),
):
    """Check whether two players are direct friends."""
    exists = svc.friendship_exists(player_a, player_b)
    return {"player_a": player_a, "player_b": player_b, "are_friends": exists}


# ── FRIENDS of a player ───────────────────────────────────────────────────────

@router.get("/player/{player_id}", response_model=list[FriendEntry])
def get_friends(player_id: str):
    """
    List all friends of a player.
    Each entry includes username and level fetched from MongoDB.
    """
    return svc.get_friends(player_id)


# ── GRAPH operations ──────────────────────────────────────────────────────────

@router.get("/common", response_model=CommonFriendsResponse)
def common_friends(
    player_a: str = Query(...),
    player_b: str = Query(...),
):
    """Find players who are friends with both player_a and player_b."""
    if player_a == player_b:
        raise HTTPException(status_code=400, detail="player_a and player_b must be different")
    return svc.get_common_friends(player_a, player_b)


@router.get("/path", response_model=FriendPathResponse)
def friendship_path(
    player_a: str = Query(...),
    player_b: str = Query(...),
):
    """
    Find the shortest friendship path between two players (BFS).
    Returns the chain of player IDs and the number of degrees of separation.
    """
    if player_a == player_b:
        raise HTTPException(status_code=400, detail="player_a and player_b must be different")
    return svc.find_friendship_path(player_a, player_b)
