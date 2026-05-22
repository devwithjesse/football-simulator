import os

from dotenv import load_dotenv

load_dotenv()

# API
API_KEY = os.getenv("API_FOOTBALL_KEY")
BASE_URL = "https://v3.football.api-sports.io"
HEADERS = {"x-apisports-key": API_KEY}

# Free tier only allows 2022-2024 for season-dependent endpoints
API_SEASON = 2024

# Cache Time-To-Live (TTL) in seconds
CACHE_TTL = {
    "squad": 86400,  # daily
    "form": 21600,  # 3 hours
    "h2h": 604800,  # 1 week
    "standings": 43200,  # 12 hours
    "team_id": None,  # forever
}

CACHE_DIR = "cache"

# Simulation Weights

# Home advantage boost applied to attack strength
HOME_ADVANTAGE = 0.10

# Competition type modifiers (affect xG scaling)
COMPETITION_MODIFIERS = {
    "league": 1.0,
    "knockout": 0.85,  # tighter, lower scoring
    "cup": 0.90,
    "friendly": 1.15,  # more open, higher scoring
}

# Scorer probability weights by position
SCORER_WEIGHTS = {
    "Attacker": 0.55,
    "Midfielder": 0.28,
    "Defender": 0.13,
    "Goalkeeper": 0.04,  # own goals, rare
}

# Form result values (used to compute form scores)
FORM_VALUES = {
    "W": 1.0,
    "D": 0.5,
    "L": 0.0,
}

# How much each component contributes to final strength score
STRENGTH_WEIGHTS = {
    "squad_rating": 0.50,
    "form": 0.25,
    "h2h": 0.15,
    "standings": 0.10,
}

# Goal minute clusters (weighted probability across 90 mins)
# More goals tend to fall in 30-45 and 75-90 windows
MINUTE_CLUSTERS = {
    "early": (1, 29, 0.20),
    "first_hf": (30, 45, 0.30),
    "second_hf": (46, 74, 0.20),
    "late": (75, 90, 0.25),
    "stoppage": (90, 95, 0.05),
}
