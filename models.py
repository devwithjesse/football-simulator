from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class CompetitionType(Enum):
    LEAGUE = "league"
    KNOCKOUT = "knockout"
    CUP = "cup"
    FRIENDLY = "friendly"


class Venue(Enum):
    HOME = "home"
    AWAY = "away"
    NEUTRAL = "neutral"


class EventType(Enum):
    GOAL = "goal"
    OWN_GOAL = "own_goal"
    YELLOW_CARD = "yellow_card"
    RED_CARD = "red_card"
    SUBSTITUTION = "substitution"
    PENALTY = "penalty"
    MISSED_PENALTY = "missed_penalty"
    VAR = "var"


class Position(Enum):
    ATTACKER = "attacker"
    DEFENDER = "defender"
    MIDFIELDER = "midfielder"
    GOALKEEPER = "goalkeeper"


# Player
@dataclass
class Player:
    id: int
    name: str
    position: Position
    number: Optional[int] = None
    age: Optional[int] = None
    goals: int = 0
    assists: int = 0
    rating: float = 6.5  # Default avg rating if API doesn't return one.


# Club
@dataclass
class Club:
    id: int
    name: str
    short_name: str
    league_id: int
    season: int
    squad: list[Player] = field(default_factory=list)
    form: list[str] = field(default_factory=list)
    h2h_wins: int = 0
    h2h_draws: int = 0
    h2h_losses: int = 0
    league_position: Optional[int] = None
    league_points: Optional[int] = None
    avg_goals_scored: float = 1.3  # Fallback league average
    avg_goals_conceded: float = 1.1

    def form_score(self) -> float:
        """Convert last 5 results into a 0.0 - 1.0 score."""
        from config import FORM_VALUES

        if not self.form:
            return 0.5
        scores = [FORM_VALUES.get(r, 0.0) for r in self.form[-5:]]
        return sum(scores) / len(scores)

    def squad_by_position(self, position: Position) -> list[Player]:
        """Return all players of a given position."""
        return [p for p in self.squad if p.position == position]

    def attackers(self) -> list[Player]:
        """Return all players of the attack position."""
        return self.squad_by_position(Position.ATTACKER)

    def midfielders(self) -> list[Player]:
        """Return all players of the midfield position."""
        return self.squad_by_position(Position.MIDFIELDER)

    def defenders(self) -> list[Player]:
        """Return all players of the defense position."""
        return self.squad_by_position(Position.DEFENDER)

    def goalkeepers(self) -> list[Player]:
        """Return all players of the goalkeeper position."""
        return self.squad_by_position(Position.GOALKEEPER)


# Match Event
@dataclass
class MatchEvent:
    minute: int
    event_type: EventType
    club: Club
    player: Optional[Player] = None  # Primary actor
    assist_by: Optional[Player] = None  # for goals
    detail: Optional[str] = None  # e.g. "Header", "Free Kick", "Penalty"

    def __lt__(self, other: "MatchEvent") -> bool:
        "Allows sorting events by minute"
        return self.minute < other.minute


# Match Result
@dataclass
class MatchResult:
    home_club: Club
    away_club: Club
    home_goals: int
    away_goals: int
    events: list[MatchEvent] = field(default_factory=list)
    competition: CompetitionType = CompetitionType.LEAGUE
    venue_note: Optional[str] = None  # Stadium name if available

    # Match stats - populated by engine after simulation
    home_shots: int = 0
    away_shots: int = 0
    home_possession: float = 50.0
    away_possession: float = 50.0
    home_xg: float = 0.0
    away_xg: float = 0.0
    home_yellows: int = 0
    away_yellows: int = 0
    home_reds: int = 0
    away_reds: int = 0

    def winner(self) -> Optional[Club]:
        if self.home_goals > self.away_goals:
            return self.home_club
        elif self.away_goals > self.home_goals:
            return self.away_club
        return None  # Draw

    def scoreline(self) -> str:
        return f"{self.home_club.name}  {self.home_goals} – {self.away_goals}  {self.away_club.name}"

    def goal_events(self) -> list[MatchEvent]:
        return [
            e
            for e in self.events
            if e.event_type in (EventType.GOAL, EventType.PENALTY)
        ]
        
    def sorted_events(self) -> list[MatchEvent]:
        return sorted(self.events)
