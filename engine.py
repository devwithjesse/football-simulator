import random

import numpy as np 

from config import SCORER_WEIGHTS, MINUTE_CLUSTERS
from models import (
    Club, Player, MatchEvent, MatchResult, EventType, Position, CompetitionType, Venue,
)
from strength import (
    compute_attack_defence,
    compute_possession,
    compute_shots,
)

# Minute generation -> int:
def _random_minute() -> int:
    """
    Pick a match minute weighed by the clusters defined in config.
    Stoppage time returned as 90+N string-compatible int (e.g. 92).
    """
    clusters = list(MINUTE_CLUSTERS.values())
    weights = [c[2] for c in clusters]
    chosen = random.choices(clusters, weights=weights, k=1)[0]
    return random.randint(chosen[0], chosen[1])
    
def _pick_scorer(squad: list[Player]) -> Player:
    """
    Pick a goal scorer from the squad.
    Weight by position group first, then by individual goal tally + rating.
    """
    
    # group players by position
    groups: dict[str, list[Player]] = {
        "Attacker": [],
        "Midfielder": [],
        "Defender": [],
        "Goalkeeper": [],
    }
    for p in squad:
        key = p.position.value.strip().title()
        if key in groups:
            groups[key].append(p)
        
    # Pick position group using SCORER_WEIGHTS
    position_names = list(SCORER_WEIGHTS.keys())
    position_probs = list(SCORER_WEIGHTS.values())
    
    # Keep picking until we land on a non-empty group
    pool = squad  # absolute fallback
    for _ in range(10):
        chosen_pos = random.choices(position_names, weights=position_probs, k=1)[0]
        pool = groups[chosen_pos]
        if pool:
            break

    # within the group, weight by goals scored + rating
    individual_weights = [
        max(0.1, p.goals * 2 + p.rating) for p in pool
    ]
    return random.choices(pool, weights=individual_weights, k=1)[0]

def _pick_assister(squad: list[Player], scorer: Player) -> Player | None:
    """
    Pick an assister from the squad - anyone except the scorer.
    70% chance an assit is recorded, some goals are solo.
    """
    if random.random() > 0.70:
        return None
    pool = [p for p in squad if p.id != scorer.id]
    if not pool:
        return None
        
    # midfielders and attackers most likely to assist.
    weights = []
    for p in pool:
        if p.position == Position.ATTACKER:
            weights.append(3.0)
        elif p.position == Position.MIDFIELDER:
            weights.append(4.0)
        elif p.position == Position.DEFENDER:
            weights.append(1.0)
        else:
            weights.append(0.2) # Goalkeeper
    
    return random.choices(pool, weights=weights, k=1)[0]
    
# Goal detail
def _goal_detail(scorer: Player) -> str:
    """Flavour text for how the goal was scored."""
    if scorer.position == Position.DEFENDER:
        return random.choice(["Header", "Corner", "Free Kick"])
    if scorer.position == Position.GOALKEEPER:
        return "Own Goal"
    return random.choice(["Low dive", "Header", "Tap-in", "Long Range", "One-on-One", "Volley"])
    
def _simulate_cards(
    home: Club,
    away: Club,
    competition: CompetitionType,
) -> list[MatchEvent]:
    """
    Generate yellow and red card events.
    Base card count scales with competition type.
    """
    events: list[MatchEvent] = []

    # base yellow count per match (both teams combined)
    base_yellows = {
        CompetitionType.LEAGUE:   random.randint(2, 4),
        CompetitionType.KNOCKOUT: random.randint(2, 4),
        CompetitionType.CUP:      random.randint(1, 3),
        CompetitionType.FRIENDLY: random.randint(0, 2),
    }.get(competition, random.randint(2, 3))

    all_players = [(p, home) for p in home.squad] + \
                  [(p, away) for p in away.squad]

    if not all_players:
        return events

    carded: set[int] = set()

    for _ in range(base_yellows):
        eligible = [(p, c) for p, c in all_players if p.id not in carded]
        if not eligible:
            break
        player, club = random.choice(eligible)
        carded.add(player.id)
        minute = _random_minute()

        events.append(MatchEvent(
            minute     = minute,
            event_type = EventType.YELLOW_CARD,
            club       = club,
            player     = player,
        ))

        # second yellow → red (15% chance)
        if random.random() < 0.10:
            events.append(MatchEvent(
                minute     = min(minute + random.randint(5, 30), 93),
                event_type = EventType.RED_CARD,
                club       = club,
                player     = player,
                detail     = "Second yellow",
            ))

    # straight red — rare (8% chance per match)
    if random.random() < 0.05:
        player, club = random.choice(all_players)
        events.append(MatchEvent(
            minute     = _random_minute(),
            event_type = EventType.RED_CARD,
            club       = club,
            player     = player,
            detail     = "Straight red",
        ))

    return events

