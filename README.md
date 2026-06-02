# tgoyemek

Unofficial command-line client for **Trendyol GO Yemek** (Uber Eats Trendyol Go),
Turkey's food-delivery app. Browse restaurants, read menus and prices, and (soon)
build carts, place orders, and track them — all from the terminal.

> Not affiliated with or endorsed by Trendyol. Talks to the same public API the
> web app uses, authenticated with **your own** account token. Use responsibly.

## Status

Milestone 1 (read layer) — done:

- `tgo restaurants` — list restaurants delivering to a location
- `tgo search <query>` — search restaurants by name, cuisine, or dish
- `tgo menu <id>` — a restaurant's info and full menu with prices
- `tgo addresses` — your saved addresses (and their coordinates)
- `tgo raw <path>` — GET any API path (reverse-engineering helper)

Planned: favorites, cart/reorder, checkout + live order tracking.

## Install

```sh
uv tool install .          # or: pipx install .
# dev:
uv sync && uv run tgo --help
```

## Setup

**No account is required to browse.** `restaurants`, `search`, and `menu` are
public — you only need a location. Just set a default (or pass `--lat/--lng`):

```sh
tgo config location --lat 40.99 --lng 29.06
tgo restaurants
```

**A token is only needed for account features** (`addresses`, and the planned
favorites/orders/coupons). To add one:

1. Log in at <https://tgoyemek.com> in your browser.
2. DevTools → Network, click any request to `api.tgoapis.com`, copy the
   `authorization: Bearer …` header value (the JWT, without `Bearer `).
3. Save it:

   ```sh
   tgo config token <JWT>            # or: pbpaste | tgo config token
   tgo addresses                     # now works; lists saved addresses
   tgo config location --address is  # set default from a saved-address label
   ```

The token is long-lived (~years). Config lives in `~/.config/tgoyemek/config.toml`
(`chmod 600`); override per-call with `TGO_TOKEN`, `TGO_LAT`, `TGO_LNG`.

## Usage

```sh
tgo search burger                   # search by name / cuisine / dish
tgo restaurants --open -n 30        # 30 open restaurants near your default location
tgo restaurants --lat 41.11 --lng 29.02
tgo menu 17346                      # menu + prices
tgo menu 17346 --json | jq          # raw payload
```

## How it works

The consumer API is a set of bearer-authenticated JSON microservices under
`api.tgoapis.com`, keyed by path prefix (`web-discovery-…`, `web-restaurant-…`,
`web-user-…`, `web-checkout-…`). No request signing. See `src/tgoyemek/client.py`.

## License

MIT
