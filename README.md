# 🎮 Game Data Manager

A unified backend and dashboard for managing multiplayer game data across multiple storage layers: **MongoDB** for profiles, **PostgreSQL** for scores and social graphs, and **JSONL files** for high-volume event logs.

## 🏗️ Architecture

-   **FastAPI**: Unified REST API and Dashboard server.
*   **MongoDB**: Stores flexible player profiles and persistent stats.
*   **PostgreSQL**: Manages structured game sessions, relational scores, and the friendship social graph.
*   **JSONL Logs**: Append-only log file for real-time game events (kills, level-ups), optimized for analytics.
-   **Dashboard**: Vanilla JS + HTML frontend for real-time visualization.

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.12+
- Docker & Docker Compose

### 2. Infrastructure Setup
Clone the repository and initialize the environment:

```bash
# Copy environment variables
cp .env.example .env

# Start databases (MongoDB & Postgres)
docker compose up -d
```

> [!IMPORTANT]
> To avoid conflicts with local installations, the Postgres container is mapped to host port **5433** and the MongoDB container to **27018**. 
> Ensure your `.env` reflects this:
> - `POSTGRES_DSN=postgresql://gameuser:gamepass@localhost:5433/gamedb`
> - `MONGO_URI=mongodb://admin:secret@localhost:27018/gamedb?authSource=admin`

### 3. Application Setup
Install dependencies and seed the data:

```bash
# Install Python requirements
pip install -r requirements.txt

# Populate all databases with realistic dummy data
python scripts/seed.py --players 30 --games 15 --events 500
```

### 4. Running the App
Start the FastAPI server:

```bash
python -m uvicorn api.main:app --reload
```
Once running, open your browser at **[http://localhost:8000](http://localhost:8000)** to view the dashboard.

---

## 🧪 Testing
The project includes a comprehensive test suite that mocks database connections for safe execution.

```bash
python -m pytest tests/ -v
```

---

## 📡 API Reference

### Players (MongoDB)
-   `GET /players/`: List all players (paginated).
-   `POST /players/`: Register a new player.
-   `GET /players/search?q={query}`: Search players by username.

### Scores & Leaderboard (PostgreSQL)
-   `GET /scores/leaderboard`: Get global rankings.
-   `POST /scores/games`: Register a new game session.
-   `POST /scores/`: Record a score for a player.

### Social Graph (PostgreSQL)
-   `GET /relations/player/{id}`: List friends of a player (by ID).
-   `GET /relations/common?player_a={name}&player_b={name}`: Find shared friends between two players.
-   `GET /relations/path?player_a={name}&player_b={name}`: Find shortest path and degrees of separation (BFS).

### Log Analytics (JSONL)
-   `GET /logs/events`: View recent game events.
-   `GET /logs/analytics/global`: Get aggregated game stats (Total kills, most active players).

---

## 🛠️ Built With
-   **FastAPI** - The web framework
-   **Pydantic** - Data validation
-   **Psycopg2** - PostgreSQL adapter
-   **PyMongo** - MongoDB driver
-   **Faker** - Dummy data generation
-   **Lucide Icons** - Dashboard iconography