def _simulate_subs(home: Club, away: Club) -> list[MatchEvent]:
    """
    Each team makes 3 subs in the second half (Standard modern football)
    """
    events: list[MatchEvent] = []
    
    for club in (home, away):
        if len(club.squad) < 6:
            continue
        # Subs happen between 55' and 90'.
        sub_minutes = sorted(random.sample(range(55, 91), k=min(3, len(club.squad) // 4)))
        used: set[int] = set()
        for minute in sub_minutes:
            pool = [p for p in club.squad if p.id not in used]
            if len(pool) < 2:
                break
            player_off = random.choice(pool[:len(pool)//2]) # sub off a starter
            player_on = random.choice(pool[len(pool)//2:]) # bring on from the bench
            used.add(player_off.id)
            used.add(player_on.id)
            
            events.append(MatchEvent(
                minute = minute,
                event_type = EventType.SUBSTITUTION,
                club = club,
                player = player_on,
                assist_by = player_off, # repurposed player_off
                detail = f"{player_on.name} ↑  {player_off.name} ↓"
            ))
    
    return events
    
def simulate(
    home: Club,
    away: Club,
    competition: CompetitionType = CompetitionType.LEAGUE,
    venue: Venue = Venue.HOME,
) -> MatchResult:
    """
    Main entry point. Runs the full match simulation.
    Returns a populated MatchResult.
    """
    
    # Guard if squads are empty, simulation can't run meaningfully
    if not home.squad or not away.squad:
        empty = home.name if not home.squad else away.name
        raise ValueError(
            f"{empty} returned an empty squad."
            "Try clearing the cache and using season 2023."
        )
        
    
    # Compute xG and strength scores
    home_xg, away_xg, home_strength, away_strength = compute_attack_defence(home, away, competition, venue)
    
    # Poisson sample - actual goals
    home_goals = int(np.random.poisson(home_xg))
    away_goals = int(np.random.poisson(away_xg))
    
    # Build goal events
    events: list[MatchEvent] = []
    
    for _ in range(home_goals):
        scorer = _pick_scorer(home.squad)
        assister = _pick_assister(home.squad, scorer)
        minute = _random_minute()
        events.append(MatchEvent(
            minute = minute,
            event_type = EventType.GOAL,
            club = home,
            player = scorer,
            assist_by = assister,
            detail = _goal_detail(scorer)
        ))
        
    for _ in range(away_goals):
        scorer = _pick_scorer(away.squad)
        assister = _pick_assister(away.squad, scorer)
        minute = _random_minute()
        events.append(MatchEvent(
            minute = minute,
            event_type = EventType.GOAL,
            club = away,
            player = scorer,
            assist_by = assister,
            detail = _goal_detail(scorer)
        ))
        
    # Cards and subs
    events += _simulate_cards(home, away, competition)
    events += _simulate_subs(home, away)
    
    # Possession and shots
    home_possession, away_possession = compute_possession(home_strength, away_strength)
    home_shots = compute_shots(home_xg)
    away_shots = compute_shots(away_xg)
    
    # Count cards from events
    home_yellows = sum(1 for e in events if e.event_type == EventType.YELLOW_CARD and e.club.id == home.id)
    away_yellows = sum(1 for e in events if e.event_type == EventType.YELLOW_CARD and e.club.id == away.id)
    home_reds = sum(1 for e in events if e.event_type == EventType.RED_CARD and e.club.id == home.id)
    away_reds = sum(1 for e in events if e.event_type == EventType.RED_CARD and e.club.id == away.id)
    
    return MatchResult(
            home_club        = home,
            away_club        = away,
            home_goals       = home_goals,
            away_goals       = away_goals,
            events           = events,
            competition      = competition,
            home_shots       = home_shots,
            away_shots       = away_shots,
            home_possession  = home_possession,
            away_possession  = away_possession,
            home_xg          = round(home_xg, 2),
            away_xg          = round(away_xg, 2),
            home_yellows     = home_yellows,
            away_yellows     = away_yellows,
            home_reds        = home_reds,
            away_reds        = away_reds,
        )