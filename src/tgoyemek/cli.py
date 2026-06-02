"""`tgo` — command-line client for Trendyol GO Yemek."""

from __future__ import annotations

import sys
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .client import TgoClient, TgoError
from .config import Config, Location

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Unofficial CLI for Trendyol GO Yemek (Uber Eats Trendyol Go).",
)
config_app = typer.Typer(no_args_is_help=True, help="Manage token and default location.")
app.add_typer(config_app, name="config")

console = Console()
err = Console(stderr=True)


def _die(msg: str) -> None:
    err.print(f"[red]error:[/] {msg}")
    raise typer.Exit(1)


def _client() -> TgoClient:
    """Build a client. Token is optional — discovery works anonymously; account
    commands surface a friendly 401 from the API if it's missing."""
    return TgoClient(Config.load().token)


def _resolve_location(lat: Optional[float], lng: Optional[float]) -> Location:
    """Flags win; otherwise fall back to the configured default location."""
    if lat is not None and lng is not None:
        return Location(lat, lng)
    cfg = Config.load()
    if cfg.location is None:
        _die("no location: pass --lat/--lng or set one with `tgo config location`")
    return cfg.location


def _restaurant_table(rows, title: str) -> Table:
    """Render a table of restaurant-summary-ish objects (listing or search hits)."""
    table = Table(title=title)
    table.add_column("ID", justify="right", style="dim")
    table.add_column("Name")
    table.add_column("Kitchen", style="cyan")
    table.add_column("★", justify="right")
    table.add_column("Min ₺", justify="right")
    table.add_column("ETA")
    table.add_column("Dist", justify="right")
    for r in rows:
        name = r.name if not r.closed else f"[dim]{r.name} (closed)[/]"
        dist = f"{r.location.distance:g}km" if r.location and r.location.distance else "-"
        table.add_row(
            str(r.id),
            name,
            r.kitchen or "-",
            f"{r.rating:g}" if r.rating else "-",
            f"{r.min_basket_price:g}" if r.min_basket_price else "-",
            r.average_delivery_interval or "-",
            dist,
        )
    return table


# --- discovery -------------------------------------------------------------


