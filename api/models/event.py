from pydantic import BaseModel, Field
from typing import Optional, Any
from datetime import datetime
from enum import Enum


class EventType(str, Enum):
    GAME_START   = "game_start"
    GAME_END     = "game_end"
    PLAYER_KILL  = "player_kill"
    PLAYER_DEATH = "player_death"
    ITEM_PICKUP  = "item_pickup"
    LEVEL_UP     = "level_up"
    CHAT         = "chat"
    DISCONNECT   = "disconnect"
    RECONNECT    = "reconnect"


class EventCreate(BaseModel):
    event_type: EventType
    player_id: str = Field(..., min_length=1, max_length=64)
    game_id:   str = Field(..., min_length=1, max_length=64)
    data:      Optional[dict[str, Any]] = None   # flexible payload per event type


class EventResponse(BaseModel):
    event_id:   str
    event_type: str
    player_id:  str
    game_id:    str
    timestamp:  datetime
    data:       Optional[dict[str, Any]]


# ── Analytics response models ─────────────────────────────────────────────────

class PlayerActivity(BaseModel):
    player_id:    str
    games_played: int
    total_kills:  int
    total_deaths: int
    level_ups:    int
    kd_ratio:     float


class GameSummary(BaseModel):
    game_id:      str
    event_count:  int
    player_ids:   list[str]
    duration_s:   Optional[int]       # derived from first/last event timestamps
    event_types:  dict[str, int]      # counts per event_type


class GlobalStats(BaseModel):
    total_events:      int
    total_games:       int
    total_players:     int
    events_by_type:    dict[str, int]
    most_active_player: Optional[str]
    busiest_hour:      Optional[int]  # 0-23


class HourlyActivity(BaseModel):
    hour:        int                  # 0-23
    event_count: int
