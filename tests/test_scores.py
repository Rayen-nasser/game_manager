"""
Tests for Phase 2 — Scores & leaderboard (PostgreSQL)
Run with: pytest tests/test_scores.py -v
"""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from api.models.score import ScoreCreate, ScoreUpdate, GameCreate


# ── Model validation ──────────────────────────────────────────────────────────

class TestScoreModels:
    def test_valid_score(self):
        s = ScoreCreate(player_id="player1", game_id="game1", value=500)
        assert s.value == 500

    def test_negative_score_rejected(self):
        with pytest.raises(Exception):
            ScoreCreate(player_id="p1", game_id="g1", value=-10)

    def test_valid_game(self):
        g = GameCreate(id="game-001", mode="ranked", duration_s=300)
        assert g.mode == "ranked"

    def test_game_mode_default(self):
        g = GameCreate(id="game-002")
        assert g.mode == "classic"


# ── Score service (PostgreSQL mocked) ─────────────────────────────────────────

class TestScoreService:

    @patch("api.services.score_service.get_cursor")
    def test_record_score_game_not_found(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)
        cm.fetchone.return_value = None  # game not found

        from api.services.score_service import record_score
        with pytest.raises(LookupError, match="not found"):
            record_score(ScoreCreate(player_id="p1", game_id="missing", value=100))

    @patch("api.services.score_service.get_cursor")
    def test_update_score_not_found(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)
        cm.fetchone.return_value = None

        from api.services.score_service import update_score
        with pytest.raises(LookupError):
            update_score(9999, ScoreUpdate(value=200))

    @patch("api.services.score_service.get_cursor")
    def test_delete_score_not_found(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)
        cm.rowcount = 0

        from api.services.score_service import delete_score
        with pytest.raises(LookupError):
            delete_score(9999)

    @patch("api.services.score_service.get_cursor")
    def test_get_leaderboard_returns_entries(self, mock_cursor):
        now = datetime.now(timezone.utc)
        rows = [
            {"rank": 1, "player_id": "p1", "total_score": 1000,
             "games_played": 10, "best_score": 200, "average_score": 100.0},
            {"rank": 2, "player_id": "p2", "total_score": 800,
             "games_played": 8,  "best_score": 180, "average_score": 100.0},
        ]
        cm = MagicMock()
        cm.fetchall.return_value = rows
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)

        from api.services.score_service import get_leaderboard
        result = get_leaderboard(limit=10)
        assert len(result) == 2
        assert result[0].rank == 1
        assert result[0].total_score == 1000
        assert result[1].player_id == "p2"

    @patch("api.services.score_service.get_cursor")
    def test_get_player_rank_not_found_returns_none(self, mock_cursor):
        cm = MagicMock()
        cm.fetchone.return_value = None
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)

        from api.services.score_service import get_player_rank
        result = get_player_rank("unknown_player")
        assert result is None
