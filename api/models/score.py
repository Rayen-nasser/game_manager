from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class GameCreate(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    mode: str = Field(default="classic", max_length=32)
    duration_s: Optional[int] = Field(default=None, ge=0)


class ScoreCreate(BaseModel):
    player_id: str = Field(..., min_length=1, max_length=64)
    game_id: str = Field(..., min_length=1, max_length=64)
    value: int = Field(..., ge=0)


class ScoreUpdate(BaseModel):
    value: int = Field(..., ge=0)


class ScoreResponse(BaseModel):
    id: int
    player_id: str
    game_id: str
    value: int
    recorded_at: datetime


class LeaderboardEntry(BaseModel):
    rank: int
    player_id: str
    username: Optional[str] = None      # joined from MongoDB when available
    total_score: int
    games_played: int
    best_score: int
    average_score: float


class GameResponse(BaseModel):
    id: str
    mode: str
    played_at: datetime
    duration_s: Optional[int]
    scores: list[ScoreResponse] = []
