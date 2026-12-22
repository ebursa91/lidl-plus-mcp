"""Unofficial Lidl Plus MCP server (stdio)."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import client as lp
from .client import Client

mcp = FastMCP("lidl-plus")
_c: Client | None = None


def c() -> Client:
    global _c
    if _c is None:
        _c = Client()
    return _c


@mcp.tool()
def lidl_auth_status() -> dict:
    """Whether you are logged in, plus country and home store label from the environment."""
    try:
        total = c().tickets(1).get("totalCount")
        return {"logged_in": True, "country": lp.COUNTRY, "home_store": lp.HOME_STORE or None, "receipts": total}
    except Exception as e:
        return {"logged_in": False, "error": str(e)[:120], "hint": "Run: lidl-plus-login"}


@mcp.tool()
def lidl_coupons(query: str = "", only_inactive: bool = False) -> list:
    """Current Lidl Plus coupons usable in your store. Filter by name with `query`. Check before planning a shopping trip."""
    return c().coupons(query, only_inactive)


@mcp.tool()
def lidl_activate_coupon(coupon_id: str) -> str:
    """Activate one coupon (id from lidl_coupons). Changes your Lidl Plus account."""
    c().activate(coupon_id)
    return "activated"


@mcp.tool()
def lidl_activate_all_coupons() -> dict:
    """Activate every inactive coupon for your store (so none is missed at the till). Changes your Lidl Plus account."""
    return c().activate_all()


@mcp.tool()
def lidl_deactivate_coupon(coupon_id: str) -> str:
    """Deactivate one coupon. Changes your Lidl Plus account."""
    c().deactivate(coupon_id)
    return "deactivated"


@mcp.tool()
def lidl_coupon_details(coupon_id: str) -> dict:
    """Conditions and details of one coupon (id from lidl_coupons)."""
    return c().coupon_details(coupon_id)


@mcp.tool()
def lidl_offers() -> list | dict:
    """Current Lidl Plus offers in your favorite store with new and old price (use to compare with other shops)."""
    return c().offers()


@mcp.tool()
def lidl_brochures() -> list | dict:
    """Current leaflets (gazetki) for your favorite store with dates and PDF links."""
    return c().brochures()


@mcp.tool()
def lidl_store_details(store_id: str = "") -> list | dict:
    """Opening hours (next 14 days) and details of a store; default is your favorite store."""
    return c().store_details(store_id or None)


@mcp.tool()
def lidl_countdown() -> dict:
    """Seasonal countdown calendar (e.g. Christmas): boxes, availability dates and which are already opened. Read-only."""
    return c().countdown()


@mcp.tool()
def lidl_open_countdown_boxes(box_id: str = "") -> dict:
    """Open seasonal countdown boxes: all unopened boxes whose date has come (or one by box_id). Changes your Lidl Plus account."""
    return c().open_boxes(box_id)


@mcp.tool()
def lidl_scratch_cards() -> list | dict:
    """Scratch cards (purchase lottery) you can currently scratch. Read-only."""
    return c().lotteries()


@mcp.tool()
def lidl_scratch_card(lottery_id: str) -> dict:
    """Scratch one card (id from lidl_scratch_cards) and return the prize. Changes your Lidl Plus account."""
    return c().redeem_lottery(lottery_id)


@mcp.tool()
def lidl_tickets(page: int = 1, only_favorite: bool = False) -> dict:
    """List receipts (one page, 25 per page)."""
    return c().tickets(page, only_favorite)


@mcp.tool()
def lidl_ticket(ticket_id: str) -> dict:
    """One receipt: store, date, total, parsed items (name, qty, unit price, sum) and discount lines."""
    return lp.parse_receipt(c().ticket(ticket_id))


@mcp.tool()
def lidl_price_history(product: str, max_tickets: int = 60) -> list:
    """Price history of a product from your receipts (substring match on the receipt name, e.g. 'masło')."""
    return lp.price_history(c(), product, max_tickets)


@mcp.tool()
def lidl_spending_summary(max_tickets: int = 100) -> dict:
    """Spending per month and per store (visit counts) from your receipts."""
    return lp.spending_summary(c(), max_tickets)


@mcp.tool()
def lidl_savings_summary(max_tickets: int = 60) -> dict:
    """How much Lidl Plus coupons and discounts saved per month (from discount lines on receipts)."""
    return lp.savings_summary(c(), max_tickets)


@mcp.tool()
def lidl_frequent_products(max_tickets: int = 30, top: int = 30) -> list:
    """Products you buy most often (good for building shopping lists)."""
    return lp.frequent_products(c(), max_tickets, top)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
