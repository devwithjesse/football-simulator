import time

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from models import EventType, MatchEvent, MatchResult

console = Console()


# Event rendering
def _event_icon(event_type: EventType) -> str:
    return {
        EventType.GOAL: "⚽",
        EventType.OWN_GOAL: "⚽ (OG)",
        EventType.PENALTY: "⚽ (P)",
        EventType.MISSED_PENALTY: "❌",
        EventType.YELLOW_CARD: "🟨",
        EventType.RED_CARD: "🟥",
        EventType.SUBSTITUTION: "🔄",
        EventType.VAR: "📺",
    }.get(event_type, "•")


def _format_minute(minute: int) -> str:
    if minute > 90:
        return f"90+{minute - 90}'"
    return f"{minute}'"


def _render_event(event: MatchEvent, home_id: int) -> Text:
    """Build a styled Rich Text line for a signle match event."""

    is_home = event.club.id == home_id
    icon = _event_icon(event.event_type)
    minute = _format_minute(event.minute)
    et = event.event_type

    line = Text()

    # minute
    line.append(f"  {minute:>6}  ", style="dim")

    # icon
    line.append(f"{icon}  ")

    if et == EventType.GOAL:
        player_name = event.player.name if event.player else "Uknown"
        club_name = event.club.short_name

        if is_home:
            line.append(f"{player_name}", style="bold green")
            line.append(f"  ({club_name})", style="green")
        else:
            line.append(f"{player_name}", style="bold cyan")
            line.append(f"  ({club_name})", style="cyan")

        if event.assist_by:
            line.append(f"  ·  Assist: {event.assist_by.name}", style="dim")
        if event.detail:
            line.append(f"  [{event.detail}]", style="dim italic")

    elif et in (EventType.YELLOW_CARD, EventType.RED_CARD):
        color = "yellow" if et == EventType.YELLOW_CARD else "red"
        player_name = event.player.name if event.player else "Unknown"
        line.append(f"{player_name}", style=f"bold {color}")
        line.append(f"  ({event.club.short_name})", style=color)
        if event.detail:
            line.append(f"  — {event.detail}", style="dim")

    elif et == EventType.SUBSTITUTION:
        line.append(f"{event.detail}", style="dim")

    else:
        line.append(f"{event.detail or event.event_type.value}", style="dim")

    return line


# Match Header
def render_header(result: MatchResult) -> None:
    competition = result.competition.value.upper()
    home = result.home_club.name
    away = result.away_club.name

    title = Text(justify="center")
    title.append(f"{competition}\n", style="bold dim")
    title.append(f"{home}", style="bold white")
    title.append("  vs  ", style="dim")
    title.append(f"{away}", style="bold white")

    console.print()
    console.print(Panel(title, border_style="dim white", padding=(1, 4)))
    console.print()


# Live Match Log
def render_match_log(result: MatchResult, delay: float = 0.4) -> None:
    """
    Print events chronologically with a small delay between each event.
    Gives the live ticker feel.
    """

    console.print(Rule("[dim]KICK OFF[/dim]", style="dim"))
    console.print()

    half_printed = False

    for event in result.sorted_events():
        # halftime separator
        if event.minute > 45 and not half_printed:
            console.print()
            console.print(Rule("[dim]HALF TIME[/dim]", style="dim"))
            console.print()
            half_printed = True

        line = _render_event(event, result.home_club.id)
        console.print(line)
        time.sleep(delay)

    console.print()
    console.print(Rule("[dim]FULL TIME[/dim]", style="dim"))
    console.print()


# Scoreline Panel
def render_scoreline(result: MatchResult) -> None:
    home = result.home_club.name
    away = result.away_club.name
    home_goals = result.home_goals
    away_goals = result.away_goals

    score_text = Text(justify="center")
    score_text.append(f"{home}", style="bold white")
    score_text.append(f"  {home_goals}  —  {away_goals}  ", style="bold yellow")
    score_text.append(f"{away}", style="bold white")

    winner = result.winner()
    if winner:
        score_text.append(f"\n\n{winner.name} win", style="dim green")
    else:
        score_text.append("\n\nDraw", style="dim yellow")

    console.print(
        Panel(
            score_text,
            title="[bold]FULL TIME[/bold]",
            border_style="yellow",
            padding=(1, 6),
        )
    )
    console.print()


# Stats Table
def render_stats(result: MatchResult) -> None:
    home = result.home_club.short_name
    away = result.away_club.short_name

    table = Table(
        box=box.SIMPLE,
        show_header=True,
        header_style="bold dim",
        padding=(0, 2),
    )
    table.add_column(home, justify="right", style="green")
    table.add_column("vs", justify="center", style="dim")
    table.add_column(away, justify="left", style="cyan")

    rows = [
        (str(result.home_goals), "Goals", str(result.away_goals)),
        (str(result.home_shots), "Shots", str(result.away_shots)),
        (f"{result.home_possession}%", "Possession", f"{result.away_possession}%"),
        (str(result.home_xg), "xG", str(result.away_xg)),
        (str(result.home_yellows), "Yellow Cards", str(result.away_yellows)),
        (str(result.home_reds), "Red Cards", str(result.away_reds)),
    ]
    for row in rows:
        table.add_row(*row)

    console.print(
        Panel(
            table,
            title="[bold]MATCH STATS[/bold]",
            border_style="dim white",
        )
    )
    console.print()


# Goal scorers summary
def render_scorers(result: MatchResult) -> None:
    goal_events = result.goal_events()
    if not goal_events:
        return

    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column("Club", style="dim")
    table.add_column("Scorer", style="bold white")
    table.add_column("Minute", style="dim")
    table.add_column("Detail", style="dim italic")

    for e in sorted(goal_events):
        table.add_row(
            e.club.short_name,
            e.player.name if e.player else "-",
            _format_minute(e.minute),
            e.detail or "",
        )

    console.print(
        Panel(
            table,
            title="[bold]GOAL SCORERS[/bold]",
            border_style="dim white",
        )
    )
    console.print()


# Master render
def render_match(result: MatchResult, live_delay: float = 0.4) -> None:
    """Single call that renders the full match output top to bottom."""
    render_header(result)
    render_match_log(result, delay=live_delay)
    render_scoreline(result)
    render_scorers(result)
    render_stats(result)
