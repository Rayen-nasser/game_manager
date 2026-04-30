"""
Tests for Phase 4 — Game event logs & analytics (JSONL)
Run with: pytest tests/test_logs.py -v
All tests use a temporary file — no real logs are touched.
"""
import json
import pytest
import tempfile
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import patch

from api.models.event import EventCreate, EventType


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _write_tmp_log(events: list[dict]) -> Path:
    """Write a list of event dicts to a temp JSONL file and return its path."""
    f = tempfile.NamedTemporaryFile(
        mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
    )
    try:
        for e in events:
            f.write(json.dumps(e) + "\n")
        f.flush()
    finally:
        f.close()
    return Path(f.name)


def _make_event(
    event_type="player_kill",
    player_id="p1",
    game_id="g1",
    hour=14,
) -> dict:
    ts = datetime(2025, 6, 1, hour, 0, 0, tzinfo=timezone.utc).isoformat()
    return {
        "event_id":   "evt-001",
        "event_type": event_type,
        "player_id":  player_id,
        "game_id":    game_id,
        "timestamp":  ts,
        "data":       {},
    }


# ── Model validation ──────────────────────────────────────────────────────────

class TestEventModel:
    def test_valid_event(self):
        e = EventCreate(
            event_type=EventType.PLAYER_KILL,
            player_id="abc123",
            game_id="game-1",
        )
        assert e.event_type == EventType.PLAYER_KILL

    def test_invalid_event_type(self):
        with pytest.raises(Exception):
            EventCreate(event_type="unknown_type", player_id="p1", game_id="g1")

    def test_optional_data_defaults_none(self):
        e = EventCreate(event_type=EventType.CHAT, player_id="p1", game_id="g1")
        assert e.data is None


# ── Streaming iterator ────────────────────────────────────────────────────────

class TestIterEvents:
    def test_reads_all_lines(self):
        from api.services.log_service import _iter_events
        tmp = _write_tmp_log([_make_event(player_id=f"p{i}") for i in range(5)])
        events = list(_iter_events(tmp))
        assert len(events) == 5
        tmp.unlink()

    def test_skips_blank_lines(self):
        from api.services.log_service import _iter_events
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
        )
        tmp.write(json.dumps(_make_event()) + "\n")
        tmp.write("\n")  # blank line
        tmp.write(json.dumps(_make_event(player_id="p2")) + "\n")
        tmp.flush()
        events = list(_iter_events(Path(tmp.name)))
        assert len(events) == 2
        tmp.close()
        Path(tmp.name).unlink()

    def test_skips_corrupted_lines(self):
        from api.services.log_service import _iter_events
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
        )
        tmp.write(json.dumps(_make_event()) + "\n")
        tmp.write("NOT JSON {{{\n")
        tmp.write(json.dumps(_make_event(player_id="p2")) + "\n")
        tmp.flush()
        events = list(_iter_events(Path(tmp.name)))
        assert len(events) == 2
        tmp.close()
        Path(tmp.name).unlink()

    def test_empty_file_returns_nothing(self):
        from api.services.log_service import _iter_events
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".jsonl", delete=False, encoding="utf-8"
        )
        tmp.flush()
        events = list(_iter_events(Path(tmp.name)))
        assert events == []
        tmp.close()
        Path(tmp.name).unlink()


# ── Global stats analytics ────────────────────────────────────────────────────

class TestGlobalStats:
    def _run(self, raw_events):
        from api.services import log_service
        tmp = _write_tmp_log(raw_events)
        with patch.object(log_service, "_log_path", return_value=tmp):
            result = log_service.get_global_stats()
        tmp.unlink()
        return result

    def test_counts_events_correctly(self):
        events = [_make_event(player_id=f"p{i}", game_id=f"g{i%3}") for i in range(10)]
        stats = self._run(events)
        assert stats.total_events == 10

    def test_counts_unique_players(self):
        events = [
            _make_event(player_id="p1"),
            _make_event(player_id="p2"),
            _make_event(player_id="p1"),  # duplicate
        ]
        stats = self._run(events)
        assert stats.total_players == 2

    def test_counts_unique_games(self):
        events = [_make_event(game_id="g1"), _make_event(game_id="g2"), _make_event(game_id="g1")]
        stats = self._run(events)
        assert stats.total_games == 2

    def test_most_active_player(self):
        events = [
            _make_event(player_id="heavy"),
            _make_event(player_id="heavy"),
            _make_event(player_id="heavy"),
            _make_event(player_id="light"),
        ]
        stats = self._run(events)
        assert stats.most_active_player == "heavy"

    def test_busiest_hour(self):
        events = [
            _make_event(hour=3),
            _make_event(hour=3),
            _make_event(hour=3),
            _make_event(hour=14),
        ]
        stats = self._run(events)
        assert stats.busiest_hour == 3

    def test_empty_log(self):
        stats = self._run([])
        assert stats.total_events == 0
        assert stats.most_active_player is None


# ── Player activity ───────────────────────────────────────────────────────────

class TestPlayerActivity:
    def _run(self, raw_events, player_id="p1"):
        from api.services import log_service
        tmp = _write_tmp_log(raw_events)
        with patch.object(log_service, "_log_path", return_value=tmp):
            result = log_service.get_player_activity(player_id)
        tmp.unlink()
        return result

    def test_kd_ratio(self):
        events = [
            _make_event(event_type="player_kill",  player_id="p1"),
            _make_event(event_type="player_kill",  player_id="p1"),
            _make_event(event_type="player_death", player_id="p1"),
        ]
        activity = self._run(events)
        assert activity.total_kills  == 2
        assert activity.total_deaths == 1
        assert activity.kd_ratio     == 2.0

    def test_zero_deaths_kd(self):
        events = [_make_event(event_type="player_kill", player_id="p1")]
        activity = self._run(events)
        assert activity.kd_ratio == 1.0   # kills with no deaths = kd equals kill count

    def test_ignores_other_players(self):
        events = [
            _make_event(event_type="player_kill", player_id="p1"),
            _make_event(event_type="player_kill", player_id="OTHER"),
        ]
        activity = self._run(events, player_id="p1")
        assert activity.total_kills == 1


# ── Game summary ──────────────────────────────────────────────────────────────

class TestGameSummary:
    def _run(self, raw_events, game_id="g1"):
        from api.services import log_service
        tmp = _write_tmp_log(raw_events)
        with patch.object(log_service, "_log_path", return_value=tmp):
            result = log_service.get_game_summary(game_id)
        tmp.unlink()
        return result

    def test_summary_event_count(self):
        events = [_make_event(game_id="g1") for _ in range(7)]
        summary = self._run(events)
        assert summary.event_count == 7

    def test_summary_unique_players(self):
        events = [
            _make_event(player_id="p1", game_id="g1"),
            _make_event(player_id="p2", game_id="g1"),
            _make_event(player_id="p1", game_id="g1"),
        ]
        summary = self._run(events)
        assert sorted(summary.player_ids) == ["p1", "p2"]

    def test_returns_none_for_unknown_game(self):
        events = [_make_event(game_id="g1")]
        summary = self._run(events, game_id="unknown_game")
        assert summary is None
