# lidl-plus-mcp

Unofficial [Model Context Protocol](https://modelcontextprotocol.io) server for **Lidl Plus**. It lets an AI assistant
(Claude Code, Claude Desktop, any MCP client) see your coupons, activate them before you shop, and analyse your own
receipts: price history, spending per month and per store, products you buy most.

> **Unofficial.** Not affiliated with or endorsed by Lidl. It uses the same private API as the Lidl Plus mobile app,
> which can change or break at any time, and using it may conflict with Lidl's terms. Use it only with your own account
> and at your own risk. Read-only except for coupon activation.

## Tools

| Tool | What it does |
|---|---|
| `lidl_auth_status` | Logged in? Country, home store label, number of receipts |
| `lidl_coupons` | Coupons usable in your store, including store-specific deals (filter by name, only inactive) |
| `lidl_activate_coupon` | Activate one coupon |
| `lidl_activate_all_coupons` | Activate every inactive coupon so none is missed at the till |
| `lidl_deactivate_coupon` | Deactivate one coupon |
| `lidl_coupon_details` | Conditions and details of one coupon |
| `lidl_offers` | Current offers in your favorite store (new and old price, for price comparison) |
| `lidl_brochures` | Current leaflets with dates and PDF links |
| `lidl_store_details` | Opening hours and details of a store (default: favorite) |
| `lidl_countdown` | Seasonal countdown calendar (e.g. Christmas): boxes and opened state |
| `lidl_open_countdown_boxes` | Open all countdown boxes whose date has come (changes your account) |
| `lidl_scratch_cards` | Scratch cards waiting for you (read-only) |
| `lidl_scratch_card` | Scratch one card and return the prize (changes your account) |
| `lidl_tickets` | List receipts (paged) |
| `lidl_ticket` | One receipt with parsed items, unit prices and discount lines |
| `lidl_price_history` | Price of a product over time from your receipts |
| `lidl_spending_summary` | Spending per month and per store, visit counts |
| `lidl_savings_summary` | How much coupons and discounts saved you per month |
| `lidl_frequent_products` | Products you buy most often (for shopping lists) |

Write actions (activate, deactivate, open boxes, scratch) change your account; set them to "ask" in your MCP client if you want a confirmation.

## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/ebursa91/lidl-plus-mcp.git
cd lidl-plus-mcp
uv sync
```

### 1. Log in (you, in your browser)

```bash
uv run lidl-plus-login
```

It prints a Lidl login URL. Open it, sign in (reCAPTCHA or an SMS code may appear), then copy the final
`com.lidlplus.app://callback?code=...` address (browser DevTools > Network tab, or the address bar) and paste it
into the terminal. The code is exchanged for OAuth tokens that are stored in your **OS keychain**
(macOS Keychain, Windows Credential Manager, Secret Service on Linux). Your password is never typed into this
program and is never stored. Refresh tokens rotate, the new one is saved automatically.

### 2. Register with your MCP client

Claude Code:

```bash
claude mcp add --scope user lidl-plus -- uv run --directory /absolute/path/to/lidl-plus-mcp lidl-plus-mcp
```

Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "lidl-plus": {
      "command": "uv",
      "args": ["run", "--directory", "/absolute/path/to/lidl-plus-mcp", "lidl-plus-mcp"],
      "env": { "LIDL_COUNTRY": "PL", "LIDL_HOME_STORE": "City, Street 1" }
    }
  }
}
```

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `LIDL_COUNTRY` | `PL` | Two-letter country code of your Lidl Plus account |
| `LIDL_HOME_STORE` | empty | Free-text label of your store, shown by `lidl_auth_status` |
| `LIDL_STORE_ID` | favorite store from the app | Store key like `PL1234`; set it if you have no favorite store |
| `LIDL_CACHE_DIR` | `~/.cache/lidl-plus-mcp` | Where parsed receipts are cached (files are `chmod 600`, outside the repo) |

Only Poland (`PL`) has been tested. Receipt parsing targets the Polish printed-receipt layout; other countries may need
a tweak in `parse_receipt`.

## Privacy and safety

* No credentials, tokens or personal data are in this repository or sent anywhere except Lidl's own servers.
* Tokens: OS keychain only. Receipt cache: local, `chmod 600`.
* The MCP can **activate coupons** on your account. Everything else is read-only. If you want a confirmation step
  before activation, set that tool to "ask" in your MCP client's permissions.
* The OAuth client id and secret in the source are the public constants of the Lidl Plus app, not yours.

## Development

```bash
uv sync --extra dev
uv run pytest
```

## License

MIT
