"""
fetch_ids.py
Run once to populate teams.json and countries.json.
Usage: python fetch_ids.py
"""

import json
import time
from pathlib import Path

import requests

from config import BASE_URL, HEADERS

# Top 10 leagues — league_id: (name, country)
TOP_LEAGUES: dict[int, str] = {
    39: "Premier League (England)",
    140: "La Liga (Spain)",
    135: "Serie A (Italy)",
    78: "Bundesliga (Germany)",
    61: "Ligue 1 (France)",
    94: "Primeira Liga (Portugal)",
    88: "Eredivisie (Netherlands)",
    203: "Süper Lig (Turkey)",
    144: "Pro League (Belgium)",
    119: "Superliga (Denmark)",
}

CURRENT_SEASON = 2024
OUTPUT_DIR = Path("data")


def get(endpoint: str, params: dict) -> dict | None:
    url = f"{BASE_URL}/{endpoint}"
    # retry up to 3 times on timeout
    for attempt in range(3):
        try:
            resp = requests.get(url, headers=HEADERS, params=params, timeout=20)
            resp.raise_for_status()
            data = resp.json()
            if data.get("errors"):
                print(f"  API error on {endpoint}: {data['errors']}")
                return None
            return data
        except requests.exceptions.ConnectTimeout:
            print(f"  Timeout on attempt {attempt + 1}/3, retrying...")
            time.sleep(2)
        except requests.RequestException as e:
            print(f"  Request failed: {e}")
            return None
    print(f"  All retries exhausted for {endpoint}")
    return None


def fetch_countries() -> list[dict]:
    print("Fetching countries...")
    data = get("countries", {})
    if not data:
        return []
    countries = [
        {"name": c["name"], "code": c.get("code", "")} for c in data["response"]
    ]
    print(f"  → {len(countries)} countries found")
    return countries


def fetch_teams_for_league(league_id: int, league_name: str) -> list[dict]:
    print(f"  Fetching teams for {league_name}...")
    data = get("teams", {"league": league_id, "season": CURRENT_SEASON})
    if not data or not data.get("response"):
        print("    → No data returned")
        return []

    teams = []
    for entry in data["response"]:
        t = entry["team"]
        v = entry.get("venue", {})
        teams.append(
            {
                "id": t["id"],
                "name": t["name"],
                "code": t.get("code") or t["name"][:3].upper(),
                "country": t.get("country", ""),
                "league": league_name,
                "league_id": league_id,
                "venue": v.get("name", ""),
                "capacity": v.get("capacity"),
            }
        )

    print(f"    → {len(teams)} teams found")
    return teams


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    countries_path = OUTPUT_DIR / "countries.json"
    teams_path = OUTPUT_DIR / "teams.json"

    # Countries
    if not countries_path.exists():
        print("No countries file found, fetching...")
        countries = fetch_countries()
        with open(countries_path, "w", encoding="utf-8") as f:
            json.dump(countries, f, indent=2)
        print(f"Saved {len(countries)} countries → {countries_path}\n")
    else:
        print(f"  → {countries_path} already exists, skipping fetch")
    

    time.sleep(1)  # be gentle with the API

    # Teams per league
    print("Fetching teams from top leagues...")
    all_teams: list[dict] = []
    seen_ids: set[int] = set()

    if not teams_path.exists():
        for league_id, league_name in TOP_LEAGUES.items():
            teams = fetch_teams_for_league(league_id, league_name)
            for team in teams:
                if team["id"] not in seen_ids:
                    all_teams.append(team)
                    seen_ids.add(team["id"])
        time.sleep(0.3)  # small delay between calls
    else:
        print(f"  → {teams_path} already exists, skipping fetch")

    # sort by name for readability
    all_teams.sort(key=lambda t: t["name"])

    with open(teams_path, "w", encoding="utf-8") as f:
        json.dump(all_teams, f, indent=2, ensure_ascii=False)

    print(f"\nDone. Saved {len(all_teams)} teams → {teams_path}")

    # Print request usage
    status = get("status", {})
    if status:
        req = status["response"]["requests"]
        print(f"API requests used today: {req['current']} / {req['limit_day']}")


if __name__ == "__main__":
    main()
