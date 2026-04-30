from fastapi import APIRouter, HTTPException, Query
from typing import Optional

from api.models.score import (
    GameCreate, GameResponse,
    ScoreCreate, ScoreUpdate, ScoreResponse,
    LeaderboardEntry,
)
from api.services import score_service as svc

router = APIRouter()


# ── GAMES ─────────────────────────────────────────────────────────────────────

@router.post("/games", response_model=GameResponse, status_code=201)
def create_game(body: GameCreate):
    """Register a new game session."""
    try:
        return svc.create_game(body)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/games/{game_id}", response_model=GameResponse)
def get_game(game_id: str):
    """Get a game and all its scores."""
    try:
        return svc.get_game(game_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── SCORES ────────────────────────────────────────────────────────────────────

@router.post("/", response_model=ScoreResponse, status_code=201)
def record_score(body: ScoreCreate):
    """Record a player's score for a game."""
    try:
        return svc.record_score(body)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.put("/{score_id}", response_model=ScoreResponse)
def update_score(score_id: int, body: ScoreUpdate):
    """Update the value of an existing score."""
    try:
        return svc.update_score(score_id, body)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/player/{player_id}", response_model=list[ScoreResponse])
def get_player_scores(
    player_id: str,
    limit: int = Query(default=50, ge=1, le=200),
):
    """Get all scores recorded for a specific player."""
    return svc.get_scores_for_player(player_id, limit=limit)


@router.delete("/{score_id}", status_code=204)
def delete_score(score_id: int):
    """Remove a score entry."""
    try:
        svc.delete_score(score_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))


# ── LEADERBOARD ───────────────────────────────────────────────────────────────

@router.get("/leaderboard", response_model=list[LeaderboardEntry])
def get_leaderboard(
    limit: int = Query(default=20, ge=1, le=100),
    mode: Optional[str] = Query(default=None),
):
    """
    Global leaderboard ranked by total score.
    Optionally filter by game mode (e.g. ?mode=classic).
    """
    return svc.get_leaderboard(limit=limit, mode=mode)


@router.get("/leaderboard/player/{player_id}", response_model=LeaderboardEntry)
def get_player_rank(player_id: str):
    """Return a single player's position in the global leaderboard."""
    entry = svc.get_player_rank(player_id)
    if not entry:
        raise HTTPException(
            status_code=404,
            detail=f"No scores found for player '{player_id}'",
        )
    return entry
