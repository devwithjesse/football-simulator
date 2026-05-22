import sys

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from api_client import build_club, get_h2h
from config import API_KEY
from engine import simulate
from models import Club, CompetitionType, Venue
from output import render_match

console = Console()


# Guards
def _check_api_key() -> None:
    if not API_KEY:
        console.print(
            Panel(
                "[red]No API key found.[/red]\n"
                "Add your key to [bold].env[/bold]:\n\n"
                "  [dim]API_FOOTBALL_KEY=your_key_here[/dim]",
                title="[red]Setup Error[/red]",
                border_style="red",
            )
        )
        sys.exit(1)


# Branding
def _print_banner() -> None:
    console.print()
    banner = Text(justify="center")
    banner.append("JM FOOTBALL MATCH SIMULATOR  \n", style="bold yellow")
    banner.append(
        "  Powered by API-Football (https://dashboard.api-football.com/) + Poisson xG  ",
        style="dim",
    )
    console.print(Panel(banner, border_style="yellow", padding=(1, 4)))
    console.print()


# Input Helpers
def _pick_competition() -> CompetitionType:
    console.print("[bold]Competition type:[/bold]")
    options = {
        "1": ("League", CompetitionType.LEAGUE),
        "2": ("Knockout", CompetitionType.KNOCKOUT),
        "3": ("Cup", CompetitionType.CUP),
        "4": ("Friendly", CompetitionType.FRIENDLY),
    }
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column("Key", style="bold yellow")
    table.add_column("Type", style="white")
    for key, (label, _) in options.items():
        table.add_row(f"[{key}]", label)
    console.print(table)

    choice = Prompt.ask("Choose", choices=list(options.keys()), default="1")
    label, comp = options[choice]
    console.print(f"  → [green]{label}[/green]\n")
    return comp


def _pick_venue() -> Venue:
    console.print("[bold]Venue:[/bold]")
    options = {
        "1": ("Home / Away  (first team has home advantage)", Venue.HOME),
        "2": ("Neutral venue", Venue.NEUTRAL),
    }
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column("Key", style="bold yellow")
    table.add_column("Type", style="white")
    for key, (label, _) in options.items():
        table.add_row(f"[{key}]", label)
    console.print(table)

    choice = Prompt.ask("Choose", choices=["1", "2"], default="1")
    label, venue = options[choice]
    console.print(f"  → [green]{label}[/green]\n")
    return venue


def _pick_season() -> int:
    season = Prompt.ask(
        "[bold]Season[/bold] (starting year, e.g. 2024 for 2024/25), Note: Statistical data is sourced from the 2024/25 season.",
        default="2024",
    )
    try:
        return int(season)
    except ValueError:
        console.print("[red]Invalid season, defaulting to 2024/25.[/red]")
        return 2024


def _pick_league_id() -> int:
    console.print(
        "[bold]League ID[/bold] [dim](from api-football.com — e.g. 39 = Premier League). P.S. Squad refelcts the current registered roster.[/dim]"
    )
    common = {
        "39": "Premier League",
        "140": "La Liga",
        "135": "Serie A",
        "78": "Bundesliga",
        "61": "Ligue 1",
        "2": "Champions League",
        "3": "Europa League",
    }
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column("ID", style="bold yellow")
    table.add_column("League", style="white")
    for lid, name in common.items():
        table.add_row(lid, name)
    console.print(table)

    raw = Prompt.ask("League ID", default="39")
    try:
        return int(raw)
    except ValueError:
        console.print("[red]Invalid ID, defaulting to 39 (Premier League).[/red]")
        return 39


# Club Resolution
def _resolve_club(label: str, league_id: int, season: int) -> Club:
    while True:
        raw = Prompt.ask(
            f"[bold]{label} club ID[/bold] [dim](from data/teams.json)[/dim]"
        )
        try:
            club_id = int(raw)
        except ValueError:
            console.print("  [red]Enter a numeric ID.[/red]\n")
            continue

        console.print(
            f"  [dim]Fetching data for ID[/dim] [yellow]{club_id}[/yellow]..."
        )
        club = build_club(club_id, league_id)
        if club:
            console.print(
                f"  [green]✓[/green] Found: [bold]{club.name}[/bold]  "
                f"· Squad: {len(club.squad)} players  "
                f"· Form: {''.join(club.form) or 'N/A'}  "
                f"· Position: {club.league_position or 'N/A'}\n"
            )
            return club

        console.print(
            f"  [red]✗[/red] No club found for ID [bold]{club_id}[/bold]. Check data/teams.json.\n"
        )


# Simulation summary
def _confirm_simulation(home, away, competition, venue, season) -> bool:
    console.print(Rule("[dim]Simulation summary[/dim]", style="dim"))
    console.print()

    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 3))
    table.add_column("Field", style="dim")
    table.add_column("Value", style="bold white")

    table.add_row("Home", home.name)
    table.add_row("Away", away.name)
    table.add_row("Competition", competition.value.title())
    table.add_row("Venue", venue.value.title())
    table.add_row("Season", str(season))
    table.add_row("Home form", " · ".join(home.form) or "N/A")
    table.add_row("Away form", " · ".join(away.form) or "N/A")
    table.add_row(
        "H2H (home wins / draws / away wins)",
        f"{home.h2h_wins}  /  {home.h2h_draws}  /  {away.h2h_wins}",
    )

    console.print(table)
    console.print()
    return Confirm.ask("[bold yellow]Run simulation?[/bold yellow]", default=True)

    # Main


def main() -> None:
    _check_api_key()
    _print_banner()

    while True:
        # League Context
        console.print(Rule("[dim]Match setup[/dim]", style="dim"))
        console.print()

        league_id = _pick_league_id()
        season = _pick_season()
        competition = _pick_competition()
        venue = _pick_venue()

        # Resolve Clubs
        home = _resolve_club("Home", league_id, season)
        away = _resolve_club("Away", league_id, season)

        # Attach H2H Data
        console.print("  [dim]Fetching H2H record...[/dim]")
        h2h = get_h2h(home.id, away.id)

        home.h2h_wins = h2h["team1_wins"]
        home.h2h_draws = h2h["draws"]
        home.h2h_losses = h2h["team2_wins"]
        away.h2h_wins = h2h["team2_wins"]
        away.h2h_draws = h2h["draws"]
        away.h2h_losses = h2h["team1_wins"]

        console.print(
            f"  [green]✓[/green] H2H loaded: "
            f"{home.short_name} {home.h2h_wins}W – "
            f"{home.h2h_draws}D – "
            f"{away.h2h_wins}W {away.short_name}\n"
        )

        # Confirm
        if not _confirm_simulation(home, away, competition, venue, season):
            console.print("[dim]Simulation cancelled.\n[/dim]")
            if not Confirm.ask("Start over?", default=True):
                console.print("[dim]Goodbye.[/dim]")
                break
            continue

        # Simulate
        console.print()
        console.print(Rule("[dim]Simulating...[/dim]", style="dim"))
        console.print()

        try:
            result = simulate(home, away, competition, venue)
        except ValueError as e:
            console.print(f"\n  [red]✗ Simulation error:[/red] {e}\n")
            continue

        # Render
        render_match(result, live_delay=5)

        # Play again?
        console.print()
        if not Confirm.ask(
            "[bold yellow]Simulate another match?[/bold yellow]",
            default=True,
        ):
            console.print(
                "\n[dim]Thanks for using Football Match Simulator. Goodbye.[/dim]\n"
            )
            break


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("User exited.")
