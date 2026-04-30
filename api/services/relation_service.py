"""
Player relations service.

Storage: PostgreSQL `friendships` table (adjacency list, undirected).
Graph ops: BFS implemented in Python for common-friends and shortest-path.

The canonical (player_a < player_b) ordering in the DB means every
undirected edge is stored exactly once. All read queries union both
directions so callers never need to know which side a player sits on.
"""
from collections import deque
from api.db.postgres import get_cursor
from api.models.relation import (
    FriendshipCreate, FriendshipResponse,
    FriendEntry, CommonFriendsResponse, FriendPathResponse,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _row_to_friendship(row: dict) -> FriendshipResponse:
    return FriendshipResponse(
        player_a=row["player_a"],
        player_b=row["player_b"],
        created_at=row["created_at"],
    )


def _get_friend_ids(cur, player_id: str) -> set[str]:
    """Return the set of direct friend IDs for a player (both directions)."""
    cur.execute(
        """
        SELECT player_b AS friend FROM friendships WHERE player_a = %s
        UNION
        SELECT player_a AS friend FROM friendships WHERE player_b = %s
        """,
        (player_id, player_id),
    )
    return {row["friend"] for row in cur.fetchall()}


def _build_adjacency(cur) -> dict[str, set[str]]:
    """Load the full graph into memory as an adjacency dict."""
    cur.execute("SELECT player_a, player_b FROM friendships")
    graph: dict[str, set[str]] = {}
    for row in cur.fetchall():
        a, b = row["player_a"], row["player_b"]
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)
    return graph


def _resolve_username(username: str) -> str:
    """Helper to get a player's ID from their username. Useful for 'Graph by Name' operations."""
    from api.db.mongo import get_db
    doc = get_db()["players"].find_one({"username": username.lower()})
    if not doc:
        raise LookupError(f"Player with username '{username}' not found")
    return str(doc["_id"])


# ── CREATE / DELETE ───────────────────────────────────────────────────────────

def add_friendship(data: FriendshipCreate) -> FriendshipResponse:
    if data.player_a == data.player_b:
        raise ValueError("A player cannot be friends with themselves")

    a, b = data.canonical()

    with get_cursor() as cur:
        cur.execute(
            """
            INSERT INTO friendships (player_a, player_b)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            RETURNING player_a, player_b, created_at
            """,
            (a, b),
        )
        row = cur.fetchone()
        if not row:
            raise ValueError(f"Friendship between '{a}' and '{b}' already exists")
        
        # Resolve names for the response
        profiles = _fetch_mongo_profiles([row["player_a"], row["player_b"]])
        return FriendshipResponse(
            player_a=profiles.get(row["player_a"], {}).get("username", row["player_a"]),
            player_b=profiles.get(row["player_b"], {}).get("username", row["player_b"]),
            created_at=row["created_at"],
        )


def remove_friendship(player_a: str, player_b: str) -> bool:
    a, b = (player_a, player_b) if player_a < player_b else (player_b, player_a)
    with get_cursor() as cur:
        cur.execute(
            "DELETE FROM friendships WHERE player_a = %s AND player_b = %s",
            (a, b),
        )
        if cur.rowcount == 0:
            raise LookupError(f"No friendship found between '{player_a}' and '{player_b}'")
    return True


# ── READ ──────────────────────────────────────────────────────────────────────

def get_friends(player_id: str) -> list[FriendEntry]:
    """Return all direct friends of a player, enriched with MongoDB profile data."""
    with get_cursor() as cur:
        cur.execute(
            """
            SELECT player_b AS friend_id, created_at
            FROM friendships WHERE player_a = %s
            UNION ALL
            SELECT player_a AS friend_id, created_at
            FROM friendships WHERE player_b = %s
            ORDER BY created_at DESC
            """,
            (player_id, player_id),
        )
        rows = cur.fetchall()

    if not rows:
        return []

    # Enrich with MongoDB username + level
    friend_ids = [r["friend_id"] for r in rows]
    profiles = _fetch_mongo_profiles(friend_ids)

    return [
        FriendEntry(
            player_id=r["friend_id"],
            username=profiles.get(r["friend_id"], {}).get("username"),
            level=profiles.get(r["friend_id"], {}).get("level"),
            since=r["created_at"],
        )
        for r in rows
    ]


