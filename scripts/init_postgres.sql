-- ─────────────────────────────────────────────
--  Game DB — PostgreSQL schema
-- ─────────────────────────────────────────────

-- Scores table
CREATE TABLE IF NOT EXISTS scores (
    id          SERIAL PRIMARY KEY,
    player_id   VARCHAR(64)  NOT NULL,   -- references MongoDB player _id
    game_id     VARCHAR(64)  NOT NULL,
    value       INTEGER      NOT NULL DEFAULT 0,
    recorded_at TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_scores_player ON scores(player_id);
CREATE INDEX IF NOT EXISTS idx_scores_value  ON scores(value DESC);

-- Games table
CREATE TABLE IF NOT EXISTS games (
    id         VARCHAR(64)  PRIMARY KEY,
    mode       VARCHAR(32)  NOT NULL DEFAULT 'classic',
    played_at  TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    duration_s INTEGER
);

-- Friendships (adjacency list — undirected)
CREATE TABLE IF NOT EXISTS friendships (
    player_a   VARCHAR(64) NOT NULL,
    player_b   VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (player_a, player_b),
    CHECK (player_a < player_b)         -- enforce canonical order to avoid dupes
);

CREATE INDEX IF NOT EXISTS idx_friends_a ON friendships(player_a);
CREATE INDEX IF NOT EXISTS idx_friends_b ON friendships(player_b);

-- Convenience view: leaderboard (top players by total score)
CREATE OR REPLACE VIEW leaderboard AS
SELECT
    RANK() OVER (ORDER BY SUM(s.value) DESC)    AS rank,
    s.player_id,
    SUM(s.value)                                AS total_score,
    COUNT(s.id)                                 AS games_played,
    MAX(s.value)                                AS best_score,
    ROUND(AVG(s.value)::NUMERIC, 2)             AS average_score
FROM scores s
GROUP BY s.player_id;
