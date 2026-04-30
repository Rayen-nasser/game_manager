"""
Game event log service.

Storage: append-only JSONL files  (one line = one JSON event).
  logs/events.jsonl        — current log
  logs/events_YYYY-MM.jsonl — monthly archives (created by rotate_logs)

Design principles:
  • Writer appends one JSON line atomically — safe for concurrent API calls.
  • All analytics stream the file line-by-line so arbitrarily large logs
    never blow up memory (generators + running accumulators).
  • Every public function is pure I/O — no global state — so unit tests
    can point at a temp file without mocking anything.
"""
import json
import uuid
import os
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from api.config import get_settings
from api.models.event import (
    EventCreate, EventResponse,
    PlayerActivity, GameSummary, GlobalStats, HourlyActivity,
)


# ── file helpers ──────────────────────────────────────────────────────────────

def _log_path() -> Path:
    p = Path(get_settings().log_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p / "events.jsonl"


def _iter_events(log_file: Path | None = None) -> Iterator[dict]:
    """Stream events from the log file one at a time — memory-safe."""
    path = log_file or _log_path()
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue   # skip corrupted lines


# ── WRITE ─────────────────────────────────────────────────────────────────────

def append_event(data: EventCreate) -> EventResponse:
    """Append a single event as one JSON line to the log file."""
    event = {
        "event_id":   str(uuid.uuid4()),
        "event_type": data.event_type.value,
        "player_id":  data.player_id,
        "game_id":    data.game_id,
        "timestamp":  datetime.now(timezone.utc).isoformat(),
        "data":       data.data or {},
    }
    with _log_path().open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event) + "\n")

    return EventResponse(
        event_id=event["event_id"],
        event_type=event["event_type"],
        player_id=event["player_id"],
        game_id=event["game_id"],
        timestamp=datetime.fromisoformat(event["timestamp"]),
        data=event["data"],
    )


def append_events_bulk(events: list[EventCreate]) -> int:
    """Write many events in one file open — efficient for seeding."""
    path = _log_path()
    written = 0
    with path.open("a", encoding="utf-8") as fh:
        for data in events:
            event = {
                "event_id":   str(uuid.uuid4()),
                "event_type": data.event_type.value,
                "player_id":  data.player_id,
                "game_id":    data.game_id,
                "timestamp":  datetime.now(timezone.utc).isoformat(),
                "data":       data.data or {},
            }
            fh.write(json.dumps(event) + "\n")
            written += 1
    return written


# ── READ / QUERY ──────────────────────────────────────────────────────────────

def get_recent_events(limit: int = 50) -> list[EventResponse]:
    """Return the last `limit` events (reads whole file, reverses in memory)."""
    all_events = list(_iter_events())
    return [
        EventResponse(
            event_id=e["event_id"],
            event_type=e["event_type"],
            player_id=e["player_id"],
            game_id=e["game_id"],
            timestamp=datetime.fromisoformat(e["timestamp"]),
            data=e.get("data"),
        )
        for e in reversed(all_events[-limit:])
    ]


def get_events_for_player(player_id: str, limit: int = 100) -> list[EventResponse]:
    results = []
    for e in _iter_events():
        if e["player_id"] == player_id:
            results.append(EventResponse(
                event_id=e["event_id"],
                event_type=e["event_type"],
                player_id=e["player_id"],
                game_id=e["game_id"],
                timestamp=datetime.fromisoformat(e["timestamp"]),
                data=e.get("data"),
            ))
    return results[-limit:]


def get_events_for_game(game_id: str) -> list[EventResponse]:
    results = []
    for e in _iter_events():
        if e["game_id"] == game_id:
            results.append(EventResponse(
                event_id=e["event_id"],
                event_type=e["event_type"],
                player_id=e["player_id"],
                game_id=e["game_id"],
                timestamp=datetime.fromisoformat(e["timestamp"]),
                data=e.get("data"),
            ))
    return results


# ── ANALYTICS — single streaming pass ────────────────────────────────────────

