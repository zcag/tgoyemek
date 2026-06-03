# tgoyemek

A fast, **command-line** client for **Trendyol GO Yemek** (Uber Eats Trendyol Go),
Turkey's food-delivery app. Browse restaurants, filter and sort by every axis that
matters, read menus and prices — without leaving the terminal.

```console
$ tgo restaurants --cuisine Burger --min-rating 4.5 --open --sort distance -n 5
                  11 match near is of 400 nearby · sort:distance (showing 5)
┏━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━┳──────────────┳━━━━━┳━━━━━━━┳━━━━━━━━━┳━━━━━━┓
┃     ID ┃ Name                 ┃ Kitchen      ┃   ★ ┃ Min ₺ ┃ ETA     ┃ Dist ┃
┡━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇──────────────╇━━━━━╇━━━━━━━╇━━━━━━━━━╇━━━━━━┩
│ 447211 │ Star Burger House    │ Burger       │ 4.8 │   100 │ 15-25dk │ 0.7km │
│ 226091 │ Brand Burger         │ Tavuk,Burger │ 4.6 │   350 │ 30-40dk │   1km │
└────────┴──────────────────────┴──────────────┴─────┴───────┴─────────┴──────┘
```

> Unofficial. Talks to the same API the web app uses, authenticated with **your own**
> account token (and only when you need account data — browsing needs no login). Use
> responsibly; not affiliated with or endorsed by Trendyol.

## Install

```sh
uv tool install .            # or: pipx install .
# dev:
uv sync && uv run tgo --help
```

## Quick start

Browsing is **public** — just set a location once (or pass `--lat/--lng` per call):

```sh
tgo config location --lat 40.99 --lng 29.06
tgo restaurants                      # nearby, sorted by rating
tgo search burger                    # search by name / cuisine / dish
tgo menu 17346                       # full menu with prices
```

## Commands

| Command | What it does |
|---|---|
| `tgo restaurants` | List & filter nearby restaurants (see flags below) |
| `tgo search <query>` | Search restaurants by name, cuisine, or dish |
| `tgo cuisines` | Cuisines available nearby, with restaurant counts |
| `tgo menu <id>` | A restaurant's info + full menu with prices (`-q` filters items) |
| `tgo link <id> [item]` | Shareable web URL + `tgo://` app deeplink |
| `tgo addresses` | Your saved account addresses *(token)* |
| `tgo favorites` | Your favourite restaurants *(token)* |
| `tgo coupons` | Coupons available on your account *(token)* |
| `tgo orders` | Your past orders *(token)* |
| `tgo loyalty` | Win-as-you-eat progress *(token)* |
| `tgo config token\|location\|show` | Store the token / default location |
| `tgo serve` | Web view (novelty — see below) |
| `tgo raw <path> -p k=v` | GET any API path (reverse-engineering helper) |

`tgo --help` lists everything; `tgo COMMAND --help` documents every flag (kept
complete by a test). Commands marked *(token)* need `tgo config token`.

### `tgo restaurants` flags

Pulls a large nearby set (`--pool`) and filters/sorts it client-side:

| Flag | |
|---|---|
| `-c, --cuisine` | Cuisine (repeatable): `-c Burger -c Pizza` |
| `--min-rating` | Minimum rating, e.g. `4.5` |
| `--max-basket` | Max minimum-basket ₺ |
| `--max-eta` | Max delivery time (minutes) |
| `--max-distance` | Max distance (km) |
| `-q, --name` | Name contains (substring) |
| `--open` | Only currently-open |
| `--discount` | Only with a campaign/discount |
| `--flashsale` | Only flash-sale restaurants |
| `--go` | Only Trendyol GO courier delivery |
| `-s, --sort` | `rating` · `distance` · `eta` · `min_basket` · `name` (+ `--desc`) |
| `-n, --limit` / `--pool` | How many to show / how many to fetch & filter |
| `--json` | Raw JSON (pipe to `jq`) |

`tgo menu <id> -q pizza` filters the menu to matching items. Every command takes
`--json` for scripting.

### Examples

```sh
tgo restaurants -c Pizza --max-eta 30 --discount -s eta        # quick cheap pizza
tgo restaurants -q köfte --min-rating 4.6 --open               # great köfte, open now
tgo restaurants --flashsale -s rating -n 10                    # best flash-sale deals
tgo cuisines                                                   # what's around
tgo menu 226091 -q tavuk --json | jq '.sections[].products[]'  # script a menu
```

## Auth

- **Browsing (`restaurants`, `search`, `cuisines`, `menu`) needs no account.**
- **Account data (`addresses`) needs a token.** Get it from a logged-in session:
  1. Log in at <https://tgoyemek.com>.
  2. DevTools → Network → any `api.tgoapis.com` request → copy the
     `authorization: Bearer …` value (the JWT, without `Bearer `).
  3. `tgo config token <JWT>`  (or `pbpaste | tgo config token`).

The token is long-lived (~years). Config lives in `~/.config/tgoyemek/config.toml`
(`chmod 600`); override per-call with `TGO_TOKEN`, `TGO_LAT`, `TGO_LNG`. **Your token
is never committed** (gitignored).

## Web view (novelty)

`tgo serve` launches an optional single-screen browser dashboard over the same data —
filter sliders, cuisine multi-select, sort, search, a **Restaurants / Items** view
toggle (the Items view aggregates dishes across the filtered restaurants), a
**regex** text filter, links out to tgoyemek.com, and a menu side-panel. It's a nice
toy; the CLI is the product.

```sh
uv sync --extra web      # or: pip install 'tgoyemek[web]'
tgo serve                # → http://127.0.0.1:8770
```

The browser can't call `api.tgoapis.com` directly (no CORS), so `serve` runs a thin
FastAPI proxy that reuses the same client.

## How it works

The consumer API is a set of bearer-authenticated JSON microservices under
`api.tgoapis.com`, keyed by path prefix (`web-discovery-…`, `web-restaurant-…`,
`web-user-…`). No request signing. Notable quirks the client handles for you:

- **Deep listing pagination** follows `links.next` but must re-append `latitude`/
  `longitude` (the cursor drops them).
- **Server-side sort/filter params are ignored**, so all faceting is done client-side
  over a pooled nearby set (`tgoyemek/discovery.py`, shared by CLI and web).

See `src/tgoyemek/client.py`.

## License

MIT