def get_common_friends(username_a: str, username_b: str) -> CommonFriendsResponse:
    """Return players who are friends with both player_a AND player_b (by username)."""
    id_a = _resolve_username(username_a)
    id_b = _resolve_username(username_b)

    with get_cursor() as cur:
        friends_a = _get_friend_ids(cur, id_a)
        friends_b = _get_friend_ids(cur, id_b)

    common_ids = sorted(friends_a & friends_b)
    
    # ENRICHMENT: Convert IDs to Usernames
    profiles = _fetch_mongo_profiles(common_ids)
    common_names = [
        profiles.get(pid, {}).get("username", pid) 
        for pid in common_ids
    ]

    return CommonFriendsResponse(
        player_a=username_a,
        player_b=username_b,
        common_friends=common_names,
        count=len(common_names),
    )


def friendship_exists(player_a: str, player_b: str) -> bool:
    a, b = (player_a, player_b) if player_a < player_b else (player_b, player_a)
    with get_cursor() as cur:
        cur.execute(
            "SELECT 1 FROM friendships WHERE player_a = %s AND player_b = %s",
            (a, b),
        )
        return cur.fetchone() is not None


def get_all_friendships(limit: int = 100) -> list[FriendshipResponse]:
    """List all friendships, enriched with usernames from MongoDB."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT player_a, player_b, created_at FROM friendships ORDER BY created_at DESC LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()

    if not rows:
        return []

    # Bulk fetch names for all players in the list
    all_ids = set()
    for r in rows:
        all_ids.add(r["player_a"])
        all_ids.add(r["player_b"])
    
    profiles = _fetch_mongo_profiles(list(all_ids))

    return [
        FriendshipResponse(
            player_a=profiles.get(r["player_a"], {}).get("username", r["player_a"]),
            player_b=profiles.get(r["player_b"], {}).get("username", r["player_b"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]


# ── BFS: shortest friendship path ─────────────────────────────────────────────

def find_friendship_path(username_a: str, username_b: str) -> FriendPathResponse:
    """
    BFS shortest path between two players (by username) in the friendship graph.
    Returns the ordered list of usernames from player_a to player_b.
    """
    id_a = _resolve_username(username_a)
    id_b = _resolve_username(username_b)

    if id_a == id_b:
        return FriendPathResponse(
            player_a=username_a, player_b=username_b,
            path=[username_a], degrees=0, connected=True,
        )

    with get_cursor() as cur:
        graph = _build_adjacency(cur)

    if id_a not in graph or id_b not in graph:
        return FriendPathResponse(
            player_a=username_a, player_b=username_b,
            path=[], degrees=-1, connected=False,
        )

    # Standard BFS
    visited = {id_a}
    queue: deque[list[str]] = deque([[id_a]])

    while queue:
        path = queue.popleft()
        current = path[-1]

        for neighbour in graph.get(current, set()):
            if neighbour == id_b:
                full_path_ids = path + [neighbour]
                
                # ENRICHMENT: Convert IDs to Usernames
                profiles = _fetch_mongo_profiles(full_path_ids)
                path_names = [
                    profiles.get(pid, {}).get("username", pid) 
                    for pid in full_path_ids
                ]

                return FriendPathResponse(
                    player_a=username_a,
                    player_b=username_b,
                    path=path_names,
                    degrees=len(path_names) - 1,
                    connected=True,
                )
            if neighbour not in visited:
                visited.add(neighbour)
                queue.append(path + [neighbour])

    return FriendPathResponse(
        player_a=username_a, player_b=username_b,
        path=[], degrees=-1, connected=False,
    )


# ── MongoDB enrichment (optional, gracefully degraded) ────────────────────────

def _fetch_mongo_profiles(player_ids: list[str]) -> dict[str, dict]:
    """
    Fetch username + level from MongoDB for a list of player ID strings.
    Handles both String and ObjectId formats for maximum compatibility.
    """
    try:
        from bson import ObjectId
        from api.db.mongo import get_db
        
        # Build query for both string IDs and ObjectIds
        query_ids = []
        for pid in player_ids:
            query_ids.append(pid)
            try:
                query_ids.append(ObjectId(pid))
            except Exception:
                pass
                
        if not query_ids:
            return {}
            
        docs = get_db()["players"].find(
            {"_id": {"$in": query_ids}},
            {"_id": 1, "username": 1, "full_name": 1, "name": 1, "level": 1},
        )
        
        # Normalize the map keys back to strings
        result_map = {}
        for d in docs:
            # Try to find a human-readable name in order of preference
            name = d.get("username") or d.get("full_name") or d.get("name")
            result_map[str(d["_id"])] = {
                "username": name,
                "level": d.get("level", 1)
            }
        return result_map
    except Exception as e:
        print(f"MongoDB Enrichment Error: {e}")
        return {}
