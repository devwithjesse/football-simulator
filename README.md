# ⚽ JM Football Match Simulator

A CLI-based football match simulator powered by real squad data from [API-Football](https://dashboard.api-football.com/) and a Poisson xG engine. Enter two clubs, pick a competition type and venue, and get a realistic minute-by-minute match log — goals, scorers, assists, cards, substitutions, and full match stats.

> No ML. No gameplay. Just statistical modelling, real football data, and a very smart dice roll.

---

## Demo

```
────────────────────────── KICK OFF ──────────────────────────

     19'  ⚽  Estêvão  (CHE)  ·  Assist: Marc Cucurella  [Volley]

────────────────────────── HALF TIME ─────────────────────────

     67'  🔄  T. Reijnders ↑  P. Foden ↓
     78'  🟨  J. Doku  (MCI)
     80'  ⚽  M. Kovačić  (MCI)  ·  Assist: R. Cherki  [Long Range]
     83'  ⚽  Omar Marmoush  (MCI)  ·  Assist: R. Aït-Nouri  [Long Range]

────────────────────────── FULL TIME ─────────────────────────

  Chelsea  1  —  2  Manchester City
```

---

## How it works

The simulator runs a five-layer pipeline:

```
Real squad + form + H2H data (API-Football)
            ↓
    Strength calculator
    Squad rating · Form · H2H · League position
            ↓
      Poisson xG engine
    Strength score → Expected Goals → Actual goals
            ↓
      Event simulator
    Goal minutes · Scorers · Cards · Substitutions
            ↓
     Rich CLI output
    Live match log · Scoreline · Stats panel
```

### Why Poisson?

The [Poisson distribution](https://en.wikipedia.org/wiki/Poisson_distribution) is the same model used by football analysts and betting companies for expected goals modelling. Given a team's expected goals (xG), it samples a realistic goal count — which is why you can get a 0-0 even when the favourite's xG is 2.1. Exactly like real football.

---

## Features

- Live ticker-style match log with a small delay between events
- Goal scorers weighted by position and season goal tally
- Assists assigned with position-based probability
- Yellow/red cards scaled to competition type
- Substitutions in three waves across the second half
- Possession and shot estimates derived from relative strength
- H2H record factored into strength calculation
- Local JSON cache — warm simulations cost zero API requests
- Retry logic for flaky network connections

---

## Stack

| Layer | Tool |
|---|---|
| Language | Python 3.13 |
| CLI rendering | [Rich](https://github.com/Textualize/rich) |
| HTTP client | [Requests](https://docs.python-requests.org/) |
| xG sampling | [NumPy](https://numpy.org/) (Poisson) |
| Data source | [API-Football v3](https://www.api-football.com/) |
| Config | python-dotenv |

---

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/devwithjesse/football-sim.git
cd football-sim

python -m venv venv

# Windows (PowerShell)
venv\Scripts\Activate.ps1

# macOS / Linux
source venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Get an API key

Sign up for free at [dashboard.api-football.com](https://dashboard.api-football.com).
Free tier includes 100 requests/day and access to all endpoints.

Create a `.env` file in the project root:

```env
API_FOOTBALL_KEY=your_api_key_here
```

### 4. Fetch club and country IDs

Run the one-time setup script to populate `data/teams.json` and `data/countries.json`:

```bash
python fetch_ids.py
```

This pulls all clubs from the top 10 leagues (~21 API requests). Run it once — the data is saved locally and never needs to be re-fetched.

### 5. Run the simulator

```bash
python main.py
```

---

## Project structure

```
football-sim/
├── main.py           # CLI entry point
├── api_client.py     # API-Football wrapper + local cache
├── models.py         # Club, Player, MatchEvent, MatchResult dataclasses
├── strength.py       # Strength calculator (form, H2H, standings, xG)
├── engine.py         # Poisson xG engine + event simulator
├── output.py         # Rich CLI renderer
├── config.py         # API key, weights, constants
├── fetch_ids.py      # One-time script to fetch team/country IDs
├── data/
│   ├── teams.json    # Club IDs from top 10 leagues
│   └── countries.json
├── cache/            # Auto-generated local API response cache
├── .env              # API key (not committed)
└── requirements.txt
```

---

## Usage notes

- **Club IDs** — use IDs from `data/teams.json` when prompted. Common ones: Arsenal `42`, Chelsea `49`, Liverpool `40`, Man City `50`, Man United `33`, Real Madrid `541`, Barcelona `529`.
- **Season** — the free API tier supports seasons 2022–2024. Statistical data is always sourced from 2024 regardless of the season you enter. Squad data reflects the current registered roster.
- **Cache** — API responses are cached locally in `cache/` with TTLs (squads: 24h, form: 6h, H2H: 7 days, standings: 12h). Delete the folder to force a full refresh.
- **Rate limits** — 100 requests/day on the free tier. A cold simulation (both clubs never fetched) costs ~6 requests. Warm simulations cost 0.

---

## Limitations

- Squad data always reflects the current registered roster, not the historical squad for a given season
- Statistical data capped at 2024 on the free API tier
- The simulator is probabilistic — results are not predictions, they're plausible outcomes based on real data
- No extra time or penalty shootout simulation (yet)

---

## Possible extensions

- [ ] Penalty shootout simulation for knockout competitions
- [ ] Historical mode using `/players?season=X` for accurate past squads
- [ ] Export match report to PDF
- [ ] Multi-match season simulation (league table over 38 gameweeks)
- [ ] REST API wrapper around the engine
- [ ] Web UI

