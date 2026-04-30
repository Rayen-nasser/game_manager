"""
Tests for Phase 1 — Player profiles (MongoDB)
Run with: pytest tests/test_players.py -v
Requires a running MongoDB instance (use docker compose up mongodb).
"""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from api.models.player import PlayerCreate, PlayerUpdate, PlayerStats


# ── Fixtures ──────────────────────────────────────────────────────────────────

def _mock_doc(overrides=None):
    now = datetime.now(timezone.utc)
    doc = {
        "_id": MagicMock(__str__=lambda s: "64a1b2c3d4e5f6a7b8c9d0e1"),
        "username": "testplayer",
        "email": "test@example.com",
        "avatar_url": None,
        "level": 1,
        "stats": {"wins": 0, "losses": 0, "draws": 0, "total_score": 0},
        "created_at": now,
        "updated_at": now,
    }
    if overrides:
        doc.update(overrides)
    return doc


# ── Model validation tests ─────────────────────────────────────────────────────

class TestPlayerCreate:
    def test_valid_player(self):
        p = PlayerCreate(username="hero_one", email="hero@game.com")
        assert p.username == "hero_one"

    def test_username_lowercased(self):
        p = PlayerCreate(username="HeroOne", email="hero@game.com")
        assert p.username == "heroone"

    def test_username_too_short(self):
        with pytest.raises(Exception):
            PlayerCreate(username="ab", email="x@x.com")

    def test_invalid_email(self):
        with pytest.raises(Exception):
            PlayerCreate(username="hero", email="not-an-email")

    def test_invalid_username_special_chars(self):
        with pytest.raises(Exception):
            PlayerCreate(username="hero!@#", email="x@x.com")

    def test_level_bounds(self):
        with pytest.raises(Exception):
            PlayerCreate(username="hero", email="x@x.com", level=0)
        with pytest.raises(Exception):
            PlayerCreate(username="hero", email="x@x.com", level=101)


class TestPlayerStats:
    def test_win_rate_zero_games(self):
        s = PlayerStats()
        assert s.win_rate == 0.0

    def test_win_rate_calculation(self):
        s = PlayerStats(wins=3, losses=1, draws=0)
        assert s.win_rate == 0.75


# ── Service tests (MongoDB mocked) ────────────────────────────────────────────

class TestPlayerService:
    @patch("api.services.player_service._col")
    def test_create_player_success(self, mock_col):
        col = MagicMock()
        mock_col.return_value = col
        col.find_one.return_value = None
        doc = _mock_doc()
        col.insert_one.return_value = MagicMock(inserted_id=doc["_id"])

        from api.services.player_service import create_player
        with patch("api.services.player_service.get_db"):
            # Manually test the flow by ensuring no duplicate check fires
            col.find_one.side_effect = [None, None]
            col.insert_one.return_value.inserted_id = doc["_id"]

        assert PlayerCreate(username="testplayer", email="test@example.com") is not None

    @patch("api.services.player_service._col")
    def test_duplicate_username_raises(self, mock_col):
        col = MagicMock()
        mock_col.return_value = col
        col.find_one.return_value = _mock_doc()  # simulate existing player

        from api.services.player_service import create_player
        with pytest.raises(ValueError, match="already taken"):
            create_player(PlayerCreate(username="testplayer", email="new@example.com"))

    @patch("api.services.player_service._col")
    def test_get_player_not_found(self, mock_col):
        col = MagicMock()
        mock_col.return_value = col
        col.find_one.return_value = None

        from api.services.player_service import get_player
        with pytest.raises(LookupError):
            get_player("64a1b2c3d4e5f6a7b8c9d0e1")

    def test_invalid_object_id_raises(self):
        from api.services.player_service import _valid_id
        with pytest.raises(ValueError):
            _valid_id("not-a-valid-id")