@app.command("restaurants")
@app.command("ls", hidden=True)
def restaurants(
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (overrides config)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (overrides config)."),
    limit: int = typer.Option(20, "--limit", "-n", help="How many to show."),
    open_only: bool = typer.Option(False, "--open", help="Only currently-open restaurants."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """List restaurants delivering to a location."""
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            result = c.restaurants(
                loc.lat, loc.lng, page_size=limit, openRestaurants=open_only or None
            )
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=result.model_dump(by_alias=True))
        return

    where = f" near {loc.label}" if loc.label else ""
    title = f"{result.restaurant_count} restaurants{where} (showing {len(result.restaurants)})"
    console.print(_restaurant_table(result.restaurants, title))


@app.command("search")
def search(
    query: str = typer.Argument(..., help="What to search for (restaurant, cuisine, or dish)."),
    lat: Optional[float] = typer.Option(None, "--lat"),
    lng: Optional[float] = typer.Option(None, "--lng"),
    suggest: bool = typer.Option(False, "--suggest", help="Also show keyword suggestions."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """Search restaurants by name, cuisine, or dish."""
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            res = c.search(query, loc.lat, loc.lng)
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=res.model_dump(by_alias=True))
        return
    if suggest and res.keywords:
        console.print("[dim]Suggestions:[/] " + "  ".join(f"[cyan]{k}[/]" for k in res.keywords))
    if not res.restaurants:
        console.print(f"[yellow]No restaurants found for {query!r}.[/]")
        return
    console.print(_restaurant_table(res.restaurants, f"Results for {query!r}"))


@app.command("menu")
def menu(
    restaurant_id: int = typer.Argument(..., help="Restaurant id (from `tgo restaurants`)."),
    lat: Optional[float] = typer.Option(None, "--lat"),
    lng: Optional[float] = typer.Option(None, "--lng"),
    full: bool = typer.Option(False, "--full", help="Show full (untruncated) descriptions."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """Show a restaurant's info and full menu with prices."""
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            detail = c.restaurant(restaurant_id, loc.lat, loc.lng)
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=detail.model_dump(by_alias=True))
        return

    info = detail.info
    head = f"[bold]{info.name}[/]"
    if info.score and info.score.overall:
        head += f"  ★ {info.score.overall:g}"
    kitchens = [k.name for k in info.kitchens if k.name]
    if kitchens:
        head += f"  [cyan]{', '.join(kitchens)}[/]"
    if info.closed:
        head += "  [red](closed)[/]"
    console.print(head)
    if info.delivery_info:
        d = info.delivery_info
        bits = [b for b in (d.eta, f"min {d.min_price:g} ₺" if d.min_price else None) if b]
        if bits:
            console.print(f"[dim]{'  ·  '.join(bits)}[/]")
    console.print()

    for section in detail.sections:
        if not section.products:
            continue
        console.print(f"[bold yellow]{section.name}[/]")
        for p in section.products:
            price = f"{p.price.sale_price:g} ₺" if p.price and p.price.sale_price else ""
            line = f"  {p.name}" + (f"  [green]{price}[/]" if price else "")
            if not p.active:
                line = f"[dim]{line}  (unavailable)[/]"
            console.print(line)
            if p.description:
                desc = p.description.replace("\n", " ").strip()
                if not full and len(desc) > 100:
                    desc = desc[:99].rstrip() + "…"
                console.print(f"    [dim]{desc}[/]")
        console.print()


@app.command("addresses")
def addresses() -> None:
    """List the saved addresses on your account (with coordinates)."""
    with _client() as c:
        try:
            items = c.addresses()
        except TgoError as e:
            _die(str(e))
    table = Table(title="Saved addresses")
    table.add_column("ID", justify="right", style="dim")
    table.add_column("Label", style="cyan")
    table.add_column("Where")
    table.add_column("Lat,Lng", style="dim")
    for a in items:
        where = ", ".join(x for x in (a.neighborhood_name, a.district_name, a.city_name) if x)
        table.add_row(str(a.id), a.address_name or "-", where, f"{a.latitude},{a.longitude}")
    console.print(table)
    console.print("[dim]Tip: `tgo config location --address <Label>` to set your default.[/]")


@app.command("raw")
def raw_get(
    path: str = typer.Argument(..., help="API path, e.g. web-discovery-apidiscovery-santral/..."),
    params: list[str] = typer.Option([], "--param", "-p", help="key=value query param (repeatable)."),
) -> None:
    """Dev escape hatch: GET any API path and dump the JSON."""
    query = {}
    for pv in params:
        k, _, v = pv.partition("=")
        query[k] = v
    with _client() as c:
        try:
            console.print_json(data=c.get(path, **query))
        except TgoError as e:
            _die(str(e))


# --- config ----------------------------------------------------------------


@config_app.command("token")
def config_token(
    token: Optional[str] = typer.Argument(None, help="Bearer JWT. Omit to read from stdin."),
) -> None:
    """Store the bearer token (captured from the web app's API calls)."""
    if token is None:
        token = sys.stdin.read().strip()
    if not token:
        _die("empty token")
    cfg = Config.load()
    cfg.token = token
    path = cfg.save()
    console.print(f"[green]saved token[/] to {path}")


@config_app.command("location")
def config_location(
    lat: Optional[float] = typer.Option(None, "--lat"),
    lng: Optional[float] = typer.Option(None, "--lng"),
    address: Optional[str] = typer.Option(None, "--address", help="Use a saved address by label."),
) -> None:
    """Set the default delivery location (by coords or a saved address label)."""
    cfg = Config.load()
    if address:
        with _client() as c:
            match = next(
                (a for a in c.addresses() if (a.address_name or "").lower() == address.lower()),
                None,
            )
        if not match:
            _die(f"no saved address labelled {address!r}")
        cfg.location = Location(match.latitude, match.longitude, match.address_name)
    elif lat is not None and lng is not None:
        cfg.location = Location(lat, lng)
    else:
        _die("pass --address <label> or both --lat and --lng")
    path = cfg.save()
    console.print(f"[green]default location set[/] ({cfg.location.lat},{cfg.location.lng}) → {path}")


@config_app.command("show")
def config_show() -> None:
    """Show current config (token redacted)."""
    cfg = Config.load()
    tok = (cfg.token[:12] + "…") if cfg.token else None
    loc = vars(cfg.location) if cfg.location else None
    console.print_json(data={"token": tok, "location": loc})


if __name__ == "__main__":
    app()
