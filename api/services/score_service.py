from api.db.postgres import get_cursor
from api.models.score import (
    GameCreate, ScoreCreate, ScoreUpdate,
    ScoreResponse, LeaderboardEntry, GameResponse,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _row_to_score(row: dict) -> ScoreResponse:
    return ScoreResponse(
        id=row["id"],
        player_id=row["player_id"],
        game_id=row["game_id"],
        value=row["value"],
        recorded_at=row["recorded_at"],
    )


# ── GAMES ─────────────────────────────────────────────────────────────────────

def create_game(data: GameCreate) -> GameResponse:
    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO games (id, mode, duration_s)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO NOTHING
            RETURNING id, mode, played_at, duration_s
            """,
            (data.id, data.mode, data.duration_s),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Game '{data.id}' already exists")
        return GameResponse(
            id=row["id"],
            mode=row["mode"],
            played_at=row["played_at"],
            duration_s=row["duration_s"],
        )


def get_game(game_id: str) -> GameResponse:
    with get_cursor() as cur:
        cur.execute(
            "SELECT id, mode, played_at, duration_s FROM games WHERE id = %s",
            (game_id,),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError(f"Game '{game_id}' not found")

        cur.execute(
            "SELECT id, player_id, game_id, value, recorded_at FROM scores WHERE game_id = %s ORDER BY value DESC",
            (game_id,),
        )
        scores = [_row_to_score(r) for r in cur.fetchall()]

        return GameResponse(
            id=row["id"],
            mode=row["mode"],
            played_at=row["played_at"],
            duration_s=row["duration_s"],
            scores=scores,
        )


# ── SCORES ────────────────────────────────────────────────────────────────────

def record_score(data: ScoreCreate) -> ScoreResponse:
    """Insert a new score row. Auto-creates the game if it doesn't exist."""
    with get_cursor() as cur:
        # Auto-create the game if it's new
        cur.execute(
            "INSERT INTO games (id, mode) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING",
            (data.game_id, "classic"),
        )

        cur.execute(
            """
            INSERT INTO scores (player_id, game_id, value)
            VALUES (%s, %s, %s)
            RETURNING id, player_id, game_id, value, recorded_at
            """,
            (data.player_id, data.game_id, data.value),
        )
        return _row_to_score(cur.fetchone())


def update_score(score_id: int, data: ScoreUpdate) -> ScoreResponse:
    with get_cursor() as cur:
        cur.execute(
            """
            UPDATE scores SET value = %s
            WHERE id = %s
            RETURNING id, player_id, game_id, value, recorded_at
            """,
            (data.value, score_id),
        )
        row = cur.fetchone()
        if not row:
            raise LookupError(f"Score '{score_id}' not found")
        return _row_to_score(row)


def get_scores_for_player(player_id: str, limit: int = 50) -> list[ScoreResponse]:
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT id, player_id, game_id, value, recorded_at
            FROM scores
            WHERE player_id = %s
            ORDER BY recorded_at DESC
            LIMIT %s
            """,
            (player_id, limit),
        )
        return [_row_to_score(r) for r in cur.fetchall()]


def delete_score(score_id: int) -> bool:
    with get_cursor() as cur:
        cur.execute("DELETE FROM scores WHERE id = %s", (score_id,))
        if cur.rowcount == 0:
            raise LookupError(f"Score '{score_id}' not found")
        return True


# ── LEADERBOARD ───────────────────────────────────────────────────────────────

def get_leaderboard(limit: int = 20, mode: str | None = None) -> list[LeaderboardEntry]:
    """
    Returns players ranked by total_score across all games.
    Optionally filtered by game mode.
    Uses RANK() window function for proper tie handling.
    """
    mode_filter = "WHERE g.mode = %(mode)s" if mode else ""

    query = f"""
        WITH player_totals AS (
            SELECT
                s.player_id,
                SUM(s.value)                        AS total_score,
                COUNT(s.id)                         AS games_played,
                MAX(s.value)                        AS best_score,
                ROUND(AVG(s.value)::NUMERIC, 2)     AS average_score
            FROM scores s
            JOIN games g ON g.id = s.game_id
            {mode_filter}
            GROUP BY s.player_id
        )
        SELECT
            RANK() OVER (ORDER BY total_score DESC) AS rank,
            player_id,
            total_score,
            games_played,
            best_score,
            average_score
        FROM player_totals
        ORDER BY rank
        LIMIT %(limit)s
    """

    with get_cursor() as cur:
        cur.execute(query, {"mode": mode, "limit": limit})
        rows = cur.fetchall()

    if not rows:
        return []

    # ENRICHMENT: Fetch usernames from MongoDB
    from api.services.relation_service import _fetch_mongo_profiles
    player_ids = [r["player_id"] for r in rows]
    profiles = _fetch_mongo_profiles(player_ids)

    return [
        LeaderboardEntry(
            rank=int(r["rank"]),
            player_id=r["player_id"],
            username=profiles.get(r["player_id"], {}).get("username"),
            total_score=r["total_score"],
            games_played=r["games_played"],
            best_score=r["best_score"],
            average_score=float(r["average_score"]),
        )
        for r in rows
    ]


def get_player_rank(player_id: str) -> LeaderboardEntry | None:
    """Return a single player's rank in the global leaderboard."""
    query = """
        WITH player_totals AS (
            SELECT
                s.player_id,
                SUM(s.value)                        AS total_score,
                COUNT(s.id)                         AS games_played,
                MAX(s.value)                        AS best_score,
                ROUND(AVG(s.value)::NUMERIC, 2)     AS average_score
            FROM scores s
            GROUP BY s.player_id
        ),
        ranked AS (
            SELECT
                RANK() OVER (ORDER BY total_score DESC) AS rank,
                player_id, total_score, games_played, best_score, average_score
            FROM player_totals
        )
        SELECT * FROM ranked WHERE player_id = %s
    """
    with get_cursor() as cur:
        cur.execute(query, (player_id,))
        row = cur.fetchone()

    if not row:
        return None

    from api.services.relation_service import _fetch_mongo_profiles
    profiles = _fetch_mongo_profiles([row["player_id"]])

    return LeaderboardEntry(
        rank=int(row["rank"]),
        player_id=row["player_id"],
        username=profiles.get(row["player_id"], {}).get("username"),
        total_score=row["total_score"],
        games_played=row["games_played"],
        best_score=row["best_score"],
        average_score=float(row["average_score"]),
    )
