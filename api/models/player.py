from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime


class PlayerStats(BaseModel):
    wins: int = 0
    losses: int = 0
    draws: int = 0
    total_score: int = 0

    @property
    def win_rate(self) -> float:
        played = self.wins + self.losses + self.draws
        return round(self.wins / played, 2) if played > 0 else 0.0


class PlayerCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    avatar_url: Optional[str] = None
    level: int = Field(default=1, ge=1, le=100)

    @field_validator("username")
    @classmethod
    def username_alphanumeric(cls, v: str) -> str:
        if not v.replace("_", "").replace("-", "").isalnum():
            raise ValueError("Username must be alphanumeric (underscores and dashes allowed)")
        return v.lower()


class PlayerUpdate(BaseModel):
    email: Optional[str] = Field(default=None, pattern=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    avatar_url: Optional[str] = None
    level: Optional[int] = Field(default=None, ge=1, le=100)
    stats: Optional[PlayerStats] = None


class PlayerResponse(BaseModel):
    id: str
    username: str
    email: str
    avatar_url: Optional[str]
    level: int
    stats: PlayerStats
    created_at: datetime
    updated_at: datetime
