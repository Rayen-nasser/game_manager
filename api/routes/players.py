from fastapi import APIRouter, HTTPException, Query
from api.models.player import PlayerCreate, PlayerUpdate, PlayerResponse
from api.services import player_service as svc

router = APIRouter()


# ── POST /players ─────────────────────────────────────────────────────────────

@router.post("/", response_model=PlayerResponse, status_code=201)
def create_player(body: PlayerCreate):
    """Register a new player."""
    try:
        return svc.create_player(body)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


# ── GET /players ──────────────────────────────────────────────────────────────

@router.get("/", response_model=list[PlayerResponse])
def list_players(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    """List all players (paginated)."""
    return svc.list_players(skip=skip, limit=limit)


@router.get("/search", response_model=list[PlayerResponse])
def search_players(q: str = Query(..., min_length=1)):
    """Search players by username fragment."""
    return svc.search_players(q)


# ── GET /players/{id} ─────────────────────────────────────────────────────────

@router.get("/{player_id}", response_model=PlayerResponse)
def get_player(player_id: str):
    """Fetch a single player by ID."""
    try:
        return svc.get_player(player_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/by-username/{username}", response_model=PlayerResponse)
def get_player_by_username(username: str):
    """Fetch a single player by username."""
    try:
        return svc.get_player_by_username(username)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── PUT /players/{id} ────────────────────────────────────────────────────────

@router.put("/{player_id}", response_model=PlayerResponse)
def update_player(player_id: str, body: PlayerUpdate):
    """Update player fields (partial update)."""
    try:
        return svc.update_player(player_id, body)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.patch("/{player_id}/stats", response_model=PlayerResponse)
def update_stats(
    player_id: str,
    outcome: str = Query(..., pattern="^(win|loss|draw)$"),
    score: int = Query(default=0, ge=0),
):
    """Increment a player's win/loss/draw counter after a game."""
    try:
        return svc.increment_stats(player_id, outcome, score)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ── DELETE /players/{id} ─────────────────────────────────────────────────────

@router.delete("/{player_id}", status_code=204)
def delete_player(player_id: str):
    """Remove a player profile."""
    try:
        svc.delete_player(player_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
