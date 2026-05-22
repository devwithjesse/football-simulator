import json
import os
import time
from pathlib import Path
from typing import Optional

import requests

from config import API_SEASON, BASE_URL, CACHE_DIR, CACHE_TTL, HEADERS
from models import Club, Player, Position


# Cache helpers
def _cache_path(key: str) -> Path:
    return Path(CACHE_DIR) / f"{key}.json"


def _cache_read(key: str, ttl_seconds: Optional[int]) -> Optional[dict]:
    """Return cached data if it exists and hasn't expired. None otherwise."""
    path = _cache_path(key)
    if not path.exists():  # Cache miss
        return None
    with open(path, "r") as f:
        return json.load(f)


def _cache_write(key: str, data: dict | list) -> None:
    """Wrtie data to cache as JSON."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(_cache_path(key), "w") as f:
        json.dump(data, f, indent=2)


def _cache_clear() -> None:
    """Clear all cached data."""
    for path in Path(CACHE_DIR).glob("*.json"):
        path.unlink()


# Raw API fetch
def _get(endpoint: str, params: dict) -> Optional[dict]:
    url = f"{BASE_URL}/{endpoint}"
    for attempt in range(5):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            if data.get("errors"):
                return None
            return data
        except requests.exceptions.ConnectTimeout:
            print(f"Timeout, retrying ({attempt + 1}/5)...")
            time.sleep(2)
        except requests.RequestException:
            return None
    return None


def get_team_info(club_id: int) -> Optional[tuple[int, str, str]]:
    """
    Search for a club by ID.
    Returns (team_id, full_name, short_code) or None if not found.
    """
    print(f"Getting team info for club_id={club_id}")

    cache_key = f"team_info_{club_id}"
    cached = _cache_read(cache_key, CACHE_TTL["team_id"])
    if cached:
        return cached["id"], cached["name"], cached["code"]

    data = _get("teams", {"id": club_id})
    if not data or not data["response"]:
        return None

    results = data["response"]
    team = None
    for entry in results:
        t = entry["team"]
        if t.get("code") and not t.get("national", False):
            team = t
            break
    if not team:
        team = results[0]["team"]

    result = {
        "id": team["id"],
        "name": team["name"],
        "code": team.get("code", team["name"][:3].upper()),
    }

    _cache_write(cache_key, result)
    return result["id"], result["name"], result["code"]


def _map_position(raw: str) -> Position:
    """Map raw position string to Position enum."""
    mapping = {
        "attacker": Position.ATTACKER,
        "defender": Position.DEFENDER,
        "midfielder": Position.MIDFIELDER,
        "goalkeeper": Position.GOALKEEPER,
    }
    return mapping.get(
        raw.strip().lower(), Position.MIDFIELDER
    )  # Default to MIDFIELDER if not found


def get_squad(team_id: int) -> list[Player]:
    """
    Fetch squad roster for a team.
    Uses /players/squads for names + IDs (1 call)
    then /players for goal/rating stats (paginated, multiple calls).
    """

    print(f"Getting squad for team_id={team_id}")

    cache_key = f"squad_{team_id}"
    cached = _cache_read(cache_key, CACHE_TTL["squad"])
    if cached:
        return [
            Player(
                id=p["id"],
                name=p["name"],
                position=_map_position(p["position"]),
                number=p.get("number"),
                age=p.get("age"),
                goals=p.get("goals", 0),
                rating=p.get("rating", 6.5),
            )
            for p in cached
        ]

    players: list[Player] = []

    # primary: /players/squads
    squad_data = _get("players/squads", {"team": team_id})
    if squad_data and squad_data.get("response"):
        raw_players = squad_data["response"][0].get("players", [])

        # try to enrich with stats
        stats_map: dict[int, dict] = {}
        try:
            page = 1
            while True:
                stats_data = _get(
                    "players",
                    {
                        "team": team_id,
                        "season": API_SEASON,
                        "page": page,
                    },
                )
                if not stats_data or not stats_data.get("response"):
                    break
                for entry in stats_data["response"]:
                    pid = entry["player"]["id"]
                    stats = entry["statistics"][0] if entry.get("statistics") else {}
                    goals = (stats.get("goals") or {}).get("total") or 0
                    rating_raw = (stats.get("games") or {}).get("rating")
                    rating = float(rating_raw) if rating_raw else 6.5
                    stats_map[pid] = {"goals": goals, "rating": rating}
                paging = stats_data.get("paging", {})
                if page >= paging.get("pages", 1):
                    break
                page += 1
        except Exception:
            pass  # stats enrichment failed — use defaults, squad still works

        for rp in raw_players:
            pid = rp["id"]
            st = stats_map.get(pid, {})
            players.append(
                Player(
                    id=pid,
                    name=rp["name"],
                    position=_map_position(rp.get("position", "Midfielder")),
                    number=rp.get("number"),
                    age=rp.get("age"),
                    goals=st.get("goals", 0),
                    rating=st.get("rating", 6.5),
                )
            )

    if not players:
        return []

    _cache_write(
        cache_key,
        [
            {
                "id": p.id,
                "name": p.name,
                "position": p.position.value,
                "number": p.number,
                "age": p.age,
                "goals": p.goals,
                "rating": p.rating,
            }
            for p in players
        ],
    )
    return players


def get_form(team_id: int, league_id: int) -> tuple[list[str], float, float]:
    """
    Returns (form_list, avg_goals_scored, avg_goals_conceded).
    """

    print(f"Getting form for team_id={team_id}")

    cache_key = f"form_{team_id}_{API_SEASON}"
    cached = _cache_read(cache_key, CACHE_TTL["form"])
    if cached:
        return cached["form"], cached["avg_scored"], cached["avg_conceded"]

    data = _get(
        "teams/statistics",
        {
            "team": team_id,
            "league": league_id,
            "season": API_SEASON,
        },
    )
    if not data or not data.get("response"):
        return [], 1.3, 1.1

    resp = data["response"]
    raw_form: str = resp.get("form") or ""
    form = list(raw_form[-5:])

    avg_scored = float(
        (resp.get("goals", {}).get("for", {}).get("average", {}).get("total") or 1.3)
    )
    avg_conceded = float(
        (
            resp.get("goals", {}).get("against", {}).get("average", {}).get("total")
            or 1.1
        )
    )

    _cache_write(
        cache_key,
        {
            "form": form,
            "avg_scored": avg_scored,
            "avg_conceded": avg_conceded,
        },
    )
    return form, avg_scored, avg_conceded


def get_h2h(team1_id: int, team2_id: int) -> dict[str, int]:
    """
    Return H2H record: {team1_wins, team2_wins, draws}.
    Free tier only allows 2022-2024, hardcoded.
    """

    cache_key = (
        f"h2h_{min(team1_id, team2_id)}_vs_{max(team1_id, team2_id)}_{API_SEASON}"
    )
    cached = _cache_read(cache_key, CACHE_TTL["h2h"])
    if cached:
        return cached

    data = _get(
        "fixtures/headtohead",
        {
            "h2h": f"{team1_id}-{team2_id}",
            "season": API_SEASON,
        },
    )
    if not data or not data["response"]:
        return {"team1_wins": 0, "team2_wins": 0, "draws": 0}

    t1_wins = t2_wins = draws = 0
    for fixture in data["response"]:
        teams = fixture["teams"]
        home = teams["home"]
        away = teams["away"]
        if home["winner"]:
            winner_id = home["id"]
        elif away["winner"]:
            winner_id = away["id"]
        else:
            winner_id = None

        if winner_id == team1_id:
            t1_wins += 1
        elif winner_id == team2_id:
            t2_wins += 1
        else:
            draws += 1

    result = {"team1_wins": t1_wins, "team2_wins": t2_wins, "draws": draws}
    _cache_write(cache_key, result)
    return result


def get_standings(team_id: int, league_id: int) -> dict:
    """
    Return league position and points for a team
    """

    print(f"Getting standings for team_id={team_id}")

    cache_key = f"league_standings_{league_id}_{API_SEASON}"
    cached = _cache_read(cache_key, CACHE_TTL["standings"])
    if cached:
        return cached.get(str(team_id), {"position": None, "points": None})

    data = _get("standings", {"league": league_id, "season": API_SEASON})
    if not data or not data["response"]:
        return {"position": None, "points": None}

    all_standings: dict = {}
    standings_list = data["response"][0]["league"]["standings"]
    for group in standings_list:
        for entry in group:
            tid = entry["team"]["id"]
            all_standings[str(tid)] = {
                "position": entry["rank"],
                "points": entry["points"],
            }

    _cache_write(cache_key, all_standings)
    return all_standings.get(str(team_id), {"position": None, "points": None})


# Main builder
def build_club(
    club_id: int,
    league_id: int,
) -> Optional[Club]:
    """
    Full pipeline: resolve team → Fetch squad, form, standings.
    Returns a fully populated Club object
    """
    result = get_team_info(club_id)

    if not result:
        return None

    team_id, full_name, code = result

    squad = get_squad(team_id)
    form, avg_scored, avg_conceded = get_form(team_id, league_id)
    standings = get_standings(team_id, league_id)

    club = Club(
        id=team_id,
        name=full_name,
        short_name=code,
        league_id=league_id,
        season=API_SEASON,
        squad=squad,
        form=form,
        avg_goals_scored=avg_scored,
        avg_goals_conceded=avg_conceded,
        league_position=standings["position"],
        league_points=standings["points"],
    )

    # H2H is attached after both clubs are resolved — done in main.py
    return club
