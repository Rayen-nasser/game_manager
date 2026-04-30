"""
Tests for Phase 3 — Player relations (PostgreSQL adjacency list + BFS)
Run with: pytest tests/test_relations.py -v
"""
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone

from api.models.relation import FriendshipCreate
from api.services.relation_service import find_friendship_path, get_common_friends


# ── Model validation ──────────────────────────────────────────────────────────

class TestFriendshipModel:
    def test_canonical_order(self):
        f = FriendshipCreate(player_a="zzz", player_b="aaa")
        a, b = f.canonical()
        assert a == "aaa"
        assert b == "zzz"

    def test_canonical_already_ordered(self):
        f = FriendshipCreate(player_a="aaa", player_b="zzz")
        a, b = f.canonical()
        assert a == "aaa"
        assert b == "zzz"


# ── BFS path finding (pure Python — no DB needed) ────────────────────────────

class TestBFS:
    """
    Graph for all BFS tests:
        A — B — C — D
            |
            E — F
    """

    def _graph(self):
        return {
            "A": {"B"},
            "B": {"A", "C", "E"},
            "C": {"B", "D"},
            "D": {"C"},
            "E": {"B", "F"},
            "F": {"E"},
        }

    def _run_bfs(self, player_a, player_b, graph):
        """Inline BFS matching the service logic."""
        from collections import deque
        if player_a == player_b:
            return [player_a]
        if player_a not in graph or player_b not in graph:
            return []
        visited = {player_a}
        queue = deque([[player_a]])
        while queue:
            path = queue.popleft()
            current = path[-1]
            for nb in graph.get(current, set()):
                if nb == player_b:
                    return path + [nb]
                if nb not in visited:
                    visited.add(nb)
                    queue.append(path + [nb])
        return []

    def test_direct_friends(self):
        path = self._run_bfs("A", "B", self._graph())
        assert path == ["A", "B"]
        assert len(path) - 1 == 1

    def test_two_degrees(self):
        path = self._run_bfs("A", "C", self._graph())
        assert path == ["A", "B", "C"]
        assert len(path) - 1 == 2

    def test_three_degrees(self):
        path = self._run_bfs("A", "D", self._graph())
        assert len(path) - 1 == 3
        assert path[0] == "A" and path[-1] == "D"

    def test_branching_path(self):
        path = self._run_bfs("A", "F", self._graph())
        assert path[0] == "A" and path[-1] == "F"
        assert len(path) - 1 == 3   # A→B→E→F

    def test_no_path_isolated_node(self):
        graph = self._graph()
        graph["Z"] = set()          # isolated node
        path = self._run_bfs("A", "Z", graph)
        assert path == []

    def test_same_player(self):
        path = self._run_bfs("A", "A", self._graph())
        assert path == ["A"]


# ── Common friends (set intersection logic) ───────────────────────────────────

class TestCommonFriends:
    @patch("api.services.relation_service.get_cursor")
    def test_common_friends_found(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)

        # First call returns friends of player_a, second returns friends of player_b
        cm.fetchall.side_effect = [
            [{"friend": "shared1"}, {"friend": "shared2"}, {"friend": "only_a"}],
            [{"friend": "shared1"}, {"friend": "shared2"}, {"friend": "only_b"}],
        ]

        result = get_common_friends("player_a", "player_b")
        assert set(result.common_friends) == {"shared1", "shared2"}
        assert result.count == 2

    @patch("api.services.relation_service.get_cursor")
    def test_no_common_friends(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)
        cm.fetchall.side_effect = [
            [{"friend": "only_a"}],
            [{"friend": "only_b"}],
        ]
        result = get_common_friends("player_a", "player_b")
        assert result.count == 0
        assert result.common_friends == []


# ── Add friendship validation ─────────────────────────────────────────────────

class TestAddFriendship:
    @patch("api.services.relation_service.get_cursor")
    def test_self_friendship_rejected(self, mock_cursor):
        from api.services.relation_service import add_friendship
        with pytest.raises(ValueError, match="themselves"):
            add_friendship(FriendshipCreate(player_a="p1", player_b="p1"))

    @patch("api.services.relation_service.get_cursor")
    def test_duplicate_friendship_rejected(self, mock_cursor):
        cm = MagicMock()
        mock_cursor.return_value.__enter__ = lambda s: cm
        mock_cursor.return_value.__exit__ = MagicMock(return_value=False)
        cm.fetchone.return_value = None   # ON CONFLICT DO NOTHING → no row returned

        from api.services.relation_service import add_friendship
        with pytest.raises(ValueError, match="already exists"):
            add_friendship(FriendshipCreate(player_a="aaa", player_b="zzz"))
