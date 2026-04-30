from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class FriendshipCreate(BaseModel):
    player_a: str = Field(..., min_length=1, max_length=64)
    player_b: str = Field(..., min_length=1, max_length=64)

    def canonical(self) -> tuple[str, str]:
        """Always store (smaller_id, larger_id) to avoid duplicates."""
        a, b = self.player_a, self.player_b
        return (a, b) if a < b else (b, a)


class FriendshipResponse(BaseModel):
    player_a: str
    player_b: str
    created_at: datetime


class FriendEntry(BaseModel):
    player_id: str
    username: Optional[str] = None
    level: Optional[int] = None
    since: datetime


class CommonFriendsResponse(BaseModel):
    player_a: str
    player_b: str
    common_friends: list[str]
    count: int


class FriendPathResponse(BaseModel):
    player_a: str
    player_b: str
    path: list[str]          # ordered list of player_ids from a → b
    degrees: int             # len(path) - 1
    connected: bool