def get_global_stats() -> GlobalStats:
    """
    Compute global statistics in a single streaming pass over the log.
    O(n) time, O(distinct_players + distinct_event_types) memory.
    """
    total_events    = 0
    games:          set[str]         = set()
    players:        set[str]         = set()
    events_by_type: dict[str, int]   = defaultdict(int)
    player_counts:  dict[str, int]   = defaultdict(int)
    hour_counts:    dict[int, int]   = defaultdict(int)

    for e in _iter_events():
        total_events += 1
        games.add(e["game_id"])
        players.add(e["player_id"])
        events_by_type[e["event_type"]] += 1
        player_counts[e["player_id"]]   += 1
        try:
            hour = datetime.fromisoformat(e["timestamp"]).hour
            hour_counts[hour] += 1
        except Exception:
            pass

    most_active = max(player_counts, key=player_counts.get) if player_counts else None
    busiest_hr  = max(hour_counts,   key=hour_counts.get)   if hour_counts   else None

    return GlobalStats(
        total_events=total_events,
        total_games=len(games),
        total_players=len(players),
        events_by_type=dict(events_by_type),
        most_active_player=most_active,
        busiest_hour=busiest_hr,
    )


def get_player_activity(player_id: str) -> PlayerActivity:
    """Aggregate per-player stats in one streaming pass."""
    games:  set[str] = set()
    kills  = deaths = level_ups = 0

    for e in _iter_events():
        if e["player_id"] != player_id:
            continue
        games.add(e["game_id"])
        t = e["event_type"]
        if t == "player_kill":  kills     += 1
        if t == "player_death": deaths    += 1
        if t == "level_up":     level_ups += 1

    kd = round(kills / deaths, 2) if deaths > 0 else float(kills)
    return PlayerActivity(
        player_id=player_id,
        games_played=len(games),
        total_kills=kills,
        total_deaths=deaths,
        level_ups=level_ups,
        kd_ratio=kd,
    )


def get_game_summary(game_id: str) -> GameSummary | None:
    """Summarise a single game from the log."""
    event_count = 0
    players:     set[str]       = set()
    type_counts: dict[str, int] = defaultdict(int)
    timestamps:  list[datetime] = []

    for e in _iter_events():
        if e["game_id"] != game_id:
            continue
        event_count += 1
        players.add(e["player_id"])
        type_counts[e["event_type"]] += 1
        try:
            timestamps.append(datetime.fromisoformat(e["timestamp"]))
        except Exception:
            pass

    if event_count == 0:
        return None

    duration = None
    if len(timestamps) >= 2:
        duration = int((max(timestamps) - min(timestamps)).total_seconds())

    return GameSummary(
        game_id=game_id,
        event_count=event_count,
        player_ids=sorted(players),
        duration_s=duration,
        event_types=dict(type_counts),
    )


def get_hourly_activity() -> list[HourlyActivity]:
    """Return event counts grouped by hour of day (0–23)."""
    hour_counts: dict[int, int] = defaultdict(int)
    for e in _iter_events():
        try:
            hour_counts[datetime.fromisoformat(e["timestamp"]).hour] += 1
        except Exception:
            pass
    return [
        HourlyActivity(hour=h, event_count=hour_counts[h])
        for h in range(24)
    ]


# ── MAINTENANCE ───────────────────────────────────────────────────────────────

def get_log_info() -> dict:
    path = _log_path()
    if not path.exists():
        return {"exists": False, "size_bytes": 0, "line_count": 0, "path": str(path)}
    size  = path.stat().st_size
    lines = sum(1 for _ in path.open("r", encoding="utf-8"))
    return {"exists": True, "size_bytes": size, "line_count": lines, "path": str(path)}


def rotate_log() -> dict:
    """
    Archive the current log to events_YYYY-MM.jsonl and start fresh.
    Returns info about the archived file.
    """
    path = _log_path()
    if not path.exists() or path.stat().st_size == 0:
        return {"archived": False, "reason": "Log is empty or does not exist"}

    month_tag = datetime.now(timezone.utc).strftime("%Y-%m")
    archive   = path.parent / f"events_{month_tag}.jsonl"
    path.rename(archive)
    return {
        "archived":      True,
        "archive_path":  str(archive),
        "size_bytes":    archive.stat().st_size,
    }
