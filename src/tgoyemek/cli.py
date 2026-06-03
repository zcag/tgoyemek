"""`tgo` — command-line client for Trendyol GO Yemek."""

from __future__ import annotations

import sys
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from . import discovery, links
from .client import TgoClient, TgoError
from .config import Config, Location

HELP = """
Unofficial command-line client for **Trendyol GO Yemek** (Uber Eats Trendyol Go).

Browse restaurants, filter & sort by many criteria, search, and read menus with
prices — straight from the terminal.

**Browsing needs no account.** Only your personal data — saved addresses, coupons,
favourites, orders, loyalty — needs a token (`tgo config token`). Set a location
once, then explore.
"""

EPILOG = """
**Setup** — browsing needs no account: `tgo config location --lat 40.99 --lng 29.06`.
For your saved data, add a token once: `tgo config token <JWT>`.

**Try** — `tgo restaurants -c Burger --open -s rating` · `tgo search lahmacun` ·
`tgo cuisines` · `tgo menu <id> -q pizza` · `tgo coupons` · `tgo link <id>`.

Every command accepts `--json` for scripting. Run **`tgo COMMAND --help`** for the
full, always-current flag reference. Docs: https://github.com/zcag/tgoyemek
"""

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode="markdown",
    help=HELP,
    epilog=EPILOG,
)
config_app = typer.Typer(
    no_args_is_help=True,
    help="Manage your token and default location.",
    epilog="The token is only needed for personal data; browsing works without it.",
)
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
    limit: int = typer.Option(25, "--limit", "-n", help="How many to show (after filtering)."),
    pool: int = typer.Option(400, "--pool", help="How many nearby restaurants to fetch & filter."),
    sort: str = typer.Option(
        "rating", "--sort", "-s", help=f"Sort by one of: {', '.join(discovery.SORTS)}."
    ),
    desc: bool = typer.Option(False, "--desc", help="Reverse sort order."),
    cuisine: list[str] = typer.Option([], "--cuisine", "-c", help="Cuisine filter (repeatable)."),
    min_rating: Optional[float] = typer.Option(None, "--min-rating", help="Minimum rating."),
    max_basket: Optional[float] = typer.Option(None, "--max-basket", help="Max minimum-basket ₺."),
    max_eta: Optional[int] = typer.Option(None, "--max-eta", help="Max delivery time (minutes)."),
    max_distance: Optional[float] = typer.Option(None, "--max-distance", help="Max distance (km)."),
    name: Optional[str] = typer.Option(None, "--name", "-q", help="Name contains (substring)."),
    open_only: bool = typer.Option(False, "--open", help="Only currently-open restaurants."),
    discount: bool = typer.Option(False, "--discount", help="Only with a campaign/discount."),
    flashsale: bool = typer.Option(False, "--flashsale", help="Only flash-sale restaurants."),
    go: bool = typer.Option(False, "--go", help="Only Trendyol GO courier delivery."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """List & filter restaurants delivering to a location."""
    if sort not in discovery.SORTS:
        _die(f"--sort must be one of: {', '.join(discovery.SORTS)}")
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            pooled = c.restaurants_all(loc.lat, loc.lng, max_results=pool)
        except TgoError as e:
            _die(str(e))
    filters = discovery.Filters(
        cuisines=cuisine or None,
        min_rating=min_rating,
        max_min_basket=max_basket,
        max_eta=max_eta,
        max_distance=max_distance,
        open_only=open_only,
        discount=discount,
        flashsale=flashsale,
        go=go,
        query=name,
    )
    rows = discovery.apply(pooled, filters, sort=sort, desc=desc)
    shown = rows[:limit]
    if raw:
        console.print_json(data=[r.model_dump(by_alias=True) for r in shown])
        return
    where = f" near {loc.label}" if loc.label else ""
    title = f"{len(rows)} match{where} of {len(pooled)} nearby · sort:{sort} (showing {len(shown)})"
    console.print(_restaurant_table(shown, title))


@app.command("cuisines")
def cuisines(
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (decimal degrees)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (decimal degrees)."),
    pool: int = typer.Option(400, "--pool", help="How many nearby restaurants to sample."),
) -> None:
    """List the cuisines available near a location, with restaurant counts."""
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            pooled = c.restaurants_all(loc.lat, loc.lng, max_results=pool)
        except TgoError as e:
            _die(str(e))
    table = Table(title=f"Cuisines near {loc.label or 'you'} ({len(pooled)} restaurants sampled)")
    table.add_column("Cuisine", style="cyan")
    table.add_column("#", justify="right")
    for name, count in discovery.cuisine_counts(pooled):
        table.add_row(name, str(count))
    console.print(table)


@app.command("search")
def search(
    query: str = typer.Argument(..., help="What to search for (restaurant, cuisine, or dish)."),
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (decimal degrees)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (decimal degrees)."),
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
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (decimal degrees)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (decimal degrees)."),
    item: Optional[str] = typer.Option(None, "--item", "-q", help="Filter menu items (name/desc)."),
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
    console.print(f"[dim]{links.restaurant_url(restaurant_id)}[/]")
    console.print()

    q = item.lower() if item else None
    for section in detail.sections:
        products = section.products
        if q:
            products = [
                p for p in products
                if q in p.name.lower() or (p.description and q in p.description.lower())
            ]
        if not products:
            continue
        console.print(f"[bold yellow]{section.name}[/]")
        for p in products:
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


# --- account (token required) ----------------------------------------------


@app.command("favorites")
def favorites(raw: bool = typer.Option(False, "--json", help="Print raw JSON.")) -> None:
    """List your favourite restaurants."""
    with _client() as c:
        try:
            rows = c.favorites()
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=[r.model_dump(by_alias=True) for r in rows])
        return
    if not rows:
        console.print("[yellow]No favourites yet.[/]")
        return
    console.print(_restaurant_table(rows, f"{len(rows)} favourites"))


@app.command("coupons")
def coupons(
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (decimal degrees)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (decimal degrees)."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """List coupons available on your account for a location."""
    loc = _resolve_location(lat, lng)
    with _client() as c:
        try:
            result = c.coupons(loc.lat, loc.lng)
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=result.model_dump(by_alias=True))
        return
    if not result.coupons:
        console.print("[yellow]No coupons available here.[/]")
        return
    table = Table(title=f"{result.filtered_count} coupons available")
    table.add_column("Discount", style="green", justify="right")
    table.add_column("Min spend", justify="right")
    table.add_column("Title")
    table.add_column("Expires", style="dim")
    for cp in result.coupons:
        table.add_row(
            cp.amount_text or (f"{cp.discount:g} TL" if cp.discount else "-"),
            cp.lower_limit_text or "-",
            cp.title or cp.description or "-",
            cp.expires or "-",
        )
    console.print(table)


@app.command("orders")
def orders(
    limit: int = typer.Option(20, "--limit", "-n", help="How many orders."),
    raw: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """List your past orders."""
    with _client() as c:
        try:
            result = c.orders(page_size=limit)
        except TgoError as e:
            _die(str(e))
    if raw:
        console.print_json(data=result.model_dump(by_alias=True))
        return
    total = result.pagination.total_count if result.pagination else len(result.orders)
    if not result.orders:
        console.print("[yellow]No past orders.[/]")
        return
    table = Table(title=f"{total} orders")
    table.add_column("Date", style="dim")
    table.add_column("Restaurant")
    table.add_column("Status", style="cyan")
    table.add_column("Total ₺", justify="right")
    for o in result.orders:
        table.add_row(
            o.date or "-",
            o.restaurant_name or "-",
            o.status_text or o.status or "-",
            f"{o.total:g}" if o.total else "-",
        )
    console.print(table)


@app.command("loyalty")
def loyalty() -> None:
    """Show your loyalty / win-as-you-eat progress."""
    with _client() as c:
        try:
            ly = c.loyalty()
        except TgoError as e:
            _die(str(e))
    console.print(f"[bold]Points:[/] {ly.points if ly.points is not None else '-'}")
    if ly.next_tier and ly.next_tier.remaining_points is not None:
        console.print(f"[dim]{ly.next_tier.remaining_points} points to the next reward[/]")


# --- links -----------------------------------------------------------------


@app.command("link")
def link(
    restaurant_id: int = typer.Argument(..., help="Restaurant id."),
    product_id: Optional[int] = typer.Argument(None, help="Optional product id."),
) -> None:
    """Print shareable links for a restaurant (or a specific item)."""
    if product_id is not None:
        console.print(f"[bold]web:[/]  {links.product_url(restaurant_id, product_id)}")
        console.print(f"[bold]app:[/]  {links.product_deeplink(restaurant_id, product_id)}")
    else:
        console.print(f"[bold]web:[/]  {links.restaurant_url(restaurant_id)}")
        console.print(f"[bold]app:[/]  {links.restaurant_deeplink(restaurant_id)}")


@app.command("serve")
def serve(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind address."),
    port: int = typer.Option(8770, "--port", help="Port to serve on."),
    reload: bool = typer.Option(False, "--reload", help="Auto-reload (dev)."),
) -> None:
    """Launch the web discovery dashboard."""
    try:
        import uvicorn  # noqa: F401
    except ImportError:
        _die("web extra not installed — run: uv sync --extra web  (or pip install 'tgoyemek[web]')")
    console.print(f"[green]discovery dashboard[/] → http://{host}:{port}")
    import uvicorn

    uvicorn.run("tgoyemek.web.app:app", host=host, port=port, reload=reload)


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
    lat: Optional[float] = typer.Option(None, "--lat", help="Latitude (decimal degrees)."),
    lng: Optional[float] = typer.Option(None, "--lng", help="Longitude (decimal degrees)."),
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
