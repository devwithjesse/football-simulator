from config import (
    HOME_ADVANTAGE,
    STRENGTH_WEIGHTS,
)
from models import Club, CompetitionType, Venue


def _form_component(club: Club) -> float:
    """0.0-1.0 form score, already computed on the Club."""
    return club.form_score()


def _h2h_component(club: Club, total_h2h: int) -> float:
    """
    Fraction of H2H games this club won.
    Returns 0.5 (neutral) if no H2H data.
    """

    if total_h2h == 0:
        return 0.5
    return club.h2h_wins / total_h2h


def _standings_component(club: Club, opponent: Club) -> float:
    """
    Relative standing score - how much better/worse this club is positioned vs the opponent.
    Returns 0.0-1.0
    """
    pos_a = club.league_position
    pos_b = opponent.league_position

    if pos_a is None or pos_b is None:
        return 0.5  # Neutral if no data

    # Lower position number = higher in table = stronger
    # Map to 0-1: if club is top (pos 1) vs bottom (pos 20) score = 1.0
    max_pos = max(pos_a, pos_b)
    return (max_pos - pos_a) / max_pos


def _squad_rating(club: Club) -> float:
    """
    Avergae player rating across the squad, normalised to 0.0-1.0.
    Ratings from API-Football are on a 0-10 scale.
    """
    if not club.squad:
        return 0.5
    avg = sum(p.rating for p in club.squad) / len(club.squad)
    return avg / 10.0


def compute_attack_defence(
    home: Club,
    away: Club,
    competition: CompetitionType,
    venue: Venue,
) -> tuple[float, float, float, float]:
    """
    Core strength calculator.

    Returns (home_xg, away_xg, home_strength, away_strength).

    xG values feed directly into the Poission engine.
    Strength values (0.0-1.0)  are used for possession and shot estimates.
    """

    h2h_total = home.h2h_wins + home.h2h_draws + home.h2h_losses

    # Component scores
    w = STRENGTH_WEIGHTS

    home_score = (
        w["squad_rating"] * _squad_rating(home)
        + w["form"] * _form_component(home)
        + w["h2h"] * _h2h_component(home, h2h_total)
        + w["standings"] * _standings_component(home, away)
    )

    away_score = (
        w["squad_rating"] * _squad_rating(away)
        + w["form"] * _form_component(away)
        + w["h2h"] * _h2h_component(away, h2h_total)
        + w["standings"] * _standings_component(away, home)
    )

    # Venue modifier
    if venue == Venue.HOME:
        home_score *= 1 + HOME_ADVANTAGE
    elif venue == Venue.AWAY:
        away_score *= 1 + HOME_ADVANTAGE
    # NEUTRAL - no boost

    # Bad performance = 40% below avg, good = 40% above — realistic bounds
    def strength_to_modifier(score: float) -> float:
       min_mod, max_mod = 0.6, 1.4
       return min_mod + score * (max_mod - min_mod)
   
    home_modifier = strength_to_modifier(home_score)
    away_modifier = strength_to_modifier(away_score)

    # base xG from real season averages, adjusted by match modifier
    home_xg = home.avg_goals_scored * home_modifier
    away_xg = away.avg_goals_scored * away_modifier

    league_avg_conceded = 1.2  # rough PL average — fine as a constant
    home_xg *= (away.avg_goals_conceded / league_avg_conceded)
    away_xg *= (home.avg_goals_conceded / league_avg_conceded)

    # clamp to realistic bounds — never below 0.3 or above 4.0
    home_xg = max(0.3, min(4.0, home_xg))
    away_xg = max(0.3, min(4.0, away_xg))

    return home_xg, away_xg, home_score, away_score


def compute_possession(
    home_strength: float, away_strength: float
) -> tuple[float, float]:
    """
    Derive possession split from relative strenth.
    Returns (home_posessions%, away_posessions%) - always sums to 100%.
    """

    total = home_strength + away_strength

    if total == 0:
        return 50.0, 50.0

    home_possession = (home_strength / total) * 100

    return round(home_possession, 1), round(100 - home_possession, 1)


def compute_shots(xg: float) -> int:
    """
    Estimate total shots from xG.
    Rough rule: 1 xG ~ 5-7 shots (accounts for off-target, blocked).
    """
    import random

    return int(xg * random.uniform(5.0, 7.5))
